"""Topology recognition: classification and links (no OCR needed) and the add command."""

from netrix.app.commands import Context
from netrix.app.image_import import AddRecognizedTopology, ProposedDevice
from netrix.app.project_service import ProjectService
from netrix.core.model import OriginSource, Point
from netrix.core.vision.recognize import (
    PC,
    ROUTER_BIG,
    SWITCH,
    SWITCH_L3,
    DetectedDevice,
    TextBox,
    classify,
    links_from_segments,
)
from tests.unit.core.helpers_topology import REGISTRY


def box(text, x, y, h=12.0, score=0.95):
    return TextBox(text, score, x, y, 8.0 * len(text), h)


def test_names_models_and_ocr_slips():
    texts = [box("2911", 100, 80), box("Routero", 100, 95), box("Gi0/0", 130, 120),
             box("Fa0Switch0", 100, 300), box("3560-24PS", 400, 285),
             box("Multilayer Switch1", 400, 300),
             box("PCO", 50, 500), box("PC-PT", 50, 485), box("Laptop1", 200, 500),
             box("hello", 10, 10), box("PCO", 60, 700)]
    devices = {d.hostname: d for d in classify(texts)}
    assert set(devices) == {"Router0", "Switch0", "MultilayerSwitch1", "PC0", "Laptop1"}
    assert devices["Router0"].model_ref == ROUTER_BIG and devices["Router0"].confidence > 0.9
    assert devices["Switch0"].model_ref == SWITCH
    assert devices["MultilayerSwitch1"].model_ref == SWITCH_L3
    assert devices["PC0"].model_ref == PC
    assert devices["Router0"].y < 95  # the icon sits above its name


def device(name, x, y):
    return DetectedDevice(name, SWITCH, x, y, 0.9, 12.0)


def test_lines_link_devices_in_order():
    devices = [device("A", 0, 0), device("B", 0, 200), device("C", 0, 400), device("D", 300, 0)]
    # One long vertical line through B's icon, a line A–D, and a short stub near A only.
    segments = [(0, 30, 0, 370), (30, 0, 270, 0), (0, 30, 0, 50)]
    pairs = {(devices[link.a].hostname, devices[link.b].hostname)
             for link in links_from_segments(segments, devices)}
    assert pairs == {("A", "B"), ("B", "C"), ("A", "D")}


def test_add_recognized_topology_picks_ports_and_marks_review():
    service = ProjectService(REGISTRY)
    service.execute(AddRecognizedTopology((ProposedDevice("PC0", PC, Point(), 0.9),)))
    proposals = (ProposedDevice("Router0", "cisco.isr.1941", Point(), 0.9),
                 ProposedDevice("Switch0", SWITCH, Point(y=200), 0.8),
                 ProposedDevice("PC0", PC, Point(y=400), 0.7),
                 ProposedDevice("PC1", PC, Point(x=200, y=400), 1.0))
    command = AddRecognizedTopology(proposals, ((0, 1), (1, 2), (1, 3), (2, 3)))
    _patch, skipped = command.plan_with_skipped(Context(service.project, REGISTRY))
    assert skipped == [(2, 3)]  # PCs have one port each, both already used
    service.execute(command)
    project = service.project
    names = {d.hostname: d for d in project.devices.values()}
    assert "PC0" in names and len([n for n in names if n.startswith("PC")]) == 3
    new_pc = project.devices[proposals[2].device_id]
    assert new_pc.hostname != "PC0"  # taken by the earlier device
    assert new_pc.origin.source is OriginSource.IMAGE_IMPORT and new_pc.origin.needs_review
    ports = {(link.a.interface, link.b.interface) for link in project.links.values()}
    assert ("GigabitEthernet0/0", "FastEthernet0/1") in ports  # access ports before uplinks
    assert len(project.links) == 3
    service.undo()
    assert len(project.devices) == 1 and not project.links


def test_port_label_glued_after_a_name():
    texts = [box("Switch1Fa0/1", 100, 100), box("Router0/Gi0/0", 300, 100)]
    assert {d.hostname for d in classify(texts)} == {"Switch1", "Router0"}
