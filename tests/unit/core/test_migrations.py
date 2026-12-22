import pytest

from netrix.core.model import migrations
from netrix.core.model.migrations import MigrationError, NewerVersionError, migrate


def test_current_version_is_untouched():
    data = {"schema_version": 2, "name": "x"}
    assert migrate(dict(data)) == data


def test_migrations_chain_in_order(monkeypatch):
    calls = []

    def v1_to_v2(d):
        calls.append(1)
        d["renamed"] = d.pop("old")
        return d

    def v2_to_v3(d):
        calls.append(2)
        d["added"] = True
        return d

    monkeypatch.setattr(migrations, "CURRENT_SCHEMA_VERSION", 3)
    monkeypatch.setattr(migrations, "MIGRATIONS", {1: v1_to_v2, 2: v2_to_v3})
    result = migrate({"schema_version": 1, "old": "v"})
    assert result == {"schema_version": 3, "renamed": "v", "added": True}
    assert calls == [1, 2]


@pytest.mark.parametrize("version", [None, 0, -1, "1", 1.0, True])
def test_bad_versions(version):
    with pytest.raises(MigrationError):
        migrate({"schema_version": version})


def test_newer_version():
    with pytest.raises(NewerVersionError):
        migrate({"schema_version": 3})
