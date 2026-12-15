import uuid
from ipaddress import IPv4Interface, IPv4Network

import pytest
from pydantic import ValidationError

from netrix.core.library import DeviceRegistry, create_device
from netrix.core.model import (
    CableType,
    Endpoint,
    Interface,
    InterfaceKind,
    Link,
    Point,
    Project,
    StaticRoute,
    Switchport,
    VlanDef,
)


@pytest.fixture(scope="module")
def registry():
    return DeviceRegistry.builtin()


def two_device_project(registry):
    r1 = create_device(registry.get("cisco.isr.1941"), "R1")
    sw = create_device(registry.get("cisco.catalyst.2960-24tt"), "SW1", Point(x=100, y=0))
    return Project(name="t", devices={r1.id: r1, sw.id: sw}), r1, sw


def link(a, ai, b, bi, cable=CableType.COPPER_STRAIGHT):
    return Link(a=Endpoint(device_id=a.id, interface=ai),
                b=Endpoint(device_id=b.id, interface=bi), cable=cable)


def test_valid_link(registry):
    project, r1, sw = two_device_project(registry)
    lk = link(r1, "GigabitEthernet0/0", sw, "GigabitEthernet0/1")
    project.links = {lk.id: lk}
    assert project.link_at(r1.id, "GigabitEthernet0/0") is lk
    assert project.link_at(r1.id, "GigabitEthernet0/1") is None


def test_link_to_missing_interface_is_rejected(registry):
    project, r1, sw = two_device_project(registry)
    lk = link(r1, "GigabitEthernet0/5", sw, "FastEthernet0/1")
    with pytest.raises(ValidationError, match="missing interface"):
        project.links = {lk.id: lk}


def test_link_to_missing_device_is_rejected(registry):
    project, r1, _ = two_device_project(registry)
    lk = Link(a=Endpoint(device_id=r1.id, interface="GigabitEthernet0/0"),
              b=Endpoint(device_id=uuid.uuid4(), interface="FastEthernet0/1"),
              cable=CableType.COPPER_STRAIGHT)
    with pytest.raises(ValidationError, match="missing device"):
        project.links = {lk.id: lk}


def test_interface_cannot_be_used_twice(registry):
    project, r1, sw = two_device_project(registry)
    l1 = link(r1, "GigabitEthernet0/0", sw, "FastEthernet0/1")
    l2 = link(r1, "GigabitEthernet0/0", sw, "FastEthernet0/2")
    with pytest.raises(ValidationError, match="used by two links"):
        project.links = {l1.id: l1, l2.id: l2}


def test_cannot_cable_a_virtual_interface(registry):
    project, r1, sw = two_device_project(registry)
    lk = link(r1, "GigabitEthernet0/0", sw, "Vlan1")
    with pytest.raises(ValidationError, match="not a physical port"):
        project.links = {lk.id: lk}


def test_link_to_itself_is_rejected(registry):
    _, r1, _ = two_device_project(registry)
    with pytest.raises(ValidationError):
        link(r1, "GigabitEthernet0/0", r1, "GigabitEthernet0/0")


def test_dce_end_only_on_serial(registry):
    _, r1, sw = two_device_project(registry)
    with pytest.raises(ValidationError):
        Link(a=Endpoint(device_id=r1.id, interface="GigabitEthernet0/0"),
             b=Endpoint(device_id=sw.id, interface="FastEthernet0/1"),
             cable=CableType.COPPER_STRAIGHT, dce_end="a")


def test_key_mismatches_are_rejected(registry):
    _, r1, _ = two_device_project(registry)
    with pytest.raises(ValidationError, match="does not match"):
        Project(name="t", devices={uuid.uuid4(): r1})
    with pytest.raises(ValidationError, match="does not match"):
        Project(name="t", vlans={10: VlanDef(id=20, name="X")})
    with pytest.raises(ValidationError, match="does not match"):
        r1.interfaces = {"Gi0/0": r1.interfaces["GigabitEthernet0/0"]}


def test_interface_rules():
    with pytest.raises(ValidationError, match="needs a parent"):
        Interface(name="GigabitEthernet0/0.10", kind=InterfaceKind.SUBINTERFACE)
    with pytest.raises(ValidationError, match="only valid on sub-interfaces"):
        Interface(name="GigabitEthernet0/0", dot1q_vlan=10)
    with pytest.raises(ValidationError, match="switchport and have an IP"):
        Interface(name="FastEthernet0/1", switchport=Switchport(),
                  ipv4=IPv4Interface("10.0.0.1/24"))
    with pytest.raises(ValidationError, match="only sub-interfaces"):
        Interface(name="GigabitEthernet0/0", parent="GigabitEthernet0/1")
    with pytest.raises(ValidationError):
        Interface(name="Gi0/0", description="up\nshutdown")


def test_subinterface_parent_must_exist(registry):
    _, r1, _ = two_device_project(registry)
    sub = Interface(name="GigabitEthernet0/5.10", kind=InterfaceKind.SUBINTERFACE,
                    parent="GigabitEthernet0/5", dot1q_vlan=10)
    with pytest.raises(ValidationError, match="parent interface"):
        r1.interfaces = {**r1.interfaces, sub.name: sub}


def test_switchport_allowed_vlans_are_sorted_and_unique():
    sp = Switchport(mode="trunk", allowed_vlans=[30, 10, 10, 20])
    assert sp.allowed_vlans == [10, 20, 30]
    with pytest.raises(ValidationError):
        Switchport(access_vlan=4095)


def test_static_route_needs_target():
    with pytest.raises(ValidationError):
        StaticRoute(network=IPv4Network("10.0.0.0/8"))
    route = StaticRoute(network=IPv4Network("0.0.0.0/0"), exit_interface="Serial0/0/0")
    assert route.is_default


def test_position_must_be_finite():
    with pytest.raises(ValidationError):
        Point(x=float("nan"))
    with pytest.raises(ValidationError):
        Point(x=float("inf"))


def test_device_by_hostname_is_case_insensitive(registry):
    project, r1, _ = two_device_project(registry)
    assert project.device_by_hostname("r1") is project.devices[r1.id]
    assert project.device_by_hostname("nope") is None


def test_config_kind_is_discriminated(registry):
    _, r1, _ = two_device_project(registry)
    data = r1.model_dump(mode="json")
    data["config"] = {"kind": "host", "default_gateway": "10.0.0.1"}
    assert type(r1.model_validate(data).config).__name__ == "HostConfig"
    data["config"] = {"kind": "router", "default_gateway": "10.0.0.1"}
    with pytest.raises(ValidationError):
        r1.model_validate(data)
