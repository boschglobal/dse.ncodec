#!/bin/sh
# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

set -eu

: "${REPODIR:?REPODIR must name the repository}"
: "${WORKDIR:?WORKDIR must name the test work directory}"
WHEEL_DIR="${WHEEL_DIR:-$REPODIR/extra/python/dist/python}"

set -- "$WHEEL_DIR"/boschglobal_dse_ncodec-*.whl
if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
    echo "Expected exactly one boschglobal_dse_ncodec wheel in $WHEEL_DIR; run make build in extra/python first." >&2
    exit 1
fi
WHEEL="$1"

# Dependency wheels (UV_FIND_LINKS) take priority over the package index.
set --
if [ -n "${UV_FIND_LINKS:-}" ]; then
    set -- --refresh-package boschglobal-dse --refresh-package boschglobal-dse-simulation --refresh-package boschglobal-dse-fmpy
fi

uv venv --python python3.12 "$WORKDIR/.venv"
uv pip install --python "$WORKDIR/.venv/bin/python" \
    --no-deps --no-cache "$WHEEL"
python "$REPODIR/extra/python/scripts/uv.py" pip install --python "$WORKDIR/.venv/bin/python" \
    "$@" "$WHEEL"

env -u PYTHONPATH -u NCODEC_LIBRARY "$WORKDIR/.venv/bin/python" -I -c '
from importlib.metadata import version
from pathlib import Path
import sys
import dse
import dse.fmpy
import dse.ncodec
import dse.simulation
from dse.ncodec._ffi import capi

assert version("boschglobal-dse-ncodec")
assert dse.__file__ is None, "dse must remain a shared namespace package"
for module in (dse.fmpy, dse.ncodec, dse.simulation):
    if not Path(module.__file__).is_relative_to(sys.prefix):
        raise RuntimeError(f"{module.__name__} was not imported from the wheel installation")
if not Path(capi._default_path()).is_relative_to(sys.prefix):
    raise RuntimeError("NCodec library was not loaded from the wheel installation")
capi.load()
'
