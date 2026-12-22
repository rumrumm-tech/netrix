import json
import random
from pathlib import Path

import pytest

from netrix.core.io.native import (
    MAX_PROJECT_BYTES,
    ProjectFileError,
    dumps,
    load_project,
    loads,
    save_project,
)
from netrix.core.library import DeviceRegistry
from tests.sample_projects import build_sample_project

PROJECTS = Path(__file__).resolve().parents[2] / "fixtures" / "projects"
FIXTURE = PROJECTS / "v2_campus.netrix"


@pytest.fixture(scope="module")
def sample():
    return build_sample_project(DeviceRegistry.builtin())


def test_fixture_is_current(sample):
    # If this fails after a model change, the schema changed: add a migration first.
    assert FIXTURE.read_text(encoding="utf-8") == dumps(sample)


def test_version_1_files_still_open(sample):
    assert load_project(PROJECTS / "v1_campus.netrix") == sample


def test_round_trip_is_lossless(tmp_path, sample):
    path = tmp_path / "campus.netrix"
    save_project(sample, path)
    loaded = load_project(path)
    assert loaded == sample
    assert len(loaded.devices) == 50
    save_project(loaded, path)
    assert path.read_text(encoding="utf-8") == dumps(sample)
    assert (tmp_path / "campus.netrix.bak").exists()


def test_turkish_text_survives(tmp_path, sample):
    path = tmp_path / "p.netrix"
    save_project(sample, path)
    assert load_project(path).name == "Örnek kampüs"


@pytest.mark.parametrize(("text", "reason"), [
    ("", "not valid JSON"),
    ("[]", "top level"),
    ('{"name": "x"}', "not a Netrix project"),
    ('{"schema_version": "1", "name": "x"}', "not a Netrix project"),
    ('{"schema_version": true, "name": "x"}', "not a Netrix project"),
    ('{"schema_version": 99, "name": "x"}', "newer version"),
    ('{"schema_version": 1}', "invalid data"),
    ("[" * 100_000 + "]" * 100_000, "nested too deeply"),
])
def test_bad_files_give_readable_errors(text, reason):
    with pytest.raises(ProjectFileError, match=reason):
        loads(text)


def test_size_limit(tmp_path):
    path = tmp_path / "big.netrix"
    with path.open("wb") as handle:
        handle.truncate(MAX_PROJECT_BYTES + 1)
    with pytest.raises(ProjectFileError, match="too large"):
        load_project(path)


def test_not_utf8(tmp_path):
    path = tmp_path / "latin.netrix"
    path.write_bytes(b'{"name": "\xfe\xff"}')
    with pytest.raises(ProjectFileError, match="UTF-8"):
        load_project(path)


def test_missing_file(tmp_path):
    with pytest.raises(ProjectFileError, match="cannot be read"):
        load_project(tmp_path / "nope.netrix")


def test_error_details_name_the_field(sample):
    data = json.loads(dumps(sample))
    first = next(iter(data["devices"]))
    data["devices"][first]["hostname"] = "Şube Router"
    with pytest.raises(ProjectFileError) as info:
        loads(json.dumps(data))
    assert any("hostname" in d for d in info.value.details)


def _mutations(text: str, count: int, seed: int = 7):
    rnd = random.Random(seed)
    data = json.loads(text)
    device_ids = list(data["devices"])
    link_ids = list(data["links"])
    for i in range(count):
        kind = i % 5
        if kind == 0:  # truncate
            yield text[: rnd.randrange(1, len(text) - 1)]
        elif kind == 1:  # corrupt characters
            chars = list(text)
            for _ in range(rnd.randint(1, 5)):
                chars[rnd.randrange(len(chars))] = rnd.choice('{}[]",:0x\\ ')
            yield "".join(chars)
        elif kind == 2:  # drop a required key from a random object
            d = json.loads(text)
            dev = d["devices"][rnd.choice(device_ids)]
            del dev[rnd.choice(["hostname", "model_ref", "config", "definition_version"])]
            yield json.dumps(d)
        elif kind == 3:  # wrong types
            d = json.loads(text)
            dev = d["devices"][rnd.choice(device_ids)]
            iface = rnd.choice(list(dev["interfaces"].values()))
            iface[rnd.choice(["ipv4", "admin_up", "speed_mbps", "switchport"])] = rnd.choice(
                ["999.1.1.1/24", "yes", -5, [1, 2], {"mode": "hybrid"}])
            yield json.dumps(d)
        else:  # broken references
            d = json.loads(text)
            link = d["links"][rnd.choice(link_ids)]
            link["a"]["interface"] = rnd.choice(["Gi9/9", "Vlan1", ""])
            yield json.dumps(d)


def test_hundred_corrupted_files_never_crash():
    text = FIXTURE.read_text(encoding="utf-8")
    outcomes = {"rejected": 0, "accepted": 0}
    for mutated in _mutations(text, 100):
        try:
            loads(mutated)
            outcomes["accepted"] += 1  # a harmless change (e.g. inside a string) is fine
        except ProjectFileError as exc:
            assert exc.reason
            outcomes["rejected"] += 1
    assert outcomes["rejected"] >= 90


def test_files_from_before_ospf_still_load(sample):
    """Fields added later have defaults, so older schema-1 files keep loading unchanged."""
    old = FIXTURE.with_name("v1_campus_m1.netrix").read_text(encoding="utf-8")
    assert '"ospf"' not in old
    assert loads(old) == sample
