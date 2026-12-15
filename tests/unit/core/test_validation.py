"""Validation rules: each rule fires on its problem and stays quiet on a correct network."""

import time

from netrix.core.model import CableType
from netrix.core.validation import Severity, summarize, validate
from tests.sample_projects import build_sample_project
from tests.unit.core.helpers_topology import REGISTRY, Lab, office


def codes(lab: Lab) -> dict[str, list]:
    out: dict[str, list] = {}
    for finding in validate(lab.project, REGISTRY):
        out.setdefault(finding.code, []).append(finding)
    return out


def test_correct_office_has_no_problems():
    lab, _ = office()
    findings = validate(lab.project, REGISTRY)
    assert findings == []
    assert summarize(findings) == {Severity.ERROR: 0, Severity.WARNING: 0, Severity.INFO: 0}


def test_empty_project_has_no_findings():
    assert validate(Lab().project, REGISTRY) == []


def test_duplicate_ip_is_reported_on_both_interfaces():
    lab, ids = office()
    lab.ip(ids["pc2"], "FastEthernet0", "192.168.1.10/24")
    found = codes(lab)["duplicate_ip"]
    assert {f.params["hostname"] for f in found} == {"PC0", "PC1"}
    assert all(f.severity is Severity.ERROR for f in found)
    assert found[0].params["address"] == "192.168.1.10"


def test_gateway_outside_subnet_and_unknown_gateway():
    lab, ids = office()
    lab.gateway(ids["pc1"], "10.0.0.1")
    lab.gateway(ids["pc2"], "192.168.1.254")
    found = codes(lab)
    assert found["gateway_outside_subnet"][0].params["networks"] == "192.168.1.0/24"
    assert found["gateway_unknown"][0].params["hostname"] == "PC1"


def test_gateway_self_and_missing():
    lab, ids = office()
    lab.gateway(ids["pc1"], "192.168.1.10")
    found = codes(lab)
    assert "gateway_is_self" in found
    lab2 = Lab()
    pc = lab2.add("generic.pc")
    lab2.ip(pc, "FastEthernet0", "192.168.5.5/24")
    assert codes(lab2)["gateway_missing"][0].severity is Severity.WARNING


def test_gateway_interface_down_and_not_router():
    lab, ids = office()
    lab.up(ids["r"], "GigabitEthernet0/0", False)
    found = codes(lab)
    assert "gateway_interface_down" in found
    assert "interface_shutdown" in found
    lab, ids = office()
    lab.gateway(ids["pc1"], "192.168.1.11")  # the other PC
    assert codes(lab)["gateway_not_router"][0].params["owner"] == "PC1"


def test_serial_link_subnet_mismatch_and_overlap():
    lab = Lab()
    r1, r2 = lab.add("cisco.isr.1941"), lab.add("cisco.isr.1941")
    lab.module(r1)
    lab.module(r2)
    lab.link(r1, "Serial0/0/0", r2, "Serial0/0/0", CableType.SERIAL)
    lab.ip(r1, "Serial0/0/0", "10.0.0.1/30")
    lab.ip(r2, "Serial0/0/0", "10.0.0.5/30")
    lab.ip(r1, "GigabitEthernet0/0", "10.0.0.2/30", up=False)
    found = codes(lab)
    assert found["link_subnet_mismatch"][0].params["peer_address"] == "10.0.0.5/30"
    assert found["overlapping_subnets"][0].severity is Severity.ERROR


def test_wrong_cable_is_a_warning():
    lab = Lab()
    r, s = lab.add("cisco.isr.1941"), lab.add("cisco.catalyst.2960-24tt")
    lab.link(r, "GigabitEthernet0/0", s, "FastEthernet0/1", CableType.COPPER_CROSSOVER)
    found = codes(lab)["wrong_cable"][0]
    assert (found.params["cable"], found.params["wanted"]) == ("copper_crossover",
                                                               "copper_straight")
    assert found.link_id is not None


def test_host_without_address_and_isolated_device():
    lab, ids = office()
    lab.ip(ids["pc1"], "FastEthernet0", "192.168.1.10/24")
    lab.add("generic.server")
    found = codes(lab)
    assert "device_isolated" in found
    lab2 = Lab()
    pc, s = lab2.add("generic.pc"), lab2.add("cisco.catalyst.2960-24tt")
    lab2.link(pc, "FastEthernet0", s, "FastEthernet0/1")
    assert "host_without_address" in codes(lab2)


def test_router_port_without_address_is_a_note():
    lab = Lab()
    r, s = lab.add("cisco.isr.1941"), lab.add("cisco.catalyst.2960-24tt")
    lab.link(r, "GigabitEthernet0/0", s, "GigabitEthernet0/1")
    lab.up(r, "GigabitEthernet0/0")
    assert codes(lab)["router_port_without_address"][0].severity is Severity.INFO


def test_vlan_rules():
    lab = Lab()
    s = lab.add("cisco.catalyst.2960-24tt")
    lab.vlan(10, "Sales")
    lab.switchport(s, "FastEthernet0/1", mode="access", access_vlan=20)
    lab.switchport(s, "FastEthernet0/2", mode="access", access_vlan=10)
    lab.switchport(s, "GigabitEthernet0/1", mode="trunk", allowed_vlans=[10, 30])
    found = codes(lab)
    assert [f.params["vlan"] for f in found["vlan_undefined"]] == ["20"]
    assert found["trunk_vlan_undefined"][0].params["vlans"] == "30"


def test_switch_to_switch_link_rules():
    lab = Lab()
    a, b = lab.add("cisco.catalyst.2960-24tt"), lab.add("cisco.catalyst.2960-24tt")
    lab.link(a, "GigabitEthernet0/1", b, "GigabitEthernet0/1", CableType.COPPER_CROSSOVER)
    assert "trunk_not_negotiated" in codes(lab)  # both dynamic auto
    lab.switchport(a, "GigabitEthernet0/1", mode="trunk", native_vlan=99)
    assert "native_vlan_mismatch" in codes(lab)
    lab.switchport(b, "GigabitEthernet0/1", mode="trunk", native_vlan=99)
    assert codes(lab) == {}
    lab.switchport(b, "GigabitEthernet0/1", mode="access")
    assert codes(lab)["trunk_access_mismatch"][0].severity is Severity.ERROR
    lab.switchport(a, "GigabitEthernet0/1", mode="access", access_vlan=1)
    lab.vlan(5, "Five")
    lab.switchport(b, "GigabitEthernet0/1", mode="access", access_vlan=5)
    assert "access_vlan_mismatch" in codes(lab)


def test_findings_are_sorted_errors_first():
    lab, ids = office()
    lab.ip(ids["pc2"], "FastEthernet0", "192.168.1.10/24")
    lab.add("generic.server")
    severities = [f.severity for f in validate(lab.project, REGISTRY)]
    assert severities == sorted(severities)


def test_validation_of_large_sample_is_fast():
    project = build_sample_project(REGISTRY)
    start = time.perf_counter()
    validate(project, REGISTRY)
    assert time.perf_counter() - start < 0.5
