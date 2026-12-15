"""Guards for the architecture rules in docs/adr/0001-architecture.md."""

import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "netrix"


def test_import_linter_contracts_hold():
    tool = Path(sys.executable).parent / "lint-imports"
    exe = str(tool) if tool.exists() else shutil.which("lint-imports")
    if exe is None:
        pytest.skip("import-linter is not installed")
    result = subprocess.run([exe], capture_output=True, text=True, check=False,
                            cwd=SRC.parents[1])
    assert result.returncode == 0, result.stdout + result.stderr


def test_every_open_call_in_core_and_app_sets_encoding():
    offenders = []
    for path in [*SRC.joinpath("core").rglob("*.py"), *SRC.joinpath("app").rglob("*.py")]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and getattr(node.func, "attr", None)
                    in {"read_text", "write_text", "fdopen", "open"}
                    and not any(k.arg == "encoding" for k in node.keywords)):
                offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == []
