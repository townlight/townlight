#!/usr/bin/env python3
"""Write the staff role registry JSON read by the desktop and the runtime.

The one source of truth is ``townlight_core.auth.roles.registry_as_json()``.
This script writes that exact string to two checked-in copies:

* ``desktop/src-tauri/resources/staff-roles.json`` — embedded by ``auth.rs``.
* ``desktop/runtime/python-services/townlight_runtime/staff_roles.json`` —
  read by ``native_accounts.py`` and shipped as package data.

Re-running must produce no diff; CI fails when a copy drifts from Core.
"""

from __future__ import annotations

import sys
from pathlib import Path

from townlight_core.auth.roles import registry_as_json

REPO_ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    REPO_ROOT / "desktop" / "src-tauri" / "resources" / "staff-roles.json",
    REPO_ROOT
    / "desktop"
    / "runtime"
    / "python-services"
    / "townlight_runtime"
    / "staff_roles.json",
)


def main() -> int:
    payload = registry_as_json()
    for target in TARGETS:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload, encoding="utf-8")
        print(f"wrote {target.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
