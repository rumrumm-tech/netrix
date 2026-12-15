"""Build a one-folder PyInstaller bundle in ``dist/netrix/``.

One-folder mode keeps Qt as separate shared libraries (LGPL requirement) and avoids the slow
start-up and antivirus false positives of one-file bundles.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    sep = os.pathsep  # ";" on Windows, ":" elsewhere
    data = ROOT / "src" / "netrix" / "data"
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onedir", "--windowed",
            "--name", "netrix",
            "--icon", str(ROOT / "src" / "netrix" / "data" / "icons" / "netrix.ico"),
            "--add-data", f"{data}{sep}netrix/data",
            "--copy-metadata", "netrix",
            "--exclude-module", "tkinter",
            str(ROOT / "tools" / "launcher.py"),
        ],
        check=True,
        cwd=ROOT,
    )


if __name__ == "__main__":
    main()
