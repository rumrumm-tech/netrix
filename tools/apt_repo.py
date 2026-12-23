"""Build the signed apt repository index for a released .deb.

    APT_SIGNING_KEY="$(cat private.asc)" python3 tools/apt_repo.py <deb> <tag> <out-dir>

The repository lives entirely in GitHub releases. The index files written to ``out-dir`` are the
assets of a release tagged ``apt``; the packages stay where they are, in their own releases:

    <base>/apt/InRelease, Packages, Packages.gz    signed index
    <base>/apt/netrix.sources                      what a user puts in /etc/apt/sources.list.d
    <base>/v1.1.0/netrix_1.1.0_amd64.deb           ``Filename: v1.1.0/...`` in the index

Only the standard library, dpkg-deb and gpg are used, so nothing else runs next to the key.
"""

from __future__ import annotations

import gzip
import hashlib
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

BASE_URL = "https://github.com/rumrumm-tech/netrix/releases/download"
# Keys that must never sign the repository again.
RETIRED_KEYS = frozenset({"9F7EC934B48ACD116E02CC3F951F220FC8E011CB"})


def packages_entry(deb: Path, tag: str) -> str:
    """The ``Packages`` stanza of one .deb that is an asset of the release ``tag``."""
    control = subprocess.run(["dpkg-deb", "--field", str(deb)], check=True,
                             capture_output=True, text=True).stdout.rstrip("\n")
    with deb.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return (f"{control}\nFilename: {tag}/{deb.name}\nSize: {deb.stat().st_size}\n"
            f"SHA256: {digest}\n")


def release_file(files: dict[str, bytes], now: datetime) -> str:
    """The ``Release`` file: hashes of the index files, which the signature then covers."""
    lines = ["Origin: Netrix", "Label: Netrix", "Suite: stable", "Codename: apt/",
             f"Date: {now.astimezone(UTC):%a, %d %b %Y %H:%M:%S} +0000",
             "Architectures: amd64", "Description: Netrix packages", "SHA256:"]
    lines += [f" {hashlib.sha256(data).hexdigest()} {len(data)} {name}"
              for name, data in files.items()]
    return "\n".join(lines) + "\n"


def sources_file(public_key: str, base_url: str = BASE_URL) -> str:
    """A deb822 source with the public key inside (apt 2.4+: Ubuntu 22.04, Debian 12)."""
    key = "\n".join(f" {line}" if line.strip() else " ."
                    for line in public_key.strip().splitlines())
    return (f"Types: deb\nURIs: {base_url}\nSuites: apt/\nArchitectures: amd64\n"
            f"Signed-By:\n{key}\n")


def check_key(listing: str) -> None:
    """Stop unless ``gpg --list-secret-keys --with-colons`` shows one key that is not retired.

    Every key in the secret would end up trusted by users, so an old one must not tag along.
    """
    rows = [line.split(":") for line in listing.splitlines()]
    keys = [rows[i + 1][9] for i, row in enumerate(rows) if row[0] == "sec"]
    if RETIRED_KEYS.intersection(keys):
        sys.exit("APT_SIGNING_KEY contains a retired key: create a new one (docs/apt-deposu.md)")
    if len(keys) != 1:
        sys.exit(f"APT_SIGNING_KEY must contain exactly one key, found {len(keys)}")


def build(deb: Path, tag: str, out: Path, private_key: str, base_url: str = BASE_URL) -> None:
    out.mkdir(parents=True, exist_ok=True)
    packages = packages_entry(deb, tag).encode()
    files = {"Packages": packages, "Packages.gz": gzip.compress(packages, mtime=0)}
    for name, data in files.items():
        (out / name).write_bytes(data)
    with tempfile.TemporaryDirectory() as home:
        def gpg(*args: str, data: str = "") -> str:
            return subprocess.run(["gpg", "--homedir", home, "--batch", "--quiet", *args],
                                  check=True, input=data, stdout=subprocess.PIPE, text=True).stdout

        try:
            gpg("--import", data=private_key)
            check_key(gpg("--list-secret-keys", "--with-colons", "--with-fingerprint"))
            signed = gpg("--digest-algo", "SHA256", "--clearsign",
                         data=release_file(files, datetime.now(UTC)))
            public_key = gpg("--armor", "--export")
        finally:
            subprocess.run(["gpgconf", "--homedir", home, "--kill", "all"], check=False)
    (out / "InRelease").write_text(signed, encoding="utf-8")
    (out / "netrix.sources").write_text(sources_file(public_key, base_url), encoding="utf-8")


def main(argv: list[str]) -> None:
    if len(argv) != 3:
        sys.exit(__doc__)
    key = os.environ.get("APT_SIGNING_KEY", "")
    if not key.strip():
        sys.exit("APT_SIGNING_KEY is empty: add it under Settings > Secrets and variables > "
                 "Actions (see docs/apt-deposu.md)")
    build(Path(argv[0]), argv[1], Path(argv[2]), key,
          os.environ.get("APT_BASE_URL", BASE_URL))


if __name__ == "__main__":
    main(sys.argv[1:])
