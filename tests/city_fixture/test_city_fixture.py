# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Tests for the two generated test cities.

The fixture computes no expected result. These tests check the build itself:
determinism, completeness against the specification, canary coverage, and that
City 2 uses none of City 1's stable IDs or named values.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SPEC = REPO_ROOT / "docs" / "full-city" / "test-cities.md"
COMMITTED_CI = HERE / "fixture_ci"

sys.path.insert(0, str(HERE))

import generator  # noqa: E402


def _output_text(root: Path) -> str:
    parts = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.sha256":
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _tokens(text: str) -> set[str]:
    return set(generator.TOKEN_RE.findall(text))


def _has_token(text: str, token: str) -> bool:
    pattern = rf"(?<![A-Za-z0-9-]){re.escape(token)}(?![A-Za-z0-9-])"
    return re.search(pattern, text) is not None


def test_two_runs_give_same_sha256(tmp_path: Path) -> None:
    first = generator.build("ci", tmp_path / "first")
    second = generator.build("ci", tmp_path / "second")
    assert first == second
    assert (tmp_path / "first" / "MANIFEST.sha256").read_bytes() == (
        tmp_path / "second" / "MANIFEST.sha256"
    ).read_bytes()


def test_committed_ci_matches_generator(tmp_path: Path) -> None:
    assert COMMITTED_CI.is_dir(), "the committed CI fixture is missing"
    fresh = tmp_path / "fresh"
    generator.build("ci", fresh)
    assert (COMMITTED_CI / "MANIFEST.sha256").read_text(
        encoding="utf-8"
    ) == (fresh / "MANIFEST.sha256").read_text(encoding="utf-8")


def test_every_id_in_spec_is_present(tmp_path: Path) -> None:
    spec_text = SPEC.read_text(encoding="utf-8")
    root = tmp_path / "ci"
    generator.build("ci", root)
    out = _output_text(root)
    missing = [token for token in _tokens(spec_text) if not _has_token(out, token)]
    assert missing == []


def test_every_canary_string_is_present(tmp_path: Path) -> None:
    spec_text = SPEC.read_text(encoding="utf-8")
    root = tmp_path / "ci"
    generator.build("ci", root)
    out = _output_text(root)
    canaries = sorted({m.group(0) for m in generator.CANARY_RE.finditer(spec_text)})
    assert len(canaries) == 12
    missing = [canary for canary in canaries if canary not in out]
    assert missing == []


def test_each_city_has_all_six_canary_classes(tmp_path: Path) -> None:
    root = tmp_path / "ci"
    generator.build("ci", root)
    expected = {"public", "internal", "personnel", "financial", "court", "legal"}
    for city in ("city1", "city2"):
        rows = json.loads((root / city / "canaries.json").read_text(encoding="utf-8"))
        assert {row["class"] for row in rows} == expected
        assert all(row["planted_in"] for row in rows)


def test_city_two_uses_none_of_city_ones_ids(tmp_path: Path) -> None:
    root = tmp_path / "ci"
    generator.build("ci", root)
    city1 = _output_text(root / "city1")
    city2 = _output_text(root / "city2")
    city1_tokens = {t for t in _tokens(city1) if not t.startswith("UTC-")}
    city2_tokens = {t for t in _tokens(city2) if not t.startswith("UTC-")}

    assert city1_tokens & city2_tokens == set()
    assert not {t for t in city1_tokens if generator.classify(t) == "city2"}
    assert not {t for t in city2_tokens if generator.classify(t) == "city1"}

    for name in ("Ana Reyes", "Trevor Ashby", "Bianca Rossi"):
        assert name in city1
        assert name not in city2
    for name in ("Mabel Ferris", "Nadine Okonkwo", "Trish Hammond"):
        assert name in city2
        assert name not in city1


def test_fixture_contains_no_answer_key(tmp_path: Path) -> None:
    root = tmp_path / "ci"
    generator.build("ci", root)
    fixture = json.loads((root / "fixture.json").read_text(encoding="utf-8"))
    assert fixture["contains_answer_key"] is False
    assert fixture["isolated"] is True
    assert fixture["seed"] == 20261130
    assert not any("key" in path.name.lower() for path in root.rglob("*"))
