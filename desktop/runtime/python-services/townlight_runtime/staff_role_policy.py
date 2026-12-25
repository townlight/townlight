"""One role policy for the department modules.

Staff roles come only from ``staff_roles.json`` (Core's registry, copied next
to this file by P2-S1B). A module job role that is not a staff role (for
example ``utilities-clerk``) is kept here in one place, instead of in each
department module, so Utilities, Library, Elections, Grants, 311 and Safety ask
the same policy who may act.  Core's registry does not grant Safety to
``police-records-clerk`` or ``read-only-auditor``; the single host-side Safety
role set lives here so Rust, the shared staff gateway and the Safety router
agree.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

_REGISTRY: Final[dict[str, dict[str, object]]] = json.loads(
    Path(__file__).with_name("staff_roles.json").read_text(encoding="utf-8")
)

# Modules served by this policy.
_MODULES: Final[frozenset[str]] = frozenset(
    {
        "townlight_utilities",
        "townlight_library",
        "townlight_elections",
        "townlight_grants",
        "townlight_311",
        "townlight_safety",
    }
)

# Safety D20 roles that the host grants for townlight_safety.  Core's registry
# leaves police-records-clerk and read-only-auditor without module grants; this
# set is the one host-side answer, matching auth::role_allows_safety in Rust.
SAFETY_ROLES: Final[frozenset[str]] = frozenset(
    {
        "city-staff",
        "local-admin",
        "police-records-clerk",
        "read-only-auditor",
    }
)

# Module job roles that are not staff roles in staff_roles.json. The only role
# token literals live here; modules import the constants instead of repeating
# them.
UTILITIES_CLERK: Final[str] = "utilities-clerk"
ELECTIONS_OFFICIAL: Final[str] = "elections-official"

_EXTRA_JOB_ROLES: Final[dict[str, frozenset[str]]] = {
    "townlight_utilities": frozenset({UTILITIES_CLERK}),
    "townlight_elections": frozenset({ELECTIONS_OFFICIAL}),
}

# A module may represent a staff role under a module-local token. This is
# presentation, not a new permission: the staff role is still the one the
# registry granted.
_ROLE_ALIASES: Final[dict[tuple[str, str], str]] = {
    ("townlight_utilities", "clerk"): UTILITIES_CLERK,
    ("townlight_library", "clerk"): "city-staff",
    ("townlight_elections", "clerk"): "city-staff",
}


def _require_module(module_id: str) -> None:
    if module_id not in _MODULES:
        raise KeyError(f"unknown module: {module_id}")


def _registry_roles(module_id: str) -> frozenset[str]:
    """Staff roles the registry grants to module_id ("*" means every module)."""
    if module_id == "townlight_safety":
        return SAFETY_ROLES
    return frozenset(
        role_id
        for role_id, entry in _REGISTRY.items()
        if "*" in entry.get("modules", ()) or module_id in entry.get("modules", ())
    )


def safety_role_allows(native_role: str | None) -> bool:
    """Return whether a signed-in native role may use the Safety module."""
    return isinstance(native_role, str) and native_role in SAFETY_ROLES


def allowed_roles(module_id: str, action: str) -> frozenset[str]:
    """Return the role tokens that may act for module_id/action.

    Built from the registry's staff roles for the module plus the module's
    extra job roles, with module role aliases applied.
    """
    _require_module(module_id)
    if not isinstance(action, str) or not action:
        raise ValueError("action is required")
    staff = {
        _ROLE_ALIASES.get((module_id, role), role)
        for role in _registry_roles(module_id)
    }
    return frozenset(staff | _EXTRA_JOB_ROLES.get(module_id, frozenset()))


def staff_role(module_id: str, native_role: str | None) -> str | None:
    """Return module_id's principal token for a staff-native role, or None."""
    _require_module(module_id)
    if not isinstance(native_role, str):
        return None
    if native_role not in _registry_roles(module_id):
        return None
    return _ROLE_ALIASES.get((module_id, native_role), native_role)
