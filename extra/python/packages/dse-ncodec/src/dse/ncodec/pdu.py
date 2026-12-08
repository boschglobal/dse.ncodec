# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""``Pdu``: the C ``NCodecPdu`` with ``data`` (bytes) and ``meta`` (transport metadata)."""

from ctypes import POINTER, c_uint8, cast, string_at
from dataclasses import dataclass, fields

from . import ab
from .ab import NCodecPdu


@dataclass(frozen=True, slots=True)
class CanMeta:
    """CAN transport metadata (mirrors ``NCodecPduCanMessageMetadata``)."""

    frame_format: int = ab.PDU_CAN_BASE_FRAME  # ab.PDU_CAN_*_FRAME
    frame_type: int = ab.PDU_CAN_FRAME_DATA  # ab.PDU_CAN_FRAME_*
    interface_id: int = 0
    network_id: int = 0


# All metadata types. Grows with the transports: CanMeta | FlexRayMeta | ...
Meta = CanMeta

# Metadata type -> (C transport_type, member of the C transport union).
# New transport: map it in _ffi/ab.py, add a Meta dataclass and an entry here.
_TRANSPORTS: dict[type[Meta], tuple[int, str]] = {
    CanMeta: (ab.NCODEC_PDU_TRANSPORT_CAN, "can_message"),
}


class Pdu(NCodecPdu):
    """A PDU. ``swc_id`` / ``ecu_id`` 0 = use the values of the codec."""

    @property
    def data(self) -> bytes:
        """Copy of the payload bytes (``b""`` when there is none)."""
        if self.payload and self.payload_len:
            return string_at(self.payload, self.payload_len)
        return b""

    @data.setter
    def data(self, value: bytes) -> None:
        """Set ``payload`` to a copy of ``value``, owned by this PDU."""
        self._data = (c_uint8 * len(value)).from_buffer_copy(value)  # owner of the memory
        self.payload = cast(self._data, POINTER(c_uint8)) if value else POINTER(c_uint8)()
        self.payload_len = len(value)

    @property
    def meta(self) -> Meta | None:
        """Copy of the transport metadata, or None (no or unmapped transport)."""
        for cls, (transport_type, member) in _TRANSPORTS.items():
            if transport_type == self.transport_type:
                c_meta = getattr(self.transport, member)
                return cls(**{f.name: getattr(c_meta, f.name) for f in fields(cls)})
        return None

    @meta.setter
    def meta(self, value: Meta | None) -> None:
        """Set ``transport_type`` and the matching member of the C union."""
        if value is None:
            self.transport_type = ab.NCODEC_PDU_TRANSPORT_NONE
            return
        self.transport_type, member = _TRANSPORTS[type(value)]
        c_meta = getattr(self.transport, member)
        for f in fields(value):
            setattr(c_meta, f.name, getattr(value, f.name))
