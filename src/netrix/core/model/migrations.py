"""Project file schema migrations.

Each migration is a pure function that upgrades raw JSON data by exactly one version. They run
before Pydantic validation, so old files are validated against the current model. When the
schema changes: bump ``CURRENT_SCHEMA_VERSION``, add ``MIGRATIONS[old] = upgrade_fn`` and add a
fixture of the old format under ``tests/fixtures/projects/``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from netrix.core.model.project import CURRENT_SCHEMA_VERSION

RawProject = dict[str, Any]


def _v1_to_v2(data: RawProject) -> RawProject:
    """1.1 added DHCP, NAT, ACL and HSRP. All of it is optional, so old data stays as it is."""
    return data


MIGRATIONS: dict[int, Callable[[RawProject], RawProject]] = {1: _v1_to_v2}


class MigrationError(ValueError):
    """The file's schema version is missing, invalid or newer than this application."""


class NewerVersionError(MigrationError):
    """The file was written by a newer Netrix."""


def migrate(data: RawProject) -> RawProject:
    """Upgrade ``data`` to the current schema version (no-op if already current)."""
    version = data.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        msg = "schema_version is missing or not a positive integer"
        raise MigrationError(msg)
    if version > CURRENT_SCHEMA_VERSION:
        msg = (f"the file uses format version {version}; this Netrix supports up to "
               f"{CURRENT_SCHEMA_VERSION}")
        raise NewerVersionError(msg)
    while version < CURRENT_SCHEMA_VERSION:
        data = MIGRATIONS[version](data)
        version += 1
        data["schema_version"] = version
    return data
