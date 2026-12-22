"""Text for the Analysis tab: routing tables (IOS style), pings and the reachability matrix."""

from __future__ import annotations

from ipaddress import IPv4Address

from PySide6.QtCore import QCoreApplication

from netrix.core.analysis.acl import AclDrop
from netrix.core.analysis.routing import DEFAULT, Network, Ping, Route, Source, Trace
from netrix.core.config.generator import natural_key
from netrix.core.model import Device, Project


def routing_table_text(network: Network, device: Device) -> str:
    table = network.tables[device.id]
    lines = [
        QCoreApplication.translate("Analysis", "Routing table of %1").replace(
            "%1", device.hostname
        ),
        QCoreApplication.translate(
            "Analysis",
            "Codes: C - connected, L - local, S - static, O - OSPF, "
            "IA - OSPF inter area, E2 - OSPF external, * - candidate default",
        ),
        "",
    ]
    default = next((r for r in table.routes if r.network == DEFAULT), None)
    if default is not None and default.next_hop is not None:
        lines.append(f"Gateway of last resort is {default.next_hop} to network 0.0.0.0")
    else:
        lines.append("Gateway of last resort is not set")
    lines.append("")
    for route in table.sorted():
        lines.append(_ios_line(route))
    if not table.routes:
        lines.append(
            QCoreApplication.translate(
                "Analysis",
                "(no routes: the device has no enabled, connected interface with an IP address)",
            )
        )
    return "\n".join(lines) + "\n"


def _ios_line(route: Route) -> str:
    code = route.source.value
    if route.network == DEFAULT and route.source in {Source.STATIC, Source.GATEWAY}:
        code = "S*"
    network = str(route.network)
    if route.source in {Source.CONNECTED, Source.LOCAL}:
        return f"{code:<5}{network} is directly connected, {route.interface}"
    via = f"via {route.next_hop}" if route.next_hop else "is directly connected"
    out = (
        f", {route.interface}"
        if route.interface and route.source is not Source.STATIC
        else ("" if route.next_hop else f", {route.interface}")
    )
    return f"{code:<5}{network} [{route.distance}/{route.metric}] {via}{out}"


def acl_text(drop: AclDrop, hostname: str) -> str:
    """Which rule stopped the packet, e.g. ``R1: ACL WEB (Gi0/0, in) rule 2 …``."""
    if drop.line is None:
        text = QCoreApplication.translate(
            "Analysis", "{device} dropped it: ACL {acl} ({interface}, {direction}) has no rule "
            "that permits this packet (implicit deny).")
    else:
        text = QCoreApplication.translate(
            "Analysis", "{device} dropped it: ACL {acl} ({interface}, {direction}), "
            "rule {line}: {rule}")
    for key, value in (("device", hostname), ("acl", drop.acl), ("interface", drop.interface),
                       ("direction", drop.direction), ("line", str(drop.line)),
                       ("rule", drop.text)):
        text = text.replace("{" + key + "}", value)
    return text


def failure_text(trace: Trace, project: Project, destination: IPv4Address) -> str:
    if trace.drop is not None and trace.end is not None:
        return acl_text(trace.drop, project.devices[trace.end].hostname)
    device = project.devices.get(trace.end) if trace.end else None
    name = device.hostname if device else "?"
    hop = trace.hops[-1] if trace.hops else None
    texts = {
        "no_route": QCoreApplication.translate("Analysis", "%1 has no route to %2."),
        "host_unreachable": QCoreApplication.translate(
            "Analysis",
            "%1 cannot find %2 on its network (no device answers "
            "ARP: wrong VLAN, cable or address).",
        ),
        "next_hop_unreachable": QCoreApplication.translate(
            "Analysis", "%1 cannot reach the next hop %2."
        ),
        "loop": QCoreApplication.translate("Analysis", "Routing loop: the packet came back to %1."),
        "not_a_router": QCoreApplication.translate(
            "Analysis", "%1 is not a router and does not forward packets."
        ),
        "reply_translated": QCoreApplication.translate(
            "Analysis", "The reply arrives with another source address, because NAT translates it "
            "on the way back. Use the public (inside global) address instead."),
        "misdelivered": QCoreApplication.translate(
            "Analysis", "The reply ends at %1 instead of the sender."),
        "ttl_exceeded": QCoreApplication.translate(
            "Analysis", "Too many hops (TTL exceeded) at %1."
        ),
    }
    target = (
        str(hop.next_hop) if trace.status == "next_hop_unreachable" and hop else str(destination)
    )
    return texts.get(trace.status, trace.status).replace("%1", name).replace("%2", target)


def trace_lines(trace: Trace, project: Project) -> list[str]:
    lines = []
    for index, hop in enumerate(trace.hops, start=1):
        device = project.devices[hop.device_id]
        nxt = project.devices.get(hop.next_device) if hop.next_device else None
        to = f"{hop.next_hop} ({nxt.hostname})" if nxt else str(hop.next_hop)
        lines.append(
            f"  {index}. {device.hostname:<12} {hop.interface:<24} → {to}   [{hop.source.value}]"
        )
        if hop.translated is not None:
            before, after = hop.translated
            lines.append(f"     NAT: {before} → {after}")
    return lines


def ping_text(ping: Ping, project: Project, source: Device, destination: IPv4Address) -> str:
    sent = ping.there.packet
    port = f" ({sent.protocol.value.upper()} {sent.port})" if sent and sent.port else ""
    head = f"{source.hostname} → {destination}{port}: "
    if ping.ok:
        head += QCoreApplication.translate("Analysis", "SUCCESS")
    elif ping.there.ok:
        head += QCoreApplication.translate("Analysis", "FAILED on the way back")
    else:
        head += QCoreApplication.translate("Analysis", "FAILED")
    lines = [
        head,
        "",
        QCoreApplication.translate("Analysis", "Path there:"),
        *trace_lines(ping.there, project),
    ]
    if not ping.there.ok:
        lines.append("  ✗ " + failure_text(ping.there, project, destination))
    if ping.back is not None:
        back_dest = ping.back.packet.destination if ping.back.packet else destination
        lines += [
            "",
            QCoreApplication.translate("Analysis", "Path back:"),
            *trace_lines(ping.back, project),
        ]
        if not ping.back.ok:
            lines.append("  ✗ " + failure_text(ping.back, project, back_dest))
    lines += [
        "",
        QCoreApplication.translate(
            "Analysis",
            "Simulation of converged routing with ACLs, NAT and HSRP; it does not model timers "
            "or Packet Tracer's own behaviour.",
        ),
    ]
    return "\n".join(lines) + "\n"


def matrix_text(network: Network, project: Project, hosts: list[Device]) -> tuple[str, int, int]:
    """Ping every end device from every other one. Returns (text, ok count, total)."""
    ok = total = 0
    lines = [
        QCoreApplication.translate(
            "Analysis", "Reachability between end devices (✓ ping works, ✗ it fails)"
        ),
        "",
    ]
    width = max([len(h.hostname) for h in hosts] + [6])
    lines.append(" " * (width + 2) + " ".join(f"{h.hostname[:width]:<{width}}" for h in hosts))
    failures: list[str] = []
    for src in hosts:
        row = [f"{src.hostname:<{width}}  "]
        for dst in hosts:
            if dst.id == src.id:
                row.append(f"{'—':<{width}}")
                continue
            address = next((i.ipv4.ip for i in dst.interfaces.values() if i.ipv4), None)
            if address is None:
                row.append(f"{'?':<{width}}")
                continue
            result = network.ping(src, address)
            total += 1
            ok += result.ok
            row.append(f"{'✓' if result.ok else '✗':<{width}}")
            if not result.ok:
                trace = result.there if not result.there.ok else result.back
                if trace is not None:
                    failures.append(
                        f"  {src.hostname} → {dst.hostname}: "
                        + failure_text(trace, project, address)
                    )
        lines.append(" ".join(row))
    lines += [
        "",
        QCoreApplication.translate("Analysis", "%1 of %2 pings work.")
        .replace("%1", str(ok))
        .replace("%2", str(total)),
    ]
    if failures:
        lines += ["", QCoreApplication.translate("Analysis", "First problems:"), *failures[:20]]
    return "\n".join(lines) + "\n", ok, total


def services_text(network: Network) -> str:
    """State of DHCP, HSRP, NAT and ACLs in the whole project (F8)."""
    project = network.project
    lines = ["DHCP"]
    names = {d.id: d.hostname for d in project.devices.values()}
    for lease in network.leases.values():
        server = names.get(lease.server, "?") if lease.server is not None else "?"
        relay = f" (ip helper-address: {names[lease.relay]})" if lease.relay is not None else ""
        result = f"{lease.address}  ← {server}{relay}" if lease.ok else "✗ " + \
            QCoreApplication.translate("Analysis", "no address")
        lines.append(f"  {names[lease.client]:<14} {result}")
    if not network.leases:
        lines.append("  " + QCoreApplication.translate("Analysis", "(no DHCP clients)"))
    lines += ["", "HSRP"]
    for state in network.hsrp:
        lines.append("  " + QCoreApplication.translate("Analysis", "Group {group}, {address}")
                     .replace("{group}", str(state.group))
                     .replace("{address}", str(state.virtual_ip)))
        for member in state.members:
            role = "Active" if member.active else "Standby"
            lines.append(f"    {role:<8} {member.device.hostname:<14} {member.interface.name:<22} "
                         f"priority {member.priority}"
                         + (" preempt" if member.group.preempt else ""))
    if not network.hsrp:
        lines.append("  " + QCoreApplication.translate("Analysis", "(no working HSRP group)"))
    lines += ["", "NAT / ACL"]
    bindings = _bindings(project)
    lines += bindings or ["  " + QCoreApplication.translate("Analysis", "(not used)")]
    return "\n".join(lines) + "\n"


def _bindings(project: Project) -> list[str]:
    lines = []
    for device in sorted(project.devices.values(), key=lambda d: natural_key(d.hostname)):
        for iface in sorted(device.interfaces.values(), key=lambda i: natural_key(i.name)):
            parts = [f"nat {iface.nat}"] if iface.nat else []
            parts += [f"ACL {name} {way}" for name, way in ((iface.acl_in, "in"),
                                                            (iface.acl_out, "out")) if name]
            if parts:
                lines.append(f"  {device.hostname:<14} {iface.name:<22} {', '.join(parts)}")
    return lines
