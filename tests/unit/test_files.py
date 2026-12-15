import pytest

from netrix.core.io.files import FileTooLargeError, atomic_write_text, read_text_limited


def test_atomic_write_creates_parent_and_writes_utf8(tmp_path):
    target = tmp_path / "a" / "b.txt"
    atomic_write_text(target, "Şube-Router ığüşöç")
    assert target.read_text(encoding="utf-8") == "Şube-Router ığüşöç"


def test_atomic_write_keeps_backup(tmp_path):
    target = tmp_path / "p.netrix"
    atomic_write_text(target, "v1")
    atomic_write_text(target, "v2", backup=True)
    assert target.read_text(encoding="utf-8") == "v2"
    assert (tmp_path / "p.netrix.bak").read_text(encoding="utf-8") == "v1"


def test_atomic_write_leaves_no_temp_files(tmp_path):
    atomic_write_text(tmp_path / "x.txt", "data")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x.txt"]


def test_atomic_write_uses_lf_line_endings(tmp_path):
    target = tmp_path / "x.txt"
    atomic_write_text(target, "a\nb\n")
    assert target.read_bytes() == b"a\nb\n"


def test_read_limit(tmp_path):
    target = tmp_path / "big.txt"
    target.write_text("x" * 100, encoding="utf-8")
    assert read_text_limited(target, 100) == "x" * 100
    with pytest.raises(FileTooLargeError):
        read_text_limited(target, 99)
