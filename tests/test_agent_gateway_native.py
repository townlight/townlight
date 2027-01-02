# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Every agent tool against the whole app and a real, disposable PostgreSQL.

Run this file alone. Set ``TOWNLIGHT_AGENT_TEST_DATABASE`` to an empty database
on a server that has pgvector and PostGIS. The test runs the app's own
migrations first.
"""

import hashlib
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest

RUNTIME = Path(__file__).resolve().parents[1] / "desktop/runtime/python-services"
sys.path[:0] = [str(RUNTIME), str(RUNTIME / "tests")]
EMPTY = hashlib.sha256(b"").hexdigest()
MISSING = str(uuid4())


@pytest.fixture(scope="module")
def city(tmp_path_factory):
    url = os.getenv("TOWNLIGHT_AGENT_TEST_DATABASE")
    if not url:
        pytest.skip("Set TOWNLIGHT_AGENT_TEST_DATABASE to an empty, dedicated PostgreSQL database.")
    root = tmp_path_factory.mktemp("profile")
    with pytest.MonkeyPatch.context() as patch:
        for name, value in {
            "TESTING": "1", "DATABASE_URL": url, "TOWNLIGHT_PRODUCT_PROFILE": "inspections-preview",
            "TOWNLIGHT_PROFILE_ROOT": str(root), "TOWNLIGHT_DATA_DIR": str(root / "data"),
        }.items():
            patch.setenv(name, value)
        from fastapi.testclient import TestClient
        from test_agent_gateway import ADMIN, make_key, sign_in, turn_on
        from townlight_runtime import migrate, services
        from townlight_runtime.agent_tools import SCOPES

        (root / "config").mkdir()
        (root / "session-mac-secret.key").write_text("ab" * 32)
        (root / "config/first-admin.json").write_text(json.dumps({
            "email": ADMIN, "display_name": "Admin", "role": "local-admin", "passcode_hash": "x"}))
        (root / "config/staff-users.json").write_text("[]")
        migrate.upgrade_all()
        app = services.create_runtime_app(domain_enabled=True)
        with TestClient(app, base_url="http://127.0.0.1:15480", raise_server_exceptions=False) as client:
            client.admin, client.root = sign_in(root), root
            client.gateway = app.state.agent_gateway
            client.put("/api/v1/agent/policy", json={"rate_limit_per_minute": 600}, headers=client.admin)
            turn_on(client)
            client.token, client.key = make_key(client, *SCOPES, name="Test agent")
            yield client


def call(client, name, **arguments):
    from test_agent_gateway import rpc

    response = rpc(client, client.key, "tools/call", {"name": name, "arguments": arguments})
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    return result["isError"], result["content"][0]["text"]


def done(client, name, **arguments):
    failed, text = call(client, name, **arguments)
    assert not failed, f"{name}: {text}"
    return json.loads(text)


def person(client, method, path, data=None, expected=(200, 201)):
    response = client.request(method, "/desktop/v1" + path, json=data, headers=client.admin)
    assert response.status_code in expected, f"{path}: {response.text}"
    return response.json()


def agent_id(client):
    from townlight_runtime.records_import import stable_id

    return stable_id(client.root, "agent-user", client.token["id"])


def tables():
    """A fingerprint of every table, without the logs of who looked."""
    import sqlalchemy as sa

    engine = sa.create_engine(os.environ["DATABASE_URL"].replace("+asyncpg", "+psycopg2"))
    found = {}
    try:
        with engine.connect() as connection:
            names = connection.execute(sa.text(
                "SELECT schemaname, tablename FROM pg_tables "
                "WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")).all()
            for schema, table in names:
                if "audit" not in table:
                    found[f"{schema}.{table}"] = connection.scalar(sa.text(
                        f'SELECT md5(coalesce(string_agg(t::text, chr(10) ORDER BY t::text), \'\')) '
                        f'FROM "{schema}"."{table}" t'))
    finally:
        engine.dispose()
    return found


def sample(name, schema, definitions):
    """Make simple input that fits a tool's form."""
    if "$ref" in schema:
        schema = definitions[schema["$ref"].rsplit("/", 1)[1]]
    if "anyOf" in schema:
        return None
    if "enum" in schema:
        return schema["enum"][0]
    if schema.get("format") in {"date", "date-time"}:
        return {"date": "2027-02-01", "date-time": "2027-02-01T18:00:00Z"}[schema["format"]]
    kind = schema.get("type")
    if kind == "object":
        return {key: sample(key, schema["properties"][key], definitions) for key in schema.get("required", ())}
    if kind == "array":
        return [sample(name, schema["items"], definitions)] * schema.get("minItems", 0)
    if kind in {"integer", "number"}:
        return 1
    return False if kind == "boolean" else MISSING


def inputs(schema, known=None):
    return {name: (known or {}).get(name) or sample(name, schema["properties"][name], schema.get("$defs", {}))
            for name in schema.get("required", ())}


def test_every_listed_tool_is_in_the_app_and_answers(city):
    from test_agent_gateway import rpc
    from townlight_runtime.agent_tools import TOOLS

    tools = {tool["name"]: tool for tool in rpc(city, city.key, "tools/list").json()["result"]["tools"]}
    assert city.gateway.unavailable == []
    assert set(tools) == {tool.name for tool in TOOLS}

    for tool in TOOLS:
        failed, text = call(city, tool.name, **inputs(tools[tool.name]["inputSchema"]))
        # Strange input may be refused, but the tool must reach its route and not break it.
        assert not failed or "did not accept this (4" in text, f"{tool.name}: {text}"
        assert "(401)" not in text and "(403)" not in text, f"{tool.name}: {text}"


def test_records_draft_has_the_agent_as_author_and_waits_for_a_person(city):
    made = done(city, "records_create_request", requester="Ana", summary="Park budget", deadline="2027-02-01")
    request_id = made["id"]
    drafted = done(city, "records_draft_reply", request_id=request_id, responseDraft="Dear Ana",
                   expectedResponseSha256=EMPTY)
    assert drafted["request"]["status"] == "drafted"
    failed, text = call(city, "records_draft_reply", request_id=request_id, responseDraft="Again",
                        expectedResponseSha256=EMPTY)
    assert failed and "409" in text
    view = done(city, "records_get_request", request_id=request_id)
    assert view["response_draft"] == "Dear Ana" and not view["approval_notes"]
    import sqlalchemy as sa

    engine = sa.create_engine(os.environ["DATABASE_URL"].replace("+asyncpg", "+psycopg2"))
    try:
        with engine.connect() as connection:
            row = connection.execute(sa.text(
                "SELECT u.full_name, u.role, t.actor_id FROM request_timeline t JOIN users u ON u.id = t.actor_id "
                "WHERE t.request_id = :id AND t.event_type = 'response drafted'"), {"id": request_id}).one()
            assert row.full_name == "Test agent (agent)" and str(row.role).lower() == "staff"
            assert str(row.actor_id) == agent_id(city)
            assert connection.scalar(sa.text("SELECT count(*) FROM native_account_links WHERE user_id = :id"),
                                     {"id": agent_id(city)}) == 0
    finally:
        engine.dispose()


def test_the_examples_in_the_readme_work(city):
    """README.md and USER-MANUAL.md show these three calls."""
    meeting = done(city, "meetings_create_meeting", title="Synthetic documentation exercise",
                   scheduled_start="2027-11-05T18:00:00-07:00", location="Synthetic room", meeting_type="regular")
    assert done(city, "meetings_get", meeting_id=meeting["id"])["title"] == "Synthetic documentation exercise"
    assert "Synthetic documentation exercise" in json.dumps(done(city, "meetings_search"))


def test_minutes_never_say_that_a_person_wrote_the_agents_draft(city):
    meeting = done(city, "meetings_create_meeting", title="Council", location="Hall",
                   scheduled_start="2027-02-01T18:00:00Z")["id"]
    source = {"source_id": "s1", "label": "Notes", "text": "The mayor opened the meeting."}
    minutes = done(city, "meetings_draft_minutes", meeting_id=meeting, source_materials=[source],
                   sentences=[{"text": "The mayor opened the meeting.", "citations": ["s1"]}])
    assert minutes["provenance"]["model"] == "agent: Test agent"
    assert minutes["provenance"]["human_approver"].startswith("Waiting for a person")
    assert not minutes["adopted"] and not minutes["posted"] and minutes["decision_history"] == []
    failed, text = call(city, "meetings_draft_minutes", meeting_id=meeting, source_materials=[source],
                        sentences=[{"text": "No source.", "citations": []}])
    assert failed and "422" in text
    staff = person(city, "POST", f"/meetings/meetings/{meeting}/minutes/drafts",
                   {"source_materials": [source], "sentences": [{"text": "Typed."}]})
    assert staff["provenance"]["model"] == "manual"
    assert staff["decision_history"][0]["action"] == "minutes.human_draft"


def test_311_request_and_comment_are_saved_once_and_stay_inside(city):
    person(city, "POST", "/service-requests/categories",
           {"code": "road", "name": "Road", "department": "Works", "active": True})
    values = {"category": "road", "description": "Hole", "location": "Main St", "contact": {},
              "idempotency_key": "agent-1"}
    first, again = (done(city, "311_create_request", **values) for _ in range(2))
    assert first["id"] == again["id"]
    saved = done(city, "311_add_internal_comment", request_id=first["id"], expected_revision=first["revision"],
                 message="Crew saw it")
    assert "Crew saw it" in json.dumps(saved)
    listed = person(city, "GET", "/service-requests/assignees")
    assert agent_id(city) not in json.dumps(listed)
    assert agent_id(city) not in json.dumps(person(city, "GET", "/municipal-staff/grants/assignees"))


def test_other_drafts_are_saved_and_can_be_read_again(city):
    notice = {"title": "Hearing", "body": "Come", "notice_type": "hearing", "statutory_basis": "Code 1",
              "event_date": "2027-03-01", "lead_days": 10}
    saved = done(city, "notice_create", **notice)
    assert saved["state"] == "draft"
    revised = done(city, "notice_revise", notice_id=saved["notice_id"], sequence=saved["sequence"],
                   document={**notice, "title": "New hearing"})
    assert revised["state"] == "draft" and revised["document"]["title"] == "New hearing"
    article = done(city, "comms_create_article", title="News", body="Words", kind="announcement")
    assert "News" in json.dumps(done(city, "comms_get_article", article_id=article["id"]))
    event = done(city, "library_create_item", title="Story time", starts_at="2027-02-01T18:00:00+00:00",
                 location="Library", description="Books")
    assert "Story time" in json.dumps(done(city, "library_get_item", identifier=event["id"]))
    safety = done(city, "safety_create_item", kind="public_information", topic="Ice", facts=["Roads are icy."])
    assert "Ice" in json.dumps(done(city, "safety_get_item", identifier=safety["id"]))
    case = done(city, "inspections_create_case", title="Porch", property_reference="Lot 1",
                inspection_reference="i1", dataset_kind="fictional", inspector_notes="Loose step")
    assert done(city, "inspections_get_case", case_id=case["entity_id"])["payload"]["review_state"] == "draft"
    grant = done(city, "grants_create_case", title="Trees", funding_area="Parks", deadline="2027-04-01",
                 project_name="Trees", city_need="Shade")
    assert done(city, "grants_get", case_id=grant["id"])["stage"] == "draft"


def test_a_tool_that_looks_changes_no_saved_work(city):
    from townlight_runtime.agent_tools import READ, TOOLS

    meeting = done(city, "meetings_create_meeting", title="Board", location="Hall",
                   scheduled_start="2027-02-02T18:00:00Z")
    agenda = done(city, "meetings_create_agenda_item", title="Trees", department_name="Parks")
    notice = done(city, "notice_create", title="Sale", body="Come", notice_type="sale", statutory_basis="Code 2",
                  event_date="2027-03-01", lead_days=10)
    person(city, "POST", "/service-requests/categories",
           {"code": "tree", "name": "Tree", "department": "Parks", "active": True})
    service = done(city, "311_create_request", category="tree", description="Fell", location="Elm St", contact={},
                   idempotency_key="agent-2")
    article = done(city, "comms_create_article", title="Trees", body="Words", kind="faq")
    event = done(city, "library_create_item", title="Chess", starts_at="2027-02-01T18:00:00+00:00",
                 location="Library", description="Games")
    election = done(city, "elections_create_item", title="Voting", jurisdiction="City", election="2027",
                    description="Where to vote")
    safety = done(city, "safety_create_item", kind="public_information", topic="Heat", facts=["It is hot."])
    case = done(city, "inspections_create_case", title="Roof", property_reference="Lot 2",
                inspection_reference="i2", dataset_kind="fictional", inspector_notes="Leak")
    grant = done(city, "grants_create_case", title="Paths", funding_area="Parks", deadline="2027-04-01",
                 project_name="Paths", city_need="Walks")
    record = done(city, "records_create_request", requester="Bo", summary="Tree plan", deadline="2027-02-01")
    known = {
        "records": {"request_id": record["id"]}, "311": {"request_id": service["id"]},
        "meetings": {"meeting_id": meeting["id"], "item_id": agenda["id"]},
        "notice": {"notice_id": notice["notice_id"]}, "comms": {"article_id": article["id"]},
        "library": {"identifier": event["id"]}, "elections": {"identifier": election["id"]},
        "safety": {"identifier": safety["id"]}, "inspections": {"case_id": case["entity_id"]},
        "grants": {"case_id": grant["id"]},
    }
    before = tables()
    assert len(before) > 100
    answered = set()
    for tool in TOOLS:
        if tool.access == READ:
            schema = city.gateway._bound[tool.name].schema
            failed, _ = call(city, tool.name, **inputs(schema, known.get(tool.part)))
            if not failed:
                answered.add(tool.name)
    assert {"records_get_request", "311_get_request", "meetings_get_proceedings", "meetings_get_agenda_item",
            "notice_get", "comms_get_article", "library_get_item", "elections_get_item", "safety_get_item",
            "inspections_get_case", "grants_get"} <= answered
    after = tables()
    assert {name for name in before if before[name] != after.get(name)} == set()


def test_a_stopped_key_also_stops_its_account(city):
    import sqlalchemy as sa

    assert city.delete(f"/api/v1/agent/tokens/{city.token['id']}", headers=city.admin).status_code == 200
    engine = sa.create_engine(os.environ["DATABASE_URL"].replace("+asyncpg", "+psycopg2"))
    try:
        with engine.connect() as connection:
            assert connection.scalar(sa.text("SELECT is_active FROM users WHERE id = :id"),
                                     {"id": agent_id(city)}) is False
    finally:
        engine.dispose()
