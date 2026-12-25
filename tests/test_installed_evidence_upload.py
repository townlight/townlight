# SPDX-License-Identifier: Apache-2.0
"""The installed-test evidence artifacts must not carry the fixture's keys.

The community fixture writes its throwaway keys, tokens and passwords into the
evidence folder that the workflows upload. Every file name in the fixture's
source must be listed here as safe to publish, or be left out by the upload.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "desktop" / "tests" / "installed" / "community-services.py"
MAINTENANCE = ROOT / "desktop" / "scripts" / "test-installed-maintenance.ps1"
UPLOADS = {
    "desktop-windows-msi.yml": "${{ runner.temp }}/installed-evidence",
    "installed-community-existing-candidate.yml": "${{ runner.temp }}/installed-ule-${{ inputs.mode }}",
}
SECRET = {
    "localhost.key",
    "publication-signing-key.pem",
    "publication-signing-key.pass",
    "publisher.token",
    "resident.key",
}
# Public certificates, public keys, hashes and records without secrets.
PUBLIC = {
    "ca.crt",
    "fixture-state.json",
    "localhost.crt",
    "portal-spine.json",
    "publication-trusted-keys.json",
    "publisher-token.sha256",
    # Captured synthetic mail.
    "*.eml",
    "*.json",
}
FOLDERS = {"mail", "media", "static", "tls"}
# Read from the installed runtime, not written.
NOT_WRITTEN = {"townlight_runtime", "spine_status.py"}


def _fixture_names() -> set[str]:
    """Return every name, with or without a dot, that the fixture joins to a path with `/`.

    A computed part of a name becomes `*`. A name without any fixed text cannot be
    classified, so it fails. The fixture must not build paths in another way.
    """
    tree = ast.parse(FIXTURE.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            called = getattr(node.func, "attr", getattr(node.func, "id", ""))
            assert called not in {"joinpath", "with_name", "with_suffix", "write_text", "write_bytes", "open"}, (
                f"line {node.lineno}: write fixture files as folder / name with _atomic_write"
            )
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
            continue
        parts = node.right.values if isinstance(node.right, ast.JoinedStr) else [node.right]
        name = "".join(str(part.value) if isinstance(part, ast.Constant) else "*" for part in parts)
        assert name.strip("*"), f"line {node.lineno}: the file name is not in the source"
        names.add(name)
    return names


def _upload_patterns(workflow: str) -> list[str]:
    """Return the path rules of the one step that uploads the evidence folder."""
    text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    steps = [
        step
        for step in re.split(r"^      - ", text, flags=re.M)
        if "uses: actions/upload-artifact@" in step and UPLOADS[workflow] in step
    ]
    assert len(steps) == 1, f"{workflow} must have one evidence upload step"
    block = re.search(r"^          path: \|\n((?:            .+\n)+)", steps[0], re.M)
    assert block, f"{workflow} evidence upload has no path list"
    return [line.strip().replace(UPLOADS[workflow], "evidence") for line in block.group(1).splitlines()]


def _uploaded(patterns: list[str], path: str) -> bool:
    """Apply upload-artifact's rules in order; a later match wins."""
    keep = False
    for pattern in patterns:
        glob = pattern.removeprefix("!")
        parts = re.split(r"(\*\*/|\*\*|\*)", glob)
        regex = "".join(
            {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}.get(part, re.escape(part)) for part in parts
        )
        if re.fullmatch(regex, path):
            keep = not pattern.startswith("!")
    return keep


def test_every_fixture_file_is_classified() -> None:
    names = _fixture_names()
    assert SECRET <= names
    assert names - SECRET - PUBLIC - FOLDERS - NOT_WRITTEN == set(), (
        "say if the new fixture file is secret or public"
    )


def test_early_service_logs_are_redacted() -> None:
    script = MAINTENANCE.read_text(encoding="utf-8")
    block = script.partition("foreach ($logPair in @(")[2].partition("Write-Warning")[0]
    assert "python-services.log" in block and "postgres.log" in block
    assert "Copy-RedactedLog -Source $logPair.Source" in block
    assert "Copy-Item" not in block


@pytest.mark.parametrize("workflow", UPLOADS)
@pytest.mark.parametrize("folder", ["community-fixture", "community-fixture/tls", "nested/community-fixture"])
def test_evidence_upload_leaves_out_key_material(workflow: str, folder: str) -> None:
    patterns = _upload_patterns(workflow)
    leaked = {name for name in SECRET if _uploaded(patterns, f"evidence/{folder}/{name}")}
    assert leaked == set()


@pytest.mark.parametrize("workflow", UPLOADS)
def test_evidence_upload_keeps_the_useful_files(workflow: str) -> None:
    patterns = _upload_patterns(workflow)
    useful = {f"community-fixture/{name}" for name in PUBLIC if "*" not in name} | {
        "community-outcome.json",
        "community-fixture/mail/email-1.eml",
        "runtime-logs/python-services.log",
    }
    assert {name for name in useful if not _uploaded(patterns, f"evidence/{name}")} == set()
