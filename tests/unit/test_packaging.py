"""The .deb and the apt repository, checked with the real apt, dpkg-deb and gpg."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
pytestmark = pytest.mark.skipif(
    any(shutil.which(name) is None for name in ("apt-get", "dpkg-deb", "gpg")),
    reason="needs apt, dpkg-deb and gpg")


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"tools_{name}", TOOLS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def make_deb(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Package a stand-in bundle; ``sources`` is the apt source shipped inside."""
    def make(version: str, sources: str | None = None) -> Path:
        package = load("package")
        root = tmp_path / f"root-{version}"
        for part in ("packaging", "src/netrix/data/icons"):
            shutil.copytree(TOOLS.parent / part, root / part,
                            ignore=shutil.ignore_patterns("netrix.sources"))
        shutil.copy(TOOLS.parent / "LICENSE", root)
        if sources is not None:
            (root / "packaging/linux/netrix.sources").write_text(sources, encoding="utf-8")
        bundle = root / "dist/netrix"
        bundle.mkdir(parents=True)
        (bundle / "netrix").write_text("#!/bin/sh\n", encoding="utf-8")
        monkeypatch.setattr(package, "ROOT", root)
        monkeypatch.setattr(package, "BUNDLE", bundle)
        monkeypatch.setattr(package, "OUT", root / "dist/release")
        monkeypatch.setattr(package, "app_version", lambda: version)
        return package.make_deb()
    return make


@pytest.fixture(scope="module")
def signing_key(tmp_path_factory: pytest.TempPathFactory) -> str:
    # gpg-agent's socket path must stay short, hence not the long per-test directory.
    home = tmp_path_factory.mktemp("k")
    home.chmod(0o700)
    gpg = ["gpg", "--homedir", str(home), "--batch", "--quiet", "--passphrase", ""]
    subprocess.run([*gpg, "--quick-gen-key", "Test", "ed25519", "sign", "never"], check=True)
    key = subprocess.run([*gpg, "--pinentry-mode", "loopback", "--armor", "--export-secret-keys"],
                         check=True, capture_output=True, text=True).stdout
    subprocess.run(["gpgconf", "--homedir", str(home), "--kill", "all"], check=False)
    return key


class Apt:
    """apt with its own directories, so the machine's packages are not touched."""

    def __init__(self, root: Path) -> None:
        self.root = root
        for part in ("etc/sources.list.d", "state/lists/partial", "cache/archives/partial"):
            (root / part).mkdir(parents=True)
        (root / "status").touch()

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        options = {"Dir::Etc::sourcelist": "/dev/null",
                   "Dir::Etc::sourceparts": self.root / "etc/sources.list.d",
                   "Dir::State": self.root / "state", "Dir::Cache": self.root / "cache",
                   "Dir::State::status": self.root / "status",
                   "APT::Architecture": "amd64", "APT::Sandbox::User": "",
                   "Debug::NoLocking": "1"}
        flags = [x for key, value in options.items() for x in ("-o", f"{key}={value}")]
        return subprocess.run([args[0], *flags, *args[1:]], check=False,
                              capture_output=True, text=True,
                              cwd=self.root, env={**os.environ, "LC_ALL": "C"})

    def update(self) -> subprocess.CompletedProcess[str]:
        return self.run("apt-get", "update", "--error-on=any")


def test_apt_sees_and_downloads_each_new_version(tmp_path, make_deb, signing_key):
    repo = load("apt_repo")
    site = tmp_path / "site"
    apt = Apt(tmp_path / "apt")
    for version in ("1.1.0", "1.2.0"):
        tag = f"v{version}"
        (site / tag).mkdir(parents=True)
        deb = Path(shutil.copy(make_deb(version), site / tag))
        repo.build(deb, tag, site / "apt", signing_key, f"file:{site}")
        shutil.copy(site / "apt/netrix.sources", apt.root / "etc/sources.list.d")
        result = apt.update()
        assert result.returncode == 0, result.stderr
        assert "W:" not in result.stderr
        assert f"Candidate: {version}" in apt.run("apt-cache", "policy", "netrix").stdout
        uris = apt.run("apt-cache", "show", "netrix").stdout
        assert f"Filename: {tag}/{deb.name}" in uris


def test_apt_rejects_a_changed_index(tmp_path, make_deb, signing_key):
    site = tmp_path / "site"
    load("apt_repo").build(make_deb("1.1.0"), "v1.1.0", site / "apt", signing_key, f"file:{site}")
    apt = Apt(tmp_path / "apt")
    shutil.copy(site / "apt/netrix.sources", apt.root / "etc/sources.list.d")
    release = site / "apt/InRelease"
    release.write_text(release.read_text().replace("Label: Netrix", "Label: Other"))
    assert apt.update().returncode != 0


def test_deb_ships_the_apt_source_only_when_there_is_one(make_deb):
    def listing(deb: Path) -> str:
        return subprocess.run(["dpkg-deb", "--contents", str(deb)], check=True,
                              capture_output=True, text=True).stdout

    path = "/etc/apt/sources.list.d/netrix.sources"
    assert path not in listing(make_deb("1.1.0"))
    deb = make_deb("1.2.0", sources="Types: deb\n")
    assert path in listing(deb)
    conffiles = subprocess.run(["dpkg-deb", "--info", str(deb), "conffiles"], check=True,
                               capture_output=True, text=True).stdout
    assert conffiles.strip() == path


def test_only_one_key_that_is_not_retired_may_sign(tmp_path, make_deb, signing_key, monkeypatch):
    repo = load("apt_repo")
    deb = make_deb("1.1.0")
    repo.build(deb, "v1.1.0", tmp_path / "ok", signing_key)
    seen: list[str] = []
    with monkeypatch.context() as patch:
        patch.setattr(repo, "check_key", seen.append)
        repo.build(deb, "v1.1.0", tmp_path / "seen", signing_key)
    listing = seen[0]
    with pytest.raises(SystemExit, match="found 2"):
        repo.check_key(listing + listing)
    fingerprint = next(row.split(":")[9] for row in listing.splitlines() if row[:3] == "fpr")
    monkeypatch.setattr(repo, "RETIRED_KEYS", {fingerprint})
    with pytest.raises(SystemExit, match="retired"):
        repo.build(deb, "v1.1.0", tmp_path / "no", signing_key)
    assert not (tmp_path / "no/InRelease").exists()
