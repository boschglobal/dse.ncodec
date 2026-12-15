# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""NCodec streams of a simulation: an input/output signal pair carrying ASCII85 text.

Streams are found by the signal annotations ``CODEC`` (mimetype) and
``ENCODING`` (ascii85 when missing).
"""

import logging
from collections.abc import Iterator
from dataclasses import dataclass

from dse.simulation import Signal, Simulation

from ._ffi.stream import from_fmi_string, to_fmi_string

log = logging.getLogger(__name__)

# Annotation tools (and the annotation name in each) of a stream signal.
CODEC = "dse.standards.fmi-ls-binary-codec"  # "mimetype"
ENCODING = "dse.standards.fmi-ls-binary-to-text"  # "encoding"


@dataclass(frozen=True)
class Stream:
    """One bus: ``rx`` (to the model), ``tx`` (from the model) and the model's mimetype."""

    rx: Signal
    tx: Signal
    mimetype: str

    @property
    def name(self) -> str:
        """The rx signal name without ``_rx``."""
        return self.rx.name.removesuffix("_rx")

    def read(self) -> bytes:
        """Bytes the model sent in its last step."""
        return from_fmi_string(str(self.tx.value))

    def write(self, data: bytes) -> None:
        """Bytes for the model's next step."""
        self.rx.value = to_fmi_string(data) if data else ""


def _params(mimetype: str) -> tuple[str, dict[str, str]]:
    media, *params = (p.strip() for p in mimetype.split(";"))
    return media, dict(p.split("=", 1) for p in params if "=" in p)


def supported(mimetype: str) -> bool:
    """True if NCodec can handle a stream with this mimetype (PDU stream)."""
    media, params = _params(mimetype)
    return (
        media == "application/x-automotive-bus"
        and params.get("type") == "pdu"
        and params.get("interface") == "stream"
        and params.get("schema") == "fbs"
    )


def find_streams(sim: Simulation) -> Iterator[Stream]:
    """Yield the supported streams, in signal order; others are skipped with a warning."""
    groups: dict[str, list[Signal]] = {}
    for signal in sim.signal.values():
        mimetype = signal.annotation(CODEC, "mimetype")
        if mimetype is not None and signal.causality in ("input", "output"):
            groups.setdefault(mimetype, []).append(signal)
    for mimetype, signals in groups.items():
        names = ", ".join(s.name for s in signals)
        encodings = {s.annotation(ENCODING, "encoding", "ascii85") for s in signals}
        if not supported(mimetype) or encodings != {"ascii85"}:
            log.warning("%s: stream not supported by NCodec, skipped", names)
            continue
        rx = [s for s in signals if s.causality == "input"]
        tx = [s for s in signals if s.causality == "output"]
        if len(rx) != 1 or len(tx) != 1:
            log.warning("%s: needs one input and one output signal, skipped", names)
            continue
        yield Stream(rx[0], tx[0], mimetype)


def node_mimetype(mimetype: str, swc_id: int, ecu_id: int) -> bytes:
    """The model's mimetype with this node's ``swc_id`` / ``ecu_id``."""
    media, fields = _params(mimetype)
    fields["swc_id"] = str(swc_id)
    fields["ecu_id"] = str(ecu_id)
    return ";".join([media, *(f"{k}={v}" for k, v in fields.items())]).encode()
