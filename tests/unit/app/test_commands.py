import uuid
from ipaddress import IPv4Address, IPv4Interface

import pytest

from netrix.app.commands import (
    AddDevice,
    CommandError,
    Connect,
    Disconnect,
    InstallModule,
    MoveDevices,
    RemoveDevices,
    RemoveModule,
    RemoveSelection,
    RemoveVlan,
    RenameDevice,
    RenameProject,
    SetDefaultGateway,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
    SetSwitchport,
    SetVlan,
)
from netrix.app.project_service import ProjectService
from netrix.core.library import DeviceRegistry
from netrix.core.model import CableType, Endpoint, Point, Switchport


@pytest.fixture(scope="module")
def registry():
    return DeviceRegistry.builtin()


@pytest.fixture
def service(registry):
    return ProjectService(registry)


def add(service, model, hostname=None):
    cmd = AddDevice(model, Point(x=0, y=0), hostname)
    service.execute(cmd)
    return cmd.device_id


def snapshot(service):
    return service.project.model_dump(exclude={"modified_at"})


def test_add_device_assigns_free_hostnames(service):
    a = add(service, "cisco.isr.1941")
    b = add(service, "cisco.isr.2911")
    assert service.project.devices[a].hostname == "Router0"
    assert service.project.devices[b].hostname == "Router1"


def test_hostname_must_be_unique_case_insensitively(service):
    add(service, "generic.pc", "PC1")
    with pytest.raises(CommandError) as info:
        add(service, "generic.pc", "pc1")
    assert info.value.code == "hostname_taken"


def test_invalid_hostname_reports_field(service):
    with pytest.raises(CommandError) as info:
        add(service, "generic.pc", "Şube PC")
    assert info.value.code == "invalid_value"
    assert "hostname" in info.value.params["field"]


def test_unknown_model(service):
    with pytest.raises(CommandError) as info:
        add(service, "cisco.isr.4321")
    assert info.value.code == "unknown_model"


def test_connect_rules(service):
    r = add(service, "cisco.isr.1941", "R1")
    s = add(service, "cisco.catalyst.2960-24tt", "S1")
    ok = Connect(Endpoint(device_id=r, interface="GigabitEthernet0/0"),
                 Endpoint(device_id=s, interface="GigabitEthernet0/1"),
                 CableType.COPPER_STRAIGHT)
    service.execute(ok)
    cases = [
        (Endpoint(device_id=r, interface="GigabitEthernet0/0"),
         Endpoint(device_id=s, interface="FastEthernet0/1"), "interface_in_use"),
        (Endpoint(device_id=r, interface="GigabitEthernet0/9"),
         Endpoint(device_id=s, interface="FastEthernet0/1"), "unknown_interface"),
        (Endpoint(device_id=r, interface="GigabitEthernet0/1"),
         Endpoint(device_id=s, interface="Vlan1"), "not_connectable"),
        (Endpoint(device_id=r, interface="GigabitEthernet0/1"),
         Endpoint(device_id=uuid.uuid4(), interface="Fa0"), "unknown_device"),
        (Endpoint(device_id=r, interface="GigabitEthernet0/1"),
         Endpoint(device_id=r, interface="GigabitEthernet0/1"), "same_interface"),
    ]
    for a, b, code in cases:
        with pytest.raises(CommandError) as info:
            service.execute(Connect(a, b, CableType.COPPER_STRAIGHT))
        assert info.value.code == code
    assert len(service.project.links) == 1


def test_failed_command_changes_nothing(service):
    add(service, "generic.pc", "PC1")
    before = snapshot(service)
    depth = service.history.can_undo
    with pytest.raises(CommandError):
        add(service, "generic.pc", "PC1")
    assert snapshot(service) == before
    assert service.history.can_undo == depth


def test_remove_device_removes_links_and_undo_restores_them(service):
    r = add(service, "cisco.isr.1941", "R1")
    s = add(service, "cisco.catalyst.2960-24tt", "S1")
    service.execute(Connect(Endpoint(device_id=r, interface="GigabitEthernet0/0"),
                            Endpoint(device_id=s, interface="FastEthernet0/1"),
                            CableType.COPPER_STRAIGHT))
    before = snapshot(service)
    service.execute(RemoveDevices(frozenset({s})))
    assert s not in service.project.devices
    assert service.project.links == {}
    service.undo()
    assert snapshot(service) == before


def test_remove_module_removes_its_links(service, registry):
    r1 = add(service, "cisco.isr.1941", "R1")
    r2 = add(service, "cisco.isr.1941", "R2")
    for r in (r1, r2):
        service.execute(InstallModule(r, "0/0", "HWIC-2T"))
    service.execute(Connect(Endpoint(device_id=r1, interface="Serial0/0/0"),
                            Endpoint(device_id=r2, interface="Serial0/0/0"),
                            CableType.SERIAL, dce_end="a"))
    service.execute(RemoveModule(r1, "0/0"))
    assert service.project.links == {}
    assert "Serial0/0/0" not in service.project.devices[r1].interfaces
    service.undo()
    assert len(service.project.links) == 1
    with pytest.raises(CommandError) as info:
        service.execute(InstallModule(r1, "0/0", "HWIC-2T"))
    assert info.value.code == "module_error"


def test_interface_commands(service):
    r = add(service, "cisco.isr.1941", "R1")
    s = add(service, "cisco.catalyst.2960-24tt", "S1")
    service.execute(SetInterfaceIPv4(r, "GigabitEthernet0/0", IPv4Interface("192.168.1.1/24")))
    service.execute(SetInterfaceState(r, "GigabitEthernet0/0", admin_up=True))
    service.execute(SetInterfaceDescription(r, "GigabitEthernet0/0", "LAN"))
    iface = service.project.devices[r].interfaces["GigabitEthernet0/0"]
    assert (str(iface.ipv4), iface.admin_up, iface.description) == ("192.168.1.1/24", True, "LAN")
    service.execute(SetSwitchport(s, "FastEthernet0/1", Switchport(mode="access", access_vlan=10)))
    assert service.project.devices[s].interfaces["FastEthernet0/1"].switchport.access_vlan == 10
    with pytest.raises(CommandError) as info:
        service.execute(SetSwitchport(r, "GigabitEthernet0/0", Switchport()))
    assert info.value.code == "not_switchport"
    with pytest.raises(CommandError) as info:  # a switchport cannot also have an IP address
        service.execute(SetInterfaceIPv4(s, "FastEthernet0/1", IPv4Interface("10.0.0.1/24")))
    assert info.value.code == "invalid_value"
    with pytest.raises(CommandError) as info:
        service.execute(SetInterfaceDescription(r, "GigabitEthernet0/0", "LAN\nshutdown"))
    assert info.value.code == "invalid_value"


def test_move_rename_vlan_and_project(service):
    r = add(service, "cisco.isr.1941", "R1")
    service.execute(MoveDevices({r: Point(x=40, y=-20)}))
    service.execute(RenameDevice(r, "Edge1"))
    service.execute(SetVlan(10, "OGRENCI"))
    service.execute(RenameProject("Kampüs"))
    p = service.project
    assert (p.devices[r].position.x, p.devices[r].hostname, p.vlans[10].name, p.name) == \
        (40, "Edge1", "OGRENCI", "Kampüs")
    service.execute(RemoveVlan(10))
    assert p.vlans == {}
    with pytest.raises(CommandError):
        service.execute(RemoveVlan(10))
    with pytest.raises(CommandError):
        service.execute(SetVlan(5000, "X"))
    with pytest.raises(CommandError):
        service.execute(RenameProject(""))
    with pytest.raises(CommandError):
        service.execute(Disconnect(uuid.uuid4()))


def test_remove_selection_and_gateway(service):
    r = add(service, "cisco.isr.1941", "R1")
    s = add(service, "cisco.catalyst.2960-24tt", "S1")
    pc = add(service, "generic.pc", "PC1")
    c1 = Connect(Endpoint(device_id=r, interface="GigabitEthernet0/0"),
                 Endpoint(device_id=s, interface="GigabitEthernet0/1"), CableType.COPPER_STRAIGHT)
    c2 = Connect(Endpoint(device_id=pc, interface="FastEthernet0"),
                 Endpoint(device_id=s, interface="FastEthernet0/1"), CableType.COPPER_STRAIGHT)
    service.execute(c1)
    service.execute(c2)
    service.execute(SetDefaultGateway(pc, IPv4Address("192.168.1.1")))
    assert str(service.project.devices[pc].config.default_gateway) == "192.168.1.1"
    with pytest.raises(CommandError) as info:
        service.execute(SetDefaultGateway(r, IPv4Address("192.168.1.1")))
    assert info.value.code == "no_gateway"
    service.execute(RemoveSelection(frozenset({pc}), frozenset({c1.link_id})))
    assert pc not in service.project.devices and service.project.links == {}
    service.undo()
    assert len(service.project.links) == 2
