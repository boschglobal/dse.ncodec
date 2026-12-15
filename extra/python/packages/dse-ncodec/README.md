<!--
Copyright 2026 Robert Bosch GmbH

SPDX-License-Identifier: Apache-2.0
-->

# DSE Python Package - NCodec

Python 3.12+ network codec support for the Dynamic Simulation Environment
(DSE). The `dse.ncodec` module encodes and decodes PDUs with the bundled NCodec
C library, and exchanges them with the networks of a `boschglobal-dse`
simulation.

```sh
python -m pip install boschglobal-dse-ncodec
```


## Usage

```python
from dse import ncodec
from dse.ncodec import CanMeta, Pdu

with ncodec.open(swc_id=1, ecu_id=1) as tx, ncodec.open(swc_id=2, ecu_id=2) as rx:
    tx.write(Pdu(id=0x123, data=b"Hello", meta=CanMeta()))
    tx.flush()
    rx.set_stream_bytes(tx.stream_bytes())
    while (pdu := rx.read()) is not None:
        print(hex(pdu.id), pdu.swc_id, pdu.data, pdu.meta)
```

In a simulation, `@ncodec()` adds the FMU's networks to `sim.network`:

```python
from dse.fmpy import fmpy_cosim
from dse.ncodec import ncodec
from dse.simulation import autorun


@autorun
@fmpy_cosim("network.fmu", end_time=0.002, step_size=0.0005)
@ncodec()
def do_step(sim, t, dt):
    sim.network["can"].send(0x123, b"Hello")
    for msg in sim.network["can"].recv():
        print(t, hex(msg.id), msg.data)
```

Set `NCODEC_LIBRARY` to use another build of the NCodec library.
