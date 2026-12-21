# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Tests for the docs truth checks in scripts/docs/verify_docs_truth.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "docs"))

import verify_docs_truth


def _suite_state(root: Path, version: str) -> None:
    path = root / "config" / "suite-state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"desktop_release": {"version": version}}),
        encoding="utf-8",
    )


def _current_release_line(version: str) -> str:
    return (
        f"[Signed Windows installer](https://github.com/townlight/townlight/releases/download/"
        f"townlight-windows-v{version}/Townlight-Windows-x64-{version}.msi) · "
        f"[Release and checksums](https://github.com/townlight/townlight/releases/tag/"
        f"townlight-windows-v{version})"
    )


def test_current_release_version_check_passes_when_docs_match_suite_state(
    tmp_path: Path,
) -> None:
    _suite_state(tmp_path, "1.13.0-1")
    line = _current_release_line("1.13.0.1")
    for relative in verify_docs_truth.CURRENT_VERSION_FILES:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Title\n\n{line}\n", encoding="utf-8")

    assert verify_docs_truth.check_current_release_versions(tmp_path) == []


def test_current_release_version_check_fails_on_stale_line(tmp_path: Path) -> None:
    _suite_state(tmp_path, "1.13.0-1")
    readme = tmp_path / "README.md"
    readme.write_text(
        f"# Title\n\n{_current_release_line('1.12.0.1')}\n",
        encoding="utf-8",
    )

    errors = verify_docs_truth.check_current_release_versions(tmp_path)

    assert len(errors) == 1
    assert "README.md:3" in errors[0]
    assert "1.12.0.1" in errors[0]
    assert "1.13.0.1" in errors[0]
