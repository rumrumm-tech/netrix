"""M5: sub-interfaces, SVIs, layer-2 segments and the related rules and CLI."""

import pytest

from netrix.app.commands import (
    AddSubinterface,
    AddSvi,
    CommandError,
    RemoveInterface,
    SetIpRouting,
)
from netrix.core.analysis.l2 import Segments
from netrix.core.config import ConfigGenerator
from netrix.core.model import CableType
from netrix.core.validation import validate
from tests.unit.core.helpers_topology import REGISTRY, Lab, layer3_switch, router_on_a_stick

GEN = ConfigGenerator(REGISTRY)


def codes(lab):
    return sorted({f.code for f in validate(lab.project, REGISTRY)})


def test_router_on_a_stick_is_clean():
    lab, _ = router_on_a_stick()
    assert codes(lab) == []


def test_layer3_switch_is_clean():
    lab, _ = layer3_switch()
    assert codes(lab) == []


def test_segments_follow_vlans():
    lab, ids = router_on_a_stick()
    seg = Segments(lab.project)
    pc10 = seg.segment(ids["pc10"], "FastEthernet0")
    pc20 = seg.segment(ids["pc20"], "FastEthernet0")
    assert pc10 != pc20
    assert seg.segment(ids["r"], "GigabitEthernet0/0.10") == pc10
    assert seg.segment(ids["r"], "GigabitEthernet0/0.20") == pc20
    assert seg.switched(pc10)


def test_access_port_towards_router_breaks_router_on_a_stick():
    lab, ids = router_on_a_stick()
    lab.switchport(ids["s"], "GigabitEthernet0/1", mode="access", access_vlan=10)
    found = codes(lab)
    assert "router_on_stick_needs_trunk" in found
    assert "gateway_unreachable" in found


def test_wrong_access_vlan_makes_gateway_unreachable():
    lab, ids = router_on_a_stick()
    lab.switchport(ids["s"], "FastEthernet0/2", mode="access", access_vlan=10)
    found = codes(lab)
    assert "gateway_unreachable" in found
    assert "segment_subnet_mismatch" in found


def test_trunk_allowed_list_and_parent_state():
    lab, ids = router_on_a_stick()
    lab.switchport(ids["s"], "GigabitEthernet0/1", mode="trunk", allowed_vlans=[10])
    assert "trunk_blocks_vlan" in codes(lab)
    lab, ids = router_on_a_stick()
    lab.up(ids["r"], "GigabitEthernet0/0", False)
    found = codes(lab)
    assert "subinterface_parent_down" in found and "gateway_unreachable" in found


def test_undefined_vlans_on_subinterface_and_svi():
    lab = Lab()
    r, s = lab.add("cisco.isr.1941"), lab.add("cisco.catalyst.2960-24tt")
    lab.up(r, "GigabitEthernet0/0")
    lab.sub(r, "GigabitEthernet0/0", 30, "10.30.0.1/24")
    lab.svi(s, 40, "10.40.0.2/24")
    found = codes(lab)
    assert {"subinterface_vlan_undefined", "svi_vlan_undefined"} <= set(found)


def test_gateway_on_switch_without_routing():
    lab, ids = layer3_switch()
    lab.routing(ids["s"], False)
    assert "gateway_switch_no_routing" in codes(lab)


def test_native_vlan_mismatch_merges_vlans_like_real_switches():
    lab = Lab()
    a, b = lab.add("cisco.catalyst.2960-24tt"), lab.add("cisco.catalyst.2960-24tt")
    pa, pb = lab.add("generic.pc"), lab.add("generic.pc")
    lab.vlan(10, "X")
    lab.vlan(20, "Y")
    lab.link(a, "GigabitEthernet0/1", b, "GigabitEthernet0/1", CableType.COPPER_CROSSOVER)
    lab.link(pa, "FastEthernet0", a, "FastEthernet0/1")
    lab.link(pb, "FastEthernet0", b, "FastEthernet0/1")
    lab.switchport(a, "GigabitEthernet0/1", mode="trunk", native_vlan=10)
    lab.switchport(b, "GigabitEthernet0/1", mode="trunk", native_vlan=20)
    lab.switchport(a, "FastEthernet0/1", mode="access", access_vlan=10)
    lab.switchport(b, "FastEthernet0/1", mode="access", access_vlan=20)
    seg = Segments(lab.project)
    assert seg.segment(pa, "FastEthernet0") == seg.segment(pb, "FastEthernet0")


def test_subinterface_commands_validate_input():
    lab, ids = router_on_a_stick()
    service = lab.service
    with pytest.raises(CommandError) as error:
        service.execute(AddSubinterface(ids["r"], "GigabitEthernet0/0", 10))
    assert error.value.code == "vlan_in_use"
    with pytest.raises(CommandError) as error:
        service.execute(AddSubinterface(ids["s"], "GigabitEthernet0/1", 30))
    assert error.value.code == "not_supported"
    with pytest.raises(CommandError) as error:
        service.execute(AddSvi(ids["s"], 1))
    assert error.value.code == "interface_exists"
    with pytest.raises(CommandError) as error:
        service.execute(RemoveInterface(ids["s"], "Vlan1"))
    assert error.value.code == "not_removable"
    with pytest.raises(CommandError) as error:
        service.execute(SetIpRouting(ids["s"], True))  # 2960 is layer 2
    assert error.value.code == "not_supported"
    service.execute(RemoveInterface(ids["r"], "GigabitEthernet0/0.20"))
    assert "GigabitEthernet0/0.20" not in service.project.devices[ids["r"]].interfaces
    service.undo()
    assert "GigabitEthernet0/0.20" in service.project.devices[ids["r"]].interfaces


def test_router_on_a_stick_cli():
    lab, ids = router_on_a_stick()
    assert GEN.generate(lab.project, ids["r"]).plain() == (
        "enable\nconfigure terminal\nhostname Router0\nno ip domain-lookup\n"
        "interface GigabitEthernet0/0\n no shutdown\n exit\n"
        "interface GigabitEthernet0/0.10\n encapsulation dot1Q 10\n"
        " ip address 192.168.10.1 255.255.255.0\n exit\n"
        "interface GigabitEthernet0/0.20\n encapsulation dot1Q 20\n"
        " ip address 192.168.20.1 255.255.255.0\n exit\n"
        "end\n"
    )


def test_layer3_switch_cli():
    lab, ids = layer3_switch()
    text = GEN.generate(lab.project, ids["s"]).plain()
    assert "ip routing\n" in text
    assert "interface Vlan10\n ip address 10.10.0.1 255.255.255.0\n no shutdown\n" in text
    assert "ip default-gateway" not in text
