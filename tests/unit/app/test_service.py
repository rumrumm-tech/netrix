import pytest

from netrix.app.commands import AddDevice, RenameDevice
from netrix.app.project_service import ProjectService
from netrix.app.undo import Entry, UndoStack
from netrix.core.io.native import ProjectFileError
from netrix.core.library import DeviceRegistry
from netrix.core.model import Point
from netrix.core.model.patch import Patch


@pytest.fixture(scope="module")
def registry():
    return DeviceRegistry.builtin()


def test_undo_redo_and_clean_state(registry, tmp_path):
    service = ProjectService(registry)
    events = []
    service.subscribe(events.append)
    assert not service.is_modified
    cmd = AddDevice("generic.pc", Point(), "PC1")
    service.execute(cmd)
    assert service.is_modified
    assert service.history.undo_code == "add_device"
    path = service.save(tmp_path / "lab")
    assert path.name == "lab.netrix"
    assert not service.is_modified
    service.undo()
    assert service.is_modified and service.project.devices == {}
    service.redo()
    assert not service.is_modified
    assert service.project.devices[cmd.device_id].hostname == "PC1"
    assert service.undo() is not None and service.undo() is None
    assert len(events) == 4  # execute, undo, redo, undo
    assert cmd.device_id in events[0].devices


def test_new_command_after_undo_drops_redo(registry):
    service = ProjectService(registry)
    cmd = AddDevice("generic.pc", Point(), "PC1")
    service.execute(cmd)
    service.undo()
    service.execute(AddDevice("generic.pc", Point(), "PC2"))
    assert not service.history.can_redo


def test_open_and_save_round_trip(registry, tmp_path):
    service = ProjectService(registry)
    cmd = AddDevice("cisco.isr.2911", Point(x=5, y=5), "R1")
    service.execute(cmd)
    service.execute(RenameDevice(cmd.device_id, "Core"))
    path = service.save(tmp_path / "x.netrix")
    other = ProjectService(registry)
    seen = []
    other.subscribe(seen.append)
    other.open(path)
    assert other.project == service.project
    assert other.path == path and not other.is_modified and not other.history.can_undo
    assert seen[0].project


def test_failed_open_keeps_current_project(registry, tmp_path):
    service = ProjectService(registry)
    service.execute(AddDevice("generic.pc", Point(), "PC1"))
    bad = tmp_path / "bad.netrix"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(ProjectFileError):
        service.open(bad)
    assert len(service.project.devices) == 1


def test_save_without_path_needs_a_name(registry):
    with pytest.raises(ValueError, match="no file name"):
        ProjectService(registry).save()


def test_undo_stack_limit_and_clean_tracking():
    stack = UndoStack(limit=3)
    entries = [Entry(AddDevice("generic.pc"), Patch(), Patch()) for _ in range(5)]
    for i, entry in enumerate(entries):
        stack.push(entry)
        if i == 0:
            stack.mark_clean()
    assert not stack.is_clean  # the saved state fell off the stack
    undone = [stack.take_undo() for _ in range(4)]
    assert undone[-1] is None
    assert undone[:3] == entries[:1:-1]
