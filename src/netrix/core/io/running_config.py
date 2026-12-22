"""Read Cisco IOS ``show running-config`` output (or a pasted CLI script) into plain data.

Only what Netrix models is read; everything else is reported as a note with its line number,
so the user knows exactly what was skipped. Secrets (passwords, keys) never appear in notes.
The parser accepts both indented running-config output and unindented pasted scripts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface, IPv4Network
from typing import Any, Literal

from netrix.core.io import service_lines
from netrix.core.io.service_lines import StandbyLines, UnsupportedLineError
from netrix.core.model import OspfConfig, OspfNetwork, StaticRoute
from netrix.core.model.naming import InterfaceNameError, normalize
from netrix.core.model.services import (
    Acl,
    AclEntry,
    AddressRange,
    DhcpConfig,
    DhcpPool,
    NatConfig,
    NatPool,
    NatRule,
    StaticNat,
    acl_kind_of_number,
)

MAX_INPUT_CHARS = 2_000_000
MAX_NOTE_TEXT = 120


@dataclass(frozen=True, slots=True)
class Note:
    """Something the import skipped or could not read. ``code`` is translated by the GUI."""

    line: int
    code: str
    text: str = ""


@dataclass(slots=True)
class ParsedInterface:
    name: str
    line: int
    description: str | None = None
    ipv4: IPv4Interface | None = None
    shutdown: bool = False
    switchport_seen: bool = False
    mode: str | None = None  # access | trunk | dynamic_auto | dynamic_desirable
    access_vlan: int = 1
    native_vlan: int = 1
    allowed_vlans: list[int] | None = None  # None = all
    dot1q_vlan: int | None = None
    trunk_encapsulation: bool = False
    acl_in: str | None = None
    acl_out: str | None = None
    nat: Literal["inside", "outside"] | None = None
    helper_addresses: list[IPv4Address] = field(default_factory=list)
    standby: dict[int, StandbyLines] = field(default_factory=dict)


@dataclass(slots=True)
class RunningConfig:
    hostname: str | None = None
    interfaces: dict[str, ParsedInterface] = field(default_factory=dict)
    vlans: dict[int, str | None] = field(default_factory=dict)
    ip_routing: bool | None = None
    default_gateway: IPv4Address | None = None
    static_routes: list[StaticRoute] = field(default_factory=list)
    ospf: OspfConfig | None = None
    banner_motd: str | None = None
    domain_name: str | None = None
    acls: list[Acl] = field(default_factory=list)
    dhcp: DhcpConfig = field(default_factory=DhcpConfig)
    nat: NatConfig = field(default_factory=NatConfig)
    notes: list[Note] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not (self.hostname or self.interfaces or self.vlans or self.static_routes
                    or self.ospf or self.ip_routing is not None or self.default_gateway
                    or self.acls or self.dhcp.pools or not self.nat.is_empty)


# Top-level lines that carry nothing Netrix models and are not worth a note.
_SILENT = (
    "version ", "service ", "no service ", "boot", "end", "enable", "configure", "conf ",
    "conf t", "exit", "no ip domain-lookup", "no ip domain lookup", "ip cef", "no ip cef",
    "ipv6 cef", "no ipv6 cef", "spanning-tree mode", "spanning-tree extend", "license ",
    "no aaa new-model", "ip classless", "no ip http", "ip http", "control-plane", "write",
    "copy ", "do ", "building configuration", "current configuration", "last configuration",
    "logging ", "no logging", "ip subnet-zero",
)
_SECRET_WORDS = ("password", "secret", "key", "community")

# Sub-commands that belong to each kind of block (used for unindented pasted scripts).
_BLOCK_WORDS = {
    "interface": ("description", "ip address", "no ip address", "shutdown", "no shutdown",
                  "switchport", "no switchport", "encapsulation", "clock rate", "no clock",
                  "duplex", "speed", "bandwidth", "ip ospf", "ip helper-address", "no ip", "cdp",
                  "no cdp", "spanning-tree", "mdix", "no mdix", "standby", "ip nat",
                  "ip access-group",
                  "channel-group", "ipv6", "no ipv6", "negotiation", "mtu", "keepalive",
                  "delay", "no keepalive", "exit"),
    "ospf": ("router-id", "network", "passive-interface", "no passive-interface",
             "default-information", "log-adjacency", "auto-cost", "area", "redistribute",
             "distance", "default-metric", "exit"),
    "vlan": ("name", "state", "exit"),
    "dhcp": ("network", "default-router", "dns-server", "domain-name", "lease", "option",
             "netbios-name-server", "exit"),
    "acl": ("permit", "deny", "remark", "exit"),
    "other": (),
}

_PROMPT = re.compile(r"^[A-Za-z0-9_.-]+(\([a-z-]+\))?[#>]")
_MORE = re.compile(r"\s*--More--\s*|\x08+")


def _redact(text: str) -> str:
    lowered = text.lower()
    if any(word in lowered for word in _SECRET_WORDS):
        words = text.split()
        keep = []
        for word in words:
            keep.append(word)
            if any(secret in word.lower() for secret in _SECRET_WORDS):
                break
        return " ".join(keep) + " …"
    return text if len(text) <= MAX_NOTE_TEXT else text[:MAX_NOTE_TEXT] + "…"


def _iface_name(text: str) -> str | None:
    try:
        return normalize(text.replace(" ", ""))
    except InterfaceNameError:
        return None


def parse_vlan_ids(text: str) -> list[int] | None:
    """``10,20-22`` → [10, 20, 21, 22]; returns None when the text is not a VLAN list."""
    result: list[int] = []
    for part in text.replace(" ", "").split(","):
        if not part:
            return None
        first, dash, last = part.partition("-")
        if not first.isdigit() or (dash and not last.isdigit()):
            return None
        start, end = int(first), int(last) if dash else int(first)
        if not 1 <= start <= end <= 4094:
            return None
        result.extend(range(start, end + 1))
    return result


class _Parser:
    def __init__(self, text: str) -> None:
        self.cfg = RunningConfig()
        self.block = "none"
        self.iface: ParsedInterface | None = None
        self.vlan_ids: list[int] = []
        self.ospf_lines: list[tuple[int, str]] = []
        self.ospf_seen = False
        self.ospf_ignored = False
        self.acl_name = ""
        self.acl_kinds: dict[str, Literal["standard", "extended"]] = {}
        self.acl_entries: dict[str, list[AclEntry]] = {}
        self.acl_remarks: dict[str, str] = {}
        self.pools: dict[str, dict[str, Any]] = {}
        self.pool_lines: dict[str, int] = {}
        self.pool_name = ""
        self.excluded: list[AddressRange] = []
        self.nat_items: list[StaticNat | NatPool | NatRule] = []
        self.lines = text[:MAX_INPUT_CHARS].splitlines()
        self.index = 0

    def note(self, line: int, code: str, text: str = "") -> None:
        self.cfg.notes.append(Note(line, code, _redact(text.strip())))

    # --- driver ---------------------------------------------------------------------------

    def run(self) -> RunningConfig:
        while self.index < len(self.lines):
            number = self.index + 1
            raw = _MORE.sub("", self.lines[self.index]).rstrip()
            self.index += 1
            stripped = raw.strip()
            if not stripped or stripped.startswith("!"):
                if stripped == "!" and not raw.startswith(" "):
                    self._close_block()
                continue
            if _PROMPT.match(stripped):
                continue  # "R1#show running-config"
            indented = raw[:1] in {" ", "\t"}
            lowered = stripped.lower()
            if self.block != "none" and (indented or self._belongs(lowered)):
                if lowered == "exit":
                    self._close_block()
                    continue
                self._sub(number, stripped, lowered)
                continue
            if indented and self.block == "none":
                continue  # inside a block Netrix does not model (line vty, crypto …)
            self._close_block()
            self._top(number, stripped, lowered)
        self._close_block()
        self._finish_services()
        return self.cfg

    def _belongs(self, lowered: str) -> bool:
        key = "ospf" if self.block == "ospf" else self.block
        if lowered.startswith(("ip nat inside source", "ip nat outside source", "ip nat pool")):
            return False  # global commands, although "ip nat inside" is an interface command
        if key == "acl":  # "10 permit any": a sequence number may come first
            lowered = lowered.lstrip("0123456789 ")
        return any(lowered == w or lowered.startswith(w + " ") for w in _BLOCK_WORDS.get(key, ()))

    def _close_block(self) -> None:
        if self.block == "ospf":
            self._finish_ospf()
        self.block, self.iface, self.vlan_ids = "none", None, []

    # --- top level ------------------------------------------------------------------------

    def _top(self, number: int, text: str, lowered: str) -> None:  # noqa: PLR0912 - one branch per IOS command
        words = text.split()
        if lowered.startswith("hostname "):
            self.cfg.hostname = words[1] if len(words) == 2 else None
            if self.cfg.hostname is None:
                self.note(number, "invalid", text)
        elif lowered.startswith("interface "):
            self._start_interface(number, text[len("interface "):])
        elif lowered.startswith("router ospf"):
            self._start_ospf(number, words)
        elif lowered.startswith("vlan ") and not lowered.startswith("vlan internal"):
            ids = parse_vlan_ids(text[len("vlan "):])
            if ids is None:
                self.note(number, "invalid", text)
                self.block = "other"
                return
            for vlan in ids:
                self.cfg.vlans.setdefault(vlan, None)
            self.block, self.vlan_ids = "vlan", ids
        elif lowered == "ip routing":
            self.cfg.ip_routing = True
        elif lowered == "no ip routing":
            self.cfg.ip_routing = False
        elif lowered.startswith("ip default-gateway "):
            self.cfg.default_gateway = self._address(number, text, words[-1])
        elif lowered.startswith("ip route "):
            self._route(number, text, words[2:])
        elif lowered.startswith(("access-list ", "ip access-list ", "ip dhcp ", "ip nat ")):
            self._service_line(number, text, lowered, words)
        elif lowered.startswith(("ip domain-name ", "ip domain name ")):
            self.cfg.domain_name = words[-1]
        elif lowered.startswith("banner motd"):
            self._banner(number, text)
        elif lowered.startswith("banner "):
            self._skip_banner(text)
            self.note(number, "ignored", " ".join(words[:2]))
        elif any(lowered.startswith(prefix) for prefix in _SILENT):
            self.block = "other"
        else:
            self.note(number, "ignored", text)
            self.block = "other"

    # --- ACL, DHCP and NAT ------------------------------------------------------------------

    def _service_line(self, number: int, text: str, lowered: str, words: list[str]) -> None:
        self.block = "other"
        try:
            if lowered.startswith("access-list "):
                kind = acl_kind_of_number(int(words[1]))
                if kind is None:
                    raise UnsupportedLineError(text)
                self.acl_kinds.setdefault(words[1], kind)
                self._acl_line(number, words[1], text.split(None, 2)[2])
            elif lowered.startswith(("ip access-list standard ", "ip access-list extended ")):
                self.acl_name = words[3]
                self.acl_kinds.setdefault(
                    words[3], "standard" if words[2].lower() == "standard" else "extended")
                self.block = "acl"
            elif lowered.startswith("ip dhcp excluded-address "):
                self.excluded.append(service_lines.excluded_range(words[3:]))
            elif lowered.startswith("ip dhcp pool ") and len(words) == 4:
                self.pool_name = words[3]
                self.pools.setdefault(words[3], {"name": words[3]})
                self.pool_lines[words[3]] = number
                self.block = "dhcp"
            elif lowered.startswith("ip nat "):
                self.nat_items.append(service_lines.nat_line(words[2:]))
            else:
                raise UnsupportedLineError(text)
        except UnsupportedLineError:
            self.note(number, "ignored", text)
        except (ValueError, IndexError):
            self.note(number, "invalid", text)

    def _acl_line(self, number: int, name: str, text: str) -> None:
        entries = self.acl_entries.setdefault(name, [])
        if text.lower().startswith("remark"):
            self.acl_remarks.setdefault(name, text[len("remark"):].strip()[:100])
            return
        try:
            entries.append(service_lines.acl_entry(text, self.acl_kinds[name]))
        except (ValueError, IndexError):
            self.note(number, "acl_entry_skipped", f"{name}: {text}")

    def _dhcp_line(self, number: int, text: str, lowered: str) -> None:
        words = text.split()
        pool = self.pools[self.pool_name]
        try:
            if lowered.startswith("network ") and len(words) == 3:
                pool["network"] = IPv4Network(f"{words[1]}/{words[2].lstrip('/')}", strict=False)
            elif lowered.startswith("default-router "):
                pool["default_router"] = IPv4Address(words[1])
            elif lowered.startswith("dns-server "):
                pool["dns_server"] = IPv4Address(words[1])
            elif lowered.startswith("domain-name "):
                pool["domain_name"] = words[1]
            else:
                raise UnsupportedLineError(text)
            if len(words) > 2 and not lowered.startswith("network "):
                self.note(number, "ignored", " ".join(words[2:]))
        except UnsupportedLineError:
            self.note(number, "ignored", text)
        except (ValueError, IndexError):
            self.note(number, "invalid", text)

    def _finish_services(self) -> None:
        for name, kind in self.acl_kinds.items():
            try:
                self.cfg.acls.append(Acl(name=name, kind=kind, remark=self.acl_remarks.get(name),
                                         entries=self.acl_entries.get(name, [])))
            except ValueError:
                self.note(0, "invalid", f"access-list {name}")
        pools = []
        for name, data in self.pools.items():
            try:
                pools.append(DhcpPool.model_validate(data))
            except ValueError:
                self.note(self.pool_lines[name], "invalid", f"ip dhcp pool {name}")
        self.cfg.dhcp = DhcpConfig(pools=pools, excluded=self.excluded)
        try:
            self.cfg.nat = NatConfig(
                static=[i for i in self.nat_items if isinstance(i, StaticNat)],
                pools=[i for i in self.nat_items if isinstance(i, NatPool)],
                rules=[i for i in self.nat_items if isinstance(i, NatRule)])
        except ValueError:
            self.note(0, "invalid", "ip nat")

    def _interface_service(self, number: int, text: str, lowered: str,
                           iface: ParsedInterface) -> bool:
        """Read a service line of an interface. False if the line is something else."""
        words = text.split()
        try:
            match lowered.split():
                case ["ip", "access-group", _, "in"]:
                    iface.acl_in = words[2]
                case ["ip", "access-group", _, "out"]:
                    iface.acl_out = words[2]
                case ["ip", "nat", "inside"]:
                    iface.nat = "inside"
                case ["ip", "nat", "outside"]:
                    iface.nat = "outside"
                case ["ip", "helper-address", address]:
                    iface.helper_addresses.append(IPv4Address(address))
                case ["standby", group, *_rest] if group.isdigit():
                    iface.standby.setdefault(int(group), StandbyLines()).read(words[2:])
                case ["standby", *_rest]:
                    iface.standby.setdefault(0, StandbyLines()).read(words[1:])
                case _:
                    return False
        except UnsupportedLineError:
            self.note(number, "ignored", f"{iface.name}: {text}")
        except (ValueError, IndexError):
            self.note(number, "invalid", f"{iface.name}: {text}")
        return True

    def _address(self, number: int, text: str, value: str) -> IPv4Address | None:
        try:
            return IPv4Address(value)
        except ValueError:
            self.note(number, "invalid", text)
            return None

    def _route(self, number: int, text: str, args: list[str]) -> None:
        try:
            network = IPv4Network(f"{args[0]}/{args[1]}")
            rest = args[2:]
            exit_iface = next_hop = None
            distance = 1
            if rest and not rest[0][0].isdigit():
                exit_iface = _iface_name(rest.pop(0))
                if exit_iface is None:
                    raise ValueError(text)
            if rest and "." in rest[0]:
                next_hop = IPv4Address(rest.pop(0))
            if rest and rest[0].isdigit():
                distance = int(rest.pop(0))
            route = StaticRoute(network=network, next_hop=next_hop, exit_interface=exit_iface,
                                distance=distance)
        except (ValueError, IndexError):
            self.note(number, "invalid", text)
            return
        if rest:
            self.note(number, "route_options", text)
        if route not in self.cfg.static_routes:
            self.cfg.static_routes.append(route)

    def _banner(self, number: int, text: str) -> None:
        body = text.split(None, 2)[2] if len(text.split(None, 2)) > 2 else ""
        if not body:
            self.note(number, "invalid", text)
            return
        delimiter = "^C" if body.startswith("^C") else body[0]
        body = body[len(delimiter):]
        collected: list[str] = []
        while True:
            if delimiter in body:
                collected.append(body[:body.index(delimiter)])
                break
            collected.append(body)
            if self.index >= len(self.lines):
                break
            body = self.lines[self.index]
            self.index += 1
        message = " ".join(part.strip() for part in collected if part.strip())
        self.cfg.banner_motd = message[:200] or None

    def _skip_banner(self, text: str) -> None:
        parts = text.split(None, 2)
        if len(parts) < 3:
            return
        body = parts[2]
        delimiter = "^C" if body.startswith("^C") else body[0]
        if delimiter in body[len(delimiter):]:
            return
        while self.index < len(self.lines):
            line = self.lines[self.index]
            self.index += 1
            if delimiter in line:
                return

    # --- interfaces -----------------------------------------------------------------------

    def _start_interface(self, number: int, name_text: str) -> None:
        name = _iface_name(name_text)
        if name is None:
            self.note(number, "invalid_interface", "interface " + name_text)
            self.block = "other"
            return
        if name in self.cfg.interfaces:
            self.iface = self.cfg.interfaces[name]
        else:
            self.iface = ParsedInterface(name, number)
            self.cfg.interfaces[name] = self.iface
        self.block = "interface"

    def _sub(self, number: int, text: str, lowered: str) -> None:
        if self.block == "interface" and self.iface is not None:
            self._interface_line(number, text, lowered, self.iface)
        elif self.block == "ospf":
            self.ospf_lines.append((number, text))
        elif self.block == "acl":
            self._acl_line(number, self.acl_name, text)
        elif self.block == "dhcp":
            self._dhcp_line(number, text, lowered)
        elif self.block == "vlan":
            if lowered.startswith("name ") and len(self.vlan_ids) == 1:
                self.cfg.vlans[self.vlan_ids[0]] = text.split(None, 1)[1][:32]
            elif not lowered.startswith(("name ", "state active")):
                self.note(number, "ignored", text)

    def _interface_line(  # noqa: PLR0912 - one branch per IOS command
            self, number: int, text: str, lowered: str, iface: ParsedInterface) -> None:
        words = text.split()
        if lowered.startswith("description "):
            iface.description = text.split(None, 1)[1][:240]
        elif lowered.startswith("ip address "):
            if lowered.endswith(" secondary"):
                self.note(number, "secondary_address", f"{iface.name}: {text}")
            elif len(words) == 4:
                try:
                    iface.ipv4 = IPv4Interface(f"{words[2]}/{words[3]}")
                except ValueError:
                    self.note(number, "invalid", text)
            else:
                self.note(number, "ignored", f"{iface.name}: {text}")
        elif lowered == "no ip address":
            iface.ipv4 = None
        elif lowered == "shutdown":
            iface.shutdown = True
        elif lowered == "no shutdown":
            iface.shutdown = False
        elif lowered.startswith("switchport"):
            self._switchport(number, text, lowered, iface)
        elif lowered.startswith("encapsulation dot1q "):
            vlan = words[2] if len(words) >= 3 else ""
            if vlan.isdigit() and 1 <= int(vlan) <= 4094:
                iface.dot1q_vlan = int(vlan)
                if len(words) > 3:
                    self.note(number, "ignored", f"{iface.name}: {text}")
            else:
                self.note(number, "invalid", text)
        elif lowered.startswith(("clock rate", "duplex auto", "speed auto", "no clock")):
            pass  # Netrix derives the clock rate from the DCE end; auto is the default
        elif self._interface_service(number, text, lowered, iface):
            pass
        else:
            self.note(number, "ignored", f"{iface.name}: {text}")

    def _switchport(self, number: int, text: str, lowered: str, iface: ParsedInterface) -> None:
        iface.switchport_seen = True
        words = lowered.split()
        if lowered in {"switchport", "switchport trunk encapsulation dot1q"}:
            iface.trunk_encapsulation = iface.trunk_encapsulation or "encapsulation" in lowered
            return
        if lowered.startswith("switchport mode "):
            mode = " ".join(words[2:])
            mapped = {"access": "access", "trunk": "trunk", "dynamic auto": "dynamic_auto",
                      "dynamic desirable": "dynamic_desirable"}.get(mode)
            if mapped is None:
                self.note(number, "ignored", f"{iface.name}: {text}")
            iface.mode = mapped or iface.mode
        elif lowered.startswith("switchport access vlan ") and len(words) == 4:
            ids = parse_vlan_ids(words[3])
            if ids and len(ids) == 1:
                iface.access_vlan = ids[0]
            else:
                self.note(number, "invalid", text)
        elif lowered.startswith("switchport trunk native vlan ") and len(words) == 5:
            ids = parse_vlan_ids(words[4])
            if ids and len(ids) == 1:
                iface.native_vlan = ids[0]
            else:
                self.note(number, "invalid", text)
        elif lowered.startswith("switchport trunk allowed vlan "):
            self._allowed(number, text, words[4:], iface)
        else:
            self.note(number, "ignored", f"{iface.name}: {text}")

    def _allowed(self, number: int, text: str, args: list[str], iface: ParsedInterface) -> None:
        if args == ["all"]:
            iface.allowed_vlans = None
            return
        if args == ["none"]:
            iface.allowed_vlans = []
            return
        action = args[0] if args and args[0] in {"add", "remove", "except"} else "set"
        ids = parse_vlan_ids("".join(args[1:] if action != "set" else args))
        if ids is None:
            self.note(number, "invalid", text)
            return
        current = set(range(1, 4095)) if iface.allowed_vlans is None else set(
            iface.allowed_vlans)
        if action == "set":
            result = set(ids)
        elif action == "add":
            result = current | set(ids)
        elif action == "remove":
            result = current - set(ids)
        else:
            result = set(range(1, 4095)) - set(ids)
        iface.allowed_vlans = None if result == set(range(1, 4095)) else sorted(result)

    # --- OSPF -----------------------------------------------------------------------------

    def _start_ospf(self, number: int, words: list[str]) -> None:
        if self.ospf_seen or len(words) != 3 or not words[2].isdigit():
            self.note(number, "ospf_extra_process", " ".join(words))
            self.block, self.ospf_ignored = "ospf", True
            return
        self.ospf_seen = True
        self.ospf_lines = [(number, " ".join(words))]
        self.block = "ospf"

    def _finish_ospf(self) -> None:  # noqa: PLR0912 - one branch per IOS command
        if self.ospf_ignored:
            self.ospf_ignored = False
            self.ospf_lines = []
            return
        if not self.ospf_lines:
            return
        number, header = self.ospf_lines[0]
        process = int(header.split()[2])
        router_id: IPv4Address | None = None
        networks: list[OspfNetwork] = []
        passive: list[str] = []
        originate = False
        for line, text in self.ospf_lines[1:]:
            words = text.split()
            lowered = text.lower()
            try:
                if lowered.startswith("router-id ") and len(words) == 2:
                    router_id = IPv4Address(words[1])
                elif lowered.startswith("network ") and len(words) == 5 and \
                        words[3].lower() == "area":
                    wildcard = int(IPv4Address(words[2]))
                    mask = IPv4Address(0xFFFFFFFF ^ wildcard)
                    network = IPv4Network(f"{words[1]}/{mask}", strict=False)
                    area = int(IPv4Address(words[4])) if "." in words[4] else int(words[4])
                    networks.append(OspfNetwork(network=network, area=area))
                elif lowered.startswith("passive-interface ") and len(words) == 2:
                    name = _iface_name(words[1])
                    if name is None:
                        self.note(line, "ospf_ignored", text)
                    else:
                        passive.append(name)
                elif lowered.startswith("default-information originate"):
                    originate = True
                    if "always" in lowered or "metric" in lowered:
                        self.note(line, "ospf_ignored", text)
                elif lowered.startswith("log-adjacency-changes"):
                    pass
                else:
                    self.note(line, "ospf_ignored", text)
            except ValueError:
                self.note(line, "invalid", text)
        try:
            self.cfg.ospf = OspfConfig(process_id=process, router_id=router_id,
                                       networks=networks, passive_interfaces=passive,
                                       default_originate=originate)
        except ValueError:
            self.note(number, "invalid", header)
        self.ospf_lines = []


def parse_running_config(text: str) -> RunningConfig:
    """Parse IOS configuration text. Never raises for bad input; problems become notes."""
    return _Parser(text).run()


_START = re.compile(r"^(building configuration|current configuration)", re.IGNORECASE)
_SHOW_RUN = re.compile(r"^\S+#\s*(sh|sho|show)\s+(run|running-config)", re.IGNORECASE)


def split_configs(text: str) -> list[str]:
    """Split text holding several devices' configurations (pasted one after another).

    A new device starts at a ``show running-config`` prompt or a "Building configuration"
    header once the current part already has a hostname, or at a second ``hostname`` line.
    """
    parts: list[list[str]] = [[]]
    has_hostname = False
    header_pending = False
    for line in text[:MAX_INPUT_CHARS].splitlines():
        stripped = line.strip()
        starts = bool(_SHOW_RUN.match(stripped) or _START.match(stripped))
        if starts and has_hostname and not header_pending:
            parts.append([])
            has_hostname = False
        header_pending = starts or (header_pending and not stripped.lower().startswith(
            "hostname "))
        if stripped.lower().startswith("hostname ") and not line[:1].isspace():
            if has_hostname:
                parts.append([])
            has_hostname = True
            header_pending = False
        parts[-1].append(line)
    return ["\n".join(part) for part in parts if any(p.strip() for p in part)]
