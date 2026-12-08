# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""@fmpy_cosim + @ncodec on the real brake FMU (set NCODEC_TEST_FMU; Windows-only FMU)."""

import os

import pytest

from dse.fmpy import fmpy_cosim
from dse.ncodec import CanMeta, ab, ncodec
from dse.simulation import run

FMU = os.environ.get("NCODEC_TEST_FMU")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not FMU, reason="NCODEC_TEST_FMU not set"),
]

RX_PDU_ID = 93  # sent to the FMU: BCS_Drv_Frame_Det10_ST3, 64 bytes
TX_PDU_ID = 94  # sent by the FMU: PT4_PTCoor_WhlTrq_Stat2_ST3, 64 bytes
OUT_SQC = "SQC_BCS_Drv_Det10_Pr5_ST3"  # FMU output, PDU 93 payload[2]
OUT_AVL = "BCS_BrkSys_Avl_ST3"  # FMU output, PDU 93 payload[3] bits 0-1
CAN_FD = CanMeta(frame_format=ab.PDU_CAN_FD_BASE_FRAME)


def test_brake_fmu_round_trip(lib):
    payload = bytearray(64)
    payload[2] = 42  # SQC
    payload[3] = 2  # BrkSys_Avl
    seen: set[int] = set()
    outputs = {}

    @fmpy_cosim(FMU, end_time=0.05, step_size=0.005)
    @ncodec(swc_id=1, ecu_id=1, nets={"CAN": ("network_0_0", CAN_FD)})
    def do_step(sim, t, dt):
        sim.network["CAN"].send(RX_PDU_ID, bytes(payload))
        seen.update(pdu.id for pdu in sim.network["CAN"].recv())
        outputs.update({name: sim.signal[name].value for name in (OUT_SQC, OUT_AVL)})

    run(do_step)

    assert TX_PDU_ID in seen
    assert outputs == {OUT_SQC: 42, OUT_AVL: 2}
