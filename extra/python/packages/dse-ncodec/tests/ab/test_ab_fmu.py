# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""AB codec CAN frames exchanged with an FMI 2 FMU through the stream.

Flow, same as the C reference in examples/ab-codec-fmi/main.c:
  frame -> ncodec_write -> stream bytes -> ASCII85 -> FMU input variable
  do_step
  FMU output variable -> ASCII85 -> stream bytes -> ncodec_read -> frame
"""

import ctypes
import errno
import logging
import os
import time
from ctypes import byref
from pathlib import Path

import pytest
from ab_helpers import (
    can_mime,
    get_payload,
    get_pdu_payload,
    open_node,
    pdu_mime,
    set_payload,
    set_pdu_payload,
)
from fake_fmu import FakeFmu

from dse.ncodec._ffi.ab import (
    CAN_BASE_FRAME,
    NCODEC_PDU_TRANSPORT_CAN,
    PDU_CAN_FD_BASE_FRAME,
    PDU_CAN_FRAME_DATA,
    NCodecCanMessage,
    NCodecPdu,
)
from dse.ncodec._ffi.capi import set_trace
from dse.ncodec._ffi.stream import (
    from_fmi_string,
    set_stream_bytes,
    stream_bytes,
    to_fmi_string,
)
from dse.ncodec._ffi.structs import NCODEC_SEEK_RESET

FMU = os.environ.get("NCODEC_TEST_FMU")  # Env variable path to the actual .fmu file
pytestmark = pytest.mark.integration


@pytest.fixture
def fmu(lib):
    """Fake FMU (echoes CAN frames). The real brake FMU is used only by the
    tests below that do not take this fixture."""
    f = FakeFmu(lib)
    yield f
    f.close()  # always, also when the test fails


# Adapt to the FMU (names in its modelDescription.xml).
RX_VARIABLE = "network_0_0_rx"  # input of the FMU
TX_VARIABLE = "network_0_0_tx"  # output of the FMU


# Purpose : To test that a CAN frame can travel from Python through NCodec into an FMU and back into Python
# param lib : loaded NCodec C library accessed though ctypes
# param fmu : real or fake
def test_frame_round_trip_through_fmu(lib, fmu):
    mime = can_mime(node_id=1)  # creates CAN MIME configuration for node 1
    nc = open_node(lib, mime)
    try:
        # Tx: frame -> codec stream -> FMU input.
        lib.ncodec_seek(nc, 0, NCODEC_SEEK_RESET)  # start with an empty stream
        tx = NCodecCanMessage(
            frame_id=0x42, frame_type=CAN_BASE_FRAME
        )  # create CAN message structure
        set_payload(tx, b"Hello")  # assign actual data to CAN frame
        assert (
            lib.ncodec_write(nc, byref(tx)) == 5
        )  # write the frame into NCodec (Assert : NCodec accepted all 5 payload bytes)
        assert (
            lib.ncodec_flush(nc) > 0
        )  # ensure pending encoded data is not hold internally by NCodec but pushed into the stream
        fmu.set_rx(
            to_fmi_string(stream_bytes(lib, nc))
        )  # read the encoded stream --> convert to ascii85 --> and set it to the FMU Rx

        fmu.do_step()

        # Rx: FMU output -> codec stream -> frame.
        set_stream_bytes(lib, nc, from_fmi_string(fmu.get_tx()))
        rx = NCodecCanMessage()  # creates an empty receive structure
        assert lib.ncodec_read(nc, byref(rx)) > 0  # read the received frame
        assert get_payload(rx) == b"Hello"  # adapt to what the FMU sends
        assert (
            lib.ncodec_read(nc, byref(rx)) == -errno.ENOMSG
        )  # to test there are no additional messages
    finally:
        lib.ncodec_close(nc)


# ---- Real brake FMU (Windows only): SQC alive counter of PDU 94 ----------

# Constants used to identify a particular PDU
PDU_ID = 94  # PT4_PTCoor_WhlTrq_Stat2_ST3, standalone, 64 bytes
SQC_BYTE = 2  # SQC signal: start bit 16, length 8 -> payload byte 2
HALT = "BRAKE_BRAKE_0__alive_counter__SQC_PT4_WhlTrq_Stat2_Pr5_ST3"  # FMU Real input to stop the alive counter


def sqc_values(lib, nc, fmu, rx_var, tx_var, steps):
    """Step the FMU; return the SQC byte (SQC alive counter) of every 'PDU 94' seen on its tx stream."""
    values = []
    for i in range(steps):
        t0 = time.perf_counter()  # to calculate the total elapsed time at the end of simulation
        rx_var.value = ""  # nothing sent to the FMU
        fmu.step()  # executes one simulation step (5ms)
        text = tx_var.value  # ASCII85 text from the FMU
        raw = from_fmi_string(text)  # ASCII85 -> stream bytes
        ids = []  # PDU ids receieved in this step (diagnostic)
        if raw:
            set_stream_bytes(lib, nc, raw)  # loads the FMU's encoded stream into NCodec instance
            while True:  # read all available PDUs
                pdu = NCodecPdu()
                if lib.ncodec_read(nc, ctypes.byref(pdu)) < 0:  # -ENOMSG = no more PDUs
                    break
                ids.append(pdu.id)
                if pdu.id == PDU_ID:  # to checl if the received PDU is 'PDU 94'
                    values.append(get_pdu_payload(pdu)[SQC_BYTE])  # copy at once
            lib.ncodec_truncate(nc)  # End of the cycle, resets the codec reader for the next stream
        # Temporary diagnostics: step, FMU time, wall time of do_step/get_tx, tx length, ids.
        print(
            f"step {i:3d} t={fmu.sim.time:.3f} dt={time.perf_counter() - t0:.3f}s "
            f"txlen={len(text)} ids={ids}"
        )
    return values  # returns all the SQC counter values collected across the simulation steps


# Purpose : Verifies the behavior of a signal inside the actual simulation model.
# 1). SQC alive counter increments by one.
# 2). And after activating halt input, the SQC alive counter stops changing.
@pytest.mark.skipif(
    not FMU, reason="NCODEC_TEST_FMU not set"
)  # skip test if the ENV variable is not set with a real FMU
def test_brake_fmu_sqc_alive_counter(lib):
    from dse.fmpy.fmpy_model import FmpyModel

    # initialize the FMU (step size 5 ms) and look up the stream signals by name
    fmu = FmpyModel(FMU, step_size=0.005)
    rx_var = fmu.sim.signal[RX_VARIABLE]
    tx_var = fmu.sim.signal[TX_VARIABLE]
    nc = open_node(lib, pdu_mime(swc_id=1, ecu_id=1))  # the FMU itself is 63/63
    try:
        # Running: the counter goes up by 1 per PDU (wraps at 255).
        running = sqc_values(
            lib, nc, fmu, rx_var, tx_var, steps=60
        )  # 0.3 s, about 30 PDUs. Executes 60 FMU steps and collects the SQC values from 'PDU 94'
        print("SQC running:", running)
        assert len(running) >= 10
        assert all(
            (b - a) % 256 == 1 for a, b in zip(running, running[1:], strict=False)
        )  # to check that the counter is correctly incremented by 1.

        # Halted: the counter stays constant.
        fmu.sim.signal[HALT].value = 1.0  # FMU should now stop incrementing the counter
        halted = sqc_values(
            lib, nc, fmu, rx_var, tx_var, steps=40
        )  # run another 40 simulation steps to check for halted counter
        print("SQC halted:", halted)
        assert len(halted) >= 5
        assert len(set(halted)) == 1  # [42,42,42] --> [42] removes duplicates
    finally:
        lib.ncodec_close(nc)
        fmu.close()


# ---- Real brake FMU: full duplex PDU exchange (Python <-> FMU) ----------

RX_PDU_ID = (
    93  # [PDU sent from Python to BRAKE FMU] : BCS_Drv_Frame_Det10_ST3, dir Rx, 64 bytes, FdBase
)
OUT_SQC = "SQC_BCS_Drv_Det10_Pr5_ST3"  # [FMU output signal for SQC value] : PDU 93 start 16 len 8  -> payload[2]
OUT_AVL = "BCS_BrkSys_Avl_ST3"  # [FMU output signal for brake system availability] : PDU 93 start 24 len 2  -> payload[3] bits 0-1


def exchange(lib, nc, fmu, rx_var, tx_var, pdu_id, payload):
    """One co-simulation cycle: send one CAN PDU to the FMU, step, read its Tx PDUs.

    Order per cycle (same as a bus model step):
      write -> flush -> stream -> FMU input -> do_step -> FMU output -> read -> truncate
    Returns the PDU ids received from the FMU in this cycle.
    """
    # Tx: PDU -> codec stream -> ASCII85 -> FMU input.
    pdu = NCodecPdu(id=pdu_id, transport_type=NCODEC_PDU_TRANSPORT_CAN)
    pdu.transport.can_message.frame_format = PDU_CAN_FD_BASE_FRAME  # as in the FMU's network.yaml
    pdu.transport.can_message.frame_type = PDU_CAN_FRAME_DATA
    set_pdu_payload(pdu, payload)  # attach actual payload to the PDU
    assert lib.ncodec_write(nc, byref(pdu)) == len(payload)  # pass the PDU to NCodec library
    assert lib.ncodec_flush(nc) > 0
    rx_var.value = to_fmi_string(
        stream_bytes(lib, nc)
    )  # extract the stream data --> convert to ascii85 --> assign to FMU input variable

    fmu.step()

    # Rx: FMU output -> ASCII85 -> codec stream -> PDUs.
    ids = []  # list to collect received PDU IDs
    raw = from_fmi_string(tx_var.value)
    if raw:
        set_stream_bytes(lib, nc, raw)  # load the binary stream into NCodec
        while True:  # until all PDUs in this step are read
            rx = NCodecPdu()
            if lib.ncodec_read(nc, byref(rx)) < 0:  # -ENOMSG = no more PDUs
                break
            ids.append(rx.id)
    lib.ncodec_truncate(nc)  # end of cycle: clears stream and reader, empty for the next write
    return ids


# Test:
# PDU 93 : Python sends SQC and AVL --> FMU
# PDU 94 : PDU 94 appears in received PDU IDs (Python receives it)
@pytest.mark.skipif(not FMU, reason="NCODEC_TEST_FMU not set")
def test_brake_fmu_pdu_round_trip(lib):
    from dse.fmpy.fmpy_model import FmpyModel

    fmu = FmpyModel(FMU, step_size=0.005)
    rx_var = fmu.sim.signal[RX_VARIABLE]
    tx_var = fmu.sim.signal[TX_VARIABLE]
    nc = open_node(lib, pdu_mime(swc_id=1, ecu_id=1))  # sender is not the FMU (63)

    # Python trace functions installed into the codec vtable, writing to a log file.
    out_dir = (
        Path(__file__).resolve().parents[1] / "out"
    )  # creates a log file at : tests/out/ncodec_trace.log
    out_dir.mkdir(exist_ok=True)  # created on first run
    log = logging.getLogger("ncodec.trace")  # gets a named Python logger
    log.setLevel(logging.INFO)  # enables INFO level messages
    handler = logging.FileHandler(
        out_dir / "ncodec_trace.log", mode="w"
    )  # writes messages to log file. "w" overwrites the previous log on each test run
    handler.setFormatter(
        logging.Formatter("%(message)s")
    )  # writes only the message, without timestamps or logging-level information
    log.addHandler(handler)  # connects the file handler to the logger

    # creating a dynamic callback
    def trace(direction):  # receives direction : TX or RX
        def cb(nc_, msg):  # actual callback
            pdu = NCodecPdu.from_address(msg)
            log.info(
                "%s id=%d len=%d swc=%d payload=%s",
                direction,
                pdu.id,
                pdu.payload_len,
                pdu.swc_id,
                get_pdu_payload(pdu)[:8].hex(),
            )

        return cb

    set_trace(nc, write=trace("TX"), read=trace("RX"))  # registering the callback

    try:
        # test two different SQC and AVL combinations
        # to demonstrate that the FMU output follows different input values, rther than simply retaining one hardcoded value
        for sqc, avl in ((42, 2), (17, 1)):  # second pair proves the output follows
            payload = bytearray(64)  # create a 64byte payload (PDU 93 is 64 bytes)
            payload[2] = sqc  # set SQC signal
            payload[3] = avl  # set BrkSys_Avl, bits 0-1
            seen = []  # list to collect the IDs of all PDUs receieved from the FMU
            for _ in range(10):  # PDU is sent every step (for 10 times); covers latency
                seen += exchange(
                    lib, nc, fmu, rx_var, tx_var, RX_PDU_ID, bytes(payload)
                )  # sends 'PDU 93' to the FMU --> advances simulation --> retreives all outgoing PDU IDs
            got_sqc = fmu.sim.signal[OUT_SQC].value  # read FMU's output signal
            got_avl = fmu.sim.signal[OUT_AVL].value  # read FMU's output signal
            print("sent:", sqc, avl, "FMU outputs:", got_sqc, got_avl)

            # first iteration, exprected result
            # Sent       : SQC = 42, AVL = 2
            # FMU output : SQC = 42, AVL = 2

            # second iteration, exprected result
            # Sent       : SQC = 17, AVL = 1
            # FMU output : SQC = 17, AVL = 1
            assert got_sqc == sqc  # Python -> FMU worked
            assert got_avl == avl
            assert PDU_ID in seen  # and FMU -> Python still works (PDU 94)
    finally:
        lib.ncodec_close(nc)
        fmu.close()
        log.removeHandler(handler)
        handler.close()  # flushes the file
