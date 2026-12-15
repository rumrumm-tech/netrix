"""Writing export files safely (atomic replace, no path tricks inside archives)."""

from __future__ import annotations

import csv
import io
import os
import re
import tempfile
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from netrix.core.io.files import atomic_write_text, default_file_mode

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_file_name(name: str, suffix: str = "") -> str:
    """A file name that is valid on Windows and Linux (hostnames are already ASCII)."""
    cleaned = _SAFE_NAME.sub("_", name).strip("._") or "file"
    if cleaned.upper().split(".")[0] in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in
                                                                       range(1, 10)),
                                         *(f"LPT{i}" for i in range(1, 10))}:
        cleaned = f"_{cleaned}"
    return cleaned[:120] + suffix


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    """CSV that Excel opens directly in Turkish and English locales (UTF-8 BOM, ``;``)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([_cell(value) for value in row])
    atomic_write_text(path, "﻿" + buffer.getvalue())


def _cell(value: object) -> str:
    text = str(value)
    # Neutralise spreadsheet formulas (CSV injection) without changing normal values.
    return "'" + text if text[:1] in {"=", "+", "-", "@"} and not _is_number(text) else text


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def write_zip(path: Path, files: Mapping[str, str | bytes]) -> None:
    """Write a zip atomically; names are flattened to safe file names."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                stem, dot, ext = name.rpartition(".")
                safe = safe_file_name(stem, f".{ext}") if dot else safe_file_name(name)
                data = content.encode("utf-8") if isinstance(content, str) else content
                archive.writestr(safe, data)
        Path(tmp).chmod(default_file_mode())
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
