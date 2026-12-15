# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""How NCodecPdu crosses between Python and the C codec (type=pdu stream).

Same raw mapping as test_ab_frame.py: ncodec_* functions, ctypes structures.
Flow follows dse/ncodec/examples/ab-codec/pdu_cosim.c.
"""

import ctypes
import errno
import sys
from ctypes import byref

import pytest
from ab_helpers import get_pdu_payload, open_node, pdu_mime, set_pdu_payload

from dse.ncodec._ffi.ab import (
    NCODEC_PDU_TRANSPORT_CAN,
    PDU_CAN_EXTENDED_FRAME,
    PDU_CAN_FRAME_DATA,
    NCodecPdu,
)
from dse.ncodec._ffi.capi import set_trace
from dse.ncodec._ffi.stream import set_stream_bytes, stream_bytes
from dse.ncodec._ffi.structs import NCODEC_SEEK_END, NCODEC_SEEK_SET

# Write a PDU into NCodec and read the same PDU back.
pytestmark = pytest.mark.integration


def test_pdu_write_then_read_one_node(lib):
    mime = pdu_mime(swc_id=1, ecu_id=1, loopback=True)  # loopback: reads own PDUs
    nc = open_node(lib, mime)

    tx = NCodecPdu(id=42)
    set_pdu_payload(tx, b"Hello")

    assert (
        lib.ncodec_seek(nc, 0, NCODEC_SEEK_END) == 0
    )  # write to the end of the stream to avoid overwriting existing data (if any)
    assert (
        lib.ncodec_write(nc, byref(tx)) == 5
    )  # Python passes the PDU to C library. Returns the payload length
    assert lib.ncodec_flush(nc) > 0
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)

    rx = NCodecPdu()
    assert lib.ncodec_read(nc, byref(rx)) == 5
    assert rx.id == 42
    assert get_pdu_payload(rx) == b"Hello"
    assert rx.swc_id == 1 and rx.ecu_id == 1  # defaults from the MIME type
    assert lib.ncodec_read(nc, byref(rx)) == -errno.ENOMSG  # no more message left to read

    lib.ncodec_close(nc)


# CAN transport metadata survives the round trip.
def test_pdu_can_transport_metadata(lib):
    mime = pdu_mime(swc_id=1, ecu_id=1, loopback=True)
    nc = open_node(lib, mime)

    tx = NCodecPdu(id=0x123, transport_type=NCODEC_PDU_TRANSPORT_CAN)  # create a CAN transport PDU

    # Fill in the CAN metadata
    tx.transport.can_message.frame_format = PDU_CAN_EXTENDED_FRAME
    tx.transport.can_message.frame_type = PDU_CAN_FRAME_DATA
    tx.transport.can_message.interface_id = 2
    tx.transport.can_message.network_id = 3

    set_pdu_payload(tx, b"\x01\x02\x03")  # attach the payload

    assert lib.ncodec_write(nc, byref(tx)) == 3
    assert lib.ncodec_flush(nc) > 0
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)

    rx = NCodecPdu()
    assert lib.ncodec_read(nc, byref(rx)) == 3
    assert rx.transport_type == NCODEC_PDU_TRANSPORT_CAN
    assert rx.transport.can_message.frame_format == PDU_CAN_EXTENDED_FRAME
    assert rx.transport.can_message.interface_id == 2
    assert rx.transport.can_message.network_id == 3
    assert get_pdu_payload(rx) == b"\x01\x02\x03"

    lib.ncodec_close(nc)


# Two nodes: the receiver sees the PDU, the sender does not (swc_id filter).
def test_pdu_two_nodes_sender_filter(lib):
    mime_a = pdu_mime(swc_id=1, ecu_id=1)
    mime_b = pdu_mime(swc_id=2, ecu_id=2)
    node_a = open_node(lib, mime_a)
    node_b = open_node(lib, mime_b)

    tx = NCodecPdu(id=7)
    set_pdu_payload(tx, b"ping")
    assert lib.ncodec_write(node_a, byref(tx)) == 4  # node A writes the PDU (sender)
    assert lib.ncodec_flush(node_a) > 0
    data = stream_bytes(lib, node_a)  # what goes onto the "bus"

    # Node B receives it, sender identified by swc_id.
    set_stream_bytes(lib, node_b, data)  # loads the encoded stream data into node B's stream
    rx = NCodecPdu()
    assert lib.ncodec_read(node_b, byref(rx)) == 4  # node B reads and decodes the stream data
    assert rx.id == 7 and rx.swc_id == 1
    assert get_pdu_payload(rx) == b"ping"

    # Node A gets its own PDU back from the bus: filtered out.
    set_stream_bytes(lib, node_a, data)  # stream data is loaded into node A's stream
    assert (
        lib.ncodec_read(node_a, byref(rx)) == -errno.ENOMSG
    )  # since loopback is disabled it filters its own PDU

    lib.ncodec_close(node_a)
    lib.ncodec_close(node_b)


# Purpose : If C codec itself can record the stream into a binary file
# The AB codec's own file trace (NCODEC_TRACE_PATH): the codec dumps the stream
# it reads into ncodec.<ecu>-<cc>-<swc>.bin. No Python code involved.
def test_pdu_file_trace(lib, tmp_path, monkeypatch):
    # monkeypatch allows you to temporarily modify env variables and other objects during testing
    monkeypatch.setenv("NCODEC_TRACE_PATH", str(tmp_path))  # read at codec creation
    if sys.platform == "win32":
        # The MinGW-built DLL reads the environment through msvcrt.dll, which
        # does not see variables set by Python (UCRT). Set it there as well.
        ctypes.CDLL("msvcrt")._putenv(f"NCODEC_TRACE_PATH={tmp_path}".encode())
    try:
        nc = open_node(lib, pdu_mime(swc_id=1, ecu_id=1, loopback=True))

        tx = NCodecPdu(id=42)
        set_pdu_payload(tx, b"Hello")
        assert lib.ncodec_write(nc, byref(tx)) == 5
        assert lib.ncodec_flush(nc) > 0
        lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)
        rx = NCodecPdu()
        assert lib.ncodec_read(nc, byref(rx)) == 5
        assert (
            lib.ncodec_read(nc, byref(rx)) == -errno.ENOMSG
        )  # end of the read cycle writes the trace
        lib.ncodec_close(nc)  # closes (flushes) the file

        files = list(tmp_path.glob("ncodec.*.bin"))
        assert (
            len(files) == 1 and files[0].stat().st_size > 0
        )  # asserts exact one trace file was created and has data
    finally:
        if sys.platform == "win32":
            ctypes.CDLL("msvcrt")._putenv(b"NCODEC_TRACE_PATH=")  # empty value removes it


# Purpose : If C codec can call Python functions whenever it successfully reads or writes a PDU message
# Python functions installed into the codec trace vtable.
def test_pdu_python_trace(lib):
    events = []

    # define write callback
    def on_write(nc, msg):
        pdu = NCodecPdu.from_address(msg)  # msg = NCodecPdu* of this codec
        events.append(("TX", pdu.id, get_pdu_payload(pdu)))  # copy payload now

    # define read callback
    def on_read(nc, msg):
        pdu = NCodecPdu.from_address(msg)
        events.append(("RX", pdu.id, get_pdu_payload(pdu)))

    nc = open_node(lib, pdu_mime(swc_id=1, ecu_id=1, loopback=True))
    set_trace(nc, write=on_write, read=on_read)  # register callbacks

    tx = NCodecPdu(id=42)
    set_pdu_payload(tx, b"Hello")
    assert (
        lib.ncodec_write(nc, byref(tx)) == 5
    )  # with ncodec_write C implementation invokes the registered Python write callback --> adds ("TX", 42, b"Hello") to events
    assert lib.ncodec_flush(nc) > 0
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)
    rx = NCodecPdu()
    assert (
        lib.ncodec_read(nc, byref(rx)) == 5
    )  # with ncodec_read C implementation invokes the registered Python read callback --> adds ("RX", 42, b"Hello") to events
    assert lib.ncodec_read(nc, byref(rx)) == -errno.ENOMSG  # failed reads are not traced

    assert events == [("TX", 42, b"Hello"), ("RX", 42, b"Hello")]
    lib.ncodec_close(nc)
