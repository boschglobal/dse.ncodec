# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

import ctypes
from ctypes import POINTER, c_uint8

from dse.ncodec._ffi import capi
from dse.ncodec._ffi.ab import NCodecCanMessage, NCodecPdu


def can_mime(node_id: int = 0) -> bytes:
    """MIME type of a CAN frame codec. ``node_id`` 0 = not set."""
    mime = (
        "application/x-automotive-bus; interface=stream;type=frame;"
        "bus=can;schema=fbs;bus_id=1;interface_id=1"
    )
    if node_id:
        mime += f";node_id={node_id}"
    return mime.encode()  # Converts the string into bytes


def pdu_mime(swc_id: int, ecu_id: int, loopback: bool = False) -> bytes:
    """MIME type of a PDU codec.

    The codec drops PDUs whose swc_id equals its own, unless loopback=1.
    PDUs written without swc_id/ecu_id get the values given here.
    """
    mime = (
        "application/x-automotive-bus; interface=stream;type=pdu;"
        f"schema=fbs;swc_id={swc_id};ecu_id={ecu_id}"
    )
    if loopback:
        mime += ";loopback=1"
    return mime.encode()


def set_payload(msg: NCodecCanMessage, data: bytes) -> None:
    """Write path: point msg.buffer/len at a copy of ``data``.

    The array is stored on ``msg`` so it stays alive until ncodec_write()
    has returned (the codec copies the payload during that call).
    """
    msg._payload = (c_uint8 * len(data)).from_buffer_copy(data)  # actual payload data
    msg.buffer = ctypes.cast(
        msg._payload, POINTER(c_uint8)
    )  # assigning address of the payload array to the buffer field of NCodecCanMessage
    msg.len = len(data)


def set_pdu_payload(pdu: NCodecPdu, data: bytes) -> None:
    """Write path: point pdu.payload/payload_len at a copy of ``data``.

    The array is stored on ``pdu`` so it stays alive until ncodec_write()
    has returned (the codec copies the payload during that call).
    """
    pdu._payload = (c_uint8 * len(data)).from_buffer_copy(data)
    pdu.payload = ctypes.cast(pdu._payload, POINTER(c_uint8))
    pdu.payload_len = len(data)


def get_payload(msg: NCodecCanMessage) -> bytes:
    """Read path: copy the bytes msg.buffer points to.

    msg.buffer points into the codec stream and is valid only until the next
    read/truncate/stream write, so copy it immediately.
    """
    if not msg.buffer or not msg.len:
        return b""
    return ctypes.string_at(
        msg.buffer, msg.len
    )  # Copy the specified number of bytes from the memory address


def get_pdu_payload(pdu: NCodecPdu) -> bytes:
    """Read path: copy the bytes pdu.payload points to (codec owned)."""
    if not pdu.payload or not pdu.payload_len:
        return b""
    return ctypes.string_at(pdu.payload, pdu.payload_len)


def open_node(lib, mime: bytes):
    """Buffer stream + codec. ``mime`` must outlive the codec (caller holds it)."""
    stream = lib.ncodec_buffer_stream_create(0)
    nc = capi.ncodec_open(lib, mime, stream)
    assert nc
    return nc
