# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""AB codec PDU structures match the C layout (pdu.h)."""

from pathlib import Path

import pytest
from conftest import layout_mismatches

from dse.ncodec._ffi import ab

pytestmark = pytest.mark.integration


def test_ab_pdu_layout_matches_c():
    mismatches = layout_mismatches(Path(__file__).with_name("layout_pdu.c"), ab)
    assert not mismatches, "\n".join(mismatches)
