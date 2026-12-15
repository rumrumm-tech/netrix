"""Commands: every change to a project is one of these.

A command turns the current project into a :class:`Patch` (``plan``) and checks its own
preconditions, raising :class:`CommandError` with a stable ``code`` that the GUI translates.
Commands never mutate model objects they did not create; they build copies.
"""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface
from typing import Any

from pydantic import TypeAdapter, ValidationError

from netrix.core.library import (
    DeviceRegistry,
    ModuleError,
    UnknownDeviceError,
    create_device,
    install_module,
    remove_module,
)
from netrix.core.model import (
    CableType,
    Device,
    Endpoint,
    Link,
    Point,
    Project,
    Switchport,
    VlanDef,
)
from netrix.core.model.patch import Patch
from netrix.core.model.text import ShortName

_PROJECT_NAME: TypeAdapter[str] = TypeAdapter(ShortName)


class CommandError(Exception):
    """A command cannot run. ``code`` is a stable key for translated messages."""

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code, params)
        self.code = code
        self.params = params

    def __str__(self) -> str:
        details = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.code} ({details})" if details else self.code


@dataclass(frozen=True)
class Context:
    project: Project
    registry: DeviceRegistry


class Command(ABC):
    """Base class. ``code`` names the command for undo menu text ("Undo <code>")."""

    code: str = "command"

    @abstractmethod
    def plan(self, ctx: Context) -> Patch:
        """Return the patch this command applies to the current project."""


# --- helpers -----------------------------------------------------------------------------


def _device(ctx: Context, device_id: uuid.UUID) -> Device:
    device = ctx.project.devices.get(device_id)
    if device is None:
        raise CommandError("unknown_device", device=str(device_id))
    return device


def _check_interface(device: Device, name: str) -> None:
    if name not in device.interfaces:
        raise CommandError("unknown_interface", device=device.hostname, interface=name)


def _hostname_taken(project: Project, hostname: str, exclude: uuid.UUID | None = None) -> bool:
    wanted = hostname.lower()
    return any(d.hostname.lower() == wanted and d.id != exclude for d in project.devices.values())


def _validated[T](build: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    try:
        result = build(*args, **kwargs)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise CommandError("invalid_value", field=".".join(map(str, first["loc"])),
                           reason=first["msg"]) from exc
    return result


def _updated_device(device: Device, **changes: Any) -> Device:
    data = device.model_dump()
    data.update(changes)
    return _validated(Device.model_validate, data)


def _updated_interface(device: Device, name: str, **changes: Any) -> Device:
    _check_interface(device, name)
    iface = device.interfaces[name].model_dump()
    iface.update(changes)
    interfaces = {k: v.model_dump() for k, v in device.interfaces.items()}
    interfaces[name] = iface
    return _updated_device(device, interfaces=interfaces)


def next_hostname(project: Project, prefix: str) -> str:
    """First free ``<prefix><n>`` hostname, e.g. Router0, Router1 …"""
    n = 0
    while _hostname_taken(project, f"{prefix}{n}"):
        n += 1
    return f"{prefix}{n}"


# --- devices -----------------------------------------------------------------------------


@dataclass(frozen=True)
class AddDevice(Command):
    model_ref: str
    position: Point = field(default_factory=Point)
    hostname: str | None = None
    device_id: uuid.UUID = field(default_factory=uuid.uuid4)
    code = "add_device"

    def plan(self, ctx: Context) -> Patch:
        try:
            definition = ctx.registry.get(self.model_ref)
        except UnknownDeviceError as exc:
            raise CommandError("unknown_model", model=self.model_ref) from exc
        hostname = self.hostname or next_hostname(ctx.project, definition.hostname_prefix)
        if _hostname_taken(ctx.project, hostname):
            raise CommandError("hostname_taken", hostname=hostname)
        device = _validated(create_device, definition, hostname, self.position)
        device = device.model_copy(update={"id": self.device_id})
        return Patch(devices={device.id: device})


@dataclass(frozen=True)
class RemoveDevices(Command):
    """Remove devices and every link attached to them."""

    device_ids: frozenset[uuid.UUID]
    code = "remove_devices"

    def plan(self, ctx: Context) -> Patch:
        for device_id in self.device_ids:
            _device(ctx, device_id)
        links: dict[uuid.UUID, Link | None] = {
            link.id: None for link in ctx.project.links.values()
            if link.a.device_id in self.device_ids or link.b.device_id in self.device_ids
        }
        return Patch(devices=dict.fromkeys(self.device_ids), links=links)


@dataclass(frozen=True)
class RemoveSelection(Command):
    """Delete key: remove the selected devices (with their links) and selected links."""

    device_ids: frozenset[uuid.UUID] = frozenset()
    link_ids: frozenset[uuid.UUID] = frozenset()
    code = "remove_selection"

    def plan(self, ctx: Context) -> Patch:
        devices = RemoveDevices(self.device_ids).plan(ctx)
        links = dict(devices.links)
        for link_id in self.link_ids:
            if link_id not in ctx.project.links:
                raise CommandError("unknown_link", link=str(link_id))
            links[link_id] = None
        return Patch(devices=devices.devices, links=links)


@dataclass(frozen=True)
class MoveDevices(Command):
    positions: Mapping[uuid.UUID, Point]
    code = "move_devices"

    def plan(self, ctx: Context) -> Patch:
        return Patch(devices={
            device_id: _device(ctx, device_id).model_copy(update={"position": point})
            for device_id, point in self.positions.items()
        })


@dataclass(frozen=True)
class RenameDevice(Command):
    device_id: uuid.UUID
    hostname: str
    code = "rename_device"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        if _hostname_taken(ctx.project, self.hostname, exclude=self.device_id):
            raise CommandError("hostname_taken", hostname=self.hostname)
        return Patch(devices={device.id: _updated_device(device, hostname=self.hostname)})


@dataclass(frozen=True)
class InstallModule(Command):
    device_id: uuid.UUID
    slot: str
    module_id: str
    code = "install_module"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        try:
            updated = install_module(device, ctx.registry, self.slot, self.module_id)
        except (ModuleError, UnknownDeviceError) as exc:
            raise CommandError("module_error", reason=str(exc)) from exc
        return Patch(devices={device.id: updated})


@dataclass(frozen=True)
class RemoveModule(Command):
    """Remove a module; links on its ports are removed too (and restored on undo)."""

    device_id: uuid.UUID
    slot: str
    code = "remove_module"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        try:
            updated = remove_module(device, self.slot)
        except ModuleError as exc:
            raise CommandError("module_error", reason=str(exc)) from exc
        gone = set(device.interfaces) - set(updated.interfaces)
        links: dict[uuid.UUID, Link | None] = {
            link.id: None for link in ctx.project.links.values()
            if any(end.device_id == device.id and end.interface in gone
                   for end in link.endpoints())
        }
        return Patch(devices={device.id: updated}, links=links)


# --- links -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Connect(Command):
    a: Endpoint
    b: Endpoint
    cable: CableType
    dce_end: str | None = None
    link_id: uuid.UUID = field(default_factory=uuid.uuid4)
    code = "connect"

    def plan(self, ctx: Context) -> Patch:
        for end in (self.a, self.b):
            device = _device(ctx, end.device_id)
            _check_interface(device, end.interface)
            if not device.interfaces[end.interface].is_connectable:
                raise CommandError("not_connectable", device=device.hostname,
                                   interface=end.interface)
            if ctx.project.link_at(end.device_id, end.interface) is not None:
                raise CommandError("interface_in_use", device=device.hostname,
                                   interface=end.interface)
        if self.a == self.b:
            raise CommandError("same_interface")
        link = _validated(Link, id=self.link_id, a=self.a, b=self.b, cable=self.cable,
                          dce_end=self.dce_end)
        return Patch(links={link.id: link})


@dataclass(frozen=True)
class Disconnect(Command):
    link_id: uuid.UUID
    code = "disconnect"

    def plan(self, ctx: Context) -> Patch:
        if self.link_id not in ctx.project.links:
            raise CommandError("unknown_link", link=str(self.link_id))
        return Patch(links={self.link_id: None})


# --- interfaces --------------------------------------------------------------------------


@dataclass(frozen=True)
class SetInterfaceIPv4(Command):
    device_id: uuid.UUID
    interface: str
    address: IPv4Interface | None
    code = "set_ipv4"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        return Patch(devices={device.id: _updated_interface(device, self.interface,
                                                            ipv4=self.address)})


@dataclass(frozen=True)
class SetInterfaceState(Command):
    device_id: uuid.UUID
    interface: str
    admin_up: bool
    code = "set_interface_state"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        return Patch(devices={device.id: _updated_interface(device, self.interface,
                                                            admin_up=self.admin_up)})


@dataclass(frozen=True)
class SetInterfaceDescription(Command):
    device_id: uuid.UUID
    interface: str
    description: str | None
    code = "set_description"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        return Patch(devices={device.id: _updated_interface(device, self.interface,
                                                            description=self.description)})


@dataclass(frozen=True)
class SetSwitchport(Command):
    device_id: uuid.UUID
    interface: str
    switchport: Switchport
    code = "set_switchport"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _check_interface(device, self.interface)
        if device.interfaces[self.interface].switchport is None:
            raise CommandError("not_switchport", device=device.hostname,
                               interface=self.interface)
        return Patch(devices={device.id: _updated_interface(
            device, self.interface, switchport=self.switchport.model_dump())})


@dataclass(frozen=True)
class SetDefaultGateway(Command):
    """Default gateway of a host, or ``ip default-gateway`` of a layer-2 switch."""

    device_id: uuid.UUID
    gateway: IPv4Address | None
    code = "set_gateway"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        if device.config.kind not in {"host", "switch"}:
            raise CommandError("no_gateway", device=device.hostname)
        config = device.config.model_copy(update={"default_gateway": self.gateway})
        return Patch(devices={device.id: _updated_device(device, config=config.model_dump())})


# --- VLANs and project -------------------------------------------------------------------


@dataclass(frozen=True)
class SetVlan(Command):
    """Create or rename a VLAN in the project catalogue."""

    vlan_id: int
    name: str
    code = "set_vlan"

    def plan(self, ctx: Context) -> Patch:
        vlan = _validated(VlanDef, id=self.vlan_id, name=self.name)
        return Patch(vlans={vlan.id: vlan})


@dataclass(frozen=True)
class RemoveVlan(Command):
    vlan_id: int
    code = "remove_vlan"

    def plan(self, ctx: Context) -> Patch:
        if self.vlan_id not in ctx.project.vlans:
            raise CommandError("unknown_vlan", vlan=self.vlan_id)
        return Patch(vlans={self.vlan_id: None})


@dataclass(frozen=True)
class RenameProject(Command):
    name: str
    code = "rename_project"

    def plan(self, ctx: Context) -> Patch:
        name = _validated(_PROJECT_NAME.validate_python, self.name)
        return Patch(name=name)
