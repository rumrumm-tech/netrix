import pytest

from netrix.core.analysis.cabling import (
    CablingError,
    Reason,
    compatible_free_ports,
    free_ports,
    recommend_cable,
)
from netrix.core.library import DeviceRegistry, create_device, install_module
from netrix.core.model import CableType, Endpoint, Link, Project

R = DeviceRegistry.builtin()


def dev(model, name):
    return create_device(R.get(model), name)


ROUTER, SWITCH, L3, PC, SERVER, AP = ("cisco.isr.1941", "cisco.catalyst.2960-24tt",
                                      "cisco.catalyst.3560-24ps", "generic.pc",
                                      "generic.server", "generic.access-point")

# Rule table every port pair is checked against (MDI vs MDI-X).
TABLE = [
    (ROUTER, "GigabitEthernet0/0", SWITCH, "FastEthernet0/1", CableType.COPPER_STRAIGHT),
    (ROUTER, "GigabitEthernet0/0", PC, "FastEthernet0", CableType.COPPER_CROSSOVER),
    (ROUTER, "GigabitEthernet0/0", ROUTER, "GigabitEthernet0/1", CableType.COPPER_CROSSOVER),
    (SWITCH, "GigabitEthernet0/1", SWITCH, "GigabitEthernet0/1", CableType.COPPER_CROSSOVER),
    (SWITCH, "GigabitEthernet0/1", L3, "GigabitEthernet0/1", CableType.COPPER_CROSSOVER),
    (SWITCH, "FastEthernet0/1", PC, "FastEthernet0", CableType.COPPER_STRAIGHT),
    (SWITCH, "FastEthernet0/2", SERVER, "FastEthernet0", CableType.COPPER_STRAIGHT),
    (PC, "FastEthernet0", PC, "FastEthernet0", CableType.COPPER_CROSSOVER),
    (AP, "Port 0", SWITCH, "FastEthernet0/1", CableType.COPPER_CROSSOVER),
    (AP, "Port 0", ROUTER, "GigabitEthernet0/0", CableType.COPPER_STRAIGHT),
]


@pytest.mark.parametrize(("ma", "pa", "mb", "pb", "expected"), TABLE)
def test_rule_table(ma, pa, mb, pb, expected):
    a, b = dev(ma, "A"), dev(mb, "B")
    rec = recommend_cable(R, a, a.interfaces[pa], b, b.interfaces[pb])
    assert rec.cable is expected
    reverse = recommend_cable(R, b, b.interfaces[pb], a, a.interfaces[pa])
    assert reverse.cable is expected  # symmetric


def test_serial_and_mismatches():
    r1 = install_module(dev(ROUTER, "R1"), R, "0/0", "HWIC-2T")
    r2 = install_module(dev(ROUTER, "R2"), R, "0/0", "HWIC-2T")
    rec = recommend_cable(R, r1, r1.interfaces["Serial0/0/0"], r2, r2.interfaces["Serial0/0/0"])
    assert (rec.cable, rec.reason, rec.dce_on_first) == (CableType.SERIAL, Reason.SERIAL, True)
    with pytest.raises(CablingError) as info:
        recommend_cable(R, r1, r1.interfaces["Serial0/0/0"], r2,
                        r2.interfaces["GigabitEthernet0/0"])
    assert info.value.code == "medium_mismatch"
    ap = dev(AP, "AP1")
    with pytest.raises(CablingError) as info:
        recommend_cable(R, ap, ap.interfaces["Port 1"], r2, r2.interfaces["GigabitEthernet0/0"])
    assert info.value.code == "not_cable_port"


def test_free_ports_skip_used_virtual_and_wireless():
    sw, pc = dev(SWITCH, "S1"), dev(PC, "PC1")
    link = Link(a=Endpoint(device_id=sw.id, interface="FastEthernet0/1"),
                b=Endpoint(device_id=pc.id, interface="FastEthernet0"),
                cable=CableType.COPPER_STRAIGHT)
    project = Project(name="t", devices={sw.id: sw, pc.id: pc}, links={link.id: link})
    names = [p.name for p in free_ports(project, sw)]
    assert "FastEthernet0/1" not in names and "Vlan1" not in names and len(names) == 25
    assert free_ports(project, pc) == []
    ap = dev(AP, "AP1")
    assert [p.name for p in free_ports(Project(name="t", devices={ap.id: ap}), ap)] == ["Port 0"]


def test_compatible_ports_filter_by_medium():
    r1 = install_module(dev(ROUTER, "R1"), R, "0/0", "HWIC-2T")
    r2 = install_module(dev(ROUTER, "R2"), R, "0/0", "HWIC-2T")
    project = Project(name="t", devices={r1.id: r1, r2.id: r2})
    ports = compatible_free_ports(project, R, r1, r1.interfaces["Serial0/0/1"], r2)
    assert [p.name for p in ports] == ["Serial0/0/0", "Serial0/0/1"]
