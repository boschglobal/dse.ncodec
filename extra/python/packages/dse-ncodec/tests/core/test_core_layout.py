# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Core ctypes structures match the C layout (codec.h)."""

from pathlib import Path

import pytest
from conftest import layout_mismatches

from dse.ncodec._ffi import structs

pytestmark = pytest.mark.integration


def test_core_layout_matches_c():
    mismatches = layout_mismatches(Path(__file__).with_name("layout.c"), structs)
    assert not mismatches, "\n".join(mismatches)
