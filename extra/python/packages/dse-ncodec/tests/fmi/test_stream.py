# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Streams of a simulation found by mimetype (fake model, no FMU)."""

import pytest
from fake_model import MIMETYPE, FakeBusModel, Values, stream_signals

from dse.ncodec.stream import find_streams, node_mimetype


@pytest.mark.integration
def test_find_streams_by_mimetype(lib):
    (stream,) = find_streams(FakeBusModel().sim)
    assert (stream.rx.name, stream.tx.name, stream.name) == (
        "network_0_0_rx",
        "network_0_0_tx",
        "network_0_0",
    )
    assert "swc_id=63" in stream.mimetype


@pytest.mark.integration
def test_incomplete_streams_skipped(lib, caplog):
    v = Values()
    signals = [
        stream_signals(v, 2, "input"),
        stream_signals(v, 2, "output"),
        stream_signals(v, 1, "input"),  # no tx: skipped
        stream_signals(v, 0, "output"),  # no rx: skipped
    ]
    assert [s.name for s in find_streams(FakeBusModel(signals).sim)] == ["network_2_0"]
    assert "needs one input and one output" in caplog.text


@pytest.mark.integration
def test_same_mimetype_on_two_streams_skipped(lib, caplog):
    v = Values()
    signals = [stream_signals(v, b, c, MIMETYPE) for b in (0, 1) for c in ("input", "output")]
    assert list(find_streams(FakeBusModel(signals).sim)) == []  # which rx goes with which tx?
    assert "network_0_0_rx, network_0_0_tx, network_1_0_rx, network_1_0_tx" in caplog.text


@pytest.mark.integration
def test_unsupported_streams_are_skipped(lib, caplog):
    v = Values()
    frame = "application/x-automotive-bus; interface=stream; type=frame; bus=can"
    signals = [
        stream_signals(v, 0, "input", encoding="base64"),
        stream_signals(v, 0, "output"),
        stream_signals(v, 1, "input", mimetype=frame),
        stream_signals(v, 1, "output", mimetype=frame),
        stream_signals(v, 2, "input"),
        stream_signals(v, 2, "output"),
    ]
    assert [s.name for s in find_streams(FakeBusModel(signals).sim)] == ["network_2_0"]
    assert "not supported" in caplog.text


@pytest.mark.integration
def test_missing_encoding_is_ascii85(lib):
    v = Values()
    signals = [stream_signals(v, 0, c, encoding=None) for c in ("input", "output")]
    assert [s.name for s in find_streams(FakeBusModel(signals).sim)] == ["network_0_0"]


@pytest.mark.integration
def test_stream_write_then_read(lib):
    (stream,) = find_streams(FakeBusModel().sim)
    stream.write(b"")
    assert stream.rx.value == ""  # nothing to send = empty string
    assert stream.read() == b""


def test_node_mimetype_replaces_identity():
    mime = node_mimetype(
        "application/x-automotive-bus; interface=stream; type=pdu; schema=fbs; swc_id=63; ecu_id=63",
        swc_id=1,
        ecu_id=2,
    )
    assert mime == (
        b"application/x-automotive-bus;interface=stream;type=pdu;schema=fbs;swc_id=1;ecu_id=2"
    )
