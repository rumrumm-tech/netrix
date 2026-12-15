"""Import from show running-config: parsing, model guessing and round trips."""

from ipaddress import IPv4Address, IPv4Interface, IPv4Network

import pytest

from netrix.app.cli_import import ImportRunningConfig, plan_import
from netrix.app.commands import CommandError, Context
from netrix.app.project_service import ProjectService
from netrix.core.config import ConfigGenerator
from netrix.core.io.cli_import import guess_model
from netrix.core.io.running_config import (
    parse_running_config,
    parse_vlan_ids,
    split_configs,
)
from netrix.core.model import OriginSource, Point
from tests.unit.core.helpers_topology import (
    REGISTRY,
    layer3_switch,
    office,
    router_on_a_stick,
    three_routers,
)

PT_ROUTER = """\
R1#show running-config
Building configuration...

Current configuration : 1234 bytes
!
version 15.1
no service timestamps log datetime msec
service password-encryption
!
hostname R1
!
enable secret 5 $1$mERr$hx5rVt7rPNoS4wqbXKX7m0
!
ip cef
no ipv6 cef
!
username admin privilege 15 password 7 0822455D0A16
license udi pid CISCO1941/K9 sn FTX1524X5V7
!
spanning-tree mode pvst
!
interface GigabitEthernet0/0
 description LAN
 ip address 192.168.1.1 255.255.255.0
 duplex auto
 speed auto
!
interface GigabitEthernet0/0.10
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
!
interface GigabitEthernet0/1
 no ip address
 duplex auto
 speed auto
 shutdown
!
interface Serial0/0/0
 ip address 10.0.0.1 255.255.255.252
 clock rate 64000
!
interface Serial0/0/1
 no ip address
 clock rate 2000000
 shutdown
!
interface Vlan1
 no ip address
 shutdown
!
router ospf 1
 router-id 1.1.1.1
 log-adjacency-changes
 passive-interface GigabitEthernet0/0
 network 192.168.1.0 0.0.0.255 area 0
 network 10.0.0.0 0.0.0.3 area 0
 default-information originate
!
ip classless
ip route 0.0.0.0 0.0.0.0 Serial0/0/0
ip route 172.16.0.0 255.255.0.0 10.0.0.2 5
!
ip flow-export version 9
!
banner motd ^C
Yetkisiz erisim yasaktir!
^C
!
line con 0
 password 7 0822455D0A16
 login
!
line vty 0 4
 password 7 0822455D0A16
 login
!
end
"""


def test_parse_packet_tracer_router():
    cfg = parse_running_config(PT_ROUTER)
    assert cfg.hostname == "R1"
    gi0 = cfg.interfaces["GigabitEthernet0/0"]
    assert gi0.ipv4 == IPv4Interface("192.168.1.1/24") and gi0.description == "LAN"
    assert not gi0.shutdown
    assert cfg.interfaces["GigabitEthernet0/1"].shutdown
    assert cfg.interfaces["GigabitEthernet0/0.10"].dot1q_vlan == 10
    assert cfg.ospf is not None and cfg.ospf.router_id == IPv4Address("1.1.1.1")
    assert [n.network for n in cfg.ospf.networks] == [IPv4Network("192.168.1.0/24"),
                                                      IPv4Network("10.0.0.0/30")]
    assert cfg.ospf.passive_interfaces == ["GigabitEthernet0/0"]
    assert cfg.ospf.default_originate
    assert [(str(r.network), r.exit_interface, r.next_hop, r.distance)
            for r in cfg.static_routes] == [
        ("0.0.0.0/0", "Serial0/0/0", None, 1),
        ("172.16.0.0/16", None, IPv4Address("10.0.0.2"), 5)]
    assert cfg.banner_motd == "Yetkisiz erisim yasaktir!"
    ignored = {n.text for n in cfg.notes}
    assert "ip flow-export version 9" in ignored
    assert "line con 0" in ignored
    # Secrets never reach the notes.
    joined = " ".join(n.text for n in cfg.notes)
    assert "0822455D0A16" not in joined and "$1$" not in joined


def test_import_packet_tracer_router_creates_a_1941_with_a_serial_module():
    service = ProjectService(REGISTRY)
    plan = plan_import(Context(service.project, REGISTRY), PT_ROUTER, Point())
    assert plan.created and plan.model_ref == "cisco.isr.1941"
    assert any(n.code == "module_installed" for n in plan.notes)
    service.execute(ImportRunningConfig(PT_ROUTER, device_id=plan.device_id))
    device = service.project.devices[plan.device_id]
    assert device.modules == {"0/0": "HWIC-2T"}
    assert device.origin.source is OriginSource.CLI_IMPORT
    assert device.interfaces["Serial0/0/0"].ipv4 == IPv4Interface("10.0.0.1/30")
    assert device.interfaces["Serial0/0/0"].admin_up
    assert not device.interfaces["GigabitEthernet0/1"].admin_up
    assert device.interfaces["GigabitEthernet0/0.10"].ipv4 == IPv4Interface("192.168.10.1/24")
    assert device.config.ospf is not None and len(device.config.static_routes) == 2
    assert device.config.banner_motd == "Yetkisiz erisim yasaktir!"
    # Importing again updates the same device instead of adding another.
    again = plan_import(Context(service.project, REGISTRY), PT_ROUTER, Point())
    assert not again.created and again.device_id == plan.device_id
    service.undo()
    assert not service.project.devices


SWITCH = """\
hostname SW1
vlan 10
 name Ogrenci
vlan 20,30
interface FastEthernet0/1
 switchport access vlan 10
 switchport mode access
interface FastEthernet0/2
 switchport mode access
 switchport access vlan 99
interface GigabitEthernet0/1
 switchport trunk native vlan 99
 switchport trunk allowed vlan 10,20
 switchport trunk allowed vlan add 30
 switchport mode trunk
interface Vlan1
 ip address 192.168.1.2 255.255.255.0
ip default-gateway 192.168.1.1
"""


def test_import_switch_with_vlans_and_trunk():
    service = ProjectService(REGISTRY)
    plan = plan_import(Context(service.project, REGISTRY), SWITCH, Point())
    assert plan.model_ref == "cisco.catalyst.2960-24tt"
    assert plan.new_vlans == (10, 20, 30)
    service.execute(ImportRunningConfig(SWITCH, device_id=plan.device_id))
    device = service.project.devices[plan.device_id]
    sp = device.interfaces["GigabitEthernet0/1"].switchport
    assert sp.mode == "trunk" and sp.native_vlan == 99 and sp.allowed_vlans == [10, 20, 30]
    assert device.interfaces["FastEthernet0/1"].switchport.access_vlan == 10
    assert device.interfaces["FastEthernet0/2"].switchport.access_vlan == 99
    assert device.interfaces["Vlan1"].ipv4 == IPv4Interface("192.168.1.2/24")
    assert device.config.default_gateway == IPv4Address("192.168.1.1")
    assert service.project.vlans[10].name == "Ogrenci"
    assert service.project.vlans[20].name == "VLAN0020"


def test_layer3_hints_choose_the_3560():
    cfg = parse_running_config("hostname D1\nip routing\ninterface Vlan10\n ip address "
                               "10.0.0.1 255.255.255.0\n")
    assert guess_model(cfg, REGISTRY) == "cisco.catalyst.3560-24ps"
    unindented = parse_running_config("hostname R9\ninterface gi0/2\nip address 10.0.0.1 "
                                      "255.255.255.0\nno shutdown\nexit\n")
    assert guess_model(unindented, REGISTRY) == "cisco.isr.2911"
    assert unindented.interfaces["GigabitEthernet0/2"].ipv4 == IPv4Interface("10.0.0.1/24")


def test_rejects_empty_and_unknown_input():
    service = ProjectService(REGISTRY)
    with pytest.raises(CommandError) as empty:
        service.execute(ImportRunningConfig("hello\nworld\n"))
    assert empty.value.code == "import_empty"
    with pytest.raises(CommandError) as unknown:
        service.execute(ImportRunningConfig("hostname X\ninterface Serial9/9/9\n"))
    assert unknown.value.code == "import_unknown_model"


def test_vlan_lists():
    assert parse_vlan_ids("10,20-22") == [10, 20, 21, 22]
    assert parse_vlan_ids("0") is None and parse_vlan_ids("a") is None


def _texts(project):
    generator = ConfigGenerator(REGISTRY)
    return {c.hostname: [line.text for line in c.lines
                         if line.text and not line.text.startswith(" clock rate")]
            for c in generator.generate_all(project)}


@pytest.mark.parametrize("build", [office, router_on_a_stick, layer3_switch, three_routers])
def test_generated_configuration_round_trips(build):
    lab, ids = build()
    if build is three_routers:
        lab.ospf(ids["r1"], "10.0.12.0/30", "192.168.1.0/24", router_id="1.1.1.1",
                 passive_interfaces=["GigabitEthernet0/0"])
        lab.route(ids["r3"], "0.0.0.0/0", "10.0.23.1")
        lab.describe(ids["r2"], "Serial0/0/1", "R3 baglantisi")
    original = _texts(lab.project)
    service = ProjectService(REGISTRY)
    for hostname, lines in original.items():
        device = next(d for d in lab.project.devices.values() if d.hostname == hostname)
        # A 2911 using only Gi0/0 is indistinguishable from a 1941, so name the model there.
        model = device.model_ref if build is router_on_a_stick else None
        command = ImportRunningConfig("\n".join(lines), model_ref=model)
        service.execute(command)
        assert service.project.devices[command.device_id].model_ref == device.model_ref
    assert _texts(service.project) == original


def test_split_several_pasted_configurations():
    text = PT_ROUTER + "\nSW1#show running-config\nBuilding configuration...\n" + SWITCH \
        + "\nhostname R3\ninterface Gi0/0\n ip address 10.3.0.1 255.255.255.0\n"
    parts = split_configs(text)
    assert [parse_running_config(p).hostname for p in parts] == ["R1", "SW1", "R3"]
    assert parse_running_config(parts[0]).interfaces["Serial0/0/0"].ipv4 is not None
    assert split_configs(SWITCH) == [SWITCH.rstrip("\n")]
