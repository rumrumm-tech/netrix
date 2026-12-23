"""Package the PyInstaller bundle (``dist/netrix``) for release.

    python tools/package.py zip      # dist/release/Netrix-<v>-<os>-x64.zip
    python tools/package.py deb      # dist/release/netrix_<v>_amd64.deb   (Linux, dpkg-deb)
    python tools/package.py setup    # dist/release/Netrix-<v>-setup.exe   (Windows, Inno Setup)

The version comes from the installed package metadata (``pyproject.toml``).
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import zipfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "dist" / "netrix"
OUT = ROOT / "dist" / "release"
DEB_DEPENDS = ("libegl1, libgl1, libxkbcommon0, libxkbcommon-x11-0, libfontconfig1, "
               "libdbus-1-3, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0")


def app_version() -> str:
    return version("netrix")


def _require_bundle() -> None:
    if not (BUNDLE / ("netrix.exe" if os.name == "nt" else "netrix")).exists():
        sys.exit("dist/netrix is missing: run python tools/build.py first")


def make_zip() -> Path:
    """Zip the bundle, keeping Unix permissions so the program stays executable."""
    _require_bundle()
    system = "windows" if os.name == "nt" else "linux"
    target = OUT / f"Netrix-{app_version()}-{system}-x64.zip"
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(BUNDLE.rglob("*")):
            name = Path("Netrix") / path.relative_to(BUNDLE)
            info = zipfile.ZipInfo.from_file(path, name.as_posix())
            if path.is_dir():
                archive.writestr(info, "")
                continue
            info.compress_type = zipfile.ZIP_DEFLATED
            with path.open("rb") as source:
                archive.writestr(info, source.read())
    return target


def make_deb() -> Path:
    _require_bundle()
    v = app_version()
    root = OUT / "deb-root"
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(BUNDLE, root / "opt" / "netrix", symlinks=True)
    (root / "usr" / "bin").mkdir(parents=True)
    (root / "usr" / "bin" / "netrix").symlink_to("/opt/netrix/netrix")
    share = root / "usr" / "share"
    for src, dst in (
        (ROOT / "packaging" / "linux" / "netrix.desktop", share / "applications"),
        (ROOT / "packaging" / "linux" / "netrix-mime.xml", share / "mime" / "packages"),
        (ROOT / "src" / "netrix" / "data" / "icons" / "netrix.png",
         share / "icons" / "hicolor" / "512x512" / "apps"),
        (ROOT / "LICENSE", share / "doc" / "netrix"),
    ):
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst / ("netrix.xml" if src.name == "netrix-mime.xml" else src.name))
    (share / "doc" / "netrix" / "LICENSE").rename(share / "doc" / "netrix" / "copyright")
    # Written by the release workflow; lets apt find later versions (docs/apt-deposu.md).
    apt_source = ROOT / "packaging" / "linux" / "netrix.sources"
    if apt_source.exists():
        sources_dir = root / "etc" / "apt" / "sources.list.d"
        sources_dir.mkdir(parents=True)
        shutil.copy2(apt_source, sources_dir)
    size_kb = sum(p.stat().st_size for p in root.rglob("*") if p.is_file()) // 1024
    debian = root / "DEBIAN"
    debian.mkdir()
    (debian / "control").write_text(
        f"Package: netrix\nVersion: {v}\nSection: net\nPriority: optional\n"
        f"Architecture: amd64\nInstalled-Size: {size_kb}\nDepends: {DEB_DEPENDS}\n"
        "Maintainer: Netrix contributors <noreply@github.com>\n"
        "Homepage: https://github.com/rumrumm-tech/netrix\n"
        "Description: Network topology designer and Cisco IOS configuration assistant\n"
        " Design networks by drag and drop, check addressing, VLANs and routing,\n"
        " and generate Cisco IOS configuration. Turkish and English interface.\n",
        encoding="utf-8")
    if apt_source.exists():
        (debian / "conffiles").write_text("/etc/apt/sources.list.d/netrix.sources\n",
                                          encoding="utf-8")
    postinst = debian / "postinst"
    postinst.write_text(
        "#!/bin/sh\nset -e\n"
        "command -v update-desktop-database >/dev/null && update-desktop-database -q || true\n"
        "command -v update-mime-database >/dev/null && update-mime-database /usr/share/mime "
        "|| true\n"
        "command -v gtk-update-icon-cache >/dev/null && "
        "gtk-update-icon-cache -q /usr/share/icons/hicolor || true\n", encoding="utf-8")
    postinst.chmod(0o755)
    for path in root.rglob("*"):
        if path.is_dir():
            path.chmod(0o755)
        elif not path.is_symlink():
            mode = path.stat().st_mode
            path.chmod(0o755 if mode & stat.S_IXUSR else 0o644)
    target = OUT / f"netrix_{v}_amd64.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(root), str(target)],
                   check=True)
    shutil.rmtree(root)
    return target


def make_setup() -> Path:
    _require_bundle()
    iscc = shutil.which("iscc") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run([iscc, f"/DAppVersion={app_version()}", f"/DSourceDir={BUNDLE}",
                    f"/DOutputDir={OUT}", str(ROOT / "packaging" / "windows" / "netrix.iss")],
                   check=True)
    return OUT / f"Netrix-{app_version()}-setup.exe"


def main(argv: list[str]) -> None:
    makers = {"zip": make_zip, "deb": make_deb, "setup": make_setup}
    for name in argv or ["zip"]:
        print(makers[name]())


if __name__ == "__main__":
    main(sys.argv[1:])
