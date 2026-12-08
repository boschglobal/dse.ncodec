# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Co-simulation of an FMU with an NCodec network: @fmpy_cosim + @ncodec.

Sends one CAN FD PDU to the FMU in every step and prints what the FMU sends.
NCodec finds the FMU's stream by its mimetype; ``nets`` names it "CAN".

Run from extra/python:
    uv run --all-packages python packages/dse-ncodec/examples/cosim.py path/to/model.fmu
"""

import os
import sys

from dse.fmpy import fmpy_cosim
from dse.ncodec import CanMeta, ab, ncodec
from dse.simulation import run

FMU = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("NCODEC_TEST_FMU", "")
CAN_FD = CanMeta(frame_format=ab.PDU_CAN_FD_BASE_FRAME)


@fmpy_cosim(FMU, end_time=0.05, step_size=0.005)
@ncodec(swc_id=1, ecu_id=1, nets={"CAN": ("network_0_0", CAN_FD)})
def do_step(sim, t, dt):
    sim.network["CAN"].send(93, bytes(64))
    for pdu in sim.network["CAN"].recv():
        print(f"t={t:.3f} CAN: id={pdu.id} len={len(pdu.data)} meta={pdu.meta}")


if __name__ == "__main__":
    if not FMU:
        sys.exit("usage: cosim.py <model.fmu>  (or set NCODEC_TEST_FMU)")
    run(do_step)
