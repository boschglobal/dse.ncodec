# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""ctypes mirror of the structures and constants of ``dse/ncodec/codec.h``.

Field order, types and alignment must match C (checked by the layout tests).
"""

from ctypes import (
    CFUNCTYPE,
    POINTER,
    Structure,
    c_bool,
    c_char_p,
    c_double,
    c_int32,
    c_int64,
    c_size_t,
    c_ssize_t,
    c_uint8,
    c_void_p,
)

# -------------------------- codec.h --------------------------------------

# NCodecStreamSeekOperation
NCODEC_SEEK_SET = 0
NCODEC_SEEK_CUR = 1
NCODEC_SEEK_END = 2
NCODEC_SEEK_RESET = 3  # empty the stream

# NCodecStreamPosOperation
NCODEC_POS_UPDATE = 0  # read the position and advance it
NCODEC_POS_NC = 1  # read the position, no change

# NCodecTraceLogLevel
NCODEC_LOG_TRACE = 0
NCODEC_LOG_DEBUG = 1
NCODEC_LOG_CODEC = 2
NCODEC_LOG_INFO = 3
NCODEC_LOG_NOTICE = 4
NCODEC_LOG_QUIET = 5
NCODEC_LOG_ERROR = 6
NCODEC_LOG_FATAL = 7


# Stream vtable functions. C declares size_t results but returns negative
# errno on error: c_ssize_t keeps those negative in Python.
_StreamRead = CFUNCTYPE(c_ssize_t, c_void_p, POINTER(POINTER(c_uint8)), POINTER(c_size_t), c_int32)
_StreamWrite = CFUNCTYPE(c_ssize_t, c_void_p, c_void_p, c_size_t)
_StreamSeek = CFUNCTYPE(c_int64, c_void_p, c_size_t, c_int32)
_StreamTell = CFUNCTYPE(c_int64, c_void_p)
_StreamEof = CFUNCTYPE(c_int32, c_void_p)
_StreamClose = CFUNCTYPE(c_int32, c_void_p)


class NCodecStreamVTable(Structure):
    """Mirrors ``NCodecStreamVTable``."""

    _fields_ = [
        ("read", _StreamRead),
        ("write", _StreamWrite),
        ("seek", _StreamSeek),
        ("tell", _StreamTell),
        ("eof", _StreamEof),
        ("close", _StreamClose),
    ]


class NCodecConfigItem(Structure):
    """Mirrors ``NCodecConfigItem`` (passed and returned by value)."""

    _fields_ = [("name", c_char_p), ("value", c_char_p)]


class NCodecUtimeOperation(Structure):
    """Mirrors ``NCodecUtimeOperation``."""

    _fields_ = [
        ("simulation_time", c_double),
        ("step_size", c_double),
        ("broadcast", c_bool),
        ("force", c_bool),
    ]


class NCodecVTable(Structure):
    """Mirrors ``NCodecVTable`` (not called from Python: opaque pointers)."""

    _fields_ = [
        (name, c_void_p)
        for name in ("config", "stat", "write", "read", "flush", "truncate", "utime", "close")
    ]


# Trace callbacks (NCodecTraceWrite/Read/Log). msg is an NCodecMessage*: an
# NCodecPdu for type=pdu, an NCodecCanMessage for type=frame.
TraceMessage = CFUNCTYPE(None, c_void_p, c_void_p)  # (NCODEC*, NCodecMessage*)
TraceLog = CFUNCTYPE(None, c_void_p, c_int32, c_char_p)  # (NCODEC*, level, text)


class NCodecTraceVTable(Structure):
    """Mirrors ``NCodecTraceVTable``."""

    _fields_ = [("write", TraceMessage), ("read", TraceMessage), ("log", TraceLog)]


class NCodecInstance(Structure):
    """Mirrors the codec instance that ``NCODEC*`` points to."""

    _fields_ = [
        ("mime_type", c_char_p),
        ("codec", NCodecVTable),
        ("stream", POINTER(NCodecStreamVTable)),
        ("trace", NCodecTraceVTable),
        ("private", c_void_p),
    ]
