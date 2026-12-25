import json
import sqlite3
from types import SimpleNamespace

import pytest
from civicutility.workflow import UtilityPolicyVersion, UtilityPrincipal
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from townlight_runtime import (
    department_pg_switch,
    department_workpapers,
    elections_staff,
    library_staff,
    safety_staff,
    spine_status,
    utilities_staff,
)
from townlight_runtime.department_workpapers import initialize_department_workpapers


def _assert_repositories(app):
    state = app.state
    assert state.desktop_utilities is not None
    assert state.desktop_library is not None
    assert state.desktop_elections is not None
    assert state.desktop_elections_officials == frozenset()
    assert state.desktop_safety is not None


def test_missing_311_repository_refuses_and_creates_no_data(tmp_path, monkeypatch):
    monkeypatch.delenv("TOWNLIGHT_DATA_DIR", raising=False)
    profile = tmp_path / "profile"
    app = SimpleNamespace(state=SimpleNamespace())

    with pytest.raises(RuntimeError):
        initialize_department_workpapers(app, profile)

    assert not (profile / "Data").exists()


def test_relative_explicit_data_root_rejected(tmp_path, monkeypatch):
    monkeypatch.delenv("TOWNLIGHT_DATA_DIR", raising=False)
    app = SimpleNamespace(state=SimpleNamespace(desktop_service_requests=object()))

    with pytest.raises(ValueError):
        initialize_department_workpapers(
            app, tmp_path / "profile", data_root="relative-workpapers"
        )


def test_custom_absolute_data_dir_persists_policy(tmp_path, monkeypatch):
    custom = tmp_path / "custom-data"
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "config").mkdir()
    monkeypatch.setenv("TOWNLIGHT_DATA_DIR", str(custom))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    app1 = SimpleNamespace(state=SimpleNamespace(desktop_service_requests=object()))
    initialize_department_workpapers(app1, profile)
    _assert_repositories(app1)

    principal = UtilityPrincipal(
        "local-admin", "Local Admin", roles=frozenset({"local-admin"})
    )
    policy_text = "Utility payment policy text used to verify durable storage."
    policy = UtilityPolicyVersion(
        "payment", 3, "Payment policy", policy_text, "citation", True
    )
    app1.state.desktop_utilities.register_policy(principal, policy)

    app2 = SimpleNamespace(state=SimpleNamespace(desktop_service_requests=object()))
    initialize_department_workpapers(app2, profile)
    _assert_repositories(app2)

    assert (custom / "utilities.sqlite3").is_file()
    assert (custom / "library.sqlite3").is_file()
    assert (custom / "elections.sqlite3").is_file()
    assert (custom / "safety.sqlite3").is_file()
    assert not (profile / "Data").exists()

    conn = sqlite3.connect(custom / "utilities.sqlite3")
    try:
        row = conn.execute(
            "SELECT text FROM policies WHERE policy_id=? AND version=?",
            ("payment", 3),
        ).fetchone()
    finally:
        conn.close()

    assert row == (policy_text,)


def _profile_with_marker(tmp_path, monkeypatch, scope):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "config").mkdir()
    custom = tmp_path / "custom-data"
    custom.mkdir()
    monkeypatch.setenv("TOWNLIGHT_DATA_DIR", str(custom))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv(spine_status.STRICT_ENV, raising=False)
    spine_status.reset()
    department_pg_switch.authority_marker_path(custom / f"{scope}.sqlite3").write_text(
        json.dumps({"version": 1, "scope": scope}), encoding="utf-8"
    )
    return profile, custom


def test_one_department_unavailable_keeps_other_departments_running(
    tmp_path, monkeypatch
):
    profile, custom = _profile_with_marker(tmp_path, monkeypatch, "utilities")
    app = SimpleNamespace(state=SimpleNamespace(desktop_service_requests=object()))

    initialize_department_workpapers(app, profile)

    state = app.state
    assert state.desktop_utilities is None
    assert state.desktop_library is not None
    assert state.desktop_elections is not None
    assert state.desktop_safety is not None
    assert list(state.desktop_department_unavailable) == ["utilities"]
    message = state.desktop_department_unavailable["utilities"]
    assert "Utilities records on this computer are kept in PostgreSQL" in message
    assert "DATABASE_URL" in message
    assert not (custom / "utilities.sqlite3").exists()
    assert (custom / "library.sqlite3").is_file()
    assert (custom / "elections.sqlite3").is_file()
    assert (custom / "safety.sqlite3").is_file()
    spine_status.reset()


def test_unavailable_department_staff_helpers_use_message(tmp_path, monkeypatch):
    profile, _ = _profile_with_marker(tmp_path, monkeypatch, "utilities")
    app = SimpleNamespace(state=SimpleNamespace(desktop_service_requests=object()))
    initialize_department_workpapers(app, profile)
    request = SimpleNamespace(app=SimpleNamespace(state=app.state))

    with pytest.raises(HTTPException) as caught:
        utilities_staff.get_repository(request)
    assert caught.value.status_code == 503
    assert caught.value.detail == app.state.desktop_department_unavailable["utilities"]
    assert library_staff.get_repository(request) is app.state.desktop_library
    assert elections_staff.get_repository(request) is app.state.desktop_elections
    assert safety_staff.get_repository(request) is app.state.desktop_safety
    spine_status.reset()


def test_department_staff_helpers_keep_default_detail_without_message():
    state = SimpleNamespace(
        desktop_utilities=None,
        desktop_library=None,
        desktop_elections=None,
        desktop_safety=None,
    )
    request = SimpleNamespace(app=SimpleNamespace(state=state))
    for helper, detail in (
        (utilities_staff.get_repository, "utilities unavailable"),
        (library_staff.get_repository, "library unavailable"),
        (elections_staff.get_repository, "elections unavailable"),
        (safety_staff.get_repository, "safety unavailable"),
    ):
        with pytest.raises(HTTPException) as caught:
            helper(request)
        assert caught.value.status_code == 503
        assert caught.value.detail == detail


@pytest.mark.parametrize(
    "module,department,path,attr,override_name,default_detail",
    [
        (
            utilities_staff,
            "utilities",
            "/desktop/v1/utilities/policies",
            "desktop_utilities",
            "current_principal",
            "utilities unavailable",
        ),
        (
            library_staff,
            "library",
            "/desktop/v1/library/items",
            "desktop_library",
            "current_actor",
            "library unavailable",
        ),
        (
            elections_staff,
            "elections",
            "/desktop/v1/elections/items",
            "desktop_elections",
            "current_actor",
            "elections unavailable",
        ),
        (
            safety_staff,
            "safety",
            "/desktop/v1/safety/items",
            "desktop_safety",
            "current_actor",
            "safety unavailable",
        ),
    ],
)
def test_unavailable_department_503_body_carries_code(
    module, department, path, attr, override_name, default_detail
):
    message = f"{department} records are stopped for a test."
    app = FastAPI()
    app.include_router(module.router)
    setattr(app.state, attr, None)
    app.state.desktop_department_unavailable = {department: message}
    principal = (
        UtilityPrincipal("actor", "Actor", roles=frozenset({"local-admin"}))
        if override_name == "current_principal"
        else SimpleNamespace(id="actor", full_name="Actor")
    )
    app.dependency_overrides[getattr(module, override_name)] = lambda: principal

    with TestClient(app) as client:
        response = client.get(path)

    assert response.status_code == 503
    assert response.json() == {
        "detail": message,
        "code": "department-store-unavailable",
        "department": department,
    }


@pytest.mark.parametrize(
    "module,department,path,attr,override_name,default_detail",
    [
        (
            utilities_staff,
            "utilities",
            "/desktop/v1/utilities/policies",
            "desktop_utilities",
            "current_principal",
            "utilities unavailable",
        ),
        (
            library_staff,
            "library",
            "/desktop/v1/library/items",
            "desktop_library",
            "current_actor",
            "library unavailable",
        ),
        (
            elections_staff,
            "elections",
            "/desktop/v1/elections/items",
            "desktop_elections",
            "current_actor",
            "elections unavailable",
        ),
        (
            safety_staff,
            "safety",
            "/desktop/v1/safety/items",
            "desktop_safety",
            "current_actor",
            "safety unavailable",
        ),
    ],
)
def test_plain_503_body_has_no_department_code(
    module, department, path, attr, override_name, default_detail
):
    app = FastAPI()
    app.include_router(module.router)
    setattr(app.state, attr, None)
    app.state.desktop_department_unavailable = {}
    principal = (
        UtilityPrincipal("actor", "Actor", roles=frozenset({"local-admin"}))
        if override_name == "current_principal"
        else SimpleNamespace(id="actor", full_name="Actor")
    )
    app.dependency_overrides[getattr(module, override_name)] = lambda: principal

    with TestClient(app) as client:
        response = client.get(path)

    assert response.status_code == 503
    assert response.json() == {"detail": default_detail}


def test_other_initialization_errors_still_propagate(tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "config").mkdir()
    monkeypatch.delenv("TOWNLIGHT_DATA_DIR", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv(spine_status.STRICT_ENV, raising=False)

    def failing_library_store(*args, **kwargs):
        raise RuntimeError("synthetic library failure")

    monkeypatch.setattr(
        department_workpapers, "open_library_store", failing_library_store
    )
    app = SimpleNamespace(
        state=SimpleNamespace(desktop_service_requests=object())
    )

    with pytest.raises(RuntimeError, match="synthetic library failure"):
        initialize_department_workpapers(app, profile)
    assert not hasattr(app.state, "desktop_department_unavailable")