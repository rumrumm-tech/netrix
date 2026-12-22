"""Validation rules for DHCP, ACLs, NAT and HSRP."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterator
from ipaddress import IPv4Address

from netrix.core.analysis.acl import entry_text, find_acl, shadowed_entries
from netrix.core.analysis.dhcp import dhcp_of
from netrix.core.model import Device, Interface, Project
from netrix.core.model.device import HostConfig, RouterConfig, SwitchConfig
from netrix.core.model.services import DhcpPool, HsrpGroup
from netrix.core.validation.findings import Finding
from netrix.core.validation.rules import Ctx, E, I, Rule, W, addresses_of, make


def _hostname(project: Project, device_id: object) -> str:
    return next((d.hostname for d in project.devices.values() if d.id == device_id), "?")


# --- DHCP --------------------------------------------------------------------------------


def dhcp_clients(ctx: Ctx) -> Iterator[Finding]:
    """A DHCP client that would not get an address, with the reason."""
    for lease in ctx.network.leases.values():
        if lease.ok or lease.status == "not_connected":
            continue  # an unplugged client is reported as isolated
        client = ctx.project.devices[lease.client]
        yield make(f"dhcp_{lease.status}", W, client, client.interfaces.get(lease.interface),
                   server=_hostname(ctx.project, lease.server),
                   relay=_hostname(ctx.project, lease.relay),
                   pool=lease.pool.name if lease.pool else "")


def _helper_targets(project: Project) -> set[IPv4Address]:
    return {a for d in project.devices.values() for i in d.interfaces.values()
            for a in i.helper_addresses}


def dhcp_pools(ctx: Ctx) -> Iterator[Finding]:
    helpers = _helper_targets(ctx.project)
    addresses = {a.ip for _d, _i, a in addresses_of(ctx.project)}
    virtual = {g.virtual_ip for d in ctx.project.devices.values()
               for i in d.interfaces.values() for g in i.hsrp}
    for device in ctx.project.devices.values():
        dhcp = dhcp_of(device)
        if dhcp is None:
            continue
        own = [i.ipv4 for i in device.interfaces.values() if i.ipv4 is not None]
        for pool in dhcp.pools:
            router = pool.default_router
            if router is None:
                yield make("dhcp_pool_no_router", W, device, pool=pool.name)
            elif router not in pool.network:
                yield make("dhcp_router_outside_pool", E, device, pool=pool.name,
                           router=router, network=pool.network)
            elif router not in addresses | virtual:
                yield make("dhcp_router_unknown", W, device, pool=pool.name, router=router)
            if not any(a.ip in pool.network for a in own) and \
                    not any(a.ip in helpers for a in own):
                yield make("dhcp_pool_unused", I, device, pool=pool.name, network=pool.network)
            static = _static_in_pool(ctx, pool)
            free = [f"{d.hostname} ({ip})" for d, ip in static
                    if d.id != device.id and not any(ip in r for r in dhcp.excluded)]
            if free:
                yield make("dhcp_static_in_range", W, device, pool=pool.name,
                           addresses=", ".join(free))


def _static_in_pool(ctx: Ctx, pool: DhcpPool) -> list[tuple[Device, IPv4Address]]:
    return [(d, a.ip) for d, _i, a in addresses_of(ctx.project)
            if a.ip in pool.network
            and not (isinstance(d.config, HostConfig) and d.config.dhcp)]


# --- ACL ---------------------------------------------------------------------------------


def acl_checks(ctx: Ctx) -> Iterator[Finding]:
    for device in ctx.project.devices.values():
        if not isinstance(device.config, RouterConfig | SwitchConfig):
            continue
        applied: set[str] = set()
        for iface in device.interfaces.values():
            for name in (iface.acl_in, iface.acl_out):
                if name is None:
                    continue
                applied.add(name)
                acl = find_acl(device, name)
                if acl is None:
                    yield make("acl_undefined", W, device, iface, acl=name)
        used = set(applied)
        if isinstance(device.config, RouterConfig):
            used |= {rule.acl for rule in device.config.nat.rules}
        for acl in device.config.acls:
            if acl.name not in used:
                yield make("acl_unused", I, device, acl=acl.name)
            if not acl.entries:
                yield make("acl_empty", W, device, acl=acl.name)
            elif acl.name in applied and all(e.action == "deny" for e in acl.entries):
                yield make("acl_denies_all", W, device, acl=acl.name)
            for later, earlier in shadowed_entries(acl):
                yield make("acl_entry_shadowed", W, device, acl=acl.name, line=later + 1,
                           entry=entry_text(acl.entries[later], acl.kind), earlier=earlier + 1,
                           earlier_entry=entry_text(acl.entries[earlier], acl.kind))


# --- NAT ---------------------------------------------------------------------------------


def nat_checks(ctx: Ctx) -> Iterator[Finding]:
    for device in ctx.project.devices.values():
        if not isinstance(device.config, RouterConfig):
            continue
        nat = device.config.nat
        roles = {i.nat for i in device.interfaces.values() if i.nat is not None}
        if not (nat.static or nat.rules):
            if roles:
                yield make("nat_no_rules", W, device)
            continue
        if "inside" not in roles:
            yield make("nat_no_inside", W, device)
        if "outside" not in roles:
            yield make("nat_no_outside", W, device)
        pools = {p.name for p in nat.pools}
        for rule in nat.rules:
            if find_acl(device, rule.acl) is None:
                yield make("nat_acl_undefined", W, device, acl=rule.acl)
            if rule.pool is not None and rule.pool not in pools:
                yield make("nat_pool_undefined", W, device, pool=rule.pool)
            target = device.interfaces.get(rule.interface or "")
            if target is not None and target.nat != "outside" and "outside" in roles:
                yield make("nat_interface_not_outside", W, device, target)
            if target is not None and target.ipv4 is None:
                yield make("nat_interface_no_address", W, device, target)


# --- HSRP --------------------------------------------------------------------------------


Member = tuple[Device, Interface, HsrpGroup]


def hsrp_interfaces(ctx: Ctx) -> Iterator[Finding]:
    """Each group on its own: addresses that IOS refuses or that cannot work."""
    owners = {a.ip: (d, i) for d, i, a in addresses_of(ctx.project)}
    for device, iface, group in _hsrp_members(ctx):
        values = {"group": group.group, "address": group.virtual_ip}
        if iface.ipv4 is None:
            yield make("hsrp_no_address", W, device, iface, **values)
        elif group.virtual_ip not in iface.ipv4.network:
            yield make("hsrp_outside_subnet", E, device, iface, network=iface.ipv4.network,
                       **values)
        if group.virtual_ip in owners:
            owner, owner_iface = owners[group.virtual_ip]
            yield make("hsrp_address_in_use", E, device, iface, owner=owner.hostname,
                       owner_interface=owner_iface.name, **values)
        if group.track_interface is not None and group.track_interface not in device.interfaces:
            yield make("hsrp_track_unknown", W, device, iface, track=group.track_interface,
                       **values)


def hsrp_groups(ctx: Ctx) -> Iterator[Finding]:
    """The routers of one group together: same virtual address, a partner, a takeover."""
    groups: dict[tuple[Hashable, int], list[Member]] = defaultdict(list)
    for member in _hsrp_members(ctx):
        device, iface, group = member
        groups[ctx.segments.segment(device.id, iface.name), group.group].append(member)
    for (_segment, number), members in groups.items():
        device, iface, first = members[0]
        if len(members) == 1:
            yield make("hsrp_single_router", W, device, iface, group=number)
            continue
        for other, other_iface, group in members[1:]:
            if group.virtual_ip != first.virtual_ip:
                yield make("hsrp_address_mismatch", E, other, other_iface, group=number,
                           address=group.virtual_ip, peer=device.hostname,
                           peer_address=first.virtual_ip)
        for tracking, tracking_iface, group in members:
            others = [(d, g) for d, _i, g in members if d.id != tracking.id]
            if group.track_interface is None or not others:
                continue
            lowered = group.priority - group.track_decrement
            if not any(g.preempt and g.priority > lowered for _d, g in others):
                yield make("hsrp_track_no_takeover", W, tracking, tracking_iface, group=number,
                           track=group.track_interface, lowered=max(lowered, 0),
                           peers=", ".join(d.hostname for d, _g in others))


def hsrp_gateways(ctx: Ctx) -> Iterator[Finding]:
    """Hosts that use one router's own address do not benefit from HSRP."""
    physical = {i.ipv4.ip: (d, i.hsrp[0].virtual_ip) for d in ctx.project.devices.values()
                for i in d.interfaces.values() if i.ipv4 is not None and i.hsrp}
    for device in ctx.project.devices.values():
        if not isinstance(device.config, HostConfig) or device.config.default_gateway is None:
            continue
        found = physical.get(device.config.default_gateway)
        if found is not None:
            yield make("hsrp_gateway_not_virtual", W, device,
                       gateway=device.config.default_gateway, router=found[0].hostname,
                       address=found[1])


def _hsrp_members(ctx: Ctx) -> Iterator[Member]:
    for device in ctx.project.devices.values():
        for iface in device.interfaces.values():
            for group in iface.hsrp:
                yield device, iface, group


SERVICE_RULES: tuple[Rule, ...] = (
    dhcp_clients, dhcp_pools, acl_checks, nat_checks, hsrp_interfaces, hsrp_groups,
    hsrp_gateways,
)
