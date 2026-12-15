# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""AB codec frame structures match the C layout (frame.h)."""

from pathlib import Path

import pytest
from conftest import layout_mismatches

from dse.ncodec._ffi import ab

pytestmark = pytest.mark.integration


def test_ab_frame_layout_matches_c():
    mismatches = layout_mismatches(Path(__file__).with_name("layout.c"), ab)
    assert not mismatches, "\n".join(mismatches)
