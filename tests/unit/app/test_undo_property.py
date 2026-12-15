"""Property test: any sequence of commands can be undone back to the start and redone."""

from ipaddress import IPv4Interface

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from netrix.app.commands import (
    AddDevice,
    CommandError,
    Connect,
    InstallModule,
    MoveDevices,
    RemoveDevices,
    RemoveModule,
    RenameDevice,
    SetInterfaceIPv4,
    SetInterfaceState,
    SetSwitchport,
    SetVlan,
)
from netrix.app.project_service import ProjectService
from netrix.core.library import DeviceRegistry
from netrix.core.model import CableType, Endpoint, Point, Switchport
from tests.sample_projects import build_sample_project

REGISTRY = DeviceRegistry.builtin()
MODELS = [d.id for d in REGISTRY.devices()]


def _pick(seq, i):
    return seq[i % len(seq)] if seq else None


def build_command(service, op, i, j, x):  # noqa: PLR0911
    p = service.project
    devices = sorted(p.devices, key=str)
    device = _pick(devices, i)
    other = _pick(devices, j)
    if device is None:
        return AddDevice(_pick(MODELS, i), Point(x=x, y=-x))
    ifaces = sorted(p.devices[device].interfaces)
    iface = _pick(ifaces, j)
    match op:
        case 0:
            return AddDevice(_pick(MODELS, i), Point(x=x, y=x))
        case 1:
            return RemoveDevices(frozenset({device}))
        case 2:
            return MoveDevices({device: Point(x=x, y=x / 2)})
        case 3:
            return RenameDevice(device, f"N{abs(int(x))}")
        case 4:
            other_ifaces = sorted(p.devices[other].interfaces)
            return Connect(Endpoint(device_id=device, interface=iface),
                           Endpoint(device_id=other, interface=_pick(other_ifaces, i)),
                           CableType.COPPER_STRAIGHT)
        case 5:
            return SetInterfaceIPv4(device, iface, IPv4Interface(f"10.{i % 250}.{j % 250}.1/24"))
        case 6:
            return SetInterfaceState(device, iface, admin_up=bool(i % 2))
        case 7:
            return SetSwitchport(device, iface, Switchport(mode="access", access_vlan=1 + j % 50))
        case 8:
            return SetVlan(1 + i % 100, f"V{j % 1000}")
        case 9:
            return InstallModule(device, "0/0", "HWIC-2T")
        case _:
            return RemoveModule(device, "0/0")


def state(service):
    return service.project.model_dump(mode="json", exclude={"modified_at"})


ops = st.lists(st.tuples(st.integers(0, 10), st.integers(0, 10_000), st.integers(0, 10_000),
                         st.floats(-500, 500, allow_nan=False)), min_size=1, max_size=25)


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(ops=ops, start_with_sample=st.booleans())
def test_undo_all_restores_start_and_redo_all_restores_end(ops, start_with_sample):
    project = build_sample_project(REGISTRY) if start_with_sample else None
    service = ProjectService(REGISTRY, project)
    start = state(service)
    applied = 0
    for op, i, j, x in ops:
        try:
            service.execute(build_command(service, op, i, j, x))
            applied += 1
        except CommandError:
            pass
    end = state(service)
    for _ in range(applied):
        assert service.undo() is not None
    assert state(service) == start
    for _ in range(applied):
        assert service.redo() is not None
    assert state(service) == end
