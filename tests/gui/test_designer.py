"""End-to-end designer workflows driven through the main window (no real mouse needed)."""

import time
import uuid
import zipfile
from ipaddress import IPv4Address, IPv4Interface

import pytest
from PySide6.QtCore import QPoint, QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from netrix.app.commands import (
    AddDevice,
    Connect,
    InstallModule,
    RenameDevice,
    SetDefaultGateway,
    SetInterfaceDescription,
    SetInterfaceIPv4,
    SetInterfaceState,
)
from netrix.app.settings import Language, Settings, SettingsStore, UserMode
from netrix.core.library import DeviceRegistry
from netrix.core.model import CableType, Endpoint, Point
from netrix.core.vision import recognize as vision
from netrix.gui.dialogs.vlan_ports import VlanPortsDialog
from netrix.gui.i18n import LanguageManager
from netrix.gui.main_window import MainWindow

pytestmark = pytest.mark.gui
REGISTRY = DeviceRegistry.builtin()


@pytest.fixture
def warnings(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Discard)
    return shown


@pytest.fixture
def window(qtbot, tmp_path, warnings):
    languages = LanguageManager(QApplication.instance())
    languages.set_language(Language.TURKISH)
    win = MainWindow(Settings(), SettingsStore(tmp_path), languages, REGISTRY)
    qtbot.addWidget(win)
    win.show()
    yield win
    win.service.history.mark_clean()  # no save prompt on close
    languages.set_language(Language.ENGLISH)


def connect_by_clicks(window, a, a_port, b, b_port):
    """Drive the connect flow as a user would, answering the port menus."""
    answers = iter([a_port, b_port])
    window.choose_port = lambda ports, where: next(answers)
    window.set_connect_mode(True)
    window._connect_clicked(window.scene.device_items[a], QPoint())
    window._connect_clicked(window.scene.device_items[b], QPoint())


def test_build_small_topology(window):
    r = window.add_device("cisco.isr.1941", Point(x=0, y=0))
    s = window.add_device("cisco.catalyst.2960-24tt", Point(x=0, y=200))
    pcs = [window.add_device("generic.pc", Point(x=-100 + 100 * i, y=400)) for i in range(3)]
    assert len(window.scene.device_items) == 5
    assert window.scene.device_items[r].hostname == "Router0"
    connect_by_clicks(window, r, "GigabitEthernet0/0", s, "GigabitEthernet0/1")
    for i, pc in enumerate(pcs):
        connect_by_clicks(window, pc, "FastEthernet0", s, f"FastEthernet0/{i + 1}")
    links = window.service.project.links.values()
    assert len(window.scene.link_items) == 4
    assert {lk.cable for lk in links} == {CableType.COPPER_STRAIGHT}
    assert "Bakır düz" in window.statusBar().currentMessage()
    assert window.windowTitle().startswith("Adsız*")


def test_education_mode_explains_the_cable(window):
    r = window.add_device("cisco.isr.1941", Point())
    pc = window.add_device("generic.pc", Point(x=100))
    connect_by_clicks(window, r, "GigabitEthernet0/0", pc, "FastEthernet0")
    assert "çapraz" in window.statusBar().currentMessage().lower()
    assert "—" in window.statusBar().currentMessage()
    window.change_mode(UserMode.PROFESSIONAL)
    r2 = window.add_device("cisco.isr.1941", Point(x=200))
    connect_by_clicks(window, r, "GigabitEthernet0/1", r2, "GigabitEthernet0/0")
    assert "—" not in window.statusBar().currentMessage()


def test_occupied_ports_are_not_offered(window):
    s = window.add_device("cisco.catalyst.2960-24tt", Point())
    pc1 = window.add_device("generic.pc", Point(x=100))
    pc2 = window.add_device("generic.pc", Point(x=200))
    connect_by_clicks(window, pc1, "FastEthernet0", s, "FastEthernet0/1")
    offered = []

    def remember(ports, where):
        offered.append([p.name for p in ports])
        return ports[0].name

    window.choose_port = remember
    window._connect_clicked(window.scene.device_items[pc2], QPoint())
    window._connect_clicked(window.scene.device_items[s], QPoint())
    assert "FastEthernet0/1" not in offered[1]
    assert "Vlan1" not in offered[1]
    # pc1 has no free port left: nothing is offered and nothing is connected
    before = len(window.service.project.links)
    window._connect_clicked(window.scene.device_items[pc1], QPoint())
    assert len(window.service.project.links) == before
    assert "boş port" in window.statusBar().currentMessage()


def test_serial_link_marks_dce(window):
    r1 = window.add_device("cisco.isr.1941", Point())
    r2 = window.add_device("cisco.isr.1941", Point(x=200))
    for r in (r1, r2):
        assert window.run_command(InstallModule(r, "0/0", "HWIC-2T"))
    connect_by_clicks(window, r1, "Serial0/0/0", r2, "Serial0/0/1")
    link = next(iter(window.service.project.links.values()))
    assert (link.cable, link.dce_end) == (CableType.SERIAL, "a")


def test_move_delete_undo_redo(window):
    r = window.add_device("cisco.isr.1941", Point())
    s = window.add_device("cisco.catalyst.2960-24tt", Point(x=0, y=200))
    connect_by_clicks(window, r, "GigabitEthernet0/0", s, "FastEthernet0/1")
    window.scene.move_requested.emit({r: Point(x=300, y=40)})
    assert window.scene.device_items[r].pos().x() == 300
    link_item = next(iter(window.scene.link_items.values()))
    assert link_item.line().p1().x() == 300
    window.scene.device_items[s].setSelected(True)
    window.delete_selection()
    assert s not in window.scene.device_items and not window.scene.link_items
    assert "Seçimi Sil" in window.act_undo.text()
    window.undo()
    assert s in window.scene.device_items and len(window.scene.link_items) == 1
    window.redo()
    assert s not in window.scene.device_items


def test_properties_panel_edits_go_through_commands(window, warnings):
    r = window.add_device("cisco.isr.1941", Point())
    window.scene.device_items[r].setSelected(True)
    panel = window.properties_panel
    assert panel.stack.currentIndex() == 1
    panel.table.selectRow(0)
    panel.ip_edit.setText("192.168.1.1 255.255.255.0")
    panel.up_check.setChecked(True)
    panel.apply_button.click()
    iface = window.service.project.devices[r].interfaces["GigabitEthernet0/0"]
    assert (str(iface.ipv4), iface.admin_up) == ("192.168.1.1/24", True)
    panel.ip_edit.setText("192.168.1.0/24")
    panel.apply_button.click()
    assert warnings and "Geçersiz IP" in warnings[-1]
    panel.hostname_edit.setText("Şube Router")
    panel.hostname_edit.editingFinished.emit()
    assert "Sube-Router" in warnings[-1]
    assert window.service.project.devices[r].hostname == "Router0"
    panel.hostname_edit.setText("Edge1")
    panel.hostname_edit.editingFinished.emit()
    assert window.service.project.devices[r].hostname == "Edge1"
    assert window.scene.device_items[r].hostname == "Edge1"


def test_switchport_and_gateway_editing(window):
    s = window.add_device("cisco.catalyst.2960-24tt", Point())
    pc = window.add_device("generic.pc", Point(x=100))
    window.scene.device_items[s].setSelected(True)
    panel = window.properties_panel
    panel.table.selectRow(0)
    panel.mode_combo.setCurrentIndex(2)  # access
    panel.vlan_spin.setValue(10)
    panel.apply_button.click()
    sp = window.service.project.devices[s].interfaces["FastEthernet0/1"].switchport
    assert (sp.mode, sp.access_vlan) == ("access", 10)
    window.scene.clearSelection()
    window.scene.device_items[pc].setSelected(True)
    panel.gateway_edit.setText("192.168.10.1")
    panel.gateway_edit.editingFinished.emit()
    assert str(window.service.project.devices[pc].config.default_gateway) == "192.168.10.1"


def test_duplicate_hostname_shows_translated_error(window, warnings):
    a = window.add_device("generic.pc", Point())
    window.add_device("generic.pc", Point(x=100))
    assert not window.run_command(RenameDevice(a, "pc1"))
    assert "pc1" in warnings[-1] and "kullanılıyor" in warnings[-1]


def test_save_and_open(window, tmp_path):
    window.add_device("cisco.isr.2911", Point(x=40, y=40))
    assert window._save(tmp_path / "lab")
    assert window.windowTitle() == "lab.netrix — Netrix"
    window.service.new_project()
    window.scene.reset(window.service.project)
    assert not window.scene.device_items
    assert window.open_project(tmp_path / "lab.netrix")
    assert len(window.scene.device_items) == 1


def test_open_broken_file_shows_error(window, tmp_path, warnings):
    bad = tmp_path / "bad.netrix"
    bad.write_text("{}", encoding="utf-8")
    assert not window.open_project(bad)
    assert "açılamadı" in warnings[-1]


def test_two_hundred_devices_render_fast(window):
    """Acceptance (M3): panning a 200-device topology stays at 30+ frames per second."""
    service = window.service
    switches = []
    for i in range(20):
        cmd = AddDevice("cisco.catalyst.2960-24tt", Point(x=(i % 5) * 300, y=(i // 5) * 400))
        service.execute(cmd)
        switches.append(cmd.device_id)
    for i in range(180):
        cmd = AddDevice("generic.pc", Point(x=(i % 30) * 60 - 300, y=1800 + (i // 30) * 80))
        service.execute(cmd)
        service.execute(Connect(Endpoint(device_id=cmd.device_id, interface="FastEthernet0"),
                                Endpoint(device_id=switches[i % 20],
                                         interface=f"FastEthernet0/{i // 20 + 1}"),
                                CableType.COPPER_STRAIGHT))
    assert len(window.scene.device_items) == 200
    window.view.resize(1280, 800)
    window.view.set_zoom(0.4)
    image = QImage(1280, 800, QImage.Format.Format_ARGB32_Premultiplied)
    frames = 40
    start = time.perf_counter()
    for step in range(frames):
        window.view.centerOn(step * 20, 900)
        painter = QPainter(image)
        window.view.render(painter, QRectF(image.rect()), window.view.viewport().rect())
        painter.end()
    fps = frames / (time.perf_counter() - start)
    print(f"render fps with 200 devices: {fps:.0f}")
    assert fps >= 30


def test_unknown_device_id_in_clicks_is_ignored(window):
    window.set_connect_mode(True)
    fake = type("Item", (), {"device_id": uuid.uuid4()})()
    window._connect_clicked(fake, QPoint())  # must not raise


def test_live_findings_and_jump_to_device(window, qtbot):
    pc = window.add_device("generic.pc", Point())
    s = window.add_device("cisco.catalyst.2960-24tt", Point(x=0, y=200))
    connect_by_clicks(window, pc, "FastEthernet0", s, "FastEthernet0/1")
    window.refresh_analysis()
    codes = [f.code for f in window.findings]
    assert codes == ["host_without_address"]
    assert window.findings_label.text() == "0 hata, 1 uyarı, 0 not"
    panel = window.output_panel
    assert panel.tabText(1) == "Bulgular (1)"
    row = panel.findings_view.topLevelItem(0)
    assert (row.text(0), row.text(1)) == ("Uyarı", "PC0")
    assert "IP adresi yok" in row.text(3)
    panel.findings_view.itemActivated.emit(row, 0)
    assert window.scene.selected_ids()[0] == {pc}
    # changes are re-analysed automatically after a short delay
    window.run_command(SetInterfaceIPv4(pc, "FastEthernet0", IPv4Interface("10.0.0.5/24")))
    qtbot.waitUntil(lambda: [f.code for f in window.findings] == ["gateway_missing"])


def test_generate_config_for_selection_and_all(window, tmp_path, monkeypatch):
    r = window.add_device("cisco.isr.1941", Point())
    s = window.add_device("cisco.catalyst.2960-24tt", Point(x=0, y=200))
    window.add_device("generic.pc", Point(x=0, y=400))
    window.scene.device_items[r].setSelected(True)
    window.generate_config()
    text = window.output_panel.cli_view.toPlainText()
    assert "hostname Router0" in text and "Switch0" not in text
    assert "! Router0: Netrix tarafından üretildi" in text  # education mode explains
    window.change_mode(UserMode.PROFESSIONAL)
    assert "!" not in window.output_panel.cli_view.toPlainText()
    window.scene.clearSelection()
    window.generate_config()
    text = window.output_panel.cli_view.toPlainText()
    assert "hostname Router0" in text and "hostname Switch0" in text and "PC0" not in text
    # the CLI follows later edits
    window.run_command(RenameDevice(s, "Kat1-SW"))
    window.refresh_analysis()
    assert "hostname Kat1-SW" in window.output_panel.cli_view.toPlainText()
    target = tmp_path / "config.txt"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    window.output_panel.cli.save_button.click()
    assert "hostname Kat1-SW" in target.read_text(encoding="utf-8")
    window.output_panel.cli.copy_button.click()
    assert "hostname Router0" in QApplication.clipboard().text()


def test_generate_without_routers_explains(window):
    window.add_device("generic.pc", Point())
    window.generate_config()
    assert "router veya switch" in window.statusBar().currentMessage()


def test_vlan_panel_add_rename_delete(window):
    panel = window.vlan_panel
    panel.id_spin.setValue(10)
    panel.name_edit.setText("Ogrenci")
    panel.save_button.click()
    panel.id_spin.setValue(20)
    panel.name_edit.setText("")
    panel.save_button.click()
    assert {v.id: v.name for v in window.service.project.vlans.values()} == {
        10: "Ogrenci", 20: "VLAN0020"}
    assert panel.table.rowCount() == 2
    panel.table.selectRow(0)
    assert panel.name_edit.text() == "Ogrenci"
    panel.name_edit.setText("Lab")
    panel.save_button.click()
    assert window.service.project.vlans[10].name == "Lab"
    panel.table.selectRow(1)
    panel.delete_button.click()
    assert set(window.service.project.vlans) == {10}
    window.undo()
    assert set(window.service.project.vlans) == {10, 20}


def test_router_on_a_stick_from_the_panel(window):
    r = window.add_device("cisco.isr.2911", Point())
    s = window.add_device("cisco.catalyst.2960-24tt", Point(x=0, y=200))
    connect_by_clicks(window, r, "GigabitEthernet0/0", s, "GigabitEthernet0/1")
    window.scene.device_items[r].setSelected(True)
    panel = window.properties_panel
    panel.table.selectRow(0)  # Gi0/0
    assert panel.add_sub_button.isEnabled() and not panel.remove_iface_button.isEnabled()
    panel.ask_vlan = lambda title, label: 10
    panel.add_sub_button.click()
    device = window.service.project.devices[r]
    assert device.interfaces["GigabitEthernet0/0.10"].dot1q_vlan == 10
    assert panel._selected_interface() == "GigabitEthernet0/0.10"
    assert panel.remove_iface_button.isEnabled()
    panel.ip_edit.setText("192.168.10.1/24")
    panel.apply_button.click()
    assert str(window.service.project.devices[r].interfaces[
        "GigabitEthernet0/0.10"].ipv4) == "192.168.10.1/24"
    # switch side: trunk with an allowed list
    window.scene.clearSelection()
    window.scene.device_items[s].setSelected(True)
    panel._select_interface("GigabitEthernet0/1")
    panel.mode_combo.setCurrentIndex(3)
    panel.allowed_edit.setText("10, 20-21")
    panel.native_spin.setValue(99)
    panel.apply_button.click()
    sp = window.service.project.devices[s].interfaces["GigabitEthernet0/1"].switchport
    assert (sp.mode, sp.allowed_vlans, sp.native_vlan) == ("trunk", [10, 20, 21], 99)
    assert panel.allowed_edit.text() == "10,20-21"
    assert not panel.add_sub_button.isVisible()


def test_invalid_allowed_vlans_are_rejected(window, warnings):
    s = window.add_device("cisco.catalyst.2960-24tt", Point())
    window.scene.device_items[s].setSelected(True)
    panel = window.properties_panel
    panel._select_interface("GigabitEthernet0/1")
    panel.allowed_edit.setText("10-5")
    panel.apply_button.click()
    assert "Geçersiz VLAN listesi" in warnings[-1]


def test_layer3_switch_routing_and_svi_from_the_panel(window):
    s = window.add_device("cisco.catalyst.3560-24ps", Point())
    window.scene.device_items[s].setSelected(True)
    panel = window.properties_panel
    assert panel.routing_check.isVisible()
    panel.routing_check.click()
    assert window.service.project.devices[s].config.ip_routing is True
    panel.ask_vlan = lambda title, label: 30
    panel.add_svi_button.click()
    assert "Vlan30" in window.service.project.devices[s].interfaces
    panel.remove_iface_button.click()
    assert "Vlan30" not in window.service.project.devices[s].interfaces


def _two_lans(window):
    """PC0 — R0 =serial= R1 — PC1, addressed, no routing yet."""
    r0 = window.add_device("cisco.isr.1941", Point())
    r1 = window.add_device("cisco.isr.1941", Point(x=300))
    pc0 = window.add_device("generic.pc", Point(y=200))
    pc1 = window.add_device("generic.pc", Point(x=300, y=200))
    for r in (r0, r1):
        window.run_command(InstallModule(r, "0/0", "HWIC-2T"))
    connect_by_clicks(window, r0, "Serial0/0/0", r1, "Serial0/0/0")
    connect_by_clicks(window, pc0, "FastEthernet0", r0, "GigabitEthernet0/0")
    connect_by_clicks(window, pc1, "FastEthernet0", r1, "GigabitEthernet0/0")
    for device, port, address in ((r0, "Serial0/0/0", "10.0.0.1/30"),
                                  (r1, "Serial0/0/0", "10.0.0.2/30"),
                                  (r0, "GigabitEthernet0/0", "192.168.0.1/24"),
                                  (r1, "GigabitEthernet0/0", "192.168.1.1/24"),
                                  (pc0, "FastEthernet0", "192.168.0.10/24"),
                                  (pc1, "FastEthernet0", "192.168.1.10/24")):
        window.run_command(SetInterfaceIPv4(device, port, IPv4Interface(address)))
        window.run_command(SetInterfaceState(device, port, True))
    window.run_command(SetDefaultGateway(pc0, IPv4Address("192.168.0.1")))
    window.run_command(SetDefaultGateway(pc1, IPv4Address("192.168.1.1")))
    return r0, r1, pc0, pc1


def test_ospf_from_the_routing_dialog_makes_ping_work(window):
    r0, r1, pc0, _pc1 = _two_lans(window)
    target = IPv4Address("192.168.1.10")
    result = window.run_ping(pc0, target)
    assert not result.ok
    text = window.output_panel.analysis_view.toPlainText()
    assert "BAŞARISIZ" in text and "rota yok" in text
    assert window.output_panel.currentIndex() == 2
    for router in (r0, r1):
        window.scene.clearSelection()
        window.scene.device_items[router].setSelected(True)
        window.properties_panel.routing_button.click()
        dialog = window.routing_dialog
        assert dialog is not None and dialog.isVisible()
        dialog.ospf_check.click()
        assert window.service.project.devices[router].config.ospf is not None
        dialog.add_connected_button.click()
        dialog.close()
    assert len(window.service.project.devices[r0].config.ospf.networks) == 2
    result = window.run_ping(pc0, target)
    assert result.ok
    assert "BAŞARILI" in window.output_panel.analysis_view.toPlainText()
    highlighted = [i for i in window.scene.link_items.values() if i.highlight is not None]
    assert len(highlighted) == 3
    window.scene.clearSelection()
    window.scene.device_items[r0].setSelected(True)
    window.show_routing_table()
    table = window.output_panel.analysis_view.toPlainText()
    assert "O    192.168.1.0/24 [110/65] via 10.0.0.2, Serial0/0/0" in table
    assert "C    10.0.0.0/30 is directly connected, Serial0/0/0" in table
    assert "router ospf 1" in window.generator.generate(
        window.service.project, r0).plain()


def test_static_routes_from_the_routing_dialog(window, warnings):
    r0, r1, pc0, _pc1 = _two_lans(window)
    window.open_routing_dialog(r0)
    dialog = window.routing_dialog
    dialog.network_edit.setText("192.168.1.0 255.255.255.0")
    dialog.next_hop_edit.setText("10.0.0.2")
    dialog.add_route_button.click()
    assert dialog.route_table.rowCount() == 1
    dialog.network_edit.setText("not a network")
    dialog.add_route_button.click()
    assert "Geçersiz adres" in warnings[-1]
    dialog.close()
    window.open_routing_dialog(r1)
    window.routing_dialog.network_edit.setText("default")
    window.routing_dialog.exit_combo.setCurrentIndex(
        window.routing_dialog.exit_combo.findData("Serial0/0/0"))
    window.routing_dialog.add_route_button.click()
    assert window.run_ping(pc0, IPv4Address("192.168.1.10")).ok
    window.routing_dialog.route_table.selectRow(0)
    window.routing_dialog.remove_route_button.click()
    assert not window.service.project.devices[r1].config.static_routes
    window.undo()
    assert window.service.project.devices[r1].config.static_routes


def test_reachability_matrix_and_ping_dialog(window, monkeypatch):
    _r0, _r1, pc0, _pc1 = _two_lans(window)
    window.reachability_matrix()
    text = window.output_panel.analysis_view.toPlainText()
    assert "2 pingden 0 tanesi" in text
    monkeypatch.setattr(window, "ask_ping", lambda: (pc0, IPv4Address("192.168.0.1")))
    window.ping()
    assert window.statusBar().currentMessage() == "Ping başarılı."


def _export(window, kind, path):
    window.ask_export_path = lambda _kind: path
    assert window.export(kind)
    assert path.exists() and path.stat().st_size > 0
    return path


def test_export_everything(window, tmp_path):
    _two_lans(window)
    png = _export(window, "png", tmp_path / "t.png")
    image = QImage(str(png))
    assert image.width() > 400 and image.height() > 200
    svg = _export(window, "svg", tmp_path / "t.svg").read_text(encoding="utf-8")
    assert svg.startswith("<?xml") and "<svg" in svg
    bundle = _export(window, "zip", tmp_path / "c.zip")
    with zipfile.ZipFile(bundle) as archive:
        names = set(archive.namelist())
        assert len(names) == 3 and "README.txt" in names
        readme = archive.read("README.txt").decode()
        configs = [archive.read(n).decode() for n in names if n != "README.txt"]
    assert "192.168.0.10/24" in readme and "192.168.0.1" in readme
    assert all("hostname" in text for text in configs)
    html = _export(window, "html", tmp_path / "r.html").read_text(encoding="utf-8")
    assert "data:image/png;base64," in html and "Bulgular" in html
    assert "192.168.1.10" in html
    pdf = _export(window, "pdf", tmp_path / "r.pdf").read_bytes()
    assert pdf.startswith(b"%PDF")
    csv = _export(window, "csv", tmp_path / "a.csv").read_text(encoding="utf-8-sig")
    assert csv.splitlines()[0].startswith("Cihaz;")
    assert "192.168.0.10" in csv
    # The canvas is left as it was: grid back on.
    assert window.scene.draw_grid


def test_export_needs_devices(window, tmp_path):
    window.ask_export_path = lambda _kind: tmp_path / "x.png"
    assert not window.export("png")
    window.add_device("generic.pc", Point())
    assert not window.export("zip")  # nothing configurable
    assert window.export("png")


def test_report_escapes_user_text(window, tmp_path):
    pc = window.add_device("generic.pc", Point())
    window.run_command(RenameDevice(pc, "PC-1"))
    window.ask_export_path = lambda _kind: tmp_path / "r.html"
    window.run_command(SetInterfaceDescription(pc, "FastEthernet0", "<script>x</script>"))
    assert window.export("html")
    html = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_import_running_config_files_and_paste(window, tmp_path):
    router = tmp_path / "R1.txt"
    router.write_text("hostname R1\ninterface GigabitEthernet0/0\n ip address 192.168.1.1 "
                      "255.255.255.0\n no shutdown\nline vty 0 4\n password cisco\n",
                      encoding="utf-8")
    switch = tmp_path / "SW1.txt"
    switch.write_text("hostname SW1\nvlan 10\n name Ogrenci\ninterface FastEthernet0/1\n"
                      " switchport mode access\n switchport access vlan 10\n", encoding="utf-8")
    window.ask_import_files = lambda: [router, switch]
    window.import_config_files()
    names = {d.hostname: d for d in window.service.project.devices.values()}
    assert set(names) == {"R1", "SW1"}
    assert names["SW1"].model_ref == "cisco.catalyst.2960-24tt"
    assert names["R1"].position != names["SW1"].position
    report = window.output_panel.analysis_view.toPlainText()
    assert "R1 (Cisco 1941) oluşturuldu." in report and "cisco" not in report.split("vty")[-1]
    assert 10 in window.service.project.vlans
    # Pasting an update for R1 changes the existing device; undo restores it.
    window.ask_pasted_config = lambda: ("hostname R1\ninterface Gi0/0\n shutdown\n", None)
    window.paste_config()
    assert not window.service.project.devices[names["R1"].id].interfaces[
        "GigabitEthernet0/0"].admin_up
    assert "güncellendi" in window.output_panel.analysis_view.toPlainText()
    window.undo()
    assert window.service.project.devices[names["R1"].id].interfaces[
        "GigabitEthernet0/0"].admin_up


def test_import_reports_unreadable_text(window):
    window.ask_pasted_config = lambda: ("merhaba dünya", None)
    window.paste_config()
    assert not window.service.project.devices
    assert "IOS" in window.output_panel.analysis_view.toPlainText()


def test_simple_vlan_workflow(window):
    """Two switches, PCs get their VLAN from Properties, ports in bulk, trunks automatically."""
    s1 = window.add_device("cisco.catalyst.2960-24tt", Point())
    s2 = window.add_device("cisco.catalyst.2960-24tt", Point(x=300))
    pc1 = window.add_device("generic.pc", Point(y=200))
    connect_by_clicks(window, s1, "GigabitEthernet0/1", s2, "GigabitEthernet0/1")
    connect_by_clicks(window, pc1, "FastEthernet0", s1, "FastEthernet0/1")
    for vlan, name in ((10, "Ogrenci"), (20, "Ogretmen")):
        window.vlan_panel.id_spin.setValue(vlan)
        window.vlan_panel.name_edit.setText(name)
        window.vlan_panel.save_button.click()
    # A PC: choose the VLAN in Properties; the switch port follows.
    window.scene.clearSelection()
    window.scene.device_items[pc1].setSelected(True)
    panel = window.properties_panel
    assert panel.host_vlan_combo.isVisible() and panel.host_vlan_combo.isEnabled()
    panel.host_vlan_combo.setCurrentIndex(panel.host_vlan_combo.findData(20))
    panel.host_vlan_combo.activated.emit(panel.host_vlan_combo.currentIndex())
    sp = window.service.project.devices[s1].interfaces["FastEthernet0/1"].switchport
    assert sp.mode == "access" and sp.access_vlan == 20
    # Many ports at once from the VLAN tab.
    window.vlan_panel.table.selectRow(0)  # VLAN 10

    def accept(vlan):
        dialog = VlanPortsDialog(window.service.project, vlan, window)
        dialog.switch_combo.setCurrentIndex(dialog.switch_combo.findData(s2))
        dialog.set_checked({"FastEthernet0/1", "FastEthernet0/2", "FastEthernet0/3"})
        return dialog

    window.vlan_panel.ports_dialog = accept
    window.vlan_panel.ports_button.click()
    ports = window.service.project.devices[s2].interfaces
    assert all(ports[f"FastEthernet0/{n}"].switchport.access_vlan == 10 for n in (1, 2, 3))
    window.undo()
    ports = window.service.project.devices[s2].interfaces
    assert ports["FastEthernet0/1"].switchport.mode == "dynamic_auto"
    window.redo()
    # The switch-to-switch link becomes a trunk on both ends with one click.
    assert window.vlan_panel.trunk_button.isEnabled()
    window.vlan_panel.trunk_button.click()
    for sw in (s1, s2):
        assert window.service.project.devices[sw].interfaces[
            "GigabitEthernet0/1"].switchport.mode == "trunk"
    assert not window.vlan_panel.trunk_button.isEnabled()


def test_paste_several_devices_and_packet_tracer_files(window, tmp_path):
    text = ("R1#show running-config\nhostname R1\ninterface Gi0/0\n ip address 10.0.0.1 "
            "255.255.255.0\nSW1#show running-config\nBuilding configuration...\nhostname SW1\n"
            "vlan 30\n")
    window.ask_pasted_config = lambda: (text, None)
    window.paste_config()
    assert {d.hostname for d in window.service.project.devices.values()} == {"R1", "SW1"}
    positions = [d.position for d in window.service.project.devices.values()]
    assert positions[0] != positions[1]
    pkt = tmp_path / "lab.pkt"
    pkt.write_bytes(b"\x00\x01\x02binary")
    window.ask_import_files = lambda: [pkt]
    window.import_config_files()
    assert window.pt_guide_box is not None and window.pt_guide_box.isVisible()
    assert "running-config" in window.pt_guide_box.text()
    window.pt_guide_box.close()
    assert len(window.service.project.devices) == 2


@pytest.mark.skipif(not vision.available(), reason="image recognition packages not installed")
def test_topology_from_image_round_trip(window, tmp_path):
    """Draw a lab, export it as PNG, and recognise it again in an empty project."""
    r = window.add_device("cisco.isr.2911", Point(x=200, y=0))
    s0 = window.add_device("cisco.catalyst.2960-24tt", Point(x=200, y=200))
    s1 = window.add_device("cisco.catalyst.2960-24tt", Point(x=500, y=200))
    pcs = [window.add_device("generic.pc", Point(x=x, y=400)) for x in (0, 200, 400)]
    window.connect_ports(r, "GigabitEthernet0/0", s0, "GigabitEthernet0/1")
    window.connect_ports(s0, "GigabitEthernet0/2", s1, "GigabitEthernet0/1")
    window.connect_ports(pcs[0], "FastEthernet0", s0, "FastEthernet0/1")
    window.connect_ports(pcs[1], "FastEthernet0", s0, "FastEthernet0/2")
    window.connect_ports(pcs[2], "FastEthernet0", s1, "FastEthernet0/1")
    image = tmp_path / "lab.png"
    window.ask_export_path = lambda _kind: image
    assert window.export("png")
    window.new_project()
    window.ask_image_file = lambda: image
    seen = {}

    def review(recognition):
        seen["names"] = {d.hostname for d in recognition.devices}
        rows = [(i, d.hostname, d.model_ref) for i, d in enumerate(recognition.devices)]
        return rows, True

    window.review_recognition = review
    assert window.import_image()
    assert seen["names"] == {"Router0", "Switch0", "Switch1", "PC0", "PC1", "PC2"}
    project = window.service.project
    assert len(project.devices) == 6
    by_id = {d.id: d.hostname for d in project.devices.values()}
    pairs = {frozenset((by_id[link.a.device_id], by_id[link.b.device_id]))
             for link in project.links.values()}
    assert pairs == {frozenset(p) for p in (("Router0", "Switch0"), ("Switch0", "Switch1"),
                                            ("Switch0", "PC0"), ("Switch0", "PC1"),
                                            ("Switch1", "PC2"))}
