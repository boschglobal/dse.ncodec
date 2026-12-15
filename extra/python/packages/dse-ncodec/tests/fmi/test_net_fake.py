# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Simulation.run + @ncodec on the fake model (needs the NCodec library, no FMU).

The step functions are the same as with ``fmpy_cosim``: only the runner differs.
"""

import pytest
from fake_model import FakeBusModel, Values, stream_signals

from dse.ncodec import CanMeta, NCodec, Pdu, ab, ncodec

FD = CanMeta(frame_format=ab.PDU_CAN_FD_BASE_FRAME)
pytestmark = pytest.mark.integration


def two_bus_model() -> FakeBusModel:
    """Streams on bus 0 and bus 1; the model echoes bus 0 only."""
    v = Values()
    return FakeBusModel([stream_signals(v, b, c) for b in (0, 1) for c in ("input", "output")])


def test_send_and_recv_round_trip(lib):
    model = FakeBusModel()  # echoes every PDU in its next step
    received = []

    model.sim.end_time = 0.3

    @ncodec(swc_id=1, ecu_id=1, nets={"CAN": ("network_0_0", FD)})
    def do_step(sim, t, dt):
        if t == 0:
            sim.network["CAN"].send(0x123, b"Hello")
        received.extend((t, pdu) for pdu in sim.network["CAN"].recv())

    with model.sim.run(do_step):
        pass

    assert model.closed == 1
    assert model.sim.network == {}  # removed after the run
    assert len(received) == 1  # sent at t=0, echoed in the first step
    t, pdu = received[0]
    assert t == pytest.approx(0.1)
    assert (pdu.id, pdu.data, pdu.swc_id) == (0x123, b"Hello", 63)  # sent by the model node
    assert pdu.meta == FD


def test_default_net_names(lib):
    model = FakeBusModel()
    names = []

    model.sim.end_time = 0.1

    @ncodec(swc_id=1, ecu_id=1)  # configures itself: one net per stream
    def do_step(sim, t, dt):
        names.extend(sim.network)

    with model.sim.run(do_step):
        pass
    assert names == ["network_0_0"]


def test_no_arguments(lib):
    model = FakeBusModel()
    received = []

    model.sim.end_time = 0.2

    @ncodec()  # default node identity, one net per stream
    def do_step(sim, t, dt):
        if t == 0:
            sim.network["network_0_0"].send(0x123, b"Hello")
        received.extend(sim.network["network_0_0"].recv())

    with model.sim.run(do_step):
        pass
    assert [(p.id, p.data, p.swc_id) for p in received] == [(0x123, b"Hello", 63)]


def test_stacked_decorators(lib):
    model = two_bus_model()
    names, received = [], []

    model.sim.end_time = 0.2

    @ncodec(swc_id=1, ecu_id=1, nets={"A": ("network_0_0", FD)})
    @ncodec(swc_id=2, ecu_id=2, nets={"B": ("network_1_0", FD)})
    def do_step(sim, t, dt):
        names.append(sorted(sim.network))
        if t == 0:
            sim.network["A"].send(1, b"a")
        received.extend(pdu.id for pdu in sim.network["A"].recv())

    with model.sim.run(do_step):
        pass
    assert names == [["A", "B"], ["A", "B"]]
    assert received == [1]
    assert model.sim.network == {}


@pytest.mark.parametrize(
    "outer, inner",
    [
        ({"A": "network_0_0"}, {"A": "network_1_0"}),  # same name
        ({"A": "network_0_0"}, {"B": "network_0_0"}),  # same stream
    ],
)
def test_stacked_decorators_clash(lib, outer, inner):
    model = two_bus_model()

    model.sim.end_time = 0.1

    @ncodec(swc_id=1, ecu_id=1, nets=outer)
    @ncodec(swc_id=2, ecu_id=2, nets=inner)
    def do_step(sim, t, dt):
        pass

    with pytest.raises(ValueError, match="already used"):
        with model.sim.run(do_step):
            pass
    assert model.closed == 1
    assert model.sim.network == {}


def test_named_net_with_default_meta(lib):
    model = FakeBusModel()
    with NCodec(model.sim, swc_id=1, ecu_id=1, nets={"CAN_1": ("network_0_0", FD)}) as nc:
        net = nc.net["CAN_1"]
        net.send(1, b"a")  # the net's metadata
        net.send(2, b"b", CanMeta(interface_id=5))
        nc.push(t=0)
        model.step()
        nc.pull(t=model.sim.time)
        assert [(p.id, p.meta) for p in net.recv()] == [(1, FD), (2, CanMeta(interface_id=5))]
        assert list(net.recv()) == []  # recv() consumes


def test_sender_and_receiver_decorators(lib):
    model = FakeBusModel()
    first, second = [], []
    with NCodec(model.sim, swc_id=1, ecu_id=1) as nc:
        net = nc.net["network_0_0"]

        @net.sender
        def source(t):
            yield Pdu(id=7, data=b"x", meta=CanMeta())

        net.receiver(lambda t, pdu: first.append(pdu.id))
        net.receiver(lambda t, pdu: second.append(pdu.id))
        nc.push(t=0)
        model.step()
        nc.pull(t=model.sim.time)
    assert first == second == [7]


def test_receiver_can_reply(lib):
    model = FakeBusModel()  # echoes every PDU in its next step
    with NCodec(model.sim, swc_id=1, ecu_id=1) as nc:
        net = nc.net["network_0_0"]
        net.receiver(lambda t, pdu: net.send(pdu.id + 1, b"reply") if pdu.id == 7 else None)
        net.send(7, b"x", CanMeta())
        nc.push(t=0)
        model.step()
        nc.pull(t=model.sim.time)  # receives 7, replies 8
        nc.push(t=model.sim.time)
        model.step()
        nc.pull(t=model.sim.time)
        assert [pdu.id for pdu in net.recv()] == [8]


def test_nets_with_the_same_stream_are_rejected(lib):
    model = FakeBusModel()
    with pytest.raises(ValueError, match="stream 'network_0_0' already used"):
        NCodec(model.sim, swc_id=1, ecu_id=1, nets={"A": "network_0_0", "B": "network_0_0"})


def test_nothing_sent_gives_empty_stream(lib):
    model = FakeBusModel()
    with NCodec(model.sim, swc_id=1, ecu_id=1) as nc:
        nc.push(t=0)
        assert model.sim.signal["network_0_0_rx"].value == ""


def test_nets_select_buses(lib):
    sim = two_bus_model().sim
    with NCodec(sim, swc_id=1, ecu_id=1) as nc:
        assert list(nc.net) == ["network_0_0", "network_1_0"]
    with NCodec(sim, swc_id=1, ecu_id=1, nets={"B": "network_1_0"}) as nc:
        assert list(nc.net) == ["B"]
        assert nc.net["B"].stream.rx.name == "network_1_0_rx"
    with pytest.raises(ValueError, match="no supported stream 'network_5_0'"):
        NCodec(sim, swc_id=1, ecu_id=1, nets={"X": "network_5_0"})


def test_ncodec_closed_on_error(lib):
    model = FakeBusModel()

    model.sim.end_time = 1.0

    @ncodec(swc_id=1, ecu_id=1)
    def do_step(sim, t, dt):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        with model.sim.run(do_step):
            pass
    assert model.closed == 1
    assert model.sim.network == {}
