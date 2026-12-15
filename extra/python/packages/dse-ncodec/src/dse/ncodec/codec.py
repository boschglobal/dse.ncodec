# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""PDU codec node on a buffer stream."""

import ctypes
import errno
from ctypes import byref

from ._ffi import capi
from ._ffi.stream import set_stream_bytes, stream_bytes
from .exceptions import NCodecError, check
from .pdu import Pdu

_lib: ctypes.CDLL | None = None


def _library() -> ctypes.CDLL:
    """The NCodec library, loaded on first use."""
    global _lib
    if _lib is None:
        _lib = capi.load()
    return _lib


class Codec:
    """One node of a PDU stream. Create it with ``ncodec.open()``."""

    def __init__(self, mime: bytes):
        self._lib = _library()
        self._mime = mime  # the codec keeps the pointer: must outlive it
        stream = self._lib.ncodec_buffer_stream_create(0)
        self._nc = capi.ncodec_open(self._lib, self._mime, stream)
        if not self._nc:
            raise NCodecError(errno.EINVAL, "ncodec_open: codec not created")

    def write(self, pdu: Pdu) -> int:
        """Write a PDU. Returns the payload length."""
        return check(self._lib.ncodec_write(self._nc, byref(pdu)), "ncodec_write")

    def flush(self) -> int:
        """Encode the written PDUs into the stream. Returns the stream size."""
        return check(self._lib.ncodec_flush(self._nc), "ncodec_flush")

    def read(self) -> Pdu | None:
        """Read the next PDU (payload copied), or None when there are no more."""
        pdu = Pdu()
        rc = self._lib.ncodec_read(self._nc, byref(pdu))
        if rc == -errno.ENOMSG:
            return None
        check(rc, "ncodec_read")
        pdu.data = pdu.data  # the codec owns the payload memory and reuses it: copy it
        return pdu

    def rewind(self) -> None:
        """Read the stream again from the beginning (e.g. own flushed PDUs).

        Resets the reader: PDUs written but not flushed are discarded.
        """
        self.set_stream_bytes(self.stream_bytes())

    def truncate(self) -> None:
        """End of a cycle: reset the stream and the reader."""
        check(self._lib.ncodec_truncate(self._nc), "ncodec_truncate")

    def stream_bytes(self) -> bytes:
        """Copy of the stream content (outgoing data)."""
        return stream_bytes(self._lib, self._nc)

    def set_stream_bytes(self, data: bytes) -> None:
        """Replace the stream content (incoming data) and reset the reader.

        PDUs written but not flushed are discarded.
        """
        set_stream_bytes(self._lib, self._nc, data)

    def close(self) -> None:
        if self._nc:
            self._lib.ncodec_close(self._nc)
            self._nc = 0

    def __enter__(self) -> "Codec":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def open(swc_id: int, ecu_id: int, loopback: bool = False) -> Codec:
    """Open a PDU codec node.

    Args:
        swc_id: Software component ID; set on PDUs written without one.
        ecu_id: ECU ID; set on PDUs written without one.
        loopback: Also read own PDUs (same ``swc_id``), dropped by default.
    """
    mime = (
        "application/x-automotive-bus; interface=stream;type=pdu;"
        f"schema=fbs;swc_id={swc_id};ecu_id={ecu_id}"
    )
    if loopback:
        mime += ";loopback=1"
    return Codec(mime.encode())
