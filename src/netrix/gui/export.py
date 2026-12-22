"""Export: topology image (PNG/SVG), configuration bundle (zip), report (HTML/PDF), CSV.

Everything here only reads the project. Generated CLI is written to files for the user to
review; nothing is ever sent to a device.
"""

from __future__ import annotations

import base64
import datetime as dt
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QObject, QRectF, QSize, QUrl
from PySide6.QtGui import (
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QTextDocument,
)
from PySide6.QtSvg import QSvgGenerator

from netrix import APP_NAME, __version__
from netrix.core.analysis.dhcp import simulate
from netrix.core.config import ConfigGenerator, GenerationError
from netrix.core.config.generator import natural_key
from netrix.core.export.files import safe_file_name, write_csv, write_zip
from netrix.core.export.report import FindingEntry, ReportContext, TextBlock, render_report
from netrix.core.export.tables import AddressRow, address_rows, device_rows, link_rows
from netrix.core.io.files import atomic_write_text
from netrix.core.library import DeviceRegistry
from netrix.core.model import CableType, Project
from netrix.core.validation import Finding, Severity, summarize
from netrix.gui.analysis_text import routing_table_text
from netrix.gui.canvas.view import TopologyScene
from netrix.gui.explain import finding_texts, render_config, severity_name
from netrix.gui.messages import cable_name
from netrix.gui.theme import dark

MARGIN = 40.0
REPORT_IMAGE_WIDTH = 900
SEVERITY_CLASS = {Severity.ERROR: "error", Severity.WARNING: "warning", Severity.INFO: "info"}


class ExportError(Exception):
    """Raised when there is nothing to export (``code``) or a file cannot be written."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# --- topology image --------------------------------------------------------------------------


def topology_rect(scene: TopologyScene) -> QRectF:
    items = [*scene.device_items.values(), *scene.link_items.values()]
    if not items:
        raise ExportError("empty")
    rect = QRectF()
    for item in items:
        rect = rect.united(item.sceneBoundingRect())
    return rect.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)


class _CleanScene:
    """Render without grid, selection or ping highlights; restore everything afterwards."""

    def __init__(self, scene: TopologyScene) -> None:
        self.scene = scene

    def __enter__(self) -> TopologyScene:
        self.selected = self.scene.selectedItems()
        self.scene.clearSelection()
        self.scene.draw_grid = False
        return self.scene

    def __exit__(self, *_exc: object) -> None:
        self.scene.draw_grid = True
        for item in self.selected:
            item.setSelected(True)


def render_image(scene: TopologyScene, scale: float = 2.0) -> QImage:
    source = topology_rect(scene)
    size = QSize(max(1, round(source.width() * scale)), max(1, round(source.height() * scale)))
    image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(dark.CANVAS)
    with _CleanScene(scene):
        painter = QPainter(image)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing
                               | QPainter.RenderHint.TextAntialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform)
        scene.render(painter, QRectF(0, 0, size.width(), size.height()), source)
        painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")  # type: ignore[call-overload]  # stubs say bytes
    buffer.close()
    return bytes(data.data())


def write_png(scene: TopologyScene, path: Path) -> None:
    write_bytes(path, png_bytes(render_image(scene)))


def write_svg(scene: TopologyScene, path: Path, title: str) -> None:
    source = topology_rect(scene)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    generator = QSvgGenerator()
    generator.setOutputDevice(buffer)
    generator.setSize(source.size().toSize())
    generator.setViewBox(QRectF(0, 0, source.width(), source.height()))
    generator.setTitle(title)
    generator.setDescription(f"{APP_NAME} {__version__}")
    with _CleanScene(scene):
        painter = QPainter(generator)
        painter.fillRect(QRectF(0, 0, source.width(), source.height()), dark.CANVAS)
        scene.render(painter, QRectF(0, 0, source.width(), source.height()), source)
        painter.end()
    buffer.close()
    write_bytes(path, bytes(data.data()))


def write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


# --- texts used by several exports ---------------------------------------------------------


class ExportTexts(QObject):
    """Translated labels (a QObject so lupdate files them under the "ExportTexts" context)."""

    def labels(self) -> dict[str, str]:
        return {
            "topology": self.tr("Topology"), "findings": self.tr("Findings"),
            "severity": self.tr("Severity"), "device": self.tr("Device"),
            "interface": self.tr("Interface"), "problem": self.tr("Problem"),
            "suggestion": self.tr("Suggestion"),
            "no_findings": self.tr("No problems were found."),
            "devices": self.tr("Devices"), "hostname": self.tr("Hostname"),
            "model": self.tr("Model"), "software": self.tr("Software"),
            "interfaces": self.tr("Interfaces"), "links": self.tr("Links"),
            "addressing": self.tr("Addressing"), "address": self.tr("Address"),
            "mask": self.tr("Subnet mask"), "vlan": self.tr("VLAN / role"),
            "state": self.tr("State"), "connected_to": self.tr("Connected to"),
            "description": self.tr("Description"), "vlans": self.tr("VLANs"),
            "name": self.tr("Name"), "cabling": self.tr("Cabling"),
            "end_a": self.tr("End A"), "end_b": self.tr("End B"), "cable": self.tr("Cable"),
            "routing": self.tr("Routing Tables"), "configs": self.tr("Configurations"),
            "footer": self.tr("Created with %1 %2. The configurations are generated for review; "
                              "check them before applying them to real devices.")
            .replace("%1", APP_NAME).replace("%2", __version__),
        }

    def csv_header(self) -> list[str]:
        return [self.tr("Device"), self.tr("Model"), self.tr("Interface"), self.tr("Address"),
                self.tr("Subnet mask"), self.tr("Prefix"), self.tr("VLAN / role"),
                self.tr("State"), self.tr("Connected to"), self.tr("Description")]

    def state(self, value: str) -> str:
        return self.tr("up") if value == "up" else self.tr("shut down")

    def readme(self, project: Project, findings: list[Finding], hosts: list[str]) -> str:
        counts = summarize(findings)
        lines = [
            f"{APP_NAME} {__version__} — {project.name}",
            self.tr("Created: %1").replace("%1", _now()),
            "",
            self.tr("One file per router and switch. Paste a file into the device's CLI "
                    "(privileged EXEC mode) after reviewing it. Netrix never sends commands "
                    "to devices."),
            "",
            self.tr("Findings: %1 errors, %2 warnings, %3 notes")
            .replace("%1", str(counts[Severity.ERROR]))
            .replace("%2", str(counts[Severity.WARNING]))
            .replace("%3", str(counts[Severity.INFO])),
        ]
        for finding in findings:
            problem, _suggestion = finding_texts(finding)
            device = project.devices.get(finding.device_id) if finding.device_id else None
            where = " ".join(p for p in (device.hostname if device else "",
                                         finding.interface or "") if p)
            lines.append(f"  [{severity_name(finding.severity)}] "
                         + (f"{where}: " if where else "") + problem)
        if hosts:
            lines += ["", self.tr("IP settings for PCs and servers (enter these by hand):"),
                      *hosts]
        return "\n".join(lines) + "\n"

    def host_line(self, hostname: str, address: str, gateway: str) -> str:
        return (self.tr("  %1: address %2, default gateway %3")
                .replace("%1", hostname).replace("%2", address or "-")
                .replace("%3", gateway or "-"))

    def dhcp_host_line(self, hostname: str) -> str:
        return self.tr("  %1: automatic (DHCP)").replace("%1", hostname)

    def summary(self, project: Project, findings: list[Finding]) -> list[tuple[str, str]]:
        counts = summarize(findings)
        return [
            (self.tr("devices"), str(len(project.devices))),
            (self.tr("links"), str(len(project.links))),
            (self.tr("VLANs"), str(len(project.vlans))),
            (self.tr("errors"), str(counts[Severity.ERROR])),
            (self.tr("warnings"), str(counts[Severity.WARNING])),
        ]

    def subtitle(self) -> str:
        return self.tr("Network report · %1").replace("%1", _now())


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


# --- configuration bundle ----------------------------------------------------------------------


def config_files(project: Project, generator: ConfigGenerator, *, explain: bool
                 ) -> dict[str, str]:
    files: dict[str, str] = {}
    for device in sorted(project.devices.values(), key=lambda d: natural_key(d.hostname)):
        if not generator.supports(device):
            continue
        try:
            result = generator.generate(project, device.id)
        except GenerationError as exc:
            text = f"! {exc.code}\n"
        else:
            text = render_config(result.lines, explain=explain)
        name = safe_file_name(device.hostname, ".txt")
        while name in files:
            name = safe_file_name(name.removesuffix(".txt") + "_", ".txt")
        files[name] = text
    return files


def host_lines(project: Project, texts: ExportTexts) -> list[str]:
    lines = []
    for device in sorted(project.devices.values(), key=lambda d: natural_key(d.hostname)):
        if device.config.kind != "host":
            continue
        addresses = [str(i.ipv4) for i in device.interfaces.values() if i.ipv4 is not None]
        gateway = device.config.default_gateway
        if device.config.dhcp:
            lines.append(texts.dhcp_host_line(device.hostname))
            continue
        lines.append(texts.host_line(device.hostname, ", ".join(addresses),
                                     str(gateway) if gateway else ""))
    return lines


def write_config_bundle(path: Path, project: Project, generator: ConfigGenerator,
                        findings: list[Finding], *, explain: bool) -> int:
    files: dict[str, str | bytes] = dict(config_files(project, generator, explain=explain))
    if not files:
        raise ExportError("no_configurable")
    count = len(files)
    texts = ExportTexts()
    files["README.txt"] = texts.readme(project, findings, host_lines(project, texts))
    write_zip(path, files)
    return count


# --- CSV ---------------------------------------------------------------------------------------


def write_address_csv(path: Path, project: Project, registry: DeviceRegistry) -> None:
    texts = ExportTexts()
    rows = [(r.hostname, r.model, r.interface, r.address, r.mask, r.prefix, r.vlan,
             texts.state(r.state), r.connected_to, r.description)
            for r in address_rows(project, registry)]
    write_csv(path, texts.csv_header(), rows)


# --- report ------------------------------------------------------------------------------------

PDF_IMAGE = "netrix-topology.png"


def report_context(project: Project, registry: DeviceRegistry, generator: ConfigGenerator,
                   findings: list[Finding], scene: TopologyScene | None, *, explain: bool,
                   image_src: str | None = None, lang: str = "tr"
                   ) -> tuple[ReportContext, bytes | None]:
    texts = ExportTexts()
    image: bytes | None = None
    width: int | None = None
    if scene is not None and scene.device_items:
        rendered = render_image(scene)
        image = png_bytes(rendered)
        width = min(REPORT_IMAGE_WIDTH, round(rendered.width() / 2))
    entries = []
    for finding in findings:
        problem, suggestion = finding_texts(finding)
        device = project.devices.get(finding.device_id) if finding.device_id else None
        entries.append(FindingEntry(SEVERITY_CLASS[finding.severity],
                                    severity_name(finding.severity),
                                    device.hostname if device else "", finding.interface or "",
                                    problem, suggestion))
    network = simulate(project)
    routed = sorted((d for d in project.devices.values() if d.config.kind in {"router", "switch"}
                     and (d.config.kind == "router" or getattr(d.config, "ip_routing", False))),
                    key=lambda d: natural_key(d.hostname))
    routing = [TextBlock(d.hostname, routing_table_text(network, d)) for d in routed]
    configs = [TextBlock(name.removesuffix(".txt"), text) for name, text
               in config_files(project, generator, explain=explain).items()]
    addresses = [_translated_state(row, texts) for row in address_rows(project, registry)]
    context = ReportContext(
        title=project.name, subtitle=texts.subtitle(), labels=texts.labels(),
        summary=texts.summary(project, findings), devices=device_rows(project, registry),
        addresses=addresses,
        vlans=[(vlan.id, vlan.name) for vlan in sorted(project.vlans.values(),
                                                        key=lambda v: v.id)],
        links=link_rows(project), findings=entries, routing=routing, configs=configs,
        image_src=(image_src or "data:image/png;base64," + base64.b64encode(image).decode())
        if image else None,
        image_width=width,
        cable_names={cable.value: cable_name(cable) for cable in CableType},
        lang=lang,
    )
    return context, image


def _translated_state(row: AddressRow, texts: ExportTexts) -> AddressRow:
    return replace(row, state=texts.state(row.state))


def write_html_report(path: Path, context: ReportContext) -> None:
    atomic_write_text(path, render_report(context))


def write_pdf_report(path: Path, context: ReportContext, image: bytes | None) -> None:
    document = QTextDocument()
    if image is not None:
        document.addResource(QTextDocument.ResourceType.ImageResource, QUrl(PDF_IMAGE),
                             QImage.fromData(image))
    document.setHtml(render_report(context))
    tmp = path.with_name(f".{path.name}.tmp")
    writer = QPdfWriter(str(tmp))
    writer.setTitle(context.title)
    writer.setCreator(f"{APP_NAME} {__version__}")
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
    writer.setResolution(96)
    document.setPageSize(writer.pageLayout().paintRectPixels(96).size().toSizeF())
    document.print_(writer)
    del writer
    tmp.replace(path)


__all__ = [
    "PDF_IMAGE", "ExportError", "ExportTexts", "config_files", "report_context",
    "write_address_csv", "write_config_bundle", "write_html_report", "write_pdf_report",
    "write_png", "write_svg",
]
