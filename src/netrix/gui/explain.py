"""Translated texts for validation findings and CLI notes.

Source strings use ``{name}`` placeholders filled from the finding's params, so translators can
reorder them. Every string is a literal ``QCoreApplication.translate`` call for lupdate.
"""

from __future__ import annotations

from collections.abc import Mapping

from PySide6.QtCore import QCoreApplication

from netrix.core.config import ConfigLine
from netrix.core.model import CableType
from netrix.core.validation import Finding, Severity
from netrix.gui.messages import cable_name


def _fill(text: str, params: Mapping[str, str]) -> str:
    for key, value in params.items():
        text = text.replace("{" + key + "}", value)
    return text


def severity_name(severity: Severity) -> str:
    return {
        Severity.ERROR: QCoreApplication.translate("Findings", "Error"),
        Severity.WARNING: QCoreApplication.translate("Findings", "Warning"),
        Severity.INFO: QCoreApplication.translate("Findings", "Note"),
    }[severity]


def _finding_texts() -> dict[str, tuple[str, str]]:
    return {
        "duplicate_ip": (
            QCoreApplication.translate("Findings", "{address} is also used on {others}."),
            QCoreApplication.translate("Findings", "Give every interface a unique address."),
        ),
        "overlapping_subnets": (
            QCoreApplication.translate(
                "Findings", "{network} overlaps {other_network} on {other}."
            ),
            QCoreApplication.translate(
                "Findings", "Each interface of a router needs its own, separate network."
            ),
        ),
        "link_subnet_mismatch": (
            QCoreApplication.translate(
                "Findings",
                "{address} and {peer} {peer_interface} ({peer_address}) are in different networks.",
            ),
            QCoreApplication.translate(
                "Findings", "Both ends of a routed link must be in the same network."
            ),
        ),
        "gateway_missing": (
            QCoreApplication.translate("Findings", "No default gateway is set."),
            QCoreApplication.translate(
                "Findings",
                "Set the address of the router interface in this network as the default gateway.",
            ),
        ),
        "gateway_outside_subnet": (
            QCoreApplication.translate(
                "Findings", "The gateway {gateway} is not in the device's network ({networks})."
            ),
            QCoreApplication.translate(
                "Findings", "The gateway must be an address in the same network as the device."
            ),
        ),
        "gateway_is_self": (
            QCoreApplication.translate(
                "Findings", "The gateway {gateway} is the device's own address."
            ),
            QCoreApplication.translate("Findings", "Use the router's address, not the device's."),
        ),
        "gateway_unknown": (
            QCoreApplication.translate(
                "Findings", "No device in the topology has the gateway address {gateway}."
            ),
            QCoreApplication.translate(
                "Findings",
                "Assign {gateway} to the router interface for this network, or fix the gateway.",
            ),
        ),
        "gateway_not_router": (
            QCoreApplication.translate(
                "Findings", "The gateway {gateway} belongs to {owner}, which does not route."
            ),
            QCoreApplication.translate(
                "Findings", "Point the gateway to a router or layer 3 switch."
            ),
        ),
        "gateway_interface_down": (
            QCoreApplication.translate(
                "Findings", "The gateway interface {owner} {owner_interface} is shut down."
            ),
            QCoreApplication.translate("Findings", "Enable it with no shutdown."),
        ),
        "host_without_address": (
            QCoreApplication.translate(
                "Findings", "The device is connected but has no IP address."
            ),
            QCoreApplication.translate(
                "Findings", "Give it an address in the network of its gateway."
            ),
        ),
        "interface_shutdown": (
            QCoreApplication.translate("Findings", "The port is cabled but shut down."),
            QCoreApplication.translate(
                "Findings", "Router ports are off by default: enable it with no shutdown."
            ),
        ),
        "router_port_without_address": (
            QCoreApplication.translate(
                "Findings", "The port is cabled and enabled but has no IP address."
            ),
            QCoreApplication.translate(
                "Findings", "Give it an address, or add sub-interfaces for router-on-a-stick."
            ),
        ),
        "wrong_cable": (
            QCoreApplication.translate(
                "Findings",
                "The link to {peer} {peer_interface} uses {cable}, but {wanted} is needed.",
            ),
            QCoreApplication.translate("Findings", "Replace the cable."),
        ),
        "vlan_undefined": (
            QCoreApplication.translate("Findings", "Access VLAN {vlan} is not in the VLAN list."),
            QCoreApplication.translate("Findings", "Create VLAN {vlan} or choose an existing one."),
        ),
        "trunk_vlan_undefined": (
            QCoreApplication.translate(
                "Findings", "The trunk allows VLANs that are not defined: {vlans}."
            ),
            QCoreApplication.translate(
                "Findings", "Create these VLANs or remove them from the allowed list."
            ),
        ),
        "trunk_access_mismatch": (
            QCoreApplication.translate(
                "Findings", "This end is {mode}, but {peer} {peer_interface} is {peer_mode}."
            ),
            QCoreApplication.translate(
                "Findings", "Set both ends of a switch-to-switch link to trunk."
            ),
        ),
        "trunk_not_negotiated": (
            QCoreApplication.translate(
                "Findings", "Both ends are dynamic auto, so no trunk forms with {peer}."
            ),
            QCoreApplication.translate("Findings", "Set at least one end to trunk."),
        ),
        "native_vlan_mismatch": (
            QCoreApplication.translate(
                "Findings",
                "Native VLAN {native} does not match {peer} {peer_interface} "
                "(native VLAN {peer_native}).",
            ),
            QCoreApplication.translate("Findings", "Use the same native VLAN on both ends."),
        ),
        "access_vlan_mismatch": (
            QCoreApplication.translate(
                "Findings",
                "Access VLAN {vlan} does not match {peer} {peer_interface} (VLAN {peer_vlan}).",
            ),
            QCoreApplication.translate(
                "Findings", "Use a trunk between switches, or the same VLAN on both ends."
            ),
        ),
        "gateway_switch_no_routing": (
            QCoreApplication.translate(
                "Findings", "The gateway {gateway} is on {owner}, which has IP routing off."
            ),
            QCoreApplication.translate(
                "Findings", "Turn on ip routing on {owner}, or use a router as the gateway."
            ),
        ),
        "gateway_unreachable": (
            QCoreApplication.translate(
                "Findings",
                "The gateway {owner} {owner_interface} is not in the same VLAN or segment.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Check the access VLAN of the switch ports and the trunk between them.",
            ),
        ),
        "subinterface_vlan_undefined": (
            QCoreApplication.translate("Findings", "VLAN {vlan} is not in the VLAN list."),
            QCoreApplication.translate("Findings", "Create VLAN {vlan} in the VLAN list."),
        ),
        "subinterface_parent_down": (
            QCoreApplication.translate("Findings", "The parent port {parent} is shut down."),
            QCoreApplication.translate(
                "Findings", "Sub-interfaces only work when {parent} is enabled (no shutdown)."
            ),
        ),
        "router_on_stick_needs_trunk": (
            QCoreApplication.translate(
                "Findings", "The switch port {peer} {peer_interface} is not a trunk."
            ),
            QCoreApplication.translate(
                "Findings", "Router-on-a-stick needs the switch port in trunk mode."
            ),
        ),
        "trunk_blocks_vlan": (
            QCoreApplication.translate(
                "Findings", "The trunk on {peer} {peer_interface} does not allow VLAN {vlan}."
            ),
            QCoreApplication.translate("Findings", "Add VLAN {vlan} to the allowed VLANs."),
        ),
        "svi_vlan_undefined": (
            QCoreApplication.translate("Findings", "VLAN {vlan} is not in the VLAN list."),
            QCoreApplication.translate(
                "Findings", "Create VLAN {vlan}, otherwise the interface stays down."
            ),
        ),
        "svi_shutdown": (
            QCoreApplication.translate(
                "Findings", "The VLAN interface has an address but is shut down."
            ),
            QCoreApplication.translate("Findings", "Enable it with no shutdown."),
        ),
        "segment_subnet_mismatch": (
            QCoreApplication.translate(
                "Findings", "{network} differs from the other addresses in this VLAN ({expected})."
            ),
            QCoreApplication.translate(
                "Findings", "Devices in one VLAN should use the same network."
            ),
        ),
        "static_routes_ignored": (
            QCoreApplication.translate(
                "Findings",
                "Static routes are set, but this switch does not route (ip routing is off).",
            ),
            QCoreApplication.translate("Findings", "Turn on ip routing or remove the routes."),
        ),
        "static_next_hop_unreachable": (
            QCoreApplication.translate(
                "Findings",
                "The next hop {next_hop} of the route to {network} is not in any of my networks.",
            ),
            QCoreApplication.translate(
                "Findings", "Use the address of a directly connected neighbour as the next hop."
            ),
        ),
        "ospf_network_unused": (
            QCoreApplication.translate(
                "Findings",
                "The OSPF network {network} (area {area}) matches none of my interfaces.",
            ),
            QCoreApplication.translate(
                "Findings", "Check the network and wildcard, or remove the statement."
            ),
        ),
        "ospf_no_neighbors": (
            QCoreApplication.translate("Findings", "OSPF runs but has no neighbour."),
            QCoreApplication.translate(
                "Findings",
                "Add the link networks to OSPF on both routers, in the same area, "
                "and do not make them passive.",
            ),
        ),
        "ospf_router_id_duplicate": (
            QCoreApplication.translate(
                "Findings", "OSPF router ID {router_id} is also used by {others}."
            ),
            QCoreApplication.translate("Findings", "Give every router a unique router-id."),
        ),
        "ospf_area_mismatch": (
            QCoreApplication.translate(
                "Findings",
                "This interface is in OSPF area {area}, "
                "but {peer} {peer_interface} is in area {peer_area}.",
            ),
            QCoreApplication.translate(
                "Findings", "Both ends of a link must be in the same OSPF area."
            ),
        ),
        "device_isolated": (
            QCoreApplication.translate("Findings", "The device is not connected to anything."),
            QCoreApplication.translate("Findings", "Connect it or remove it."),
        ),
    }


def _service_finding_texts() -> dict[str, tuple[str, str]]:
    return {
        "dhcp_no_server": (
            QCoreApplication.translate("Findings", "No DHCP server answers in this network."),
            QCoreApplication.translate(
                "Findings",
                "Add a DHCP pool for this network to its router, or set ip helper-address on "
                "the router interface.",
            ),
        ),
        "dhcp_no_pool": (
            QCoreApplication.translate(
                "Findings",
                "{server} is a DHCP server but has no pool for this network.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Add a pool whose network matches the router interface of this device.",
            ),
        ),
        "dhcp_exhausted": (
            QCoreApplication.translate(
                "Findings",
                "The DHCP pool {pool} on {server} has no free address left.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Exclude fewer addresses or use a larger network.",
            ),
        ),
        "dhcp_blocked": (
            QCoreApplication.translate(
                "Findings",
                "An access list on the router interface blocks the DHCP request.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Permit UDP port 67 (bootps) from any to any in the inbound list.",
            ),
        ),
        "dhcp_relay_unreachable": (
            QCoreApplication.translate(
                "Findings",
                "{relay} forwards DHCP requests, but the server does not answer.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Check the ip helper-address and the routes in both directions.",
            ),
        ),
        "dhcp_pool_no_router": (
            QCoreApplication.translate(
                "Findings",
                "The DHCP pool {pool} gives out no default gateway.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Set the default gateway, otherwise clients cannot leave their network.",
            ),
        ),
        "dhcp_router_outside_pool": (
            QCoreApplication.translate(
                "Findings",
                "The default gateway {router} of pool {pool} is not in {network}.",
            ),
            QCoreApplication.translate(
                "Findings",
                "The gateway must be an address in the network of the pool.",
            ),
        ),
        "dhcp_router_unknown": (
            QCoreApplication.translate(
                "Findings",
                "No interface has the default gateway {router} of pool {pool}.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Use the address of the router interface in this network.",
            ),
        ),
        "dhcp_pool_unused": (
            QCoreApplication.translate(
                "Findings",
                "The DHCP pool {pool} ({network}) matches none of my interfaces.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Check the network of the pool, or point ip helper-address to this router.",
            ),
        ),
        "dhcp_static_in_range": (
            QCoreApplication.translate(
                "Findings",
                "Pool {pool} may also give out fixed addresses: {addresses}.",
            ),
            QCoreApplication.translate("Findings", "Exclude these addresses from the pool."),
        ),
        "acl_undefined": (
            QCoreApplication.translate(
                "Findings",
                "The access list {acl} does not exist, so nothing is filtered here.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Create the list or remove it from the interface.",
            ),
        ),
        "acl_unused": (
            QCoreApplication.translate(
                "Findings",
                "The access list {acl} is not used anywhere.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Apply it to an interface (in or out), or delete it.",
            ),
        ),
        "acl_empty": (
            QCoreApplication.translate("Findings", "The access list {acl} has no rules."),
            QCoreApplication.translate(
                "Findings",
                "Add rules; an empty list lets everything through.",
            ),
        ),
        "acl_denies_all": (
            QCoreApplication.translate(
                "Findings",
                "The access list {acl} has no permit rule, so it blocks all traffic.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Add a permit rule at the end, for example permit ip any any.",
            ),
        ),
        "acl_entry_shadowed": (
            QCoreApplication.translate(
                "Findings",
                "ACL {acl}, rule {line} ({entry}) never matches: rule {earlier} "
                "({earlier_entry}) comes first.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Move the more specific rule up, or delete it.",
            ),
        ),
        "nat_no_rules": (
            QCoreApplication.translate(
                "Findings",
                "Interfaces are marked for NAT, but there is no translation rule.",
            ),
            QCoreApplication.translate("Findings", "Add a PAT rule or a static translation."),
        ),
        "nat_no_inside": (
            QCoreApplication.translate(
                "Findings",
                "NAT is set up, but no interface is marked as inside.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Mark the LAN interface as inside (ip nat inside).",
            ),
        ),
        "nat_no_outside": (
            QCoreApplication.translate(
                "Findings",
                "NAT is set up, but no interface is marked as outside.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Mark the Internet interface as outside (ip nat outside).",
            ),
        ),
        "nat_acl_undefined": (
            QCoreApplication.translate(
                "Findings",
                "The NAT rule uses access list {acl}, which does not exist.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Create a standard list that permits the inside network.",
            ),
        ),
        "nat_pool_undefined": (
            QCoreApplication.translate(
                "Findings",
                "The NAT rule uses pool {pool}, which does not exist.",
            ),
            QCoreApplication.translate("Findings", "Create the pool or use an interface."),
        ),
        "nat_interface_not_outside": (
            QCoreApplication.translate(
                "Findings",
                "The NAT rule uses this interface, but it is not marked as outside.",
            ),
            QCoreApplication.translate("Findings", "Mark it as outside (ip nat outside)."),
        ),
        "nat_interface_no_address": (
            QCoreApplication.translate(
                "Findings",
                "The NAT rule uses this interface, but it has no IP address.",
            ),
            QCoreApplication.translate("Findings", "Give it an address."),
        ),
        "hsrp_no_address": (
            QCoreApplication.translate(
                "Findings",
                "HSRP group {group} needs an IP address on this interface.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Give the interface its own address; the virtual address is an extra one.",
            ),
        ),
        "hsrp_outside_subnet": (
            QCoreApplication.translate(
                "Findings",
                "The virtual address {address} of group {group} is not in {network}.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Use a free address of the interface's network.",
            ),
        ),
        "hsrp_address_in_use": (
            QCoreApplication.translate(
                "Findings",
                "The virtual address {address} is already the address of {owner} "
                "{owner_interface}.",
            ),
            QCoreApplication.translate("Findings", "Use a free address that no device has."),
        ),
        "hsrp_track_unknown": (
            QCoreApplication.translate(
                "Findings",
                "HSRP group {group} tracks {track}, which does not exist.",
            ),
            QCoreApplication.translate("Findings", "Choose an existing interface to track."),
        ),
        "hsrp_single_router": (
            QCoreApplication.translate(
                "Findings",
                "HSRP group {group} has only one router in this network.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Set the same group and virtual address on a second router.",
            ),
        ),
        "hsrp_address_mismatch": (
            QCoreApplication.translate(
                "Findings",
                "Group {group} uses {address} here, but {peer} uses {peer_address}.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Use the same virtual address on all routers of the group.",
            ),
        ),
        "hsrp_track_no_takeover": (
            QCoreApplication.translate(
                "Findings",
                "If {track} fails, the priority drops to {lowered}, but {peers} does not take "
                "over.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Turn on preempt on the other router and lower the priority below its "
                "priority.",
            ),
        ),
        "hsrp_gateway_not_virtual": (
            QCoreApplication.translate(
                "Findings",
                "The gateway {gateway} is {router}'s own address, not the HSRP address.",
            ),
            QCoreApplication.translate(
                "Findings",
                "Use the virtual address {address}, so the device keeps working if {router} "
                "fails.",
            ),
        ),
    }


_CABLE_KEYS = {"cable", "wanted"}


def finding_texts(finding: Finding) -> tuple[str, str]:
    """(problem, suggestion) for a finding, translated."""
    params = dict(finding.params)
    for key in {"mode", "peer_mode"} & params.keys():
        params[key] = params[key].replace("_", " ")
    for key in _CABLE_KEYS & params.keys():
        params[key] = cable_name(CableType(params[key]))
    texts = (_finding_texts() | _service_finding_texts()).get(finding.code)
    if texts is None:
        return finding.code, ""
    return _fill(texts[0], params), _fill(texts[1], params)


def _note_texts() -> dict[str, str]:
    return {
        "header": QCoreApplication.translate(
            "ConfigNotes", "{hostname}: generated by Netrix. Review before pasting into the device."
        ),
        "hostname": QCoreApplication.translate("ConfigNotes", "Device name shown in the prompt."),
        "no_domain_lookup": QCoreApplication.translate(
            "ConfigNotes", "Do not treat mistyped commands as host names (avoids long waits)."
        ),
        "static_routes": QCoreApplication.translate(
            "ConfigNotes", "Static routes: network, mask and next hop or exit interface."
        ),
        "save": QCoreApplication.translate(
            "ConfigNotes", "Save with: copy running-config startup-config"
        ),
        "dot1q": QCoreApplication.translate(
            "ConfigNotes", "Sub-interface for VLAN {vlan} (router-on-a-stick)."
        ),
        "clock_rate": QCoreApplication.translate(
            "ConfigNotes",
            "This is the DCE end of the serial cable, so it sets the clock rate ({rate} bit/s).",
        ),
        "no_shutdown": QCoreApplication.translate(
            "ConfigNotes", "Router interfaces are shut down by default."
        ),
        "vlans": QCoreApplication.translate("ConfigNotes", "VLAN list of the project."),
        "ip_routing": QCoreApplication.translate(
            "ConfigNotes", "Turns on routing between VLANs on this layer 3 switch."
        ),
        "access": QCoreApplication.translate(
            "ConfigNotes", "Access port: carries only VLAN {vlan}."
        ),
        "trunk_encapsulation": QCoreApplication.translate(
            "ConfigNotes",
            "This switch (IOS 12.2) needs the trunk encapsulation set before trunk mode.",
        ),
        "trunk": QCoreApplication.translate(
            "ConfigNotes", "Trunk port: carries many VLANs with 802.1Q tags."
        ),
        "svi": QCoreApplication.translate(
            "ConfigNotes", "Management address of the switch (VLAN interface)."
        ),
        "default_gateway": QCoreApplication.translate(
            "ConfigNotes", "Gateway the switch uses for its own management traffic."
        ),
        "ospf": QCoreApplication.translate(
            "ConfigNotes",
            "OSPF shares routes with the other routers. Process number: {process}.",
        ),
        "acl": QCoreApplication.translate(
            "ConfigNotes",
            "Access list {name}: rules are tried from top to bottom; whatever matches none "
            "is denied.",
        ),
        "dhcp_excluded": QCoreApplication.translate(
            "ConfigNotes",
            "Addresses the DHCP server must not hand out.",
        ),
        "dhcp_pool": QCoreApplication.translate(
            "ConfigNotes",
            "DHCP server for {network}: PCs get their settings automatically.",
        ),
        "nat_static": QCoreApplication.translate(
            "ConfigNotes",
            "Static NAT: private address, then the public address it is reached at.",
        ),
        "nat_pool": QCoreApplication.translate("ConfigNotes", "Public addresses for dynamic NAT."),
        "nat_overload": QCoreApplication.translate(
            "ConfigNotes",
            "PAT: every address in list {acl} shares one public address.",
        ),
        "nat_dynamic": QCoreApplication.translate(
            "ConfigNotes",
            "Dynamic NAT: every address in list {acl} gets its own public address.",
        ),
        "helper": QCoreApplication.translate(
            "ConfigNotes",
            "Forwards DHCP requests to a server in another network.",
        ),
        "acl_in": QCoreApplication.translate(
            "ConfigNotes",
            "Filters packets that enter this interface with list {name}.",
        ),
        "acl_out": QCoreApplication.translate(
            "ConfigNotes",
            "Filters packets that leave this interface with list {name}.",
        ),
        "nat_inside": QCoreApplication.translate("ConfigNotes", "NAT inside: the private side."),
        "nat_outside": QCoreApplication.translate("ConfigNotes", "NAT outside: the public side."),
        "hsrp": QCoreApplication.translate(
            "ConfigNotes",
            "HSRP group {group}: PCs use {address} as their gateway; the active router "
            "answers for it.",
        ),
        "hsrp_track": QCoreApplication.translate(
            "ConfigNotes",
            "If {interface} fails, my priority drops by {decrement} so that the other "
            "router takes over.",
        ),
    }


def render_config(lines: tuple[ConfigLine, ...], *, explain: bool) -> str:
    """CLI text; with ``explain`` the notes become translated ``!`` comments."""
    notes = _note_texts() if explain else {}
    out: list[str] = []
    for line in lines:
        if line.note is None:
            out.append(line.text)
        elif explain:
            text = _fill(notes.get(line.note, line.note), dict(line.params))
            out.append(f"! {text}")
    return "\n".join(out) + "\n"
