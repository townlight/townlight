# SPDX-License-Identifier: Apache-2.0
"""Run verify.yml's own change filter and check which jobs each change starts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "verify.yml"
BASH = shutil.which("bash")


def _job(name: str) -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  \S|\Z)", text, re.M | re.S)
    assert match, f"verify.yml has no {name} job"
    return match.group(1)


def _filter_script() -> str:
    _, _, body = _job("detect-verify-relevant-changes").partition("        run: |\n")
    assert body, "the change filter has no run script"
    return textwrap.dedent(body)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _outputs(
    tmp_path: Path, changed: list[str], event: str = "pull_request", moved_from: str | None = None
) -> dict[str, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    if moved_from:
        old = repo / moved_from
        old.parent.mkdir(parents=True)
        old.write_text("changed\n", encoding="utf-8")
        _git(repo, "add", "-A", "-f")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    if moved_from:
        old.unlink()
    for name in changed:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("changed\n", encoding="utf-8")
    _git(repo, "add", "-A", "-f")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "change")
    script = (
        _filter_script()
        .replace("${{ github.event_name }}", event)
        .replace("${{ github.event.pull_request.base.sha }}", base)
        .replace("${{ github.event.pull_request.head.sha }}", _git(repo, "rev-parse", "HEAD"))
    )
    assert "${{" not in script
    output = tmp_path / "output"
    # The same options GitHub uses for `shell: bash`.
    subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        cwd=repo,
        check=True,
        env={**os.environ, "GITHUB_OUTPUT": output.as_posix()},
    )
    return dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())


def test_each_job_uses_its_own_filter_output() -> None:
    gate = "    if: needs.detect-verify-relevant-changes.outputs.{} == 'true'\n"
    assert gate.format("relevant") in _job("verify")
    assert gate.format("runtime") in _job("phase2-runtime-tests")
    detect = _job("detect-verify-relevant-changes")
    for name in ("relevant", "runtime"):
        assert f"      {name}: ${{{{ steps.diff.outputs.{name} }}}}\n" in detect


@pytest.mark.skipif(BASH is None, reason="the filter is a bash script")
@pytest.mark.parametrize(
    ("changed", "relevant", "runtime"),
    [
        (["desktop/runtime/python-services/townlight_runtime/services.py"], False, True),
        (["desktop/runtime/python-services/tests/test_spine_status.py"], False, True),
        (["desktop/src-tauri/resources/staff-roles.json"], False, True),
        (["docs/guide.md", "desktop/runtime/python-services/townlight_runtime/services.py"], True, True),
        ([".github/workflows/verify.yml"], True, True),
        (["tests/test_windows_shared_staff.py"], True, True),
        # A document that a runtime test reads is code for that job.
        (["docs/architecture/store-inventory.md"], True, True),
        # Docs only: the documentation checks run, the PostgreSQL job does not.
        (["docs/guide.md", "README.md", ".agent-workflows/note.md"], True, False),
        (["README.txt", "USER-MANUAL.txt"], True, False),
        (["requirements.txt"], True, True),
        (["desktop/README.md", "desktop/runtime/python-services/LICENSE"], False, False),
        ([".github/workflows/desktop-windows-msi.yml"], True, False),
        ([".github/workflows/installed-community-existing-candidate.yml"], True, False),
        (["desktop/tests/installed/community-services.py"], True, False),
        (["desktop/scripts/test-installed-maintenance.ps1"], True, False),
        (["desktop/src/main.js"], False, False),
    ],
)
def test_changed_files_start_the_jobs_that_cover_them(
    tmp_path: Path, changed: list[str], relevant: bool, runtime: bool
) -> None:
    assert _outputs(tmp_path, changed) == {
        "relevant": str(relevant).lower(),
        "runtime": str(runtime).lower(),
    }


@pytest.mark.skipif(BASH is None, reason="the filter is a bash script")
@pytest.mark.parametrize(
    ("moved_from", "moved_to"),
    [
        ("docs/architecture/store-inventory.md", "docs/archive/store-inventory.md"),
        ("desktop/runtime/python-services/townlight_runtime/services.py", "desktop/old/services.py"),
    ],
)
def test_moving_a_covered_file_away_starts_the_runtime_job(
    tmp_path: Path, moved_from: str, moved_to: str
) -> None:
    assert _outputs(tmp_path, [moved_to], moved_from=moved_from)["runtime"] == "true"


@pytest.mark.skipif(BASH is None, reason="the filter is a bash script")
def test_a_manual_run_starts_every_job(tmp_path: Path) -> None:
    assert _outputs(tmp_path, [], event="workflow_dispatch") == {"relevant": "true", "runtime": "true"}
