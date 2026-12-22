"""Topology validation: rules that turn a project into a list of findings."""

from __future__ import annotations

from netrix.core.analysis.dhcp import simulate
from netrix.core.library import DeviceRegistry
from netrix.core.model import Project
from netrix.core.validation.findings import Finding, Severity
from netrix.core.validation.rules import RULES, Ctx
from netrix.core.validation.service_rules import SERVICE_RULES

__all__ = ["Finding", "Severity", "summarize", "validate"]


def validate(project: Project, registry: DeviceRegistry) -> list[Finding]:
    """Run every rule and return the findings, errors first."""
    network = simulate(project)  # DHCP clients take part with their simulated addresses
    ctx = Ctx(network.project, registry, network)
    findings = [finding for rule in (*RULES, *SERVICE_RULES) for finding in rule(ctx)]
    return sorted(findings, key=Finding.sort_key)


def summarize(findings: list[Finding]) -> dict[Severity, int]:
    counts = dict.fromkeys(Severity, 0)
    for finding in findings:
        counts[finding.severity] += 1
    return counts
