# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""NCodec networks of a simulation and the ``@ncodec`` decorator.

Before each step the model's output streams are decoded (``recv()``); after
it the sent PDUs are encoded into its input streams (``send()``).
"""

import functools
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from types import TracebackType
from typing import Self

from dse.simulation import Simulation, StepFn

from .codec import Codec
from .pdu import Meta, Pdu
from .stream import Stream, find_streams, node_mimetype

SendFn = Callable[[float], Iterable[Pdu]]
ReceiveFn = Callable[[float, Pdu], None]
NetSpec = str | tuple[str, Meta]  # stream name, or stream name and the net's default metadata


class Net:
    """One network: a stream of the simulation and the codec of this node.

    ``meta`` is the default metadata of ``send()`` (e.g. ``CanMeta(...)``).
    """

    def __init__(self, stream: Stream, codec: Codec, meta: Meta | None = None):
        self.stream = stream
        self.codec = codec
        self.meta = meta
        self._senders: list[SendFn] = []
        self._receivers: list[ReceiveFn] = []
        self._received: deque[Pdu] = deque()
        self._pending: list[Pdu] = []  # encoded by push(), so receivers can also send

    def send(self, id: int, data: bytes, meta: Meta | None = None) -> None:
        """Send a PDU in this step (``meta`` defaults to the net's ``meta``)."""
        self._pending.append(Pdu(id=id, data=data, meta=meta if meta is not None else self.meta))

    def recv(self) -> Iterator[Pdu]:
        """Yield (and remove) the PDUs received in this step."""
        while self._received:
            yield self._received.popleft()

    def sender(self, fn: SendFn) -> SendFn:
        """Decorator: ``fn(t)`` returns PDUs to send in each step."""
        self._senders.append(fn)
        return fn

    def receiver(self, fn: ReceiveFn) -> ReceiveFn:
        """Decorator: ``fn(t, pdu)`` is called for each PDU received."""
        self._receivers.append(fn)
        return fn

    def pull(self, t: float) -> None:
        """Decode the model's output stream (before the step)."""
        self._received.clear()
        data = self.stream.read()
        if not data:
            return
        self.codec.set_stream_bytes(data)
        try:
            while (pdu := self.codec.read()) is not None:
                self._received.append(pdu)
                for fn in self._receivers:
                    fn(t, pdu)
        finally:
            self.codec.truncate()

    def push(self, t: float) -> None:
        """Encode the sent PDUs into the model's input stream (after the step)."""
        for fn in self._senders:
            self._pending.extend(fn(t))
        if not self._pending:
            self.stream.write(b"")
            return
        try:
            for pdu in self._pending:
                self.codec.write(pdu)
            self.codec.flush()
            self.stream.write(self.codec.stream_bytes())
        finally:
            self._pending.clear()
            self.codec.truncate()


class NCodec:
    """The networks of a simulation, by name: ``nc.net[name]``.

    Arguments as for ``ncodec()``.
    """

    def __init__(
        self,
        sim: Simulation,
        swc_id: int,
        ecu_id: int,
        nets: Mapping[str, NetSpec] | None = None,
    ):
        self.net: dict[str, Net] = {}
        streams = {s.name: s for s in find_streams(sim)}
        if nets is None:
            nets = {name: name for name in streams}
        try:
            for name, spec in nets.items():
                stream_name, meta = spec if isinstance(spec, tuple) else (spec, None)
                if stream_name not in streams:
                    raise ValueError(f"net {name!r}: no supported stream {stream_name!r}")
                if any(net.stream.name == stream_name for net in self.net.values()):
                    raise ValueError(f"net {name!r}: stream {stream_name!r} already used")
                stream = streams[stream_name]
                codec = Codec(node_mimetype(stream.mimetype, swc_id, ecu_id))
                self.net[name] = Net(stream, codec, meta)
        except BaseException:
            self.close()
            raise

    def pull(self, t: float) -> None:
        """Decode the model's output streams (before the step)."""
        for net in self.net.values():
            net.pull(t)

    def push(self, t: float) -> None:
        """Encode the sent PDUs into the model's input streams (after the step)."""
        for net in self.net.values():
            net.push(t)

    def close(self) -> None:
        for net in self.net.values():
            net.codec.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


class _NCodecStep:
    """Step function wrapper: opens the networks at the first step, ``close()`` closes them."""

    def __init__(self, fn: StepFn, swc_id: int, ecu_id: int, nets: Mapping[str, NetSpec] | None):
        functools.update_wrapper(self, fn, updated=())
        self._fn = fn
        self._args = (swc_id, ecu_id, nets)
        self._nc: NCodec | None = None
        self._sim: Simulation | None = None

    def __call__(self, sim: Simulation, t: float, dt: float) -> None:
        nc = self._nc or self._open(sim)
        nc.pull(t)
        self._fn(sim, t, dt)
        nc.push(t)

    def _open(self, sim: Simulation) -> NCodec:
        nc = NCodec(sim, *self._args)
        used = {net.stream.rx.name for net in sim.network.values() if isinstance(net, Net)}
        for name, net in nc.net.items():
            if name in sim.network or net.stream.rx.name in used:
                nc.close()
                raise ValueError(f"net {name!r}: name or stream already used in sim.network")
        sim.network.update(nc.net)
        self._nc, self._sim = nc, sim
        return nc

    def close(self) -> None:
        try:
            if self._nc is not None and self._sim is not None:
                for name in self._nc.net:
                    self._sim.network.pop(name, None)
                self._nc.close()
            self._nc = self._sim = None
        finally:
            close = getattr(self._fn, "close", None)
            if close is not None:
                close()


def ncodec(
    swc_id: int = 1, ecu_id: int = 1, nets: Mapping[str, NetSpec] | None = None
) -> Callable[[StepFn], StepFn]:
    """Decorator: add the NCodec networks of the simulation to ``sim.network``.

    Args:
        swc_id: Software component ID of this node (not of the model).
        ecu_id: ECU ID of this node.
        nets: Net name -> stream name, or ``(stream name, default Meta)``.
            Default: one net per supported stream, named after the stream.
    """

    def decorate(fn: StepFn) -> StepFn:
        return _NCodecStep(fn, swc_id, ecu_id, nets)

    return decorate
