"""DHCP, ACL, NAT and HSRP through the dialog, and autosave through the main window."""

import re
import subprocess
import sys
from ipaddress import IPv4Address
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from netrix.app.project_service import ProjectService
from netrix.app.recovery import RecoveryStore
from netrix.app.settings import Language, Settings, SettingsStore
from netrix.core.library import DeviceRegistry
from netrix.core.model import Point, Protocol
from netrix.core.validation import service_rules
from netrix.gui.dialogs.ping import PingDialog
from netrix.gui.explain import _service_finding_texts
from netrix.gui.i18n import LanguageManager
from netrix.gui.main_window import MainWindow
from tests.unit.core.helpers_services import G0, G1, internet, redundant_gateways

pytestmark = pytest.mark.gui
REGISTRY = DeviceRegistry.builtin()
WEB = IPv4Address("198.51.100.10")


@pytest.fixture
def shown(monkeypatch):
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: messages.append(a[2]))
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Discard)
    return messages


@pytest.fixture
def make_window(qtbot, tmp_path, shown):
    languages = LanguageManager(QApplication.instance())
    languages.set_language(Language.TURKISH)

    def build(service: ProjectService | None = None) -> MainWindow:
        window = MainWindow(Settings(), SettingsStore(tmp_path), languages, REGISTRY,
                            service=service, recovery=RecoveryStore(tmp_path / "recovery"))
        qtbot.addWidget(window)
        window.show()
        return window

    yield build
    languages.set_language(Language.ENGLISH)


def press(page, name):
    button = page.findChild(QPushButton, name)
    assert button is not None, name
    button.click()


def choose(combo, data):
    index = combo.findData(data)
    assert index >= 0, data
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


def open_services(window, device):
    window.focus_device(device)
    window.properties_panel.services_button.click()
    return window.services_dialog.pages


def test_internet_access_is_built_with_the_dialog(make_window):
    lab, ids = internet()
    window = make_window(lab.service)
    assert not window.run_ping(ids["pc"], WEB).ok
    pages = open_services(window, ids["r1"])
    acl = pages["ACL"]
    acl.name_edit.setText("1")
    press(acl, "aclAdd")
    acl.source_edit.setText("192.168.1.0/24")
    press(acl, "aclAddEntry")
    nat = pages["NAT"]
    choose(nat.role_combos[G0], "inside")
    choose(nat.role_combos[G1], "outside")
    assert nat.target_combo.currentData() == f"interface:{G1}"
    press(nat, "natAddRule")
    assert window.run_ping(ids["pc"], WEB).ok
    assert "NAT: 192.168.1.10 → 203.0.113.2" in \
        window.output_panel.analysis_view.toPlainText()
    window.refresh_analysis()
    assert window.findings == []


def test_acl_rules_can_be_reordered_and_ping_names_the_rule(make_window, shown):
    lab, ids = internet()
    window = make_window(lab.service)
    page = open_services(window, ids["isp"])["ACL"]
    press(page, "aclAddEntry")  # no list yet
    page.name_edit.setText("iki kelime")
    press(page, "aclAdd")
    assert len(shown) == 2
    page.name_edit.setText("FILTRE")
    press(page, "aclAdd")
    press(page, "aclAddEntry")  # permit ip any any
    page.action_combo.setCurrentText("deny")
    page.protocol_combo.setCurrentText("tcp")
    page.source_edit.setText("yanlış")
    press(page, "aclAddEntry")
    assert shown[-1].startswith("Geçersiz adres")
    page.source_edit.setText("198.51.100.10")
    page.port_spin.setValue(80)
    press(page, "aclAddEntry")
    choose(page.iface_combos[G1, "acl_in"], "FILTRE")
    target = IPv4Address("203.0.113.1")
    assert window.run_ping(ids["web"], target, Protocol.TCP, 80).ok  # rule 1 comes first
    page.entry_table.selectRow(1)
    press(page, "aclUp")
    assert not window.run_ping(ids["web"], target, Protocol.TCP, 80).ok
    text = window.output_panel.analysis_view.toPlainText()
    assert "(TCP 80)" in text
    assert "1. kural: deny tcp host 198.51.100.10 any eq 80" in text
    assert window.run_ping(ids["web"], target).ok


def test_dhcp_from_the_dialog_reaches_the_pc(make_window):
    lab, ids = internet()
    window = make_window(lab.service)
    window.focus_device(ids["pc"])
    panel = window.properties_panel
    panel.dhcp_check.click()
    assert "⚠" in panel.dhcp_label.text()
    page = open_services(window, ids["r1"])["DHCP"]
    page.network_edit.setText("192.168.1.0/24")
    page.router_edit.setText("192.168.1.1")
    press(page, "dhcpAddPool")
    page.first_edit.setText("192.168.1.1")
    page.last_edit.setText("192.168.1.49")
    press(page, "dhcpExclude")
    window.focus_device(ids["pc"])
    assert "192.168.1.50/24" in panel.dhcp_label.text()
    assert panel.gateway_edit.text() == "192.168.1.1"
    window.show_services()
    assert "192.168.1.50/24" in window.output_panel.analysis_view.toPlainText()
    dialog = PingDialog(lab.project)
    assert dialog.choice() is not None
    dialog.close()
    window.undo()
    assert "192.168.1.2/24" in panel.dhcp_label.text()


def test_hsrp_from_the_dialog(make_window):
    lab, ids = redundant_gateways()
    window = make_window(lab.service)
    page = open_services(window, ids["r2"])["HSRP"]
    page.table.cellClicked.emit(0, 0)
    assert page.address_edit.text() == "192.168.1.1"
    page.priority_spin.setValue(150)
    press(page, "hsrpAdd")
    assert lab.project.devices[ids["r2"]].interfaces[G0].hsrp[0].priority == 150
    window.show_services()
    lines = window.output_panel.analysis_view.toPlainText().splitlines()
    assert any("Active" in line and "Router1" in line for line in lines)
    page.table.selectRow(0)
    press(page, "hsrpRemove")
    assert lab.project.devices[ids["r2"]].interfaces[G0].hsrp == []


def test_switch_has_no_services_button_and_deleting_closes_the_dialog(make_window):
    lab, ids = redundant_gateways()
    window = make_window(lab.service)
    window.focus_device(ids["s"])
    assert not window.properties_panel.services_button.isVisible()
    open_services(window, ids["r1"])
    window.delete_selection()
    assert window.services_dialog is None


# --- autosave ----------------------------------------------------------------------------


def recovery_files(tmp_path: Path) -> list[Path]:
    return sorted((tmp_path / "recovery").glob("*.recovery.json"))


def test_autosave_file_disappears_after_saving_and_on_exit(make_window, tmp_path):
    window = make_window()
    window.add_device("generic.pc", Point())
    assert window.autosaver.timer.isActive()
    window.autosaver.write_now()
    assert len(recovery_files(tmp_path)) == 1
    window._save(tmp_path / "a.netrix")
    assert recovery_files(tmp_path) == []
    window.add_device("generic.pc", Point(x=100))
    window.autosaver.write_now()
    assert make_window().autosaver.orphans() == []  # the first window is still running
    window.close()  # the user chose to discard
    assert list((tmp_path / "recovery").iterdir()) == []


CRASH = """
import os, sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from netrix.app.recovery import RecoveryStore
from netrix.app.settings import Settings, SettingsStore
from netrix.core.library import DeviceRegistry
from netrix.core.model import Point
from netrix.core.validation import service_rules
from netrix.gui.explain import _service_finding_texts
from netrix.gui.i18n import LanguageManager
from netrix.gui.main_window import MainWindow
app = QApplication([])
folder = Path(sys.argv[1])
window = MainWindow(Settings(), SettingsStore(folder), LanguageManager(app),
                    DeviceRegistry.builtin(), recovery=RecoveryStore(folder / "recovery"))
window.add_device("cisco.isr.1941", Point())
window.autosaver.write_now()
os._exit(1)  # no clean-up, like a crash
"""


@pytest.mark.parametrize("answer", [True, False, None])
def test_work_from_a_crashed_process_is_offered(make_window, tmp_path, monkeypatch, answer):
    subprocess.run([sys.executable, "-c", CRASH, str(tmp_path)], check=False, timeout=60)
    left = recovery_files(tmp_path)
    assert len(left) == 1
    window = make_window()
    asked = []
    monkeypatch.setattr(window, "ask_recovery", lambda work: asked.append(work) or answer)
    assert window.offer_recovery() is (answer is True)
    assert len(asked) == 1
    assert len(window.service.project.devices) == (1 if answer else 0)
    now = recovery_files(tmp_path)
    if answer:
        assert window.service.is_modified
        assert now == [window.autosaver.store.file]  # already safe again
    else:
        assert now == ([] if answer is False else left)


def test_every_service_finding_has_a_text():
    root = Path(service_rules.__file__).parents[1]
    codes = set(re.findall(r'make\("(\w+)"', Path(service_rules.__file__).read_text("utf-8")))
    source = (root / "analysis" / "dhcp.py").read_text("utf-8")
    statuses = set(re.findall(r'"(no_server|no_pool|exhausted|blocked|relay_unreachable)"',
                              source))
    assert len(statuses) == 5
    codes |= {f"dhcp_{status}" for status in statuses}
    assert codes == set(_service_finding_texts())
