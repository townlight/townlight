# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""One stable department-authority scope id per Townlight install.

Records decides department access from ``users.department_id`` and trusts Core's
persisted grant ledger. The ledger rows are keyed by a deployment scope id that
Records reads from ``settings.authority_scope_id`` (the ``AUTHORITY_SCOPE_ID``
environment variable). Without one Records refuses every department read and the
grant sync does nothing, so each install gets an id of its own, created once and
never changed after that. It is never derived from the city name.
"""

from __future__ import annotations

import os
import secrets
import time
from pathlib import Path

AUTHORITY_SCOPE_ENV = "AUTHORITY_SCOPE_ID"
SCOPE_FILE_NAME = "authority-scope-id.txt"

# A loser of the creation race may read the file before the winner has written
# it; wait briefly for the content instead of returning an empty scope.
_READ_ATTEMPTS = 100
_READ_DELAY_SECONDS = 0.01


def _scope_path(profile_root: Path) -> Path:
    return Path(profile_root) / "config" / SCOPE_FILE_NAME


def _read_created_scope(path: Path) -> str:
    for _ in range(_READ_ATTEMPTS):
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
        time.sleep(_READ_DELAY_SECONDS)
    raise RuntimeError(f"Authority scope file is empty: {path}")


def authority_scope_id(profile_root: Path) -> str:
    """Return this install's scope id, creating it once if it is missing.

    ``city-`` plus 16 lowercase hex characters matches the Core ledger's
    ``^[a-z][a-z0-9._-]{1,63}$`` scope rule. An existing file is returned as-is
    and is never rewritten.
    """

    path = _scope_path(profile_root)
    try:
        value = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        value = ""
    if value:
        return value

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return _read_created_scope(path)
    try:
        value = "city-" + secrets.token_hex(8)
        os.write(descriptor, value.encode("ascii"))
    finally:
        os.close(descriptor)
    return value
