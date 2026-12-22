from pathlib import Path

from netrix.app.commands import AddDevice
from netrix.app.project_service import ProjectService
from netrix.app.recovery import RecoveryStore
from netrix.core.library import DeviceRegistry

REGISTRY = DeviceRegistry.builtin()


def test_work_survives_and_is_restored_as_unsaved(tmp_path):
    service = ProjectService(REGISTRY)
    service.execute(AddDevice("generic.pc"))
    crashed = RecoveryStore(tmp_path)
    crashed.write(service.project, tmp_path / "Şube.netrix")

    store = RecoveryStore(tmp_path)
    assert store.others() == [crashed.file]
    work = store.read(crashed.file)
    assert work is not None and work.project == service.project
    fresh = ProjectService(REGISTRY)
    fresh.restore(work.project, work.original)
    assert fresh.path == tmp_path / "Şube.netrix"
    assert fresh.is_modified
    fresh.save(tmp_path / "saved.netrix")
    assert not fresh.is_modified


def test_unreadable_files_are_ignored_but_kept(tmp_path):
    store = RecoveryStore(tmp_path)
    for name, text in (("a", "{"), ("b", "[]"), ("c", '{"saved_at": "x", "original": null}')):
        (tmp_path / f"{name}.recovery.json").write_text(text, encoding="utf-8")
    assert len(store.others()) == 3
    assert [store.read(p) for p in store.others()] == [None, None, None]
    assert len(store.others()) == 3


def test_clear_and_missing_directory(tmp_path):
    store = RecoveryStore(tmp_path / "none")
    assert store.others() == []
    store.clear()
    store.write(ProjectService(REGISTRY).project, None)
    assert store.file.exists()
    store.clear()
    assert not store.file.exists()
    assert store.read(Path(store.file)) is None
