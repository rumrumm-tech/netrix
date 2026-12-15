"""M6: routing tables, OSPF, static routes, traces and pings."""

from ipaddress import IPv4Address, IPv4Network

from netrix.core.analysis.routing import Network, Source
from netrix.core.config import ConfigGenerator
from netrix.core.validation import validate
from tests.unit.core.helpers_topology import REGISTRY, office, router_on_a_stick, three_routers

PC3 = IPv4Address("192.168.3.10")


def ping(lab, ids, src="pc1", dst=PC3):
    net = Network(lab.project)
    return net.ping(lab.project.devices[ids[src]], dst)


def codes(lab):
    return sorted({f.code for f in validate(lab.project, REGISTRY)})


def test_without_routes_the_first_router_drops_the_packet():
    lab, ids = three_routers()
    result = ping(lab, ids)
    assert not result.ok
    assert (result.there.status, result.there.end) == ("no_route", ids["r1"])


def test_connected_and_local_routes():
    lab, ids = three_routers()
    table = Network(lab.project).tables[ids["r2"]]
    assert [(str(r.network), r.source.value) for r in table.sorted()] == [
        ("10.0.12.0/30", "C"), ("10.0.12.2/32", "L"), ("10.0.23.0/30", "C"),
        ("10.0.23.1/32", "L")]


def test_static_routes_make_ping_work_both_ways():
    lab, ids = three_routers()
    lab.route(ids["r1"], "192.168.3.0/24", "10.0.12.2")
    lab.route(ids["r2"], "192.168.3.0/24", "10.0.23.2")
    assert ping(lab, ids).there.ok
    assert not ping(lab, ids).ok  # no way back yet
    lab.route(ids["r3"], "0.0.0.0/0", "10.0.23.1")
    lab.route(ids["r2"], "192.168.1.0/24", "10.0.12.1")
    result = ping(lab, ids)
    assert result.ok
    assert [h.device_id for h in result.there.hops] == [ids["pc1"], ids["r1"], ids["r2"],
                                                        ids["r3"]]
    assert result.there.hops[1].source is Source.STATIC


def test_static_route_to_unknown_next_hop_is_flagged_and_not_installed():
    lab, ids = three_routers()
    lab.route(ids["r1"], "192.168.3.0/24", "10.9.9.9")
    assert "static_next_hop_unreachable" in codes(lab)
    table = Network(lab.project).tables[ids["r1"]]
    assert table.lookup(PC3) is None


def test_ospf_learns_every_network_with_serial_costs():
    lab, ids = three_routers()
    for r in ("r1", "r3"):
        lab.ospf(ids[r], "10.0.0.0/8", "192.168.0.0/16")
    lab.ospf(ids["r2"], "10.0.0.0/8")
    net = Network(lab.project)
    route = net.tables[ids["r1"]].lookup(PC3)
    assert route is not None and route.source is Source.OSPF
    assert route.next_hop == IPv4Address("10.0.12.2")
    assert route.metric == 64 + 64 + 1
    assert ping(lab, ids).ok
    assert codes(lab) == []


def test_ospf_area_mismatch_and_passive_interfaces():
    lab, ids = three_routers()
    lab.ospf(ids["r1"], "10.0.0.0/8", "192.168.0.0/16")
    lab.ospf(ids["r2"], "10.0.0.0/8", area=1)
    assert "ospf_area_mismatch" in codes(lab)
    lab.ospf(ids["r2"], "10.0.0.0/8", passive_interfaces=["Serial0/0/0"])
    assert "ospf_no_neighbors" in codes(lab)
    assert not Network(lab.project).ospf_neighbors().get(ids["r1"])


def test_ospf_duplicate_router_id_and_unused_network():
    lab, ids = three_routers()
    lab.ospf(ids["r1"], "10.0.0.0/8", router_id="1.1.1.1")
    lab.ospf(ids["r2"], "10.0.0.0/8", "172.16.0.0/16", router_id="1.1.1.1")
    found = codes(lab)
    assert "ospf_router_id_duplicate" in found and "ospf_network_unused" in found


def test_ospf_default_route_origination():
    lab, ids = three_routers()
    lab.route(ids["r3"], "0.0.0.0/0", exit_interface="GigabitEthernet0/0")
    lab.ospf(ids["r3"], "10.0.0.0/8", default_originate=True)
    lab.ospf(ids["r2"], "10.0.0.0/8")
    table = Network(lab.project).tables[ids["r2"]]
    default = table.lookup(IPv4Address("8.8.8.8"))
    assert default is not None and default.source is Source.OSPF_EXTERNAL
    assert default.network == IPv4Network("0.0.0.0/0")


def test_hosts_use_their_gateway_and_lan_ping_works():
    lab, ids = office()
    result = ping(lab, ids, "pc1", IPv4Address("192.168.1.11"))
    assert result.ok and len(result.there.hops) == 1
    table = Network(lab.project).tables[ids["pc1"]]
    assert any(r.source is Source.GATEWAY for r in table.routes)


def test_ping_between_vlans_through_router_on_a_stick():
    lab, ids = router_on_a_stick()
    result = ping(lab, ids, "pc10", IPv4Address("192.168.20.10"))
    assert result.ok
    assert result.there.hops[1].interface == "GigabitEthernet0/0.20"
    lab.switchport(ids["s"], "FastEthernet0/2", mode="access", access_vlan=10)
    result = ping(lab, ids, "pc10", IPv4Address("192.168.20.10"))
    assert result.there.status == "host_unreachable"


def test_shut_interface_has_no_connected_route():
    lab, ids = three_routers()
    lab.up(ids["r2"], "Serial0/0/1", False)
    table = Network(lab.project).tables[ids["r3"]]
    assert table.lookup(IPv4Address("10.0.23.1")) is None


def test_ospf_cli_block():
    lab, ids = three_routers()
    lab.ospf(ids["r1"], "10.0.12.0/30", "192.168.1.0/24", router_id="1.1.1.1",
             passive_interfaces=["GigabitEthernet0/0"])
    text = ConfigGenerator(REGISTRY).generate(lab.project, ids["r1"]).plain()
    assert text.endswith(
        "router ospf 1\n router-id 1.1.1.1\n passive-interface GigabitEthernet0/0\n"
        " network 10.0.12.0 0.0.0.3 area 0\n network 192.168.1.0 0.0.0.255 area 0\n"
        " exit\nend\n")


def test_static_routes_with_only_an_exit_interface():
    lab, ids = three_routers()
    lab.route(ids["r1"], "0.0.0.0/0", exit_interface="Serial0/0/0")
    lab.route(ids["r2"], "192.168.3.0/24", exit_interface="Serial0/0/1")
    lab.route(ids["r2"], "192.168.1.0/24", exit_interface="Serial0/0/0")
    lab.route(ids["r3"], "0.0.0.0/0", exit_interface="Serial0/0/0")
    assert ping(lab, ids).ok
