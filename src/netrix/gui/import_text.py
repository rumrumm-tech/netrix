"""Translated report of a running-config import."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QCoreApplication

from netrix.app.cli_import import ImportPlan
from netrix.core.io.running_config import Note
from netrix.core.library import DeviceRegistry


def note_text(note: Note) -> str:
    texts = {
        "ignored": QCoreApplication.translate("ImportNotes", "Not modelled, skipped: {text}"),
        "invalid": QCoreApplication.translate("ImportNotes", "Could not read: {text}"),
        "invalid_interface": QCoreApplication.translate(
            "ImportNotes", "Unknown interface, skipped: {text}"),
        "secondary_address": QCoreApplication.translate(
            "ImportNotes", "Secondary addresses are not supported: {text}"),
        "route_options": QCoreApplication.translate(
            "ImportNotes", "Route options were dropped: {text}"),
        "acl_entry_skipped": QCoreApplication.translate(
            "ImportNotes", "ACL entry not supported and left out, so the list behaves "
            "differently: {text}"),
        "ospf_extra_process": QCoreApplication.translate(
            "ImportNotes", "Only one OSPF process is supported, skipped: {text}"),
        "ospf_ignored": QCoreApplication.translate(
            "ImportNotes", "OSPF setting not supported, skipped: {text}"),
        "module_installed": QCoreApplication.translate(
            "ImportNotes", "Module installed for the serial ports: {text}"),
        "module_failed": QCoreApplication.translate(
            "ImportNotes", "No module could be installed for {text}"),
        "loopback_unsupported": QCoreApplication.translate(
            "ImportNotes", "Loopback interfaces are not supported yet: {text}"),
        "interface_unknown": QCoreApplication.translate(
            "ImportNotes", "The device has no such interface, skipped: {text}"),
        "ip_on_switchport": QCoreApplication.translate(
            "ImportNotes", "{text} is a switch port; its IP address was skipped."),
        "switchport_on_routed_port": QCoreApplication.translate(
            "ImportNotes", "{text} is not a switch port; switchport commands were skipped."),
        "dot1q_on_main_interface": QCoreApplication.translate(
            "ImportNotes", "dot1Q encapsulation only works on sub-interfaces: {text}"),
        "route_interface_unknown": QCoreApplication.translate(
            "ImportNotes", "The route to {text} uses an unknown interface and was skipped."),
        "routing_unsupported": QCoreApplication.translate(
            "ImportNotes", "This device does not support “{text}”; it was skipped."),
        "vlans_ignored": QCoreApplication.translate(
            "ImportNotes", "VLANs are only created on switches: {text}"),
    }
    text = texts.get(note.code, note.code + ": {text}").replace("{text}", note.text)
    if note.line:
        return QCoreApplication.translate("ImportNotes", "line {line}: ").replace(
            "{line}", str(note.line)) + text
    return text


def import_report(results: Sequence[tuple[str, ImportPlan | str]],
                  registry: DeviceRegistry) -> str:
    """``results`` holds (source name, plan or error text) per imported text."""
    lines = [QCoreApplication.translate("ImportNotes", "Configuration import"), ""]
    for source, result in results:
        lines.append(f"■ {source}")
        if isinstance(result, str):
            lines += ["  " + result, ""]
            continue
        model = registry.get(result.model_ref).display_name \
            if result.model_ref in registry else result.model_ref
        template = QCoreApplication.translate("ImportNotes", "{hostname} ({model}) was created.") \
            if result.created else QCoreApplication.translate(
                "ImportNotes", "{hostname} ({model}) was updated.")
        lines.append("  " + template.replace("{hostname}", result.hostname)
                     .replace("{model}", model))
        if result.new_vlans:
            lines.append("  " + QCoreApplication.translate("ImportNotes", "New VLANs: {vlans}")
                         .replace("{vlans}", ", ".join(map(str, result.new_vlans))))
        if result.created:
            lines.append("  " + QCoreApplication.translate(
                "ImportNotes", "Draw its cables on the canvas; configurations omit the far end."))
        for note in result.notes:
            lines.append("  • " + note_text(note))
        lines.append("")
    return "\n".join(lines)
