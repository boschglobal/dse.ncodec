# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""How NCodecCanMessage crosses between Python and the C codec.

Only the raw mapping is used: ncodec_* functions, ctypes structures, raw
return values. Flow follows tests/cmocka/codec/ab/test_codec.c.
"""

import errno
from ctypes import byref, c_int32

import pytest
from ab_helpers import can_mime, get_payload, open_node, set_payload

from dse.ncodec._ffi.ab import (  # AB codec data types
    CAN_BASE_FRAME,
    CAN_EXTENDED_FRAME,
    CAN_FD_BASE_FRAME,
    NCodecCanMessage,
)
from dse.ncodec._ffi.stream import set_stream_bytes, stream_bytes
from dse.ncodec._ffi.structs import (  # core types
    NCODEC_SEEK_END,
    NCODEC_SEEK_SET,
)

# Write a CAN message into NCodec and read the same message back
pytestmark = pytest.mark.integration


def test_write_then_read_one_node(lib):
    mime = can_mime()  # No node_id: the codec reads its own frames.
    nc = open_node(lib, mime)

    tx = NCodecCanMessage()
    tx.frame_id = 0x123
    tx.frame_type = CAN_EXTENDED_FRAME
    set_payload(tx, b"\x01\x02\x03")

    assert (
        lib.ncodec_seek(nc, 0, NCODEC_SEEK_END) == 0
    )  # Should move the stream position to the end
    assert (
        lib.ncodec_write(nc, byref(tx)) == 3
    )  # Returns the length. Three payload bytes should be written
    assert (
        lib.ncodec_flush(nc) > 0
    )  # should flush the pending codec data into the underlying stream
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)  # move back to the beginning of the stream

    rx = NCodecCanMessage()
    assert lib.ncodec_read(nc, byref(rx)) == 3
    assert rx.frame_id == 0x123
    assert rx.frame_type == CAN_EXTENDED_FRAME
    assert get_payload(rx) == b"\x01\x02\x03"
    # No more messages: the end of the stream is reported as -ENOMSG.
    assert lib.ncodec_read(nc, byref(rx)) == -errno.ENOMSG

    lib.ncodec_close(nc)


# Tests whether it can handle different frame types and payload lengths
@pytest.mark.parametrize(
    "frame_type,length", [(CAN_BASE_FRAME, 8), (CAN_FD_BASE_FRAME, 64), (CAN_BASE_FRAME, 0)]
)
def test_frame_types_and_lengths(lib, frame_type, length):
    mime = can_mime()
    nc = open_node(lib, mime)
    payload = bytes(range(length))

    tx = NCodecCanMessage(
        frame_id=7, frame_type=frame_type
    )  # outgoing message with frame ID 7 and the selected frame type
    if length:
        set_payload(tx, payload)  # Length 0 keeps buffer NULL, len 0.
    lib.ncodec_write(nc, byref(tx))  # Write a message
    lib.ncodec_flush(nc)  # Flush the stream
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)  # move back to the beginning of the stream

    rx = NCodecCanMessage()
    lib.ncodec_read(nc, byref(rx))
    assert rx.frame_type == frame_type and get_payload(rx) == payload
    lib.ncodec_close(nc)


# To test two seperate NCodec nodes communicating with each other
# (stream bytes can be moved between two nodes)
def test_two_nodes_sender_fields(lib):
    mime_a, mime_b = can_mime(node_id=1), can_mime(node_id=2)
    a, b = open_node(lib, mime_a), open_node(lib, mime_b)

    tx = NCodecCanMessage(frame_id=5)
    set_payload(tx, b"\xaa")
    lib.ncodec_write(a, byref(tx))
    lib.ncodec_flush(a)
    set_stream_bytes(lib, b, stream_bytes(lib, a))  # a -> b

    rx = NCodecCanMessage()
    assert lib.ncodec_read(b, byref(rx)) == 1  # 1 byte
    # sender.* is filled by the codec from the MIME type of node a.
    assert (rx.sender.bus_id, rx.sender.node_id, rx.sender.interface_id) == (1, 1, 1)

    # Node a does not receive its own frame (sender node_id filter).
    lib.ncodec_seek(a, 0, NCODEC_SEEK_SET)
    assert lib.ncodec_read(a, byref(rx)) == -errno.ENOMSG

    lib.ncodec_close(a)
    lib.ncodec_close(b)


# Memory management test : Pointer returned by C lib is not valid indefinitely
def test_read_copy_survives_truncate(lib):
    mime = can_mime()
    nc = open_node(lib, mime)
    tx = NCodecCanMessage(frame_id=1)
    set_payload(tx, b"original")
    lib.ncodec_write(nc, byref(tx))
    lib.ncodec_flush(nc)
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)

    rx = NCodecCanMessage()
    lib.ncodec_read(nc, byref(rx))
    kept = get_payload(rx)  # Copy now: rx.buffer points into the stream.
    assert lib.ncodec_truncate(nc) == 0
    assert kept == b"original"
    lib.ncodec_close(nc)


# Test if configuration parameters can be retrieved from an NCodec instance
def test_stat_returns_parameters(lib):
    mime = can_mime(node_id=3)  # Create a node with node_id=3
    nc = open_node(lib, mime)
    items, index = {}, c_int32(0)
    for _ in range(64):  # The C loop ends with index -1 / NULL name.
        item = lib.ncodec_stat(nc, byref(index))
        if index.value < 0 or item.name is None:
            break
        items[item.name] = item.value
        index.value += 1
    assert items.get(b"node_id") == b"3"
    lib.ncodec_close(nc)
