# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""In-memory models for tests: no FMI library, no FMU file.

``FakeBusModel`` has the stream signals of a real FMU (see the brake FMU) and
echoes every PDU received on ``network_{bus}_0_rx`` to ``network_{bus}_0_tx``
in its next step, like the FMU in examples/ab-codec-fmi. The model side has
its own codec (63/63). Run it with ``model.sim.run(do_step)``.
"""

from dse.ncodec import Codec
from dse.ncodec._ffi.stream import from_fmi_string, to_fmi_string
from dse.ncodec.stream import CODEC, ENCODING
from dse.simulation import Signal, Simulation, Value

MIMETYPE = (
    "application/x-automotive-bus; interface=stream; type=pdu; schema=fbs; swc_id=63; ecu_id=63"
)


class Values(dict[str, Value]):
    """Signal values by name; makes the signals of a fake model."""

    def signal(self, name: str, value: Value, causality: str, **annotations) -> Signal:
        self[name] = value

        def set(v: Value) -> None:
            self[name] = v

        return Signal(name, lambda: self[name], set, causality=causality, annotations=annotations)


def stream_signals(
    values: Values,
    bus: int,
    causality: str,
    mimetype: str | None = None,
    encoding: str | None = "ascii85",
) -> Signal:
    """A stream signal with the annotations of an FMI 2 FMU (mimetype, encoding).

    Each bus has its own mimetype. ``encoding=None``: no encoding annotation.
    """
    suffix = "rx" if causality == "input" else "tx"
    annotations = {
        CODEC: {"mimetype": mimetype or MIMETYPE.replace("ecu_id=63", f"ecu_id={63 + bus}")}
    }
    if encoding is not None:
        annotations[ENCODING] = {"encoding": encoding}
    return values.signal(f"network_{bus}_0_{suffix}", "", causality, **annotations)


class FakeBusModel:
    def __init__(self, signals: list[Signal] | None = None, step_size: float = 0.1):
        self.values = Values()
        if signals is None:
            signals = [
                stream_signals(self.values, 0, "input"),
                stream_signals(self.values, 0, "output"),
            ]
        self.sim = Simulation(signals, step_size=step_size)
        self.sim.attach(lambda simulation: self)
        self._node = Codec(MIMETYPE.replace("; ", ";").encode())  # the model's own node
        self._steps = 0
        self.closed = 0

    def step(self) -> None:
        self._steps += 1
        self.sim.time = self._steps * self.sim.step_size
        rx = next(s for s in self.sim.signal.values() if s.name.endswith("rx"))
        tx = next(s for s in self.sim.signal.values() if s.name.endswith("tx"))
        received = []
        raw = from_fmi_string(str(rx.value))
        if raw:
            self._node.set_stream_bytes(raw)
            while (pdu := self._node.read()) is not None:
                received.append(pdu)
            self._node.truncate()
        text = ""
        if received:
            for pdu in received:
                pdu.swc_id = pdu.ecu_id = 0  # the model sends as its own node
                self._node.write(pdu)
            self._node.flush()
            text = to_fmi_string(self._node.stream_bytes())
            self._node.truncate()
        tx.value = text

    def close(self) -> None:
        self.closed += 1
        self._node.close()
