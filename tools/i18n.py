"""Update and compile Qt translation catalogues.

Usage: python tools/i18n.py [--no-update]

Runs pyside6-lupdate over the GUI sources to refresh ``netrix_tr.ts`` and then pyside6-lrelease
to produce ``netrix_tr.qm``. Translations themselves are edited in the .ts file (Qt Linguist or
any text editor).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "src" / "netrix" / "data" / "i18n"
SOURCES = sorted(str(p) for p in (ROOT / "src" / "netrix" / "gui").rglob("*.py"))
LANGUAGES = ["tr"]


def _tool(name: str) -> str:
    venv_tool = Path(sys.executable).parent / name
    found = str(venv_tool) if venv_tool.exists() else shutil.which(name)
    if not found:
        raise SystemExit(f"{name} not found; install PySide6")
    return found


def main() -> None:
    update = "--no-update" not in sys.argv
    for lang in LANGUAGES:
        ts = I18N / f"netrix_{lang}.ts"
        if update:
            subprocess.run([_tool("pyside6-lupdate"), *SOURCES, "-no-obsolete", "-ts", str(ts)],
                           check=True)
        subprocess.run([_tool("pyside6-lrelease"), str(ts), "-qm", str(ts.with_suffix(".qm"))],
                       check=True)


if __name__ == "__main__":
    main()
