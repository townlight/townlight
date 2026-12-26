# SPDX-License-Identifier: Apache-2.0
"""Safety D20 staff router: roles, draft/approve/publish/retract, audit, 503.

The tests use a real ``civicsafety.d20`` SQLite repository (made-up data only)
and override only the Records session, native actor lookup and the Records
audit writer.  The app's own role policy (``safety_staff.current_actor`` and
``staff_role_policy.SAFETY_ROLES``) is exercised directly.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

os.environ.setdefault("TESTING", "true")
os.environ.setdefault("JWT_SECRET", "fictional-safety-staff-secret")
os.environ.setdefault("TOWNLIGHT_JWT_SECRET", "fictional-safety-staff-secret")

import pytest
from civicsafety.d20 import SafetyD20SqliteRepository
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from townlight_records.database import get_async_session
from townlight_records.models.user import UserRole
from townlight_runtime import safety_staff
from townlight_runtime.safety_staff import current_actor

PRIVATE_NOTE = "PRIVATE-SAFETY-NOTES"
RETRACT_REASON = "Fictional error found during review."
FACTS = ["Fictional Main Street is closed for a made-up parade."]
STATISTICS = [{"label": "Fictional calls reviewed", "count": 4}]


class _FakeResult:
    def __init__(self, user):
        self.user = user

    def scalar_one_or_none(self):
        return self.user


class _FakeSession:
    def __init__(self, user):
        self.user = user
        self.queries = 0

    async def execute(self, _statement):
        self.queries += 1
        return _FakeResult(self.user)


def _actor(actor_id, name, role):
    return SimpleNamespace(
        id=actor_id,
        full_name=name,
        email=f"{name.lower().replace(' ', '.')}@city.example",
        role=role,
    )


@pytest.fixture
def safety(tmp_path, monkeypatch):
    recorded = []
    holder = {
        "role": "police-records-clerk",
        "actor": _actor(str(uuid4()), "Fictional Policy Clerk", "police-records-clerk"),
    }

    async def recorder(session, actor, module_id, action, resource_id, details):
        recorded.append(
            {
                "session": session,
                "actor": actor,
                "module_id": module_id,
                "action": action,
                "resource_id": None if resource_id is None else str(resource_id),
                "details": dict(details or {}),
            }
        )

    monkeypatch.setattr(safety_staff, "record_department_action", recorder)

    app = FastAPI()
    app.include_router(safety_staff.router)
    app.state.desktop_safety = SafetyD20SqliteRepository(tmp_path / "safety.sqlite3")
    app.state.desktop_enabled_modules = {"townlight_safety"}
    app.state.desktop_domain_enabled = True
    app.state.desktop_department_unavailable = {}

    async def fake_session():
        yield SimpleNamespace()

    async def fake_actor(request: Request):
        request.state.native_role = holder["role"]
        return holder["actor"]

    app.dependency_overrides[get_async_session] = fake_session
    app.dependency_overrides[safety_staff.current_actor] = fake_actor
    return SimpleNamespace(
        app=app,
        client=TestClient(app),
        recorded=recorded,
        holder=holder,
        tmp_path=tmp_path,
    )


def _set_actor(environment, actor_id, name, role):
    environment.holder["role"] = role
    environment.holder["actor"] = _actor(actor_id, name, role)


def _create(environment, payload):
    return environment.client.post("/desktop/v1/safety/items", json=payload)


def _audit_trail(environment, identifier):
    environment.holder["role"] = "police-records-clerk"
    response = environment.client.get(f"/desktop/v1/safety/items/{identifier}/audit")
    assert response.status_code == 200
    return response


def test_create_edit_list_get_public_information_and_hide_internal_notes(safety):
    created = _create(
        safety,
        {
            "kind": "public_information",
            "topic": "Fictional road closure notice",
            "facts": FACTS,
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert created.status_code == 200
    item = created.json()
    assert item["kind"] == "public_information"
    assert item["status"] == "draft"
    assert item["content"]["internal_notes"] == PRIVATE_NOTE
    assert "internal_notes" not in item["public"]
    identifier = item["id"]

    edited = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/revisions",
        json={
            "expected_revision": 1,
            "topic": "Fictional road closure notice, revised",
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert edited.status_code == 200
    assert edited.json()["revision"] == 2
    assert edited.json()["content"]["topic"] == "Fictional road closure notice, revised"

    listed = safety.client.get("/desktop/v1/safety/items")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [identifier]

    old = safety.client.get(
        f"/desktop/v1/safety/items/{identifier}", params={"revision": 1}
    )
    assert old.status_code == 200
    assert old.json()["revision"] == 1
    assert old.json()["content"]["topic"] == "Fictional road closure notice"

    actions = [(row["action"], row["resource_id"], sorted(row["details"])) for row in safety.recorded]
    assert actions == [
        ("save-safety-item", identifier, ["revision", "sha256"]),
        ("save-safety-item", identifier, ["previous_revision", "revision", "sha256"]),
    ]
    assert all(row["module_id"] == "townlight_safety" for row in safety.recorded)
    assert PRIVATE_NOTE not in repr([row["details"] for row in safety.recorded])


def test_training_record_and_aggregate_statistics_keep_private_fields_out_of_public(safety):
    training = _create(
        safety,
        {
            "kind": "training_record",
            "staff_id": "STAFF-FICTIONAL-1",
            "topics": ["Fictional de-escalation training"],
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert training.status_code == 200
    training_public = training.json()["public"]
    assert training_public["excludes_cji"] is True
    assert training_public["topics"] == ["Fictional de-escalation training"]
    assert "staff_id" not in training_public
    assert "internal_notes" not in training_public

    stats = _create(
        safety,
        {
            "kind": "aggregate_statistics",
            "statistics": STATISTICS,
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert stats.status_code == 200
    stats_public = stats.json()["public"]
    assert stats_public["aggregate_only"] is True
    assert stats_public["cji_excluded"] is True
    assert stats_public["statistics"] == STATISTICS
    assert "internal_notes" not in stats_public


def test_cji_like_training_and_statistics_are_refused_without_audit_rows(safety):
    refused_payloads = [
        {
            "kind": "training_record",
            "staff_id": "STAFF-FICTIONAL-1",
            "topics": ["Fictional criminal-history note"],
        },
        {
            "kind": "training_record",
            "staff_id": "STAFF-FICTIONAL-1",
            "topics": ["Fictional case identifier ABC-123"],
        },
        {
            "kind": "aggregate_statistics",
            "statistics": [{"label": "Fictional criminal-history checks", "count": 2}],
        },
        {
            "kind": "aggregate_statistics",
            "statistics": [{"label": "Case 2026-0142 arrests", "count": 2}],
        },
    ]
    for payload in refused_payloads:
        response = _create(safety, payload)
        assert response.status_code == 422
        assert response.json()["detail"].startswith("CJI is excluded:")
        assert "criminal-justice-information-like" in response.json()["detail"]
    assert safety.client.get("/desktop/v1/safety/items").json() == []
    assert safety.recorded == []

    training = _create(
        safety,
        {
            "kind": "training_record",
            "staff_id": "STAFF-FICTIONAL-1",
            "topics": ["Fictional de-escalation training"],
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert training.status_code == 200
    training_id = training.json()["id"]
    stats = _create(
        safety,
        {
            "kind": "aggregate_statistics",
            "statistics": STATISTICS,
            "internal_notes": PRIVATE_NOTE,
        },
    )
    assert stats.status_code == 200
    stats_id = stats.json()["id"]
    assert len(safety.recorded) == 2

    refused_topic_edit = safety.client.post(
        f"/desktop/v1/safety/items/{training_id}/revisions",
        json={"expected_revision": 1, "topics": ["Fictional criminal-history note"]},
    )
    assert refused_topic_edit.status_code == 422
    assert refused_topic_edit.json()["detail"].startswith("CJI is excluded:")
    assert "training record topic 1" in refused_topic_edit.json()["detail"]

    refused_label_edit = safety.client.post(
        f"/desktop/v1/safety/items/{stats_id}/revisions",
        json={
            "expected_revision": 1,
            "statistics": [{"label": "Fictional case identifier ABC-123", "count": 3}],
        },
    )
    assert refused_label_edit.status_code == 422
    assert refused_label_edit.json()["detail"].startswith("CJI is excluded:")
    assert "aggregate statistic label 1" in refused_label_edit.json()["detail"]

    assert safety.client.get(
        f"/desktop/v1/safety/items/{training_id}"
    ).json()["revision"] == 1
    assert safety.client.get(
        f"/desktop/v1/safety/items/{stats_id}"
    ).json()["revision"] == 1
    assert len(safety.recorded) == 2
    assert [row["action"] for row in safety.recorded] == [
        "save-safety-item",
        "save-safety-item",
    ]


def test_self_approval_is_refused_and_a_different_approver_can_approve(safety):
    author_id = str(uuid4())
    _set_actor(safety, author_id, "Fictional Author Clerk", "police-records-clerk")
    created = _create(
        safety,
        {
            "kind": "public_information",
            "topic": "Fictional leaf collection schedule",
            "facts": FACTS,
        },
    )
    assert created.status_code == 200
    item = created.json()
    payload = {
        "expected_revision": item["revision"],
        "expected_sha256": item["sha256"],
        "confirm": True,
    }

    self_approval = safety.client.post(
        f"/desktop/v1/safety/items/{item['id']}/approval", json=payload
    )
    assert self_approval.status_code == 409
    assert "self-approval" in self_approval.json()["detail"].lower()

    approver_id = str(uuid4())
    _set_actor(safety, approver_id, "Fictional Approver Clerk", "police-records-clerk")
    approved = safety.client.post(
        f"/desktop/v1/safety/items/{item['id']}/approval", json=payload
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert safety.recorded[-1]["action"] == "approve-safety-item"
    assert "save-safety-item" == safety.recorded[0]["action"]


def test_publish_requires_approver_and_publish_then_source_retract_flow(safety):
    author_id = str(uuid4())
    _set_actor(safety, author_id, "Fictional Author Clerk", "police-records-clerk")
    created = _create(
        safety,
        {
            "kind": "public_information",
            "topic": "Fictional hydrant flushing notice",
            "facts": FACTS,
            "internal_notes": PRIVATE_NOTE,
        },
    )
    item = created.json()
    identifier = item["id"]

    # A city-staff account cannot approve or publish.
    staff_id = str(uuid4())
    _set_actor(safety, staff_id, "Fictional City Staff", "city-staff")
    refused = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/approval",
        json={
            "expected_revision": item["revision"],
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    )
    assert refused.status_code == 403

    # Publishing before approval is a conflict.
    approver_id = str(uuid4())
    _set_actor(safety, approver_id, "Fictional Approver Clerk", "police-records-clerk")
    before_approval = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/publish",
        json={
            "expected_revision": item["revision"],
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    )
    assert before_approval.status_code == 409

    approved = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/approval",
        json={
            "expected_revision": item["revision"],
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    )
    assert approved.status_code == 200

    _set_actor(safety, staff_id, "Fictional City Staff", "city-staff")
    staff_publish = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/publish",
        json={
            "expected_revision": item["revision"],
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    )
    assert staff_publish.status_code == 403

    _set_actor(safety, approver_id, "Fictional Approver Clerk", "police-records-clerk")
    published = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/publish",
        json={
            "expected_revision": item["revision"],
            "expected_sha256": item["sha256"],
            "confirm": True,
            "target_kind": "public_release",
        },
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"
    assert published.json()["release"]["revision"] == item["revision"]

    source = safety.client.get(
        f"/desktop/v1/safety/items/{identifier}/source",
        params={"revision": item["revision"]},
    )
    assert source.status_code == 200
    snapshot = source.json()
    assert snapshot["revision"] == item["revision"]
    assert snapshot["content"]["topic"] == "Fictional hydrant flushing notice"
    assert "internal_notes" not in snapshot["content"]
    assert PRIVATE_NOTE not in source.text
    assert snapshot["published"]["target_kind"] == "public_release"

    retracted = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/retraction",
        json={"revision": item["revision"], "reason": RETRACT_REASON},
    )
    assert retracted.status_code == 200
    assert retracted.json()["status"] == "retracted"

    gone = safety.client.get(f"/desktop/v1/safety/items/{identifier}/source")
    assert gone.status_code == 404

    again = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/retraction",
        json={"revision": item["revision"], "reason": RETRACT_REASON},
    )
    assert again.status_code == 409

    retract_row = next(row for row in safety.recorded if row["action"] == "retract-safety-item")
    assert sorted(retract_row["details"]) == ["revision", "sha256"]
    assert retract_row["details"]["revision"] == item["revision"]
    assert RETRACT_REASON not in repr(retract_row["details"])
    assert PRIVATE_NOTE not in repr([row["details"] for row in safety.recorded])


def test_edit_after_publish_keeps_published_source_revision(safety):
    author_id = str(uuid4())
    _set_actor(safety, author_id, "Fictional Author Clerk", "police-records-clerk")
    item = _create(
        safety,
        {"kind": "public_information", "topic": "Fictional park hours", "facts": FACTS},
    ).json()
    identifier = item["id"]
    approver_id = str(uuid4())
    _set_actor(safety, approver_id, "Fictional Approver Clerk", "police-records-clerk")
    assert safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/approval",
        json={
            "expected_revision": 1,
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    ).status_code == 200
    published = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/publish",
        json={
            "expected_revision": 1,
            "expected_sha256": item["sha256"],
            "confirm": True,
        },
    )
    assert published.status_code == 200

    edited = safety.client.post(
        f"/desktop/v1/safety/items/{identifier}/revisions",
        json={"expected_revision": 1, "topic": "Fictional park hours update"},
    )
    assert edited.status_code == 200
    assert edited.json()["revision"] == 2
    assert edited.json()["status"] == "draft"

    source = safety.client.get(f"/desktop/v1/safety/items/{identifier}/source")
    assert source.status_code == 200
    assert source.json()["revision"] == 1
    assert source.json()["content"]["topic"] == "Fictional park hours"


def test_audit_trail_and_chain_verify_for_staff_and_read_only_auditor(safety):
    author_id = str(uuid4())
    _set_actor(safety, author_id, "Fictional Author Clerk", "police-records-clerk")
    identifier = _create(
        safety,
        {"kind": "aggregate_statistics", "statistics": STATISTICS},
    ).json()["id"]

    trail = _audit_trail(safety, identifier)
    assert trail.json() and all(
        row["subject"]["subject_id"] == identifier for row in trail.json()
    )

    verified = safety.client.get("/desktop/v1/safety/audit/verify")
    assert verified.status_code == 200
    assert verified.json() == {"valid": True, "events": len(trail.json())}

    auditor_id = str(uuid4())
    _set_actor(safety, auditor_id, "Fictional Auditor", "read-only-auditor")
    assert safety.client.get(f"/desktop/v1/safety/items/{identifier}/audit").status_code == 200
    auditor_verify = safety.client.get("/desktop/v1/safety/audit/verify")
    assert auditor_verify.status_code == 200
    assert auditor_verify.json()["valid"] is True

    # Audit-only accounts cannot list or read staff workpapers.
    assert safety.client.get("/desktop/v1/safety/items").status_code == 403
    assert safety.client.get(f"/desktop/v1/safety/items/{identifier}").status_code == 403


def test_city_staff_can_create_but_a_disallowed_role_is_denied(safety):
    staff_id = str(uuid4())
    _set_actor(safety, staff_id, "Fictional City Staff", "city-staff")
    created = _create(
        safety,
        {"kind": "aggregate_statistics", "statistics": STATISTICS},
    )
    assert created.status_code == 200

    _set_actor(safety, str(uuid4()), "Fictional Clerk", "clerk")
    denied = safety.client.get("/desktop/v1/safety/items")
    assert denied.status_code == 403


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "unknown_kind", "topic": "X", "facts": ["Y"]},
        {"kind": "public_information", "topic": "X", "facts": ["Y"], "extra": "nope"},
        {"kind": "public_information", "topic": "X"},
        {"kind": "aggregate_statistics", "statistics": [{"label": "X", "count": -1}]},
        {"kind": "aggregate_statistics", "statistics": [{"label": "X", "count": True}]},
        {"kind": "training_record", "staff_id": "S1", "topics": []},
    ],
)
def test_invalid_create_payloads_are_rejected(safety, payload):
    response = _create(safety, payload)
    assert response.status_code in (422,)
    assert not safety.recorded


def test_invalid_approval_payloads_are_rejected(safety):
    identifier = uuid4()
    base = {"expected_revision": 1, "expected_sha256": "a" * 64, "confirm": True}
    for change in (
        {"confirm": False},
        {"expected_revision": 0},
        {"expected_sha256": "A" * 64},
        {"expected_sha256": "a" * 63},
        {"extra": 1},
    ):
        payload = {**base, **change}
        response = safety.client.post(
            f"/desktop/v1/safety/items/{identifier}/approval", json=payload
        )
        assert response.status_code == 422


def test_unavailable_store_returns_503_with_department_code_and_plain_body(safety):
    message = "Safety records are stopped for a test."
    safety.app.state.desktop_safety = None
    safety.app.state.desktop_department_unavailable = {"safety": message}
    response = safety.client.get("/desktop/v1/safety/items")
    assert response.status_code == 503
    assert response.json() == {
        "detail": message,
        "code": "department-store-unavailable",
        "department": "safety",
    }

    safety.app.state.desktop_department_unavailable = {}
    plain = safety.client.get("/desktop/v1/safety/items")
    assert plain.status_code == 503
    assert plain.json() == {"detail": "safety unavailable"}


# ---------------------------------------------------------------------------
# current_actor: native identity mapping and role gating without Core edits
# ---------------------------------------------------------------------------


def _native_principal(role, email="fictional@city.example"):
    return SimpleNamespace(email=email, display_name="Fictional Account", role=role)


def _actor_request(**state_overrides):
    state = SimpleNamespace(
        desktop_profile_root=Path("unused-profile-root"),
        desktop_enabled_modules={"townlight_safety"},
        desktop_domain_enabled=True,
    )
    for key, value in state_overrides.items():
        setattr(state, key, value)
    return SimpleNamespace(app=SimpleNamespace(state=state), state=SimpleNamespace())


def _run_actor(request, session):
    return asyncio.run(current_actor(request, session, None))


def test_current_actor_accepts_allowed_native_roles(monkeypatch):
    user = SimpleNamespace(
        id=uuid4(),
        email="fictional@city.example",
        full_name="Fictional Account",
        role=UserRole.STAFF,
        is_active=True,
        must_change_password=False,
    )
    for role in ("city-staff", "police-records-clerk", "read-only-auditor"):
        monkeypatch.setattr(
            safety_staff,
            "validate_native_session",
            lambda proof, profile_root, role=role: _native_principal(role),
        )
        request = _actor_request()
        result = _run_actor(request, _FakeSession(user))
        assert result is user
        assert request.state.native_actor_id == user.id
        assert request.state.native_role == role


def test_current_actor_maps_local_admin_to_admin_user(monkeypatch):
    admin = SimpleNamespace(
        id=uuid4(),
        email="fictional@city.example",
        full_name="Fictional Admin",
        role=UserRole.ADMIN,
        is_active=True,
        must_change_password=False,
    )
    monkeypatch.setattr(
        safety_staff,
        "validate_native_session",
        lambda proof, profile_root: _native_principal("local-admin"),
    )
    request = _actor_request()
    assert _run_actor(request, _FakeSession(admin)) is admin
    assert request.state.native_role == "local-admin"

    staff_role_user = SimpleNamespace(
        id=uuid4(),
        email="fictional@city.example",
        full_name="Fictional Account",
        role=UserRole.STAFF,
        is_active=True,
        must_change_password=False,
    )
    with pytest.raises(HTTPException) as caught:
        _run_actor(_actor_request(), _FakeSession(staff_role_user))
    assert caught.value.status_code == 403


@pytest.mark.parametrize(
    "role", ["clerk", "records-staff", "utilities-clerk", "unknown", ""]
)
def test_current_actor_denies_roles_outside_the_safety_policy(monkeypatch, role):
    monkeypatch.setattr(
        safety_staff,
        "validate_native_session",
        lambda proof, profile_root, role=role: _native_principal(role),
    )
    with pytest.raises(HTTPException) as caught:
        _run_actor(_actor_request(), _FakeSession(None))
    assert caught.value.status_code == 403


def test_current_actor_requires_enabled_module_domain_and_mapped_user(monkeypatch):
    user = SimpleNamespace(
        id=uuid4(),
        email="fictional@city.example",
        full_name="Fictional Account",
        role=UserRole.STAFF,
        is_active=True,
        must_change_password=False,
    )
    monkeypatch.setattr(
        safety_staff,
        "validate_native_session",
        lambda proof, profile_root: _native_principal("police-records-clerk"),
    )
    with pytest.raises(HTTPException) as disabled_module:
        _run_actor(_actor_request(desktop_enabled_modules=set()), _FakeSession(user))
    assert disabled_module.value.status_code == 403

    with pytest.raises(HTTPException) as domain:
        _run_actor(_actor_request(desktop_domain_enabled=False), _FakeSession(user))
    assert domain.value.status_code == 503

    with pytest.raises(HTTPException) as unmapped:
        _run_actor(_actor_request(), _FakeSession(None))
    assert unmapped.value.status_code == 403

    disabled_user = SimpleNamespace(
        id=uuid4(),
        email="fictional@city.example",
        full_name="Fictional Account",
        role=UserRole.STAFF,
        is_active=False,
        must_change_password=False,
    )
    with pytest.raises(HTTPException) as inactive:
        _run_actor(_actor_request(), _FakeSession(disabled_user))
    assert inactive.value.status_code == 403


def test_current_actor_requires_a_valid_native_proof(monkeypatch):
    def deny(_proof, profile_root):
        raise PermissionError("Sign in with an authorized Townlight desktop account.")

    monkeypatch.setattr(safety_staff, "validate_native_session", deny)
    with pytest.raises(HTTPException) as caught:
        _run_actor(_actor_request(), _FakeSession(None))
    assert caught.value.status_code == 401
