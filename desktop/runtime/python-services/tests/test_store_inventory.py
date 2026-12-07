"""Keep the checked-in data store inventory in step with the runtime code."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_INVENTORY = REPO_ROOT / "docs" / "architecture" / "store-inventory.md"
DEFAULT_SCAN_DIR = Path(__file__).resolve().parents[1] / "townlight_runtime"

SQLITE_NAME = re.compile(r"[A-Za-z0-9_.\-]+\.sqlite3")
SCAN_DIR_ENV = "TOWNLIGHT_STORE_SCAN_DIR"
INVENTORY_ENV = "TOWNLIGHT_STORE_INVENTORY"


def _scan_dir() -> Path:
    override = os.environ.get(SCAN_DIR_ENV)
    return Path(override) if override else DEFAULT_SCAN_DIR


def _inventory_path() -> Path:
    override = os.environ.get(INVENTORY_ENV)
    return Path(override) if override else DEFAULT_INVENTORY


def _names_in_code(scan_dir: Path) -> set[str]:
    if not scan_dir.is_dir():
        pytest.fail(f"Store scan directory does not exist: {scan_dir}")
    names: set[str] = set()
    for module in sorted(scan_dir.glob("*.py")):
        names.update(SQLITE_NAME.findall(module.read_text(encoding="utf-8")))
    return names


def _names_in_inventory(inventory: Path) -> set[str]:
    if not inventory.is_file():
        pytest.fail(f"Store inventory does not exist: {inventory}")
    names: set[str] = set()
    for line in inventory.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("|"):
            names.update(SQLITE_NAME.findall(line))
    return names


def test_every_sqlite_store_in_code_is_listed() -> None:
    code_names = _names_in_code(_scan_dir())
    listed_names = _names_in_inventory(_inventory_path())
    missing = sorted(code_names - listed_names)
    assert not missing, (
        "townlight_runtime code creates SQLite stores that docs/architecture/"
        f"store-inventory.md does not list: {', '.join(missing)}"
    )


def test_inventory_lists_no_removed_sqlite_store() -> None:
    code_names = _names_in_code(_scan_dir())
    listed_names = _names_in_inventory(_inventory_path())
    stale = sorted(listed_names - code_names)
    assert not stale, (
        "docs/architecture/store-inventory.md lists SQLite stores the runtime "
        f"code no longer creates: {', '.join(stale)}"
    )
