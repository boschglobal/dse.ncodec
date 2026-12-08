# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Copy codec stream content in and out of Python, and to / from FMI strings."""

import base64
import ctypes
from ctypes import POINTER, byref, c_size_t, c_uint8

from .structs import (
    NCODEC_POS_NC,
    NCODEC_SEEK_RESET,
    NCODEC_SEEK_SET,
    NCodecInstance,
)


def stream_bytes(lib, nc) -> bytes:
    """Copy of the stream content."""
    vtable = NCodecInstance.from_address(nc).stream.contents
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)
    data = POINTER(c_uint8)()
    length = c_size_t(0)
    assert vtable.read(nc, byref(data), byref(length), NCODEC_POS_NC) >= 0
    return ctypes.string_at(data, length.value) if length.value else b""


def set_stream_bytes(lib, nc, data: bytes) -> None:
    """Replace the stream content and rewind it (as the SimBus does)."""
    vtable = NCodecInstance.from_address(nc).stream.contents
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_RESET)
    buf = (c_uint8 * len(data)).from_buffer_copy(data)
    assert vtable.write(nc, ctypes.addressof(buf), len(data)) == len(data)
    lib.ncodec_seek(nc, 0, NCODEC_SEEK_SET)


def to_fmi_string(data: bytes) -> str:
    """Bytes -> ASCII85 text (as ``ncodec_ascii85_encode()``)."""
    return base64.a85encode(data).decode("ascii")


def from_fmi_string(text: str) -> bytes:
    """ASCII85 text -> bytes."""
    return base64.a85decode(text.encode("ascii")) if text else b""
