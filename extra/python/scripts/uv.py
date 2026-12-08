# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Resolve sibling wheels before registry packages without changing release metadata."""

import html
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    directory = os.environ.get("UV_FIND_LINKS")
    if not directory:
        return subprocess.call(["uv", *sys.argv[1:]])
    wheels = Path(directory).resolve(strict=True)
    if not wheels.is_dir():
        raise NotADirectoryError(wheels)
    env = dict(os.environ)
    del env["UV_FIND_LINKS"]
    with tempfile.TemporaryDirectory(prefix="dse-wheel-index-") as tmp:
        index = Path(tmp)
        for name in ("boschglobal_dse", "boschglobal_dse_simulation", "boschglobal_dse_fmpy"):
            candidates = sorted(wheels.glob(f"{name}-*.whl"))
            if not candidates:
                continue
            package = index / name.replace("_", "-")
            package.mkdir()
            (package / "index.html").write_text(
                "\n".join(
                    f'<a href="{html.escape(wheel.as_uri(), quote=True)}">'
                    f"{html.escape(wheel.name)}</a>"
                    for wheel in candidates
                )
            )
        return subprocess.call(
            [
                "uv",
                *sys.argv[1:],
                "--index",
                index.as_uri(),
                "--index-strategy",
                "unsafe-first-match",
            ],
            env=env,
        )


if __name__ == "__main__":
    sys.exit(main())
