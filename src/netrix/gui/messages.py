"""Translated texts for command names, error codes, cables and cable reasons."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QCoreApplication

from netrix.app.commands import CommandError
from netrix.core.analysis.cabling import Reason
from netrix.core.model import CableType


def command_name(code: str | None) -> str:
    names = {
        "add_device": QCoreApplication.translate("Messages", "Add Device"),
        "remove_devices": QCoreApplication.translate("Messages", "Delete Devices"),
        "remove_selection": QCoreApplication.translate("Messages", "Delete Selection"),
        "move_devices": QCoreApplication.translate("Messages", "Move Devices"),
        "rename_device": QCoreApplication.translate("Messages", "Rename Device"),
        "install_module": QCoreApplication.translate("Messages", "Install Module"),
        "remove_module": QCoreApplication.translate("Messages", "Remove Module"),
        "connect": QCoreApplication.translate("Messages", "Connect"),
        "disconnect": QCoreApplication.translate("Messages", "Disconnect"),
        "set_ipv4": QCoreApplication.translate("Messages", "Set IP Address"),
        "set_interface_state": QCoreApplication.translate("Messages", "Change Interface State"),
        "set_description": QCoreApplication.translate("Messages", "Change Description"),
        "set_switchport": QCoreApplication.translate("Messages", "Change Switchport"),
        "set_gateway": QCoreApplication.translate("Messages", "Set Default Gateway"),
        "set_vlan": QCoreApplication.translate("Messages", "Set VLAN"),
        "remove_vlan": QCoreApplication.translate("Messages", "Delete VLAN"),
        "rename_project": QCoreApplication.translate("Messages", "Rename Project"),
        "add_subinterface": QCoreApplication.translate("Messages", "Add Sub-interface"),
        "add_svi": QCoreApplication.translate("Messages", "Add VLAN Interface"),
        "remove_interface": QCoreApplication.translate("Messages", "Delete Interface"),
        "set_ip_routing": QCoreApplication.translate("Messages", "Change IP Routing"),
        "add_static_route": QCoreApplication.translate("Messages", "Add Static Route"),
        "remove_static_route": QCoreApplication.translate("Messages", "Delete Static Route"),
        "set_ospf": QCoreApplication.translate("Messages", "Change OSPF"),
        "set_host_dhcp": QCoreApplication.translate("Messages", "Change DHCP Client"),
        "set_dhcp_server": QCoreApplication.translate("Messages", "Change DHCP Server"),
        "set_acls": QCoreApplication.translate("Messages", "Change Access Lists"),
        "set_nat": QCoreApplication.translate("Messages", "Change NAT"),
        "set_interface_services": QCoreApplication.translate(
            "Messages", "Change Interface Services"),
        "import_running_config": QCoreApplication.translate("Messages", "Import Configuration"),
        "add_recognized_topology": QCoreApplication.translate("Messages", "Topology from Image"),
        "mark_reviewed": QCoreApplication.translate("Messages", "Mark as Checked"),
        "assign_vlan": QCoreApplication.translate("Messages", "Assign VLAN"),
        "auto_trunks": QCoreApplication.translate("Messages", "Set Trunks Automatically"),
    }
    return names.get(code or "", code or "")


def error_text(error: CommandError) -> str:
    p: dict[str, Any] = error.params
    texts = {
        "hostname_taken": QCoreApplication.translate(
            "Messages", "The hostname “%1” is already used by another device."
        ),
        "unknown_device": QCoreApplication.translate("Messages", "The device no longer exists."),
        "unknown_interface": QCoreApplication.translate("Messages", "%1 has no interface %2."),
        "unknown_link": QCoreApplication.translate("Messages", "The connection no longer exists."),
        "unknown_model": QCoreApplication.translate(
            "Messages", "The device model %1 is not in the library."
        ),
        "unknown_vlan": QCoreApplication.translate("Messages", "VLAN %1 does not exist."),
        "interface_in_use": QCoreApplication.translate("Messages", "%1 %2 is already connected."),
        "not_connectable": QCoreApplication.translate("Messages", "%1 %2 is not a physical port."),
        "same_interface": QCoreApplication.translate(
            "Messages", "A port cannot be connected to itself."
        ),
        "not_switchport": QCoreApplication.translate("Messages", "%1 %2 is not a switch port."),
        "no_gateway": QCoreApplication.translate("Messages", "%1 has no default gateway setting."),
        "module_error": QCoreApplication.translate("Messages", "The module cannot be changed: %1"),
        "invalid_value": QCoreApplication.translate("Messages", "Invalid value for %1: %2"),
        "integrity": QCoreApplication.translate(
            "Messages", "The change would break the topology: %1"
        ),
        "not_supported": QCoreApplication.translate(
            "Messages", "%1 does not support this setting."
        ),
        "interface_exists": QCoreApplication.translate("Messages", "%1 already has %2."),
        "not_routed_port": QCoreApplication.translate(
            "Messages", "%1 %2 cannot carry sub-interfaces."
        ),
        "vlan_in_use": QCoreApplication.translate(
            "Messages", "%1 already has a sub-interface for VLAN %2 on this port."
        ),
        "route_exists": QCoreApplication.translate("Messages", "%1 already has this route to %2."),
        "unknown_route": QCoreApplication.translate("Messages", "The route no longer exists."),
        "not_removable": QCoreApplication.translate(
            "Messages", "%1 %2 is part of the device and cannot be deleted."
        ),
        "acl_exists": QCoreApplication.translate(
            "Messages", "%1 already has an access list named %2."),
        "not_layer3_port": QCoreApplication.translate(
            "Messages", "%1 %2 is a switch port; choose a routed interface."),
        "import_empty": QCoreApplication.translate(
            "Messages", "No IOS configuration was found in the text."
        ),
        "import_unknown_model": QCoreApplication.translate(
            "Messages", "Could not tell the model of %1 from its interfaces; choose the model."
        ),
        "import_invalid": QCoreApplication.translate(
            "Messages", "The configuration could not be applied: %1"
        ),
    }
    args = {
        "hostname_taken": [p.get("hostname")],
        "unknown_interface": [p.get("device"), p.get("interface")],
        "unknown_model": [p.get("model")],
        "unknown_vlan": [p.get("vlan")],
        "interface_in_use": [p.get("device"), p.get("interface")],
        "not_connectable": [p.get("device"), p.get("interface")],
        "not_switchport": [p.get("device"), p.get("interface")],
        "no_gateway": [p.get("device")],
        "module_error": [p.get("reason")],
        "invalid_value": [p.get("field"), p.get("reason")],
        "integrity": [p.get("reason")],
        "not_supported": [p.get("device")],
        "interface_exists": [p.get("device"), p.get("interface")],
        "not_routed_port": [p.get("device"), p.get("interface")],
        "vlan_in_use": [p.get("device"), p.get("vlan")],
        "not_removable": [p.get("device"), p.get("interface")],
        "route_exists": [p.get("device"), p.get("network")],
        "acl_exists": [p.get("device"), p.get("acl")],
        "not_layer3_port": [p.get("device"), p.get("interface")],
        "import_unknown_model": [p.get("hostname")],
        "import_invalid": [p.get("reason")],
    }
    text = texts.get(
        error.code,
        QCoreApplication.translate("Messages", "The change could not be made (%1).").replace(
            "%1", error.code
        ),
    )
    for index, value in enumerate(args.get(error.code, []), start=1):
        text = text.replace(f"%{index}", str(value))
    return text


def cable_name(cable: CableType) -> str:
    return {
        CableType.COPPER_STRAIGHT: QCoreApplication.translate(
            "Messages", "Copper straight-through"
        ),
        CableType.COPPER_CROSSOVER: QCoreApplication.translate("Messages", "Copper cross-over"),
        CableType.SERIAL: QCoreApplication.translate("Messages", "Serial DCE/DTE"),
        CableType.FIBER: QCoreApplication.translate("Messages", "Fiber"),
        CableType.CONSOLE: QCoreApplication.translate("Messages", "Console"),
        CableType.WIRELESS: QCoreApplication.translate("Messages", "Wireless"),
    }[cable]


def cable_reason(reason: Reason) -> str:
    """Education-mode explanation of a cable choice."""
    return {
        Reason.SERIAL: QCoreApplication.translate(
            "Messages",
            "Serial ports are connected with a serial cable; the first end you "
            "chose is the DCE and provides the clock rate.",
        ),
        Reason.FIBER: QCoreApplication.translate("Messages", "Fiber ports need a fiber cable."),
        Reason.LIKE_DEVICES: QCoreApplication.translate(
            "Messages",
            "Both ends are the same kind of port (e.g. router–PC or "
            "switch–switch), so the transmit and receive pairs must cross.",
        ),
        Reason.UNLIKE_DEVICES: QCoreApplication.translate(
            "Messages", "A switch connects to a router or end device with a straight-through cable."
        ),
    }[reason]


def cabling_error(code: str) -> str:
    return {
        "not_cable_port": QCoreApplication.translate(
            "Messages", "This port does not take a cable."
        ),
        "medium_mismatch": QCoreApplication.translate(
            "Messages", "These ports use different media and cannot be connected."
        ),
    }.get(code, code)
