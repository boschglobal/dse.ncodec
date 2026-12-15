# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Shared NCodec library and C layout fixtures."""

import ctypes
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from dse.ncodec._ffi import capi

# .../extra/python/packages/dse-ncodec/tests/conftest.py -> repository root. Used as the
# C include path (<dse/ncodec/codec.h>) by the layout tests.
REPO_DIR = Path(__file__).resolve().parents[5]


@pytest.fixture(scope="session")  # Executing only once during the entire pytest session
def lib():
    """The bound NCodec library (set NCODEC_LIBRARY to override)."""
    try:
        return capi.load()
    except (OSError, AttributeError) as exc:
        pytest.exit(f"NCodec library not usable: {exc}", returncode=2)


_SIZEOF = re.compile(r"sizeof\((\w+)\)=(\d+)")
_OFFSETOF = re.compile(r"offsetof\((\w+),([\w.]+)\)=(\d+)")


def _offset(cls, path):
    """Offset of a (possibly nested) member, e.g. ``sender.node_id``."""
    total = 0
    for part in path.split("."):
        total += getattr(cls, part).offset
        cls = dict(cls._fields_)[part]
    return total


def layout_mismatches(source, module):
    """Compile and run a layout.c, compare its numbers with a ctypes module.

    Every ``sizeof(X)`` / ``offsetof(X,f)`` line printed by the C program
    is compared with the class ``X`` of ``module`` (same name as in C).

    Returns:
        A list of mismatch descriptions; empty when the layouts agree.
    """
    cc = shutil.which("gcc") or shutil.which("cc")
    if cc is None:
        pytest.skip("no C compiler available")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "layout"
        subprocess.run(
            [cc, "-std=gnu11", "-w", f"-I{REPO_DIR}", str(source), "-o", str(exe)], check=True
        )
        out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout
    mismatches = []
    for name, size in _SIZEOF.findall(out):
        got = ctypes.sizeof(getattr(module, name))
        if got != int(size):
            mismatches.append(f"sizeof({name}): C={size} ctypes={got}")
    for name, path, off in _OFFSETOF.findall(out):
        got = _offset(getattr(module, name), path)
        if got != int(off):
            mismatches.append(f"offsetof({name},{path}): C={off} ctypes={got}")
    return mismatches
