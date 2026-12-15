# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""ctypes bindings of the NCodec C functions (``dse/ncodec/codec.h``).

Raw C results: negative errno for integers, 0 for pointers. The codec keeps
the ``mime_type`` pointer and the stream, so both must outlive it.
"""

import ctypes
import os
import sys
from ctypes import (
    CFUNCTYPE,
    POINTER,
    c_char_p,
    c_int32,
    c_int64,
    c_size_t,
    c_void_p,
)
from pathlib import Path
from typing import Any

from .structs import (
    NCodecConfigItem,
    NCodecInstance,
    NCodecStreamVTable,
    NCodecUtimeOperation,
    TraceLog,
    TraceMessage,
)

#: Environment variable with the path of the NCodec library.
ENV_LIBRARY = "NCODEC_LIBRARY"

# Function pointer types of codec.h (not library symbols).
NCodecLoad = CFUNCTYPE(c_int32, c_char_p, c_char_p)  # (filename, hint)
NCodecOpen = CFUNCTYPE(c_void_p, c_char_p, c_void_p)  # (mime_type, stream)
NCodecCreate = CFUNCTYPE(c_void_p, c_char_p)  # (mime_type)


def _default_path() -> str:
    """The library bundled in the wheel, else the one in the repository build output."""
    name = {"win32": "libabcodec.dll", "darwin": "libabcodec.dylib"}.get(
        sys.platform, "libabcodec.so"
    )
    here = Path(__file__).resolve()
    bundled = here.parents[1] / "lib" / name  # <package>/lib: inside an installed wheel
    if bundled.exists():
        return str(bundled)
    for parent in here.parents:
        if (parent / "dse" / "ncodec" / "codec.h").is_file():
            return str(parent / "dse" / "build" / "_out" / "abcodec" / "lib" / name)
    raise FileNotFoundError(
        f"NCodec library {name} is not bundled; set {ENV_LIBRARY} to its absolute path"
    )


def _bind(lib: ctypes.CDLL) -> None:
    """Declare the C prototypes (without them ctypes assumes ``int`` and truncates pointers)."""
    p = c_void_p

    # Codec creation and configuration.
    lib.ncodec_create.restype = p
    lib.ncodec_create.argtypes = [c_char_p]

    lib.ncodec_config.restype = None  # void in C.
    lib.ncodec_config.argtypes = [p, NCodecConfigItem]

    lib.ncodec_stat.restype = NCodecConfigItem  # Struct by value.
    lib.ncodec_stat.argtypes = [p, POINTER(c_int32)]

    # Message I/O.
    lib.ncodec_write.restype = c_int32
    lib.ncodec_write.argtypes = [p, p]  # (NCODEC*, NCodecMessage*)

    lib.ncodec_read.restype = c_int32
    lib.ncodec_read.argtypes = [p, p]

    # Stream operations.
    lib.ncodec_flush.restype = c_int32
    lib.ncodec_flush.argtypes = [p]

    lib.ncodec_truncate.restype = c_int32
    lib.ncodec_truncate.argtypes = [p]

    # Resource management.
    lib.ncodec_close.restype = None
    lib.ncodec_close.argtypes = [p]

    def release_trace_refs(result, _func, args):
        address = getattr(args[0], "value", args[0])
        _trace_refs.pop(address, None)
        return result

    lib.ncodec_close.errcheck = release_trace_refs

    lib.ncodec_seek.restype = c_int64
    lib.ncodec_seek.argtypes = [p, c_size_t, c_int32]

    lib.ncodec_tell.restype = c_int64
    lib.ncodec_tell.argtypes = [p]

    lib.ncodec_utime.restype = c_int32
    lib.ncodec_utime.argtypes = [p, NCodecUtimeOperation]

    # Buffer stream creation (dse/ncodec/stream/stream.h).
    lib.ncodec_buffer_stream_create.restype = p
    lib.ncodec_buffer_stream_create.argtypes = [c_size_t]


def load(path: os.PathLike | None = None) -> ctypes.CDLL:
    """Load the NCodec library and declare its prototypes.

    Lookup: ``path``, then ``$NCODEC_LIBRARY``, then ``_default_path()``.
    """
    target = os.fspath(path) if path else (os.environ.get(ENV_LIBRARY) or _default_path())
    if sys.platform == "win32" and os.path.isabs(target):
        os.add_dll_directory(os.path.dirname(target))  # Dependent DLLs.
    lib = ctypes.CDLL(target)
    _bind(lib)
    return lib


def ncodec_open(lib: ctypes.CDLL, mime_type: bytes, stream: int) -> int:
    """The integrator's ``ncodec_open()``: create a codec and attach ``stream``.

    Returns the ``NCODEC*`` address, or 0 on failure.
    """
    nc = lib.ncodec_create(mime_type)
    if not nc:
        return 0
    instance = NCodecInstance.from_address(nc)  # NCODEC* is an NCodecInstance*
    instance.stream = ctypes.cast(stream, POINTER(NCodecStreamVTable))
    return nc


# C keeps only the raw function pointers: keep the ctypes callbacks alive here,
# by NCODEC* address (a new codec at the same address replaces a closed one).
_trace_refs: dict[int, tuple[Any, Any, Any]] = {}


def set_trace(nc: int, write=None, read=None, log=None) -> None:
    """Install Python trace callbacks in the codec (None = not set).

    ``write(nc, msg)`` / ``read(nc, msg)``: after a successful write / read;
    ``msg`` is the message address, e.g. ``NCodecPdu.from_address(msg)``.
    Copy the payload inside the callback. ``log(nc, level, text)``: level is
    ``NCODEC_LOG_*``, text is bytes. Exceptions in callbacks are ignored.
    """
    # A function pointer type called without arguments is NULL (ctypes rejects None).
    cb_write = TraceMessage(write) if write else TraceMessage()
    cb_read = TraceMessage(read) if read else TraceMessage()
    cb_log = TraceLog(log) if log else TraceLog()
    _trace_refs[nc] = (cb_write, cb_read, cb_log)

    instance = NCodecInstance.from_address(nc)
    instance.trace.write = cb_write
    instance.trace.read = cb_read
    instance.trace.log = cb_log
