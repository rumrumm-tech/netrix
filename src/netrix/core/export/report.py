"""The project report: a single self-contained HTML file (printable to PDF).

The GUI supplies translated labels and texts; this module only arranges and escapes them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from jinja2 import FileSystemLoader, StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

from netrix.core.export.tables import AddressRow, DeviceRow, LinkRow


@dataclass(frozen=True, slots=True)
class FindingEntry:
    severity: str  # "error" | "warning" | "info" (CSS class)
    severity_label: str
    device: str
    interface: str
    problem: str
    suggestion: str


@dataclass(frozen=True, slots=True)
class TextBlock:
    title: str
    text: str


@dataclass(slots=True)
class ReportContext:
    title: str
    subtitle: str
    labels: Mapping[str, str]
    summary: Sequence[tuple[str, str]]
    devices: Sequence[DeviceRow] = ()
    addresses: Sequence[AddressRow] = ()
    vlans: Sequence[tuple[int, str]] = ()
    links: Sequence[LinkRow] = ()
    findings: Sequence[FindingEntry] = ()
    routing: Sequence[TextBlock] = ()
    configs: Sequence[TextBlock] = ()
    image_src: str | None = None  # a data: URI in HTML, a resource name for the PDF
    image_width: int | None = None
    cable_names: Mapping[str, str] = field(default_factory=dict)
    lang: str = "tr"


def _templates() -> Path:
    return Path(str(resources.files("netrix") / "data" / "templates" / "report"))


def render_report(context: ReportContext) -> str:
    env = SandboxedEnvironment(loader=FileSystemLoader(str(_templates())),
                               autoescape=select_autoescape(["html", "j2"],
                                                            default_for_string=True),
                               undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    return env.get_template("report.html.j2").render(r=context, L=context.labels)
