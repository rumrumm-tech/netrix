import pytest
from PySide6.QtWidgets import QApplication

from netrix.app.settings import Language, Settings, SettingsStore, UserMode
from netrix.gui.i18n import LanguageManager
from netrix.gui.main_window import MainWindow

pytestmark = pytest.mark.gui


@pytest.fixture
def window(qtbot, tmp_path):
    store = SettingsStore(tmp_path)
    settings = Settings()
    languages = LanguageManager(QApplication.instance())
    languages.set_language(settings.language)
    win = MainWindow(settings, store, languages)
    qtbot.addWidget(win)
    win.show()
    yield win
    languages.set_language(Language.ENGLISH)


def test_starts_in_turkish_with_all_panels(window):
    assert window.menu_file.title() == "&Dosya"
    assert window.library_dock.windowTitle() == "Cihaz Kütüphanesi"
    assert window.properties_dock.windowTitle() == "Özellikler"
    assert window.output_panel.tabText(1) == "Bulgular"
    assert window.mode_label.text() == "Eğitim modu"


def test_language_switches_at_runtime_and_is_saved(window, tmp_path):
    window.change_language(Language.ENGLISH)
    assert window.menu_file.title() == "&File"
    assert window.library_panel.tree.topLevelItem(0).text(0) == "Routers"
    assert SettingsStore(tmp_path).load().language is Language.ENGLISH
    window.change_language(Language.TURKISH)
    assert window.library_panel.tree.topLevelItem(0).text(0) == "Yönlendiriciler"


def test_mode_switch_is_saved(window, tmp_path):
    window.change_mode(UserMode.PROFESSIONAL)
    assert window.mode_label.text() == "Uzman modu"
    assert SettingsStore(tmp_path).load().mode is UserMode.PROFESSIONAL


def test_zoom_is_clamped(window):
    window.view.reset_zoom()
    for _ in range(50):
        window.view.zoom_in()
    assert window.view.zoom == pytest.approx(4.0)
    for _ in range(80):
        window.view.zoom_out()
    assert window.view.zoom == pytest.approx(0.2)
    window.view.reset_zoom()
    assert window.zoom_label.text() == "Yakınlaştırma: %100"


def test_unimplemented_features_are_disabled(window):
    for action in (window.act_new, window.act_open, window.act_save, window.act_import,
                   window.act_export, window.act_analyze, window.act_generate):
        assert not action.isEnabled()
