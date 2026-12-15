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


_CABLE_KEYS = {"cable", "wanted"}


def finding_texts(finding: Finding) -> tuple[str, str]:
    """(problem, suggestion) for a finding, translated."""
    params = dict(finding.params)
    for key in {"mode", "peer_mode"} & params.keys():
        params[key] = params[key].replace("_", " ")
    for key in _CABLE_KEYS & params.keys():
        params[key] = cable_name(CableType(params[key]))
    texts = _finding_texts().get(finding.code)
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
