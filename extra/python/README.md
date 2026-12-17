<!--
Copyright 2026 Robert Bosch GmbH

SPDX-License-Identifier: Apache-2.0
-->

# DSE Python Package - NCodec

Python 3.12+ network codec support for the Dynamic Simulation Environment (DSE).

| Package | Module | Content |
| ------- | ------ | ------- |
| `boschglobal-dse-ncodec` | `dse.ncodec` | NCodec PDU networks (bundles the C library) |


```sh
python -m pip install boschglobal-dse-ncodec
```


## Example

```python
from dse.fmpy import fmpy_cosim
from dse.ncodec import ncodec, CanMeta, ab
from dse.simulation import autorun


@autorun
@fmpy_cosim("network.fmu", end_time=0.002, step_size=0.0005)
@ncodec()
def sim_step(sim, t, dt):
    can = sim.network["can"]

    # Receive network messages.
    for msg in can.recv():
        data = int.from_bytes(msg.data, "little")
        print(f"[{t:.4f}] SIM Message RX: id={msg.id} data={data}")

    # Send a CAN message.
    can.send(0x12, f"{counter}\x00".encode())
```


## Development

Requires Docker and Make. Run from `extra/python`:

```sh
# Build.
make build

# Run tests.
make test

# Lint and fix code.
make lint

# Remove build artifacts.
make clean
make cleanall
```

Run `make build examples` from the repository root first, to build the NCodec
library and the network FMU. Run `make build` in `extra/python` to prepare the
wheel.

The build files, including the package copy, licenses, and wheels, are in
`build/`. `make clean` removes them.

The `boschglobal-dse` dependency is taken from the sibling
`../dse.modelc/extra/python/dist/python` (run `make build` there first), before
the package index. Set `DSE_WHEEL_DIR` to use another wheel directory (CI uses
the wheels of the latest dse.modelc release), or set it empty to use only the
package index.
