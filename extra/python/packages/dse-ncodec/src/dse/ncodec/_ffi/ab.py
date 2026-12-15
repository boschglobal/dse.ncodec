# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""ctypes mirror of the AB codec types (``interface/frame.h``, ``interface/pdu.h``).

Only the CAN transport of ``NCodecPdu`` is mapped; padding keeps the C layout.
"""

from ctypes import (
    POINTER,
    Structure,
    Union,
    alignment,
    c_double,
    c_int,
    c_size_t,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    c_void_p,
    sizeof,
)

# -------------------------- frame.h --------------------------------------

# NCodecCanFrameType
CAN_BASE_FRAME = 0  # 11-bit ID
CAN_EXTENDED_FRAME = 1  # 29-bit ID
CAN_FD_BASE_FRAME = 2
CAN_FD_EXTENDED_FRAME = 3


class _CanSender(Structure):
    """Sender of an ``NCodecCanMessage``."""

    _fields_ = [("bus_id", c_uint8), ("node_id", c_uint8), ("interface_id", c_uint8)]


class _CanTiming(Structure):
    """Timing of an ``NCodecCanMessage`` (ns)."""

    _fields_ = [("send", c_uint64), ("arb", c_uint64), ("recv", c_uint64)]


class NCodecCanMessage(Structure):
    """Mirrors ``NCodecCanMessage``. On read, ``buffer`` belongs to the codec: copy it."""

    _fields_ = [
        ("frame_id", c_uint32),
        ("buffer", POINTER(c_uint8)),
        ("len", c_size_t),
        ("frame_type", c_int),  # enum NCodecCanFrameType
        ("__reserved__", c_uint64 * 2),
        ("sender", _CanSender),
        ("timing", _CanTiming),
    ]


# -------------------------- pdu.h ----------------------------------------

# NCodecPduTransportType
NCODEC_PDU_TRANSPORT_NONE = 0
NCODEC_PDU_TRANSPORT_CAN = 1
NCODEC_PDU_TRANSPORT_IP = 2
NCODEC_PDU_TRANSPORT_STRUCT = 3
NCODEC_PDU_TRANSPORT_FLEXRAY = 4

# NCodecPduCanFrameFormat
PDU_CAN_BASE_FRAME = 0
PDU_CAN_EXTENDED_FRAME = 1
PDU_CAN_FD_BASE_FRAME = 2
PDU_CAN_FD_EXTENDED_FRAME = 3

# NCodecPduCanFrameType
PDU_CAN_FRAME_DATA = 0
PDU_CAN_FRAME_REMOTE = 1
PDU_CAN_FRAME_ERROR = 2
PDU_CAN_FRAME_OVERLOAD = 3

# Size of the C transport union (largest member: FlexRay), by pointer size and
# uint64_t alignment, as measured with the C compilers of each platform.
_TRANSPORT_SIZE = {
    (8, 8): 184,  # 64-bit Linux and Windows
    (4, 8): 160,  # 32-bit Windows
    (4, 4): 156,  # 32-bit Linux
}[(sizeof(c_void_p), alignment(c_uint64))]


class NCodecPduCanMessageMetadata(Structure):
    """Mirrors ``NCodecPduCanMessageMetadata``."""

    _fields_ = [
        ("frame_format", c_int),  # PDU_CAN_*_FRAME
        ("frame_type", c_int),  # PDU_CAN_FRAME_*
        ("interface_id", c_uint32),
        ("network_id", c_uint32),
    ]


class _Transport(Union):
    """The ``transport`` union (``_align`` gives it the alignment of the C union)."""

    _fields_ = [
        ("can_message", NCodecPduCanMessageMetadata),
        ("_size", c_uint8 * _TRANSPORT_SIZE),
        ("_align", c_uint64),
    ]


class NCodecPdu(Structure):
    """Mirrors ``NCodecPdu``. On read, ``payload`` belongs to the codec: copy it."""

    _fields_ = [
        ("id", c_uint32),
        ("payload", POINTER(c_uint8)),
        ("payload_len", c_size_t),
        ("ecu_id", c_uint16),
        ("swc_id", c_uint32),
        ("transport_type", c_int),  # NCODEC_PDU_TRANSPORT_*
        ("transport", _Transport),
        ("simulation_time", c_double),
        ("pdu_time", c_double),  # deprecated in C, kept for the layout
    ]
