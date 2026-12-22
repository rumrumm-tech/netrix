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
from netrix.core.library.schema import Feature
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
from netrix.core.model.device import HostConfig, OspfConfig, RouterConfig, StaticRoute, SwitchConfig
from netrix.core.model.interface import Interface, InterfaceKind, Medium
from netrix.core.model.patch import Patch
from netrix.core.model.services import Acl, DhcpConfig, HsrpGroup, NatConfig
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
        updated = _updated_interface(device, self.interface, ipv4=self.address)
        if self.address is not None and isinstance(updated.config, HostConfig) \
                and updated.config.dhcp:  # typing an address turns DHCP off
            updated = _updated_device(updated, config=updated.config.model_copy(
                update={"dhcp": False}).model_dump())
        return Patch(devices={device.id: updated})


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


# --- virtual interfaces (sub-interfaces, SVIs) and routing --------------------------------


def _feature(ctx: Context, device: Device, feature: Feature) -> None:
    if device.model_ref not in ctx.registry or not ctx.registry.get(device.model_ref).has(feature):
        raise CommandError("not_supported", device=device.hostname)


def _with_interface(device: Device, iface: Interface) -> Device:
    if iface.name in device.interfaces:
        raise CommandError("interface_exists", device=device.hostname, interface=iface.name)
    interfaces = {k: v.model_dump() for k, v in device.interfaces.items()}
    interfaces[iface.name] = iface.model_dump()
    return _updated_device(device, interfaces=interfaces)


@dataclass(frozen=True)
class AddSubinterface(Command):
    """``interface Gi0/0.<vlan>`` with ``encapsulation dot1Q <vlan>`` (router-on-a-stick)."""

    device_id: uuid.UUID
    parent: str
    vlan: int
    code = "add_subinterface"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _feature(ctx, device, Feature.SUBINTERFACE_DOT1Q)
        _check_interface(device, self.parent)
        parent = device.interfaces[self.parent]
        if parent.kind is not InterfaceKind.PHYSICAL or parent.switchport is not None \
                or parent.medium in {Medium.SERIAL, Medium.VIRTUAL}:
            raise CommandError("not_routed_port", device=device.hostname,
                               interface=self.parent)
        if any(i.parent == self.parent and i.dot1q_vlan == self.vlan
               for i in device.interfaces.values()):
            raise CommandError("vlan_in_use", device=device.hostname, vlan=self.vlan)
        iface = _validated(Interface, name=f"{self.parent}.{self.vlan}",
                           kind=InterfaceKind.SUBINTERFACE, medium=Medium.VIRTUAL,
                           parent=self.parent, admin_up=True, dot1q_vlan=self.vlan)
        return Patch(devices={device.id: _with_interface(device, iface)})


@dataclass(frozen=True)
class AddSvi(Command):
    """``interface Vlan<n>`` on a switch."""

    device_id: uuid.UUID
    vlan: int
    code = "add_svi"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _feature(ctx, device, Feature.SVI_MANAGEMENT)
        iface = _validated(Interface, name=f"Vlan{self.vlan}", kind=InterfaceKind.SVI,
                           medium=Medium.VIRTUAL, admin_up=True)
        return Patch(devices={device.id: _with_interface(device, iface)})


@dataclass(frozen=True)
class RemoveInterface(Command):
    """Remove a sub-interface or an SVI added by the user (``Vlan1`` and ports stay)."""

    device_id: uuid.UUID
    interface: str
    code = "remove_interface"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _check_interface(device, self.interface)
        iface = device.interfaces[self.interface]
        builtin = ctx.registry.get(device.model_ref).virtual_interfaces \
            if device.model_ref in ctx.registry else []
        if iface.kind not in {InterfaceKind.SUBINTERFACE, InterfaceKind.SVI} or \
                any(v.name == iface.name for v in builtin):
            raise CommandError("not_removable", device=device.hostname,
                               interface=self.interface)
        interfaces = {k: v.model_dump() for k, v in device.interfaces.items()
                      if k != self.interface}
        return Patch(devices={device.id: _updated_device(device, interfaces=interfaces)})


@dataclass(frozen=True)
class SetIpRouting(Command):
    """``ip routing`` on a layer 3 switch."""

    device_id: uuid.UUID
    enabled: bool
    code = "set_ip_routing"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _feature(ctx, device, Feature.IP_ROUTING)
        if device.config.kind != "switch":
            raise CommandError("not_supported", device=device.hostname)
        config = device.config.model_copy(update={"ip_routing": self.enabled})
        return Patch(devices={device.id: _updated_device(device, config=config.model_dump())})


def _routing_config(ctx: Context, device: Device) -> RouterConfig | SwitchConfig:
    config = device.config
    if not isinstance(config, RouterConfig | SwitchConfig):
        raise CommandError("not_supported", device=device.hostname)
    if isinstance(config, SwitchConfig):
        _feature(ctx, device, Feature.IP_ROUTING)
    return config


@dataclass(frozen=True)
class AddStaticRoute(Command):
    device_id: uuid.UUID
    route: StaticRoute
    code = "add_static_route"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        config = _routing_config(ctx, device)
        if self.route.exit_interface is not None:
            _check_interface(device, self.route.exit_interface)
        if self.route in config.static_routes:
            raise CommandError("route_exists", device=device.hostname,
                               network=str(self.route.network))
        routes = [*config.static_routes, self.route]
        updated = config.model_copy(update={"static_routes": routes})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


@dataclass(frozen=True)
class RemoveStaticRoute(Command):
    device_id: uuid.UUID
    route: StaticRoute
    code = "remove_static_route"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        config = _routing_config(ctx, device)
        if self.route not in config.static_routes:
            raise CommandError("unknown_route", device=device.hostname)
        routes = [r for r in config.static_routes if r != self.route]
        updated = config.model_copy(update={"static_routes": routes})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


@dataclass(frozen=True)
class SetOspf(Command):
    """Replace the OSPF settings of a router or layer 3 switch (None turns OSPF off)."""

    device_id: uuid.UUID
    ospf: OspfConfig | None
    code = "set_ospf"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        if not isinstance(device.config, RouterConfig | SwitchConfig) or \
                device.model_ref not in ctx.registry or \
                not ctx.registry.get(device.model_ref).has(Feature.OSPF):
            raise CommandError("not_supported", device=device.hostname)
        if self.ospf is not None:
            for name in self.ospf.passive_interfaces:
                _check_interface(device, name)
        updated = device.config.model_copy(update={"ospf": self.ospf})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


# --- IP services: DHCP, ACL, NAT, HSRP ----------------------------------------------------


def _service_config(ctx: Context, device: Device, feature: Feature
                    ) -> RouterConfig | SwitchConfig:
    _feature(ctx, device, feature)
    if not isinstance(device.config, RouterConfig | SwitchConfig):
        raise CommandError("not_supported", device=device.hostname)
    return device.config


@dataclass(frozen=True)
class SetHostDhcp(Command):
    """Let an end device get its address, gateway and DNS server by DHCP (or stop that)."""

    device_id: uuid.UUID
    enabled: bool
    code = "set_host_dhcp"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        if not isinstance(device.config, HostConfig):
            raise CommandError("not_supported", device=device.hostname)
        if device.config.dhcp == self.enabled:
            return Patch()
        changes: dict[str, Any] = {"dhcp": self.enabled}
        interfaces = {k: v.model_dump() for k, v in device.interfaces.items()}
        if self.enabled:
            changes |= {"default_gateway": None, "dns_server": None}
            for data in interfaces.values():
                data["ipv4"] = None
        config = device.config.model_copy(update=changes)
        return Patch(devices={device.id: _updated_device(
            device, config=config.model_dump(), interfaces=interfaces)})


@dataclass(frozen=True)
class SetDhcpServer(Command):
    """Replace the DHCP pools and excluded addresses of a router or layer 3 switch."""

    device_id: uuid.UUID
    dhcp: DhcpConfig
    code = "set_dhcp_server"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        config = _service_config(ctx, device, Feature.DHCP_SERVER)
        updated = config.model_copy(update={"dhcp": self.dhcp})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


@dataclass(frozen=True)
class SetAcls(Command):
    """Replace all access lists of a device. Names must be unique."""

    device_id: uuid.UUID
    acls: tuple[Acl, ...]
    code = "set_acls"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        config = _service_config(ctx, device, Feature.ACL)
        names = [acl.name for acl in self.acls]
        for name in names:
            if names.count(name) > 1:
                raise CommandError("acl_exists", device=device.hostname, acl=name)
        updated = config.model_copy(update={"acls": list(self.acls)})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


@dataclass(frozen=True)
class SetNat(Command):
    device_id: uuid.UUID
    nat: NatConfig
    code = "set_nat"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        config = _service_config(ctx, device, Feature.NAT)
        for rule in self.nat.rules:
            if rule.interface is not None:
                _check_interface(device, rule.interface)
        updated = config.model_copy(update={"nat": self.nat})
        return Patch(devices={device.id: _updated_device(device, config=updated.model_dump())})


@dataclass(frozen=True)
class InterfaceServices:
    """The service settings of one routed interface."""

    acl_in: str | None = None
    acl_out: str | None = None
    nat: str | None = None
    helper_addresses: tuple[IPv4Address, ...] = ()
    hsrp: tuple[HsrpGroup, ...] = ()

    @classmethod
    def of(cls, iface: Interface) -> InterfaceServices:
        return cls(iface.acl_in, iface.acl_out, iface.nat, tuple(iface.helper_addresses),
                   tuple(iface.hsrp))


@dataclass(frozen=True)
class SetInterfaceServices(Command):
    """ACLs, NAT role, helper addresses and HSRP groups of one interface, in one undo step."""

    device_id: uuid.UUID
    interface: str
    services: InterfaceServices
    code = "set_interface_services"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        _check_interface(device, self.interface)
        wanted = self.services
        if device.interfaces[self.interface].switchport is not None:
            raise CommandError("not_layer3_port", device=device.hostname,
                               interface=self.interface)
        for used, feature in ((wanted.acl_in or wanted.acl_out, Feature.ACL),
                              (wanted.nat, Feature.NAT), (wanted.hsrp, Feature.HSRP),
                              (wanted.helper_addresses, Feature.IP_ROUTING)):
            if used:
                _feature(ctx, device, feature)
        for group in wanted.hsrp:
            if group.track_interface is not None:
                _check_interface(device, group.track_interface)
        return Patch(devices={device.id: _updated_interface(
            device, self.interface, acl_in=wanted.acl_in, acl_out=wanted.acl_out,
            nat=wanted.nat, helper_addresses=list(wanted.helper_addresses),
            hsrp=[g.model_dump() for g in wanted.hsrp])})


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


# --- VLAN shortcuts ----------------------------------------------------------------------


@dataclass(frozen=True)
class AssignAccessVlan(Command):
    """Put switch ports into access mode on one VLAN, as a single undo step.

    ``ports`` holds (device id, interface name) pairs, possibly on several switches.
    """

    ports: tuple[tuple[uuid.UUID, str], ...]
    vlan: int
    code = "assign_vlan"

    def plan(self, ctx: Context) -> Patch:
        if self.vlan != 1 and self.vlan not in ctx.project.vlans:
            raise CommandError("unknown_vlan", vlan=self.vlan)
        updated: dict[uuid.UUID, Device] = {}
        for device_id, name in self.ports:
            device = updated.get(device_id) or _device(ctx, device_id)
            _check_interface(device, name)
            current = device.interfaces[name].switchport
            if current is None:
                raise CommandError("not_switchport", device=device.hostname, interface=name)
            switchport = current.model_copy(update={"mode": "access", "access_vlan": self.vlan})
            updated[device_id] = _updated_interface(device, name,
                                                    switchport=switchport.model_dump())
        return Patch(devices=updated)


def trunk_candidates(project: Project) -> list[tuple[uuid.UUID, str]]:
    """Switch ports that should be trunks: towards another switch, or towards a router port
    that carries sub-interfaces (router-on-a-stick). Ports already in trunk mode are left out."""
    result = []
    for link in project.links.values():
        for end, other in ((link.a, link.b), (link.b, link.a)):
            device = project.devices.get(end.device_id)
            peer = project.devices.get(other.device_id)
            if device is None or peer is None:
                continue
            iface = device.interfaces.get(end.interface)
            peer_iface = peer.interfaces.get(other.interface)
            if iface is None or peer_iface is None or iface.switchport is None \
                    or iface.switchport.mode == "trunk":
                continue
            towards_switch = peer_iface.switchport is not None
            towards_stick = any(i.parent == other.interface for i in peer.interfaces.values())
            if towards_switch or towards_stick:
                result.append((device.id, end.interface))
    return sorted(set(result), key=lambda p: (str(p[0]), p[1]))


@dataclass(frozen=True)
class AutoTrunks(Command):
    """Set every switch port in :func:`trunk_candidates` to trunk mode (one undo step)."""

    code = "auto_trunks"

    def plan(self, ctx: Context) -> Patch:
        updated: dict[uuid.UUID, Device] = {}
        for device_id, name in trunk_candidates(ctx.project):
            device = updated.get(device_id) or _device(ctx, device_id)
            switchport = device.interfaces[name].switchport
            assert switchport is not None
            updated[device_id] = _updated_interface(
                device, name, switchport=switchport.model_copy(
                    update={"mode": "trunk"}).model_dump())
        return Patch(devices=updated)


@dataclass(frozen=True)
class MarkReviewed(Command):
    """Clear the "needs review" mark of an imported device."""

    device_id: uuid.UUID
    code = "mark_reviewed"

    def plan(self, ctx: Context) -> Patch:
        device = _device(ctx, self.device_id)
        if not device.origin.needs_review:
            return Patch()
        origin = device.origin.model_copy(update={"needs_review": False})
        return Patch(devices={device.id: _updated_device(device, origin=origin.model_dump())})
