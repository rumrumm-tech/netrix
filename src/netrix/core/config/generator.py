"""IOS configuration generation from the model, using Jinja2 templates.

The output is text for the user to review and paste; Netrix never sends it to a device.
Templates emit ``!@note:<code>`` marker lines. They become :class:`ConfigLine` notes that the
GUI turns into translated ``!`` comments (education mode) or drops (professional mode).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from importlib import resources
from ipaddress import IPv4Interface, IPv4Network
from pathlib import Path
from typing import Any

from jinja2 import FileSystemLoader, StrictUndefined
from jinja2.sandbox import SandboxedEnvironment

from netrix.core.analysis.acl import entry_text
from netrix.core.library import DeviceRegistry
from netrix.core.library.schema import DeviceDefinition, Feature
from netrix.core.model import Device, Interface, Project
from netrix.core.model.device import RouterConfig, StaticRoute, SwitchConfig
from netrix.core.model.interface import InterfaceKind, Medium

NOTE_PREFIX = "!@note:"
DEFAULT_CLOCK_RATE = 64000
_BANNER_DELIMITERS = "^#%$&~"


class GenerationError(ValueError):
    def __init__(self, code: str, **params: str) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True, slots=True)
class ConfigLine:
    """A CLI line, or (``text`` empty) a note code for an explanatory comment."""

    text: str = ""
    note: str | None = None
    params: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class DeviceConfigText:
    device_id: uuid.UUID
    hostname: str
    lines: tuple[ConfigLine, ...]

    def plain(self) -> str:
        """The CLI only, without notes."""
        return "\n".join(line.text for line in self.lines if line.note is None) + "\n"


def templates_dir() -> Path:
    return Path(str(resources.files("netrix") / "data" / "templates" / "ios"))


def natural_key(name: str) -> tuple[Any, ...]:
    return tuple(int(p) if p.isdigit() else p for p in re.split(r"(\d+)", name))


def vlan_ranges(vlans: list[int]) -> str:
    """[1, 2, 3, 10, 20, 21] → ``1-3,10,20-21`` (the form IOS prints and accepts)."""
    parts: list[str] = []
    ordered = sorted(set(vlans))
    start = prev = ordered[0] if ordered else 0
    for vlan in [*ordered[1:], None]:
        if vlan is not None and vlan == prev + 1:
            prev = vlan
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        if vlan is not None:
            start = prev = vlan
    return ",".join(parts) if ordered else ""


def _banner(text: str) -> str:
    for delimiter in _BANNER_DELIMITERS:
        if delimiter not in text:
            return f"{delimiter}{text}{delimiter}"
    raise GenerationError("banner_delimiter")


def _route(route: StaticRoute) -> str:
    target = " ".join(str(part) for part in (route.exit_interface, route.next_hop) if part)
    distance = f" {route.distance}" if route.distance != 1 else ""
    return f"ip route {route.network.network_address} {route.network.netmask} {target}{distance}"


def _address(address: IPv4Interface) -> str:
    return f"{address.ip} {address.netmask}"


def _netmask(prefix_length: int) -> str:
    return str(IPv4Network(f"0.0.0.0/{prefix_length}").netmask)


@dataclass(frozen=True, slots=True)
class _Port:
    """What a template needs to know about one interface."""

    iface: Interface
    clock_rate: int | None
    trunk_encapsulation: bool


def _ports(project: Project, device: Device, definition: DeviceDefinition,
           *, include_defaults: bool) -> list[_Port]:
    ports: list[_Port] = []
    encapsulation = definition.has(Feature.TRUNK_ENCAPSULATION_COMMAND)
    for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
        clock = None
        if iface.medium is Medium.SERIAL:
            link = project.link_at(device.id, iface.name)
            if link is not None and link.dce_end is not None:
                dce = link.a if link.dce_end == "a" else link.b
                if (dce.device_id, dce.interface) == (device.id, iface.name):
                    clock = DEFAULT_CLOCK_RATE
        port = _Port(iface, clock, encapsulation)
        if include_defaults or _is_configured(port, definition):
            ports.append(port)
    return ports


def _is_configured(port: _Port, definition: DeviceDefinition) -> bool:
    iface = port.iface
    if iface.kind is InterfaceKind.SUBINTERFACE or iface.ipv4 is not None or iface.description:
        return True
    if iface.admin_up != _default_up(iface, definition):
        return True
    if iface.acl_in or iface.acl_out or iface.nat or iface.helper_addresses or iface.hsrp:
        return True
    sp = iface.switchport
    return sp is not None and (sp.mode != "dynamic_auto" or sp.access_vlan != 1
                               or sp.native_vlan != 1 or sp.allowed_vlans is not None)


def _default_up(iface: Interface, definition: DeviceDefinition) -> bool:
    if iface.kind is InterfaceKind.SVI:
        return False
    if iface.kind is InterfaceKind.SUBINTERFACE:
        return True
    return definition.default_admin_up


class ConfigGenerator:
    """Builds the configuration of one device as reviewable lines."""

    def __init__(self, registry: DeviceRegistry, directory: Path | None = None) -> None:
        self.registry = registry
        self.env = SandboxedEnvironment(
            loader=FileSystemLoader(str(directory or templates_dir())),
            undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True,
            keep_trailing_newline=False, autoescape=False,
        )
        self.env.filters.update(address=_address, route=_route, banner=_banner,
                                vlan_ranges=vlan_ranges, acl_entry=entry_text,
                                netmask=_netmask)
        self.env.globals["default_up"] = _default_up

    def supports(self, device: Device) -> bool:
        return isinstance(device.config, RouterConfig | SwitchConfig)

    def generate(self, project: Project, device_id: uuid.UUID, *,
                 mode_commands: bool = True) -> DeviceConfigText:
        device = project.devices.get(device_id)
        if device is None:
            raise GenerationError("unknown_device")
        if not self.supports(device):
            raise GenerationError("not_configurable", hostname=device.hostname)
        definition = self.registry.get(device.model_ref)
        template = self.env.get_template(f"{device.config.kind}.j2")
        vlans = sorted(project.vlans.values(), key=lambda v: v.id)
        text = template.render(
            device=device, config=device.config, definition=definition,
            ports=_ports(project, device, definition, include_defaults=False),
            vlans=vlans, mode_commands=mode_commands,
            has_feature=lambda name: definition.has(Feature(name)),
        )
        return DeviceConfigText(device.id, device.hostname, _parse(text))

    def generate_all(self, project: Project, *, mode_commands: bool = True
                     ) -> list[DeviceConfigText]:
        devices = sorted((d for d in project.devices.values() if self.supports(d)),
                         key=lambda d: natural_key(d.hostname))
        return [self.generate(project, d.id, mode_commands=mode_commands) for d in devices]


def _parse(text: str) -> tuple[ConfigLine, ...]:
    lines: list[ConfigLine] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        stripped = line.strip()
        if stripped.startswith(NOTE_PREFIX):
            code, _, rest = stripped[len(NOTE_PREFIX):].partition(" ")
            params = tuple(tuple(p.split("=", 1)) for p in rest.split("|") if "=" in p)
            lines.append(ConfigLine(note=code, params=params))  # type: ignore[arg-type]
        else:
            lines.append(ConfigLine(text=line))
    return tuple(lines)
