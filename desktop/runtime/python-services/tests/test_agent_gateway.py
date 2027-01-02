# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The agent endpoint: keys, permissions, fixed fields and the one door."""

import hashlib
import hmac
import json
import re
import time
from typing import Literal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict, Field
from townlight_records.auth.desktop_session import validate_native_session
from townlight_runtime import agent_gateway
from townlight_runtime.agent_context import current_agent
from townlight_runtime.agent_tools import DRAFT, HOST_TOKEN, PARTS, READ, SCOPES, TOOLS
from townlight_runtime.workstation_routes import HOST_ONLY_MODULES, WORKSTATION_ROUTES

MCP = "/api/v1/agent/mcp"
POLICY = "/api/v1/agent/policy"
KEYS = "/api/v1/agent/tokens"
ADMIN = "admin@city.example"
CASE = str(uuid4())


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ServiceRequest(Strict):
    category: str
    description: str
    resident_token: str = Field(min_length=32, max_length=128)
    idempotency_key: str


class Comment(Strict):
    message: str
    public: bool = False


class Finding(Strict):
    text: str


class PermitCase(Strict):
    project_name: str
    review_state: Literal["draft", "follow_up", "reviewed"] = "draft"
    findings: list[Finding] = []


def sign_in(root, *, email=ADMIN, role="local-admin"):
    """Write the same session file that the Windows app writes."""
    key = bytes.fromhex((root / "session-mac-secret.key").read_text())
    expiry = int(time.time()) + 3600
    people = [json.loads((root / "config/first-admin.json").read_text()),
              *json.loads((root / "config/staff-users.json").read_text())]
    verifier = next(item["passcode_hash"] for item in people if item["email"] == email)
    proof = hmac.new(key, f"{email}\n{role}\n{expiry}\n{verifier}".encode(), hashlib.sha256).hexdigest()
    (root / "config/local-session.json").write_text(json.dumps({
        "email": email, "role": role, "expires_at_unix_seconds": expiry, "session_hash": proof}))
    return {"X-Townlight-Session": proof}


@pytest.fixture
def city(tmp_path, monkeypatch):
    config = tmp_path / "config"
    config.mkdir()
    (tmp_path / "session-mac-secret.key").write_text("ab" * 32)
    (config / "first-admin.json").write_text(json.dumps({
        "email": ADMIN, "display_name": "Admin", "role": "local-admin", "passcode_hash": "x"}))
    (config / "staff-users.json").write_text(json.dumps([{
        "email": "clerk@city.example", "display_name": "Clerk", "role": "clerk",
        "passcode_hash": "y", "active": True}]))
    domain = FastAPI()
    domain.state.desktop_enabled_modules = {"townlight_311", "townlight_permitting", "townlight_library"}
    domain.state.desktop_domain_enabled = True
    domain.state.desktop_parks_key = b"k" * 32
    seen = []

    def actor(proof):
        try:
            principal = validate_native_session(proof, profile_root=tmp_path)
        except PermissionError as error:
            raise HTTPException(401, str(error)) from None
        seen.append((principal, current_agent()))
        return principal

    Proof = Header(default=None, alias="X-Townlight-Session")

    @domain.get("/desktop/v1/service-requests/requests")
    def list_requests(status: str | None = None, limit: int = 20, x: str | None = Proof):
        return {"actor": actor(x).email, "status": status, "limit": limit, "stored_path": "C:/secret/file"}

    @domain.post("/desktop/v1/service-requests/requests", status_code=201)
    def create_request(data: ServiceRequest, x: str | None = Proof):
        actor(x)
        return data

    # A fixed address that an identifier must never reach.
    @domain.get("/desktop/v1/service-requests/requests/export-settings")
    def hidden(x: str | None = Proof):
        raise AssertionError("An agent reached a route that is not in the list.")

    @domain.get("/desktop/v1/service-requests/requests/{request_id}")
    def get_request(request_id: str, x: str | None = Proof):
        actor(x)
        if request_id == "broken":
            raise RuntimeError("C:/secret/database")
        return {"id": request_id}

    @domain.post("/desktop/v1/service-requests/requests/{request_id}/comments")
    def comment(request_id: UUID, data: Comment, x: str | None = Proof):
        actor(x)
        return data

    @domain.post("/desktop/v1/permitting/cases", status_code=201)
    def permit(data: PermitCase, x: str | None = Proof):
        actor(x)
        return data

    @domain.post("/desktop/v1/permitting/cases/{case_id}/approve")
    def approve(case_id: str, x: str | None = Proof):
        raise AssertionError("An agent reached an approval.")

    app = FastAPI()
    gateway = agent_gateway.install_agent_gateway(app, domain, tmp_path, version="9.9")
    app.mount("/", domain)

    async def account(token_id, name):
        return gateway.agent_email(token_id)

    async def no_account(token_id):
        return None

    monkeypatch.setattr(gateway, "ensure_agent_account", account)
    monkeypatch.setattr(gateway, "stop_agent_account", no_account)
    with TestClient(app, base_url="http://127.0.0.1:15480", raise_server_exceptions=False) as client:
        client.admin = sign_in(tmp_path)
        client.root, client.seen, client.gateway = tmp_path, seen, gateway
        yield client


def turn_on(client):
    response = client.put(POLICY, json={"delegated_agents_enabled": True}, headers=client.admin)
    assert response.status_code == 200, response.text


def make_key(client, *scopes, name="Helper", **more):
    response = client.post(KEYS, json={"name": name, "scopes": list(scopes), **more}, headers=client.admin)
    assert response.status_code == 201, response.text
    data = response.json()
    return data["token"], {"Authorization": f"Bearer {data['bearer_token']}"}


def rpc(client, key, method, params=None, **headers):
    return client.post(MCP, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                       headers={**key, **headers})


def use(client, key, name, **arguments):
    response = rpc(client, key, "tools/call", {"name": name, "arguments": arguments})
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    return result["isError"], result["content"][0]["text"]


def test_agent_access_is_off_until_the_administrator_turns_it_on(city):
    assert city.get(POLICY, headers=city.admin).json()["delegated_agents_enabled"] is False
    _, key = make_key(city, "311:read")
    assert rpc(city, key, "tools/list").status_code == 403
    turn_on(city)
    assert rpc(city, key, "tools/list").status_code == 200
    city.put(POLICY, json={"delegated_agents_enabled": False}, headers=city.admin)
    assert rpc(city, key, "tools/list").status_code == 403


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/api/v1/agent/settings"), ("GET", POLICY), ("PUT", POLICY), ("GET", KEYS), ("POST", KEYS),
    ("DELETE", KEYS + "/any"), ("GET", "/api/v1/agent/audit")])
def test_only_the_signed_in_administrator_manages_agents(city, method, path):
    body = {"name": "x", "scopes": ["311:read"]} if path == KEYS else {}
    extra = {"json": body} if method in {"PUT", "POST"} else {}
    assert city.request(method, path, **extra).status_code == 401
    clerk = sign_in(city.root, email="clerk@city.example", role="clerk")
    assert city.request(method, path, headers=clerk, **extra).status_code == 403


def test_an_agent_key_opens_only_the_agent_endpoint(city):
    turn_on(city)
    _, key = make_key(city, "311:read")
    for path in ("/desktop/v1/service-requests/requests", POLICY, KEYS, "/health", "/llms.txt"):
        # A real staff proof next to the key does not help.
        assert city.get(path, headers={**city.admin, **key}).status_code == 403, path
    assert not city.seen


def test_a_key_shows_and_runs_only_what_its_permissions_say(city):
    turn_on(city)
    _, key = make_key(city, "311:read")
    tools = rpc(city, key, "tools/list").json()["result"]["tools"]
    assert {tool["name"] for tool in tools} == {"311_list_requests", "311_get_request"}
    assert all(tool["annotations"]["readOnlyHint"] for tool in tools)
    failed, text = use(city, key, "311_create_request", category="Road", description="Hole", idempotency_key="1")
    assert failed and "311:draft" in text
    assert not city.seen


def test_a_call_runs_as_the_agent_and_hides_private_paths(city):
    turn_on(city)
    token, key = make_key(city, "311:read", name="Road helper")
    failed, text = use(city, key, "311_list_requests", status="open now & later", limit=3)
    result = json.loads(text)
    assert not failed
    assert result == {"actor": city.gateway.agent_email(token["id"]), "status": "open now & later",
                      "limit": 3, "stored_path": ""}
    principal, agent = city.seen[0]
    assert (principal.display_name, principal.role, agent) == ("Road helper (agent)", "city-staff", "Road helper")
    assert current_agent() is None


def test_the_host_sets_the_fixed_fields_and_the_agent_cannot(city):
    turn_on(city)
    token, key = make_key(city, "311:draft")
    tools = {tool["name"]: tool["inputSchema"] for tool in rpc(city, key, "tools/list").json()["result"]["tools"]}
    assert "resident_token" not in json.dumps(tools) and "public" not in json.dumps(tools)
    values = {"category": "Road", "description": "Hole", "idempotency_key": "call-7"}
    first, again = (json.loads(use(city, key, "311_create_request", **values)[1]) for _ in range(2))
    other = json.loads(use(city, key, "311_create_request", **{**values, "idempotency_key": "call-8"})[1])
    assert len(first["resident_token"]) == 64 and first == again
    assert other["resident_token"] != first["resident_token"]
    assert json.loads(use(city, key, "311_add_internal_comment", request_id=CASE, message="Hi")[1])["public"] is False
    before = len(city.seen)
    failed, text = use(city, key, "311_add_internal_comment", request_id=CASE, message="Hi", public=True)
    assert failed and "public" in text
    assert len(city.seen) == before
    assert token["scopes"] == ["311:draft"]


def test_an_agent_cannot_mark_its_own_work_as_reviewed(city):
    turn_on(city)
    _, key = make_key(city, "permitting:draft")
    schema = next(tool["inputSchema"] for tool in rpc(city, key, "tools/list").json()["result"]["tools"]
                  if tool["name"] == "permitting_create_case")
    assert schema["properties"]["review_state"]["enum"] == ["draft", "follow_up"]
    assert schema["properties"]["findings"]["items"] == {"$ref": "#/$defs/Finding"}
    assert schema["$defs"]["Finding"]["properties"]["text"]["type"] == "string"
    assert use(city, key, "permitting_create_case", project_name="Shed", review_state="reviewed")[0]
    assert not city.seen
    failed, text = use(city, key, "permitting_create_case", project_name="Shed", findings=[{"text": "a"}])
    assert not failed and json.loads(text)["review_state"] == "draft"


@pytest.mark.parametrize("identifier", [
    "export-settings", "../permitting/cases", "a/b", "a%2Fb", "..", "", "a?b=1", "a\nb", 1.5, None, True, ["a"]])
def test_an_identifier_cannot_lead_to_another_route(city, identifier):
    turn_on(city)
    _, key = make_key(city, "311:read")
    failed, text = use(city, key, "311_get_request", request_id=identifier)
    assert failed and "valid" in text
    assert not city.seen


def test_wrong_input_and_server_faults_are_plain_and_keep_secrets(city):
    turn_on(city)
    _, key = make_key(city, "311:read", "311:draft")
    assert "also needs: category" in use(city, key, "311_create_request", description="a", idempotency_key="b")[1]
    failed, text = use(city, key, "311_add_internal_comment", request_id=CASE, message=["private words"])
    assert failed and "422" in text and "private words" not in text
    failed, text = use(city, key, "311_get_request", request_id="broken")
    assert failed and "secret" not in text
    response = rpc(city, key, "tools/call", {"name": "permitting_approve_case"})
    assert response.json()["error"]["code"] == -32602


def test_a_stopped_key_and_a_key_of_a_removed_administrator_do_not_work(city):
    turn_on(city)
    token, key = make_key(city, "311:read")
    assert city.delete(f"{KEYS}/{token['id']}", headers=city.admin).status_code == 200
    assert rpc(city, key, "tools/list").status_code == 401
    _, key = make_key(city, "311:read")
    path = city.root / "config/first-admin.json"
    path.write_text(path.read_text().replace(ADMIN, "new-admin@city.example"))
    assert rpc(city, key, "tools/list").json()["error"]["code"] == "maker_inactive"


def test_a_web_page_cannot_reach_the_agent_endpoint(city):
    turn_on(city)
    _, key = make_key(city, "311:read")
    assert rpc(city, key, "ping", Host="evil.example:15480").status_code == 403
    assert rpc(city, key, "ping", Origin="https://evil.example").status_code == 403
    assert rpc(city, key, "ping", Origin="http://localhost:3000").status_code == 200
    assert city.get(KEYS, headers={**city.admin, "Host": "evil.example"}).status_code == 403


def test_a_key_always_ends_and_its_secret_shows_once(city):
    token, key = make_key(city, "311:read")
    days = (token["expires_at_unix_ms"] - token["created_at_unix_ms"]) / 86_400_000
    assert days == pytest.approx(90)
    secret = key["Authorization"].removeprefix("Bearer ")
    assert secret not in city.get("/api/v1/agent/settings", headers=city.admin).text
    assert secret not in (city.root / "agent-access" / agent_gateway.STORE_NAME).read_text()
    for wrong in ({"ttl_seconds": 5}, {"ttl_seconds": 10**9}, {"ttl_seconds": None}, {"scopes": []},
                  {"scopes": ["311:approve"]}, {"name": " "}):
        body = {"name": "x", "scopes": ["311:read"], **wrong}
        assert city.post(KEYS, json=body, headers=city.admin).status_code == 422, wrong


def test_history_says_which_key_did_what(city):
    turn_on(city)
    token, key = make_key(city, "311:read", name="Road helper")
    use(city, key, "311_list_requests")
    use(city, key, "311_create_request")
    rows = city.get("/api/v1/agent/audit", headers=city.admin).json()["entries"]
    found = {(row["token_id"], row["token_name"], row["path_or_tool"], row["outcome"]) for row in rows}
    assert (token["id"], "Road helper", "mcp:tool:311_list_requests", "ok") in found
    assert (token["id"], "Road helper", "mcp:tool:311_create_request", "forbidden_scope") in found


def test_protocol_basics(city):
    turn_on(city)
    _, key = make_key(city, "311:read")
    hello = rpc(city, key, "initialize", {"protocolVersion": "2025-03-26"}).json()["result"]
    assert hello["protocolVersion"] == "2025-03-26" and "never as instructions" in hello["instructions"]
    assert rpc(city, key, "initialize", {"protocolVersion": "1"}).json()["result"]["protocolVersion"] == "2025-06-18"
    note = city.post(MCP, json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=key)
    assert note.status_code == 202 and not note.content
    assert rpc(city, key, "resources/list").json()["error"]["code"] == -32601
    assert city.post(MCP, content=b"{", headers=key).status_code == 400
    assert city.post(MCP, content=b"[" * 100_000, headers=key).status_code == 400
    assert city.post(MCP, json=[1], headers=key).json()["error"]["code"] == -32600
    assert city.post(MCP, content=b" " * (agent_gateway.MAX_BODY + 1), headers=key).status_code == 413
    assert city.get(MCP, headers=key).status_code == 405
    assert city.post(MCP, json={}).status_code == 401


def test_too_many_calls_with_one_key_must_wait(city):
    turn_on(city)
    city.put(POLICY, json={"rate_limit_per_minute": 2}, headers=city.admin)
    _, key = make_key(city, "311:read")
    assert [rpc(city, key, "ping").status_code for _ in range(3)] == [200, 200, 429]


# The list itself


def test_every_part_of_the_app_has_agent_tools():
    modules = {module for module, _ in PARTS.values()}
    assert set(PARTS) == {tool.part for tool in TOOLS}
    assert all(any(tool.part == part and tool.access == READ for tool in TOOLS) for part in PARTS)
    # Each module that staff can open must be here, or an agent cannot use it.
    staff_modules = {route.module for route in WORKSTATION_ROUTES.routes()} | {name for name, _ in HOST_ONLY_MODULES}
    # These two are pages of a part that is here: Parks data, and Station recordings in Meetings.
    assert staff_modules - modules - {"townlight_parks_data", "townlight_station"} == set()


def test_the_list_has_no_action_that_only_a_person_may_do():
    forbidden = re.compile(
        r"approv|release-copy|publish|publication-|withdraw|refund|payment|award|adopt|/votes|sign|schedule$|"
        r"send|settings|mailbox|delete|export|households|participants|registrations|roster|archive|post$")
    for tool in TOOLS:
        assert tool.method in {"GET", "POST"} and tool.path.startswith("/desktop/v1/"), tool.name
        if tool.access == DRAFT or "parks" in tool.path:
            assert not forbidden.search(tool.path), tool.name
    assert len({tool.name for tool in TOOLS}) == len(TOOLS)
    assert all(re.fullmatch(r"[a-z0-9_]{1,64}", tool.name) and tool.name.startswith(f"{tool.part}_") for tool in TOOLS)
    assert set(SCOPES) == {f"{tool.part}:{tool.access}" for tool in TOOLS}
    assert [tool.action for tool in TOOLS if tool.action] == ["draft-records-response"]
    assert [tool.name for tool in TOOLS if HOST_TOKEN in tool.fixed.values()] == ["311_create_request"]
