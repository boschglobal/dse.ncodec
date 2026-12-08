# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Exceptions of the NCodec Python API."""

import os


class NCodecError(OSError):
    """An NCodec C call failed (``errno``, ``strerror``)."""


def check(result: int, what: str) -> int:
    """Return ``result``, or raise NCodecError if it is a negative errno."""
    if result < 0:
        raise NCodecError(-result, f"{what}: {os.strerror(-result)}")
    return result
