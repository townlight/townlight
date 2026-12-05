"""The one department role policy reproduces each module's old role set."""

import pytest

from townlight_runtime.staff_role_policy import allowed_roles, staff_role


# Old sets copied from the modules before they were switched to the policy.
# utilities_bridge._ALLOWED_ROLES and the values of utilities_staff._ROLE_MAP.
UTILITIES_OLD = frozenset({"utilities-clerk", "city-staff", "local-admin"})
# library_staff._native_roles output ("clerk" folded to "city-staff").
LIBRARY_OLD = frozenset({"city-staff", "local-admin"})
# elections_staff._roles output (native roles plus the official job role).
ELECTIONS_OLD = frozenset({"city-staff", "local-admin", "elections-official"})
# grants_staff.GRANTS_ASSIGNABLE_NATIVE_ROLES.
GRANTS_OLD = frozenset({"city-staff", "local-admin"})
# service_requests._ASSIGNABLE_NATIVE_ROLES.
SERVICE_REQUESTS_OLD = frozenset({"local-admin", "city-staff", "clerk"})


@pytest.mark.parametrize(
    "module,action,expected",
    [
        ("townlight_utilities", "utilities_reply", UTILITIES_OLD),
        ("townlight_utilities", "staff_access", UTILITIES_OLD),
        ("townlight_library", "staff_access", LIBRARY_OLD),
        ("townlight_elections", "staff_access", ELECTIONS_OLD),
        ("townlight_grants", "assignable", GRANTS_OLD),
        ("townlight_311", "assignable", SERVICE_REQUESTS_OLD),
    ],
)
def test_allowed_roles_matches_old_sets(module, action, expected):
    assert allowed_roles(module, action) == expected


def test_unknown_module_raises():
    with pytest.raises(KeyError):
        allowed_roles("townlight_unknown", "staff_access")


@pytest.mark.parametrize(
    "module,native,expected",
    [
        ("townlight_utilities", "clerk", "utilities-clerk"),
        ("townlight_utilities", "city-staff", "city-staff"),
        ("townlight_utilities", "local-admin", "local-admin"),
        ("townlight_library", "clerk", "city-staff"),
        ("townlight_library", "city-staff", "city-staff"),
        ("townlight_library", "local-admin", "local-admin"),
        ("townlight_elections", "clerk", "city-staff"),
        ("townlight_elections", "local-admin", "local-admin"),
        ("townlight_grants", "clerk", None),
        ("townlight_311", "clerk", "clerk"),
        ("townlight_311", "unknown", None),
        ("townlight_library", None, None),
    ],
)
def test_staff_role_folds_like_the_old_modules(module, native, expected):
    assert staff_role(module, native) == expected
