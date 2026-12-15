"""IOS configuration generator: exact output for typical labs, and safety properties."""

import pytest
from jinja2.exceptions import SecurityError

from netrix.core.config import ConfigGenerator, GenerationError, vlan_ranges
from netrix.core.config.generator import _banner
from netrix.core.model import CableType
from tests.sample_projects import build_sample_project
from tests.unit.core.helpers_topology import REGISTRY, Lab, office

GEN = ConfigGenerator(REGISTRY)


def cli(lab: Lab, device) -> str:
    return GEN.generate(lab.project, device).plain()


def test_router_office_config():
    lab, ids = office()
    lab.describe(ids["r"], "GigabitEthernet0/0", "LAN")
    assert cli(lab, ids["r"]) == (
        "enable\n"
        "configure terminal\n"
        "hostname Router0\n"
        "no ip domain-lookup\n"
        "interface GigabitEthernet0/0\n"
        " description LAN\n"
        " ip address 192.168.1.1 255.255.255.0\n"
        " no shutdown\n"
        " exit\n"
        "end\n"
    )


def test_serial_dce_gets_clock_rate_only_on_dce_end():
    lab = Lab()
    r1, r2 = lab.add("cisco.isr.2911"), lab.add("cisco.isr.2911")
    lab.module(r1)
    lab.module(r2)
    lab.link(r1, "Serial0/0/0", r2, "Serial0/0/1", CableType.SERIAL)
    lab.ip(r1, "Serial0/0/0", "10.0.0.1/30")
    lab.ip(r2, "Serial0/0/1", "10.0.0.2/30")
    assert " clock rate 64000\n" in cli(lab, r1)
    assert "clock rate" not in cli(lab, r2)


def test_switch_vlans_access_and_trunk():
    lab = Lab()
    s = lab.add("cisco.catalyst.2960-24tt")
    lab.vlan(10, "Ogrenci")
    lab.vlan(20, "Ogretmen")
    lab.switchport(s, "FastEthernet0/1", mode="access", access_vlan=10)
    lab.switchport(s, "FastEthernet0/2", mode="access", access_vlan=1)
    lab.switchport(s, "GigabitEthernet0/1", mode="trunk", native_vlan=99,
                   allowed_vlans=[10, 20, 21, 22])
    lab.up(s, "FastEthernet0/24", False)
    assert cli(lab, s) == (
        "enable\n"
        "configure terminal\n"
        "hostname Switch0\n"
        "no ip domain-lookup\n"
        "vlan 10\n name Ogrenci\n exit\n"
        "vlan 20\n name Ogretmen\n exit\n"
        "interface FastEthernet0/1\n switchport mode access\n switchport access vlan 10\n exit\n"
        "interface FastEthernet0/2\n switchport mode access\n exit\n"
        "interface FastEthernet0/24\n shutdown\n exit\n"
        "interface GigabitEthernet0/1\n switchport mode trunk\n"
        " switchport trunk native vlan 99\n switchport trunk allowed vlan 10,20-22\n exit\n"
        "end\n"
    )


def test_3560_trunk_sets_encapsulation_first():
    lab = Lab()
    s = lab.add("cisco.catalyst.3560-24ps")
    lab.switchport(s, "GigabitEthernet0/1", mode="trunk")
    text = cli(lab, s)
    assert text.index("switchport trunk encapsulation dot1q") < text.index(
        "switchport mode trunk")
    lab2 = Lab()
    s2 = lab2.add("cisco.catalyst.2960-24tt")
    lab2.switchport(s2, "GigabitEthernet0/1", mode="trunk")
    assert "encapsulation" not in cli(lab2, s2)


def test_switch_management_and_gateway():
    lab = Lab()
    s = lab.add("cisco.catalyst.2960-24tt")
    lab.ip(s, "Vlan1", "192.168.1.2/24")
    lab.gateway(s, "192.168.1.1")
    text = cli(lab, s)
    assert "interface Vlan1\n ip address 192.168.1.2 255.255.255.0\n no shutdown\n" in text
    assert "ip default-gateway 192.168.1.1\n" in text


def test_hosts_are_not_configured_by_cli():
    lab, ids = office()
    assert not GEN.supports(lab.project.devices[ids["pc1"]])
    with pytest.raises(GenerationError) as error:
        GEN.generate(lab.project, ids["pc1"])
    assert error.value.code == "not_configurable"
    assert [c.hostname for c in GEN.generate_all(lab.project)] == ["Router0", "Switch0"]


def test_without_mode_commands():
    lab, ids = office()
    text = GEN.generate(lab.project, ids["r"], mode_commands=False).plain()
    assert not text.startswith("enable") and "end" not in text.split()


def test_notes_are_separate_from_cli_lines():
    lab, ids = office()
    lines = GEN.generate(lab.project, ids["r"]).lines
    notes = [line.note for line in lines if line.note]
    assert notes[0] == "header" and "no_shutdown" in notes and notes[-1] == "save"
    assert dict(lines[0].params) == {"hostname": "Router0"}
    assert all(line.text and not line.text.startswith("!@") for line in lines if not line.note)


@pytest.mark.parametrize(("vlans", "text"), [
    ([], ""), ([5], "5"), ([1, 2, 3], "1-3"), ([30, 10, 11, 12, 20], "10-12,20,30"),
    ([4094, 1], "1,4094"), ([7, 7, 8], "7-8"),
])
def test_vlan_ranges(vlans, text):
    assert vlan_ranges(vlans) == text


def test_banner_delimiter_never_appears_in_text():
    assert _banner("Yetkisiz giris yasak") == "^Yetkisiz giris yasak^"
    assert _banner("a^b") == "#a^b#"
    with pytest.raises(GenerationError):
        _banner("^#%$&~")


def test_templates_cannot_reach_python_internals(tmp_path):
    (tmp_path / "router.j2").write_text("{{ device.__class__.__mro__ }}", encoding="utf-8")
    lab, ids = office()
    with pytest.raises(SecurityError):
        ConfigGenerator(REGISTRY, tmp_path).generate(lab.project, ids["r"])


def test_generating_every_sample_device_works():
    project = build_sample_project(REGISTRY)
    configs = GEN.generate_all(project)
    assert configs
    for config in configs:
        text = config.plain()
        assert text.startswith("enable\nconfigure terminal\nhostname ")
        assert "\n\n" not in text and "{{" not in text and "!@" not in text
