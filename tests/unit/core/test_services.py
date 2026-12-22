"""DHCP, ACL, NAT and HSRP: simulation, findings, CLI and the import round trip."""

from ipaddress import IPv4Address

import pytest
from pydantic import ValidationError

from netrix.app.cli_import import ImportRunningConfig
from netrix.app.commands import (
    CommandError,
    InterfaceServices,
    SetHostDhcp,
    SetInterfaceIPv4,
    SetInterfaceServices,
)
from netrix.app.project_service import ProjectService
from netrix.core.analysis.acl import shadowed_entries
from netrix.core.analysis.dhcp import simulate
from netrix.core.config import ConfigGenerator
from netrix.core.io.running_config import parse_running_config
from netrix.core.model import Acl, AclEntry, HsrpGroup, NatPool, NatRule, Protocol, StaticNat
from netrix.core.validation import validate
from tests.unit.core.helpers_services import (
    G0,
    G1,
    PC,
    acl,
    deny,
    dhcp,
    internet,
    nat,
    permit,
    redundant_gateways,
    services,
    use_dhcp,
)
from tests.unit.core.helpers_topology import REGISTRY, layer3_switch, office, router_on_a_stick

WEB = IPv4Address("198.51.100.10")
SERVER = IPv4Address("10.9.0.10")
LAN = Acl(name="1", kind="standard", entries=[permit(source="192.168.1.0/24")])


def ping(lab, ids, source, target, *args):
    network = simulate(lab.project)
    return network.ping(network.project.devices[ids[source]], target, *args)


def codes(lab):
    return {f.code for f in validate(lab.project, REGISTRY)}


def cli(lab, device):
    return ConfigGenerator(REGISTRY).generate(lab.project, device).plain()


# --- model -------------------------------------------------------------------------------


@pytest.mark.parametrize("build", [
    lambda: Acl(name="100", kind="standard"),
    lambda: Acl(name="10", kind="extended"),
    lambda: Acl(name="WEB\n permit ip any any"),
    lambda: Acl(name="10", kind="standard", entries=[permit(destination="10.0.0.0/8")]),
    lambda: permit(port=80),
    lambda: permit(protocol="udp", established=True),
    lambda: NatRule(acl="1"),
    lambda: NatRule(acl="1", interface=G1, pool="P"),
    lambda: NatPool(name="P", first="10.0.0.9", last="10.0.0.1", prefix_length=24),
    lambda: NatPool(name="P", first="10.0.0.9", last="10.0.1.1", prefix_length=24),
])
def test_invalid_settings_are_rejected(build):
    with pytest.raises(ValidationError):
        build()


# --- DHCP --------------------------------------------------------------------------------


def office_with_dhcp():
    lab, ids = office()
    dhcp(lab, ids["r"], "192.168.1.0/24", "192.168.1.1", ("192.168.1.1", "192.168.1.9"))
    use_dhcp(lab, ids["pc1"], ids["pc2"])
    return lab, ids


def test_clients_get_consecutive_addresses_after_the_excluded_range():
    lab, ids = office_with_dhcp()
    network = simulate(lab.project)
    assert [str(network.leases[ids[pc]].address) for pc in ("pc1", "pc2")] == [
        "192.168.1.10/24", "192.168.1.11/24"]
    assert ping(lab, ids, "pc1", IPv4Address("192.168.1.11")).ok
    assert codes(lab) == set()
    # the lease is simulated; the project itself stores no address
    assert lab.project.devices[ids["pc1"]].interfaces[PC].ipv4 is None


def test_leases_skip_addresses_in_use():
    lab, ids = office()
    dhcp(lab, ids["r"], "192.168.1.0/24", "192.168.1.1")
    use_dhcp(lab, ids["pc2"])
    lab.ip(ids["pc1"], PC, "192.168.1.2/24")
    assert str(simulate(lab.project).leases[ids["pc2"]].address) == "192.168.1.3/24"
    assert "dhcp_static_in_range" in codes(lab)


def test_a_full_pool_leaves_clients_without_address():
    lab, ids = office()
    dhcp(lab, ids["r"], "192.168.1.0/24", "192.168.1.1", ("192.168.1.3", "192.168.1.254"))
    use_dhcp(lab, ids["pc1"], ids["pc2"])
    assert simulate(lab.project).leases[ids["pc2"]].status == "exhausted"
    assert "dhcp_exhausted" in codes(lab)


def test_no_server_and_acl_that_blocks_discovery():
    lab, ids = office()
    use_dhcp(lab, ids["pc1"])
    assert "dhcp_no_server" in codes(lab)
    dhcp(lab, ids["r"], "192.168.1.0/24", "192.168.1.1")
    assert "dhcp_no_server" not in codes(lab)
    acl(lab, ids["r"], Acl(name="LAN", entries=[permit(source="192.168.1.0/24")]))
    services(lab, ids["r"], G0, acl_in="LAN")
    assert "dhcp_blocked" in codes(lab)


def test_vlan_clients_use_the_pool_of_their_own_subinterface():
    lab, ids = router_on_a_stick()
    dhcp(lab, ids["r"], "192.168.20.0/24", "192.168.20.1")
    use_dhcp(lab, ids["pc10"], ids["pc20"])
    leases = simulate(lab.project).leases
    assert leases[ids["pc10"]].status == "no_pool"
    assert str(leases[ids["pc20"]].address) == "192.168.20.2/24"


def test_relay_through_helper_address():
    lab, ids = internet()
    lab.route(ids["isp"], "192.168.1.0/24", "203.0.113.2")
    use_dhcp(lab, ids["pc"])
    dhcp(lab, ids["isp"], "192.168.1.0/24", "192.168.1.1")
    assert "dhcp_no_server" in codes(lab)
    services(lab, ids["r1"], G0, helper_addresses=(IPv4Address("203.0.113.1"),))
    lease = simulate(lab.project).leases[ids["pc"]]
    assert lease.ok and lease.relay == ids["r1"] and lease.server == ids["isp"]
    assert ping(lab, ids, "pc", WEB).ok
    lab.up(ids["isp"], G0, False)
    assert simulate(lab.project).leases[ids["pc"]].status == "relay_unreachable"


def test_dhcp_switch_clears_and_manual_address_turns_it_off():
    lab, ids = office()
    pc = ids["pc1"]
    lab.service.execute(SetHostDhcp(pc, True))
    device = lab.project.devices[pc]
    assert device.config.dhcp and device.config.default_gateway is None
    lab.service.undo()
    assert str(lab.project.devices[pc].interfaces[PC].ipv4) == "192.168.1.10/24"
    lab.service.redo()
    lab.service.execute(SetInterfaceIPv4(pc, PC, "192.168.1.77/24"))
    assert not lab.project.devices[pc].config.dhcp


# --- ACL ---------------------------------------------------------------------------------


def test_ping_names_the_acl_entry_that_dropped_it():
    lab, ids = office()
    acl(lab, ids["r"], Acl(name="BLOCK", entries=[
        permit(protocol="tcp", port=80), deny(source="192.168.1.10/32"), permit()]))
    services(lab, ids["r"], G0, acl_in="BLOCK")
    result = ping(lab, ids, "pc1", IPv4Address("192.168.1.1"))
    assert result.there.status == "acl_denied"
    drop = result.there.drop
    assert (drop.acl, drop.interface, drop.direction, drop.line) == ("BLOCK", G0, "in", 2)
    assert drop.text == "deny ip host 192.168.1.10 any"
    assert ping(lab, ids, "pc2", IPv4Address("192.168.1.1")).ok
    assert ping(lab, ids, "pc1", IPv4Address("192.168.1.1"), Protocol.TCP, 80).ok


def test_implicit_deny_and_reply_filtering():
    lab, ids = internet()
    lab.route(ids["isp"], "192.168.1.0/24", "203.0.113.2")
    assert ping(lab, ids, "pc", WEB).ok
    acl(lab, ids["r1"], Acl(name="IN", entries=[permit(protocol="tcp", established=True)]))
    services(lab, ids["r1"], G1, acl_in="IN")
    result = ping(lab, ids, "pc", WEB)
    assert result.there.ok and result.back.status == "acl_denied"
    assert result.back.drop.line is None
    assert ping(lab, ids, "pc", WEB, Protocol.TCP, 443).ok
    assert not ping(lab, ids, "web", IPv4Address("192.168.1.10"), Protocol.TCP, 443).ok
    acl(lab, ids["r1"], Acl(name="IN", entries=[permit(protocol="icmp",
                                                       icmp_type="echo-reply")]))
    assert ping(lab, ids, "pc", WEB).ok
    assert not ping(lab, ids, "web", IPv4Address("192.168.1.10")).ok


def test_outbound_acl_ignores_the_routers_own_packets():
    lab, ids = internet()
    lab.route(ids["isp"], "192.168.1.0/24", "203.0.113.2")
    acl(lab, ids["r1"], Acl(name="OUT", entries=[deny()]))
    services(lab, ids["r1"], G1, acl_out="OUT")
    assert ping(lab, ids, "r1", IPv4Address("203.0.113.1")).ok
    result = ping(lab, ids, "pc", WEB)
    assert result.there.drop.direction == "out"
    assert "acl_denies_all" in codes(lab)


def test_missing_and_empty_acls_let_traffic_through():
    lab, ids = office()
    services(lab, ids["r"], G0, acl_in="NOPE")
    assert ping(lab, ids, "pc1", IPv4Address("192.168.1.1")).ok
    assert "acl_undefined" in codes(lab)
    acl(lab, ids["r"], Acl(name="NOPE"))
    assert ping(lab, ids, "pc1", IPv4Address("192.168.1.1")).ok
    assert "acl_empty" in codes(lab)


def test_shadowed_entries():
    listed = Acl(name="A", entries=[
        permit(protocol="tcp", destination="10.0.0.0/8"),
        deny(protocol="tcp", destination="10.1.0.0/16", port=23),  # too late
        deny(protocol="udp", destination="10.1.0.0/16"),
        permit(), deny(protocol="icmp")])
    assert shadowed_entries(listed) == [(1, 0), (4, 3)]
    established = Acl(name="B", entries=[permit(protocol="tcp", established=True),
                                         deny(protocol="tcp")])
    assert shadowed_entries(established) == []


def test_acl_on_layer_3_switch_svi():
    lab, ids = layer3_switch()
    acl(lab, ids["s"], Acl(name="10", kind="standard", entries=[deny(source="10.10.0.0/24"),
                                                                permit()]))
    services(lab, ids["s"], "Vlan20", acl_out="10")
    result = ping(lab, ids, "pc10", IPv4Address("10.20.0.10"))
    assert result.there.drop.interface == "Vlan20"
    assert "ip access-group 10 out" in cli(lab, ids["s"])


def test_unsupported_devices_are_refused():
    lab, ids = office()
    with pytest.raises(CommandError, match="not_supported"):
        acl(lab, ids["s"], LAN)
    with pytest.raises(CommandError, match="not_layer3_port"):
        lab.service.execute(SetInterfaceServices(ids["s"], "FastEthernet0/1",
                                                 InterfaceServices(acl_in="1")))
    lab3, ids3 = layer3_switch()
    with pytest.raises(CommandError, match="not_supported"):
        nat(lab3, ids3["s"], static=[StaticNat(inside_local="10.0.0.1",
                                               inside_global="1.1.1.1")])


# --- NAT ---------------------------------------------------------------------------------


def test_private_lan_reaches_the_internet_only_with_pat():
    lab, ids = internet()
    result = ping(lab, ids, "pc", WEB)
    assert result.there.ok and result.back.status == "no_route"
    acl(lab, ids["r1"], LAN)
    nat(lab, ids["r1"], rules=[NatRule(acl="1", interface=G1)])
    assert {"nat_no_inside", "nat_no_outside"} <= codes(lab)
    services(lab, ids["r1"], G0, nat="inside")
    services(lab, ids["r1"], G1, nat="outside")
    result = ping(lab, ids, "pc", WEB)
    assert result.ok
    assert result.there.packet.source == IPv4Address("203.0.113.2")
    assert result.there.hops[1].translated == (IPv4Address("192.168.1.10"),
                                               IPv4Address("203.0.113.2"))
    assert codes(lab) == set()
    assert not ping(lab, ids, "web", IPv4Address("192.168.1.10")).ok


def test_static_nat_publishes_a_server():
    lab, ids = internet()
    nat(lab, ids["r1"], static=[StaticNat(inside_local="192.168.1.10",
                                          inside_global="203.0.113.5")])
    services(lab, ids["r1"], G0, nat="inside")
    services(lab, ids["r1"], G1, nat="outside")
    result = ping(lab, ids, "web", IPv4Address("203.0.113.5"))
    assert result.ok and result.there.end == ids["pc"]
    assert ping(lab, ids, "pc", WEB).ok
    # An outside host that knows the private address gets a reply from another address.
    lab.route(ids["isp"], "192.168.1.0/24", "203.0.113.2")
    assert ping(lab, ids, "web", IPv4Address("192.168.1.10")).back.status == "reply_translated"


def test_dynamic_pool():
    lab, ids = internet()
    acl(lab, ids["r1"], LAN)
    nat(lab, ids["r1"], pools=[NatPool(name="P", first="203.0.113.8", last="203.0.113.10",
                                       prefix_length=28)],
        rules=[NatRule(acl="1", pool="P", overload=False)])
    services(lab, ids["r1"], G0, nat="inside")
    services(lab, ids["r1"], G1, nat="outside")
    assert ping(lab, ids, "pc", WEB).there.packet.source == IPv4Address("203.0.113.8")
    assert ping(lab, ids, "pc", WEB).ok
    assert not ping(lab, ids, "web", IPv4Address("203.0.113.8")).ok


# --- HSRP --------------------------------------------------------------------------------


def active(lab):
    states = simulate(lab.project).hsrp
    assert len(states) == 1
    return states[0].active.device.hostname


def test_hsrp_priority_tracking_and_failover():
    lab, ids = redundant_gateways()
    assert codes(lab) == set()
    assert active(lab) == "Router0"
    result = ping(lab, ids, "pc", SERVER)
    assert result.ok and result.there.hops[1].device_id == ids["r1"]
    assert ping(lab, ids, "pc", IPv4Address("192.168.1.1")).there.end == ids["r1"]
    lab.up(ids["r1"], G1, False)  # uplink fails: 110 - 20 < 100, R2 preempts
    assert active(lab) == "Router1"
    result = ping(lab, ids, "pc", SERVER)
    assert result.ok and result.there.hops[1].device_id == ids["r2"]
    lab.up(ids["r1"], G1, True)
    lab.up(ids["r1"], G0, False)  # the LAN port itself fails
    assert active(lab) == "Router1"
    assert ping(lab, ids, "pc", SERVER).ok


def test_without_preempt_tracking_changes_nothing():
    lab, ids = redundant_gateways()
    services(lab, ids["r2"], G0, hsrp=(HsrpGroup(group=1, virtual_ip="192.168.1.1"),))
    assert "hsrp_track_no_takeover" in codes(lab)
    lab.up(ids["r1"], G1, False)
    assert active(lab) == "Router0"


@pytest.mark.parametrize(("settings", "code"), [
    ({"virtual_ip": "192.168.2.1"}, "hsrp_outside_subnet"),
    ({"virtual_ip": "192.168.1.10"}, "hsrp_address_in_use"),
    ({"virtual_ip": "192.168.1.9"}, "hsrp_address_mismatch"),
    ({"virtual_ip": "192.168.1.1", "group": 7}, "hsrp_single_router"),
])
def test_hsrp_mistakes_are_found(settings, code):
    lab, ids = redundant_gateways()
    services(lab, ids["r2"], G0, hsrp=(HsrpGroup(**{"group": 1, **settings}),))
    assert code in codes(lab)


def test_host_that_uses_a_physical_gateway_is_warned():
    lab, ids = redundant_gateways()
    lab.gateway(ids["pc"], "192.168.1.2")
    assert codes(lab) == {"hsrp_gateway_not_virtual"}


# --- CLI and import ----------------------------------------------------------------------


def full_router():
    lab, ids = internet()
    router = ids["r1"]
    acl(lab, router, LAN, Acl(name="WEB", remark="Web only", entries=[
        permit(protocol="tcp", destination="198.51.100.10/32", port=80),
        permit(protocol="tcp", established=True),
        deny(protocol="icmp", source="192.168.1.0/25", icmp_type="echo"),
        permit()]))
    nat(lab, router, static=[StaticNat(inside_local="192.168.1.20",
                                       inside_global="203.0.113.6")],
        pools=[NatPool(name="P", first="203.0.113.8", last="203.0.113.10", prefix_length=28)],
        rules=[NatRule(acl="1", interface=G1), NatRule(acl="WEB", pool="P", overload=False)])
    dhcp(lab, router, "192.168.1.0/24", "192.168.1.1", ("192.168.1.1", "192.168.1.9"),
         ("192.168.1.20", "192.168.1.20"))
    services(lab, router, G0, acl_in="WEB", nat="inside",
             helper_addresses=(IPv4Address("203.0.113.1"),),
             hsrp=(HsrpGroup(group=1, virtual_ip="192.168.1.254", priority=110, preempt=True,
                             track_interface=G1, track_decrement=20),))
    services(lab, router, G1, nat="outside")
    return lab, router


def test_cli_of_every_service():
    lab, router = full_router()
    text = cli(lab, router)
    for block in (
        "access-list 1 permit 192.168.1.0 0.0.0.255\n",
        "ip access-list extended WEB\n remark Web only\n"
        " permit tcp any host 198.51.100.10 eq 80\n permit tcp any any established\n"
        " deny icmp 192.168.1.0 0.0.0.127 any echo\n permit ip any any\n exit\n",
        "ip dhcp excluded-address 192.168.1.1 192.168.1.9\n"
        "ip dhcp excluded-address 192.168.1.20\nip dhcp pool LAN\n"
        " network 192.168.1.0 255.255.255.0\n default-router 192.168.1.1\n"
        " dns-server 8.8.8.8\n exit\n",
        " ip helper-address 203.0.113.1\n ip access-group WEB in\n ip nat inside\n"
        " standby 1 ip 192.168.1.254\n standby 1 priority 110\n standby 1 preempt\n"
        " standby 1 track GigabitEthernet0/1 20\n no shutdown\n",
        "ip nat inside source static 192.168.1.20 203.0.113.6\n"
        "ip nat pool P 203.0.113.8 203.0.113.10 netmask 255.255.255.240\n"
        "ip nat inside source list 1 interface GigabitEthernet0/1 overload\n"
        "ip nat inside source list WEB pool P\n",
    ):
        assert block in text


@pytest.mark.parametrize("indented", [True, False])
def test_generated_services_import_unchanged(indented):
    lab, router = full_router()
    text = cli(lab, router)
    if not indented:
        text = "\n".join(line.strip() for line in text.splitlines())
    assert parse_running_config(text).notes == []
    service = ProjectService(REGISTRY)
    service.execute(ImportRunningConfig(text))
    imported = next(iter(service.project.devices.values()))
    original = lab.project.devices[router]
    assert imported.config == original.config
    assert imported.interfaces == original.interfaces


def test_import_reports_what_it_cannot_represent():
    cfg = parse_running_config("""\
hostname R1
interface GigabitEthernet0/0
 ip address 10.0.0.1 255.255.255.0
 standby version 2
 standby 1 preempt
access-list 101 permit tcp any eq 80 any
access-list 101 permit ip 10.0.0.0 0.0.255.0 any
access-list 101 permit ip 10.0.0.0 255.255.255.0 any
access-list 101 deny ip any any log
access-list 7 permit 10.0.0.5
ip access-list extended X
 10 permit udp any any eq domain
ip nat inside source static tcp 10.0.0.5 80 203.0.113.1 80
ip dhcp pool BROKEN
 default-router 10.0.0.1
""")
    assert [n.code for n in cfg.notes] == ["ignored", "acl_entry_skipped", "acl_entry_skipped",
                                           "acl_entry_skipped", "ignored", "invalid"]
    lists = {a.name: a for a in cfg.acls}
    assert lists["101"].entries == [AclEntry(action="deny")]
    assert str(lists["7"].entries[0].source) == "10.0.0.5/32"
    assert lists["X"].entries[0].port == 53
