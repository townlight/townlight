"""The desktop and runtime role JSON must match Core's registry exactly."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

# The records settings module validates mounted secret files unless testing.
os.environ.setdefault("TESTING", "1")

# Roles live in the newer Townlight Core; skip cleanly until it is installed.
if importlib.util.find_spec("townlight_core.auth.roles") is None:
    pytest.skip(
        "needs the new Townlight Core (townlight_core.auth.roles); "
        "the pinned CI Core predates it",
        allow_module_level=True,
    )

from townlight_core.auth.roles import registry_as_json, role_ids
from townlight_runtime.native_accounts import ROLES

PYTHON_SERVICES = Path(__file__).resolve().parents[1]
REPO_ROOT = PYTHON_SERVICES.parents[2]
DESKTOP_JSON = REPO_ROOT / "desktop" / "src-tauri" / "resources" / "staff-roles.json"
RUNTIME_JSON = PYTHON_SERVICES / "townlight_runtime" / "staff_roles.json"

LEGACY_MODULES = {
    "local-admin": ["*"],
    "city-staff": ["*"],
    "clerk": [
        "townlight_meetings",
        "townlight_notice",
        "townlight_access",
        "townlight_comms",
        "townlight_parks",
        "townlight_utilities",
        "townlight_library",
        "townlight_elections",
        "townlight_311",
    ],
    "records-staff": ["townlight_records"],
    "code-staff": ["townlight_code"],
}


def test_desktop_json_matches_core_registry():
    assert DESKTOP_JSON.read_text(encoding="utf-8") == registry_as_json()


def test_runtime_json_matches_core_registry():
    assert RUNTIME_JSON.read_text(encoding="utf-8") == registry_as_json()


def test_runtime_roles_equal_registry_ids():
    assert ROLES == set(role_ids())


def test_legacy_roles_keep_their_module_sets():
    registry = json.loads(registry_as_json())
    for role_id, modules in LEGACY_MODULES.items():
        assert registry[role_id]["modules"] == modules
