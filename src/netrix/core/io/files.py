"""Small, safe file helpers shared by the core and application layers."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

ENCODING = "utf-8"


def atomic_write_text(path: Path, text: str, *, backup: bool = False) -> None:
    """Write ``text`` to ``path`` atomically.

    The data is written to a temporary file in the same directory, flushed to disk and then
    moved over the target with :func:`os.replace`, so a crash never leaves a half-written file.
    With ``backup=True`` the previous file, if any, is kept as ``<name>.bak``.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=ENCODING, newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        Path(tmp).chmod(default_file_mode())
        if backup and path.exists():
            Path(path).replace(path.with_name(path.name + ".bak"))
        Path(tmp).replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def read_text_limited(path: Path, max_bytes: int) -> str:
    """Read a UTF-8 text file, refusing files larger than ``max_bytes``."""
    path = Path(path)
    size = path.stat().st_size
    if size > max_bytes:
        msg = f"{path.name} is {size} bytes; the limit is {max_bytes} bytes"
        raise FileTooLargeError(msg)
    return path.read_text(encoding=ENCODING)


class FileTooLargeError(ValueError):
    """Raised when an input file exceeds the configured size limit."""


def default_file_mode() -> int:
    """The mode a normally created file gets (mkstemp would make it private, 0600)."""
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask
