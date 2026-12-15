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
