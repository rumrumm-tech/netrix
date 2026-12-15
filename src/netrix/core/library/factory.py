"""Builds model objects from library definitions."""

from __future__ import annotations

from netrix.core.library.registry import DeviceRegistry
from netrix.core.library.schema import DeviceDefinition, Feature, PortGroup
from netrix.core.model.base import Point
from netrix.core.model.device import (
    AccessPointConfig,
    Device,
    DeviceConfig,
    HostConfig,
    RouterConfig,
    SwitchConfig,
)
from netrix.core.model.interface import Interface, InterfaceKind, Medium, Switchport


class ModuleError(ValueError):
    """A module cannot be installed or removed."""


def _config_for(definition: DeviceDefinition) -> DeviceConfig:
    match definition.config_kind:
        case "router":
            return RouterConfig()
        case "switch":
            return SwitchConfig()
        case "host":
            return HostConfig()
        case "access_point":
            return AccessPointConfig()


def _port_interfaces(definition: DeviceDefinition, group: PortGroup,
                     slot: str | None = None) -> list[Interface]:
    switchport = Switchport() if definition.has(Feature.SWITCHPORT) else None
    return [
        Interface(
            name=name,
            medium=group.medium,
            speed_mbps=group.speed_mbps,
            module_slot=slot,
            admin_up=definition.default_admin_up,
            switchport=switchport.model_copy() if switchport else None,
        )
        for name in group.expand(slot)
    ]


def create_device(definition: DeviceDefinition, hostname: str,
                  position: Point | None = None) -> Device:
    """Create a device with all onboard and default virtual interfaces of its model."""
    interfaces: dict[str, Interface] = {}
    for group in definition.ports:
        for iface in _port_interfaces(definition, group):
            interfaces[iface.name] = iface
    for virtual in definition.virtual_interfaces:
        interfaces[virtual.name] = Interface(name=virtual.name, kind=virtual.kind,
                                             medium=Medium.VIRTUAL, admin_up=False)
    return Device(
        model_ref=definition.id,
        definition_version=definition.version,
        hostname=hostname,
        position=position or Point(),
        interfaces=interfaces,
        config=_config_for(definition),
    )


def install_module(device: Device, registry: DeviceRegistry, slot: str, module_id: str) -> Device:
    """Return a copy of ``device`` with ``module_id`` installed in ``slot``."""
    definition = registry.get(device.model_ref)
    slot_def = next((s for s in definition.slots if s.name == slot), None)
    if slot_def is None:
        msg = f"{definition.display_name} has no slot {slot}"
        raise ModuleError(msg)
    if module_id not in slot_def.accepts:
        msg = f"slot {slot} does not accept {module_id}"
        raise ModuleError(msg)
    if slot in device.modules:
        msg = f"slot {slot} already holds {device.modules[slot]}"
        raise ModuleError(msg)
    module = registry.module(module_id)
    updated = device.model_copy(deep=True)
    updated.modules = {**updated.modules, slot: module_id}
    new_ifaces = dict(updated.interfaces)
    for group in module.ports:
        for iface in _port_interfaces(definition, group, slot):
            new_ifaces[iface.name] = iface
    updated.interfaces = new_ifaces
    return updated


def remove_module(device: Device, slot: str) -> Device:
    """Return a copy of ``device`` without the module in ``slot`` and its interfaces.

    The caller (a command) must first remove links on those interfaces.
    """
    if slot not in device.modules:
        msg = f"slot {slot} is empty"
        raise ModuleError(msg)
    updated = device.model_copy(deep=True)
    removed = {n for n, i in updated.interfaces.items() if i.module_slot == slot}
    removed |= {n for n, i in updated.interfaces.items()
                if i.kind is InterfaceKind.SUBINTERFACE and i.parent in removed}
    updated.interfaces = {n: i for n, i in updated.interfaces.items() if n not in removed}
    updated.modules = {s: m for s, m in updated.modules.items() if s != slot}
    return updated
