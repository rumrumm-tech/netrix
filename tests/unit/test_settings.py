import json

from netrix.app.settings import Language, Settings, SettingsStore, UserMode


def test_defaults_are_turkish_and_education(tmp_path):
    settings = SettingsStore(tmp_path).load()
    assert settings.language is Language.TURKISH
    assert settings.mode is UserMode.EDUCATION


def test_round_trip(tmp_path):
    store = SettingsStore(tmp_path)
    store.save(Settings(language=Language.ENGLISH, mode=UserMode.PROFESSIONAL))
    loaded = store.load()
    assert loaded.language is Language.ENGLISH
    assert loaded.mode is UserMode.PROFESSIONAL


def test_corrupt_file_falls_back_to_defaults(tmp_path):
    store = SettingsStore(tmp_path)
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == Settings()


def test_invalid_value_falls_back_to_defaults(tmp_path):
    store = SettingsStore(tmp_path)
    store.path.write_text(json.dumps({"language": "klingon"}), encoding="utf-8")
    assert store.load() == Settings()


def test_unknown_keys_are_ignored(tmp_path):
    store = SettingsStore(tmp_path)
    store.path.write_text(json.dumps({"language": "en", "future_option": 1}), encoding="utf-8")
    assert store.load().language is Language.ENGLISH


def test_oversized_file_is_refused(tmp_path):
    store = SettingsStore(tmp_path)
    store.path.write_text(" " * 300_000, encoding="utf-8")
    assert store.load() == Settings()


def test_recent_projects_are_deduplicated_and_capped():
    settings = Settings()
    for i in range(15):
        settings.add_recent(f"/p/{i}.netrix")
    settings.add_recent("/p/12.netrix")
    assert settings.recent_projects[0] == "/p/12.netrix"
    assert len(settings.recent_projects) == 10
    assert settings.recent_projects.count("/p/12.netrix") == 1
