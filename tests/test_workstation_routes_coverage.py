# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Every staff-facing department module is accounted for by the route registry.

The module ids are read from the runtime code itself: every ``mapped_native_actor``
grant, every ``*MODULE`` string constant and every ``_MODULES`` mapping in the
runtime package.  Each id must be either registered in the one workstation route
registry or listed as host-only with a reason.  No id may be both.

The sample requests below are sent through the real shared staff gateway.  The
gateway resolves the route (and the host-only check) before it asks for a
session, so a host-only path answers 404 even without signing in; a 401 would
mean the path had been let through to authentication.
"""

import ast
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import townlight_runtime
from townlight_runtime.shared_staff import install_shared_staff
from townlight_runtime.workstation_routes import (
    HOST_ONLY_MODULES,
    HOST_ONLY_REASON,
    WORKSTATION_ROUTES,
)

PACKAGE = Path(townlight_runtime.__file__).parent
MODULE_ID = re.compile(r"townlight_[a-z0-9][a-z0-9_]*\Z")
UUID = "ea1a5515-a2bc-4bc5-aa7a-59b29d3a8ef4"
STAFF_API = "/staff/v1/api"
METHODS = ("GET", "POST", "PUT", "DELETE")


def _flatten_module_ids(node: ast.AST, found: set[str]) -> None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if MODULE_ID.fullmatch(node.value):
            found.add(node.value)
    elif isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        for element in node.elts:
            _flatten_module_ids(element, found)


def _actor_argument(node: ast.Call) -> ast.AST | None:
    if not ((isinstance(node.func, ast.Name) and node.func.id == "mapped_native_actor")
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "mapped_native_actor")):
        return None
    argument = node.args[3] if len(node.args) > 3 else None
    for keyword in node.keywords:
        if keyword.arg == "module":
            argument = keyword.value
    return argument


def _scan_runtime() -> tuple[set[str], dict[str, set[str]], dict[str, set[str]]]:
    """Return all module ids, APIRouter prefixes by file, and ids by file."""
    module_ids: set[str] = set()
    prefixes: dict[str, set[str]] = {}
    ids_by_file: dict[str, set[str]] = {}
    for path in sorted(PACKAGE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        strings: dict[str, str] = {}
        constants: dict[str, str] = {}
        file_ids: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                targets, value = [node.target], node.value
            else:
                continue
            for target in targets:
                if not isinstance(target, ast.Name):
                    continue
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    strings[target.id] = value.value
                    if target.id.endswith("MODULE") and MODULE_ID.fullmatch(value.value):
                        constants[target.id] = value.value
                        file_ids.add(value.value)
                if target.id == "_MODULES" and isinstance(value, ast.Dict):
                    for item in value.values:
                        _flatten_module_ids(item, file_ids)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            argument = _actor_argument(node)
            if argument is not None:
                if (isinstance(argument, ast.Constant) and isinstance(argument.value, str)
                        and MODULE_ID.fullmatch(argument.value)):
                    file_ids.add(argument.value)
                elif isinstance(argument, ast.Name) and argument.id in constants:
                    file_ids.add(constants[argument.id])
            if isinstance(node.func, ast.Name) and node.func.id == "APIRouter":
                for keyword in node.keywords:
                    if keyword.arg != "prefix":
                        continue
                    source = keyword.value
                    if isinstance(source, ast.Constant) and isinstance(source.value, str):
                        prefixes.setdefault(path.name, set()).add(source.value)
                    elif isinstance(source, ast.Name) and source.id in strings:
                        prefixes.setdefault(path.name, set()).add(strings[source.id])
        ids_by_file[path.name] = file_ids
        module_ids |= file_ids
    return module_ids, prefixes, ids_by_file


RUNTIME_MODULE_IDS, ROUTER_PREFIXES, FILE_MODULE_IDS = _scan_runtime()
REGISTERED_MODULE_IDS = {route.module for route in WORKSTATION_ROUTES.routes()}
HOST_ONLY_IDS = {module for module, _ in HOST_ONLY_MODULES}


def test_runtime_module_ids_are_found():
    # The scan must actually see the modules; an empty set would make the
    # coverage assertion below vacuous.
    assert {"townlight_records", "townlight_meetings", "townlight_budget"} <= RUNTIME_MODULE_IDS


def test_every_module_is_registered_or_host_only():
    uncovered = RUNTIME_MODULE_IDS - REGISTERED_MODULE_IDS - HOST_ONLY_IDS
    assert uncovered == set()


def test_no_module_is_both_registered_and_host_only():
    assert REGISTERED_MODULE_IDS & HOST_ONLY_IDS == set()


def test_host_only_entries_are_unique_and_carry_a_reason():
    modules = [module for module, _ in HOST_ONLY_MODULES]
    assert len(modules) == len(set(modules))
    for module, reason in HOST_ONLY_MODULES:
        assert MODULE_ID.fullmatch(module)
        assert reason == HOST_ONLY_REASON
        assert reason.strip()


def _host_only_prefixes() -> dict[str, set[str]]:
    by_module: dict[str, set[str]] = {}
    for filename, prefixes in ROUTER_PREFIXES.items():
        for module in FILE_MODULE_IDS.get(filename, set()) & HOST_ONLY_IDS:
            for prefix in prefixes:
                if prefix.startswith("/desktop/v1/"):
                    by_module.setdefault(module, set()).add(prefix)
    return by_module


def _host_only_requests() -> list[tuple[str, str]]:
    shapes = (
        "{prefix}/zz-host-only-probe",
        "{prefix}/zz-host-only-probe/{uuid}",
        "{prefix}/zz-host-only-probe/{uuid}/more",
        "{prefix}/zz-host-only-probe/deep/{uuid}",
        "{prefix}/zz-host-only-probe/{uuid}/more/again",
    )
    requests: list[tuple[str, str]] = []
    for prefixes in _host_only_prefixes().values():
        for prefix in sorted(prefixes):
            for shape in shapes:
                path = shape.format(prefix=prefix, uuid=UUID)
                for method in METHODS:
                    requests.append((method, path))
    return sorted(set(requests))


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    app = FastAPI()
    profile_root = tmp_path_factory.mktemp("shared-staff-profile")
    (profile_root / "config").mkdir()
    install_shared_staff(app, FastAPI(), profile_root)
    with TestClient(app) as test_client:
        yield test_client


def test_sample_set_is_large_enough():
    assert len(_host_only_requests()) >= 200


def test_host_only_module_requests_stay_denied(client):
    denied = 0
    let_through: list[tuple[str, str, int]] = []
    for method, path in _host_only_requests():
        response = client.request(method, STAFF_API + path)
        if response.status_code == 404:
            denied += 1
        else:
            let_through.append((method, path, response.status_code))
    assert denied >= 200
    assert let_through == []
