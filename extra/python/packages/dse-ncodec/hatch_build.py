# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Bundle the C library into the wheel and tag the wheel for the platform."""

import os
import struct
import sysconfig
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class PlatformWheelHook(BuildHookInterface):
    def initialize(self, version, build_data):
        configured = os.environ.get("NCODEC_BUNDLE_LIB_DIR")
        lib_dir = Path(configured).resolve() if configured else Path(self.root) / "lib"
        platform = os.environ.get("NCODEC_WHEEL_PLATFORM") or (
            sysconfig.get_platform().replace("-", "_").replace(".", "_")
        )
        filename = (
            "libabcodec.dll"
            if platform in {"win32", "win_amd64"}
            else "libabcodec.dylib"
            if platform.startswith("macosx_")
            else "libabcodec.so"
        )
        library = lib_dir / filename
        if not library.is_file():
            if configured:
                raise FileNotFoundError(f"NCodec library not found: {library}")
            return  # no library: plain pure Python wheel
        if platform in {"win32", "win_amd64"}:
            data = library.read_bytes()
            if len(data) < 64 or data[:2] != b"MZ":
                raise ValueError(f"Not a Windows DLL: {library}")
            offset = struct.unpack_from("<I", data, 60)[0]
            expected = 0x8664 if platform == "win_amd64" else 0x14C
            if (
                len(data) < offset + 6
                or data[offset : offset + 4] != b"PE\0\0"
                or struct.unpack_from("<H", data, offset + 4)[0] != expected
            ):
                raise ValueError(f"DLL architecture does not match {platform}: {library}")
        elif platform == "linux_x86_64":
            header = library.read_bytes()[:20]
            if (
                len(header) < 20
                or header[:6] != b"\x7fELF\x02\x01"
                or struct.unpack_from("<H", header, 18)[0] != 62
            ):
                raise ValueError(f"Library architecture does not match {platform}: {library}")
        elif os.environ.get("NCODEC_WHEEL_PLATFORM"):
            raise ValueError(f"Unsupported wheel platform: {platform}")
        build_data["force_include"][str(lib_dir)] = "dse/ncodec/lib"
        build_data["pure_python"] = False
        build_data["tag"] = f"py3-none-{platform}"  # e.g. py3-none-win_amd64
