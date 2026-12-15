# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Pythonic API: ncodec.open(), Pdu and the ncodec.ab types (type=pdu stream)."""

import ctypes
import dataclasses
import errno

import pytest

from dse import ncodec
from dse.ncodec import CanMeta, Pdu, ab
from dse.ncodec._ffi import ab as ffi_ab
from dse.ncodec.exceptions import NCodecError, check
from dse.ncodec.pdu import _TRANSPORTS


def test_ab_reexports_the_ffi_types():
    # No copies: ncodec.ab is the same objects as _ffi.ab (single source of truth).
    for name in ab.__all__:
        assert getattr(ab, name) is getattr(ffi_ab, name)


def test_pdu_has_the_c_layout():
    # Pdu adds no fields: same size, same fields as the C structure (per ABI, as
    # measured with the C compilers; the layout tests compare with the native C).
    expected = {(8, 8): 240, (4, 8): 200, (4, 4): 196}
    abi = (ctypes.sizeof(ctypes.c_void_p), ctypes.alignment(ctypes.c_uint64))
    assert ctypes.sizeof(Pdu) == ctypes.sizeof(ab.NCodecPdu) == expected[abi]
    assert Pdu._fields_ is ab.NCodecPdu._fields_


def test_pdu_data_property():
    pdu = Pdu(id=1)
    assert pdu.data == b""
    assert pdu.payload_len == 0
    pdu.data = b"\x01\x02\x03"
    assert pdu.data == b"\x01\x02\x03"
    assert pdu.payload_len == 3
    pdu.data = b""  # clearing releases the pointer
    assert pdu.data == b""
    assert not pdu.payload
    assert Pdu(id=2, data=b"abc").data == b"abc"  # also as a constructor argument


@pytest.mark.integration
def test_write_then_read_one_node(lib):
    with ncodec.open(swc_id=1, ecu_id=1, loopback=True) as nc:
        assert nc.write(Pdu(id=42, data=b"Hello")) == 5
        assert nc.flush() > 0
        nc.rewind()
        rx = nc.read()
        assert (rx.id, rx.data) == (42, b"Hello")
        assert (rx.swc_id, rx.ecu_id) == (1, 1)  # defaults from the codec
        assert nc.read() is None  # nothing left


@pytest.mark.integration
def test_can_metadata_round_trip(lib):
    pdu = Pdu(id=0x123, data=b"\x01\x02\x03", transport_type=ab.NCODEC_PDU_TRANSPORT_CAN)
    can = pdu.transport.can_message
    can.frame_format = ab.PDU_CAN_EXTENDED_FRAME
    can.frame_type = ab.PDU_CAN_FRAME_DATA
    can.interface_id = 2
    can.network_id = 3
    with ncodec.open(swc_id=1, ecu_id=1, loopback=True) as nc:
        assert nc.write(pdu) == 3
        nc.flush()
        nc.rewind()
        rx = nc.read()
        assert rx.data == b"\x01\x02\x03"
        match rx.transport_type:
            case ab.NCODEC_PDU_TRANSPORT_CAN:
                meta = rx.transport.can_message
                assert meta.frame_format == ab.PDU_CAN_EXTENDED_FRAME
                assert meta.frame_type == ab.PDU_CAN_FRAME_DATA
                assert (meta.interface_id, meta.network_id) == (2, 3)
            case _:
                pytest.fail(f"unexpected transport {rx.transport_type}")


def test_meta_sets_the_c_union():
    pdu = Pdu(id=1, meta=CanMeta(frame_format=ab.PDU_CAN_EXTENDED_FRAME, network_id=3))
    assert pdu.transport_type == ab.NCODEC_PDU_TRANSPORT_CAN
    assert pdu.transport.can_message.frame_format == ab.PDU_CAN_EXTENDED_FRAME
    assert pdu.transport.can_message.network_id == 3
    assert pdu.meta == CanMeta(frame_format=ab.PDU_CAN_EXTENDED_FRAME, network_id=3)
    pdu.meta = None
    assert pdu.transport_type == ab.NCODEC_PDU_TRANSPORT_NONE
    assert pdu.meta is None


def test_meta_classes_mirror_the_c_structures():
    # Guards against drift: a metadata class has the fields of its C union member.
    for cls, (_, member) in _TRANSPORTS.items():
        c_type = dict(ab.NCodecPdu._fields_)["transport"]
        c_fields = [name for name, *_ in dict(c_type._fields_)[member]._fields_]
        assert [f.name for f in dataclasses.fields(cls)] == c_fields


@pytest.mark.integration
def test_meta_round_trip(lib):
    meta = CanMeta(frame_format=ab.PDU_CAN_FD_BASE_FRAME, interface_id=2, network_id=3)
    with ncodec.open(swc_id=1, ecu_id=1, loopback=True) as nc:
        nc.write(Pdu(id=5, data=b"x", meta=meta))
        nc.flush()
        nc.rewind()
        match nc.read().meta:
            case CanMeta() as rx_meta:
                assert rx_meta == meta
            case other:
                pytest.fail(f"unexpected metadata {other}")


@pytest.mark.integration
def test_read_pdu_survives_the_next_read(lib):
    # The codec reuses its payload memory: a PDU that was read must own a copy.
    with ncodec.open(swc_id=1, ecu_id=1, loopback=True) as nc:
        nc.write(Pdu(id=1, data=b"first"))
        nc.write(Pdu(id=2, data=b"second"))
        nc.flush()
        nc.rewind()
        first, second = nc.read(), nc.read()
        assert (first.id, first.data) == (1, b"first")
        assert (second.id, second.data) == (2, b"second")


@pytest.mark.integration
def test_stream_bytes_keeps_the_stream_position(lib):
    # A copy of the stream must not make the next flush overwrite earlier PDUs.
    with ncodec.open(swc_id=1, ecu_id=1, loopback=True) as nc:
        nc.write(Pdu(id=1, data=b"a"))
        nc.flush()
        first = nc.stream_bytes()
        nc.write(Pdu(id=2, data=b"b"))
        nc.flush()
        assert nc.stream_bytes().startswith(first)
        nc.rewind()
        assert [nc.read().id, nc.read().id] == [1, 2]


@pytest.mark.integration
def test_stream_can_be_read_again(lib):
    # Replacing the stream, or rewinding it, resets the reader of the codec.
    with ncodec.open(swc_id=1, ecu_id=1) as a, ncodec.open(swc_id=2, ecu_id=2) as b:
        a.write(Pdu(id=7, data=b"ping"))
        a.flush()
        data = a.stream_bytes()
        for _ in range(2):
            b.set_stream_bytes(data)
            assert b.read().id == 7
            assert b.read() is None
        b.rewind()
        assert b.read().id == 7


@pytest.mark.integration
def test_two_nodes_sender_filter(lib):
    with ncodec.open(swc_id=1, ecu_id=1) as a, ncodec.open(swc_id=2, ecu_id=2) as b:
        a.write(Pdu(id=7, data=b"ping"))
        a.flush()
        data = a.stream_bytes()

        b.set_stream_bytes(data)
        rx = b.read()
        assert (rx.id, rx.swc_id, rx.data) == (7, 1, b"ping")

        a.set_stream_bytes(data)
        assert a.read() is None  # own PDU is filtered out


def test_errno_translation():
    with pytest.raises(NCodecError) as exc:
        check(-errno.EINVAL, "ncodec_write")
    assert exc.value.errno == errno.EINVAL
    assert check(5, "ncodec_write") == 5
