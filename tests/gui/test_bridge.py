import pytest

from netrix.app.commands import AddDevice
from netrix.app.project_service import ProjectService
from netrix.core.library import DeviceRegistry
from netrix.gui.bridge import ProjectBridge

pytestmark = pytest.mark.gui


def test_bridge_emits_signals(qtbot):
    service = ProjectService(DeviceRegistry.builtin())
    bridge = ProjectBridge(service)
    cmd = AddDevice("generic.pc")
    with qtbot.waitSignal(bridge.changed) as blocker:
        service.execute(cmd)
    assert cmd.device_id in blocker.args[0].devices
    bridge.detach()
    service.undo()  # no listener left; must not raise
