#!/usr/bin/env python3
"""Focused docs truth checks for the city-core docs cleanup slice."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

FAQ = ROOT / "FAQ.md"

CURRENT_VERSION_FILES = (
    "README.md",
    "USER-MANUAL.md",
    "STATUS.md",
    "SUPPORT.md",
    "docs/current-versions.md",
)
CURRENT_RELEASE_LINE = re.compile(
    r"\[Signed Windows installer\]\(https://github\.com/townlight/townlight/releases/download/"
    r"townlight-windows-v\d+\.\d+\.\d+\.\d+/"
)
RELEASE_VERSION = re.compile(
    r"(?:townlight-windows-v|Townlight-Windows-x64-|SHA256SUMS-Windows-|ACCEPTANCE-Windows-)"
    r"(\d+\.\d+\.\d+\.\d+)"
)

FORBIDDEN = re.compile(
    r"public-use|city-ready|procurement-ready|procurement readiness|production-ready|"
    r"production readiness|macOS lifecycle certified|macOS lifecycle certification|full-suite release",
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(not|no|never|without|blocked|forbidden|do not|does not|must not|out of scope|until)\b", re.IGNORECASE)


def check_faq_forbidden_context() -> list[str]:
    errors: list[str] = []
    lines = FAQ.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        if not FORBIDDEN.search(line):
            continue
        window = " ".join(lines[max(0, number - 2): number + 1])
        if not NEGATION.search(window):
            errors.append(f"FAQ.md:{number}: forbidden claim lacks negation context: {line}")
    return errors


def check_townlight_access_not_public_path() -> list[str]:
    text = FAQ.read_text(encoding="utf-8")
    patterns = [
        r"TownlightAccess[^\n]{0,120}public-use",
        r"public-use[^\n]{0,120}TownlightAccess",
        r"TownlightAccess\s+v1\.0\.0",
    ]
    errors: list[str] = []
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            errors.append(f"FAQ.md: TownlightAccess appears in public-use/repaired-v1 framing: {match.group(0)}")
    return errors


def check_topology() -> list[str]:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "docs" / "render_topology.py"), "--check"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if result.returncode == 0:
        return []
    detail = (result.stdout + result.stderr).strip()
    return [detail or "USER-MANUAL.md topology block is stale"]


def expected_windows_version(root: Path = ROOT) -> str:
    state = json.loads((root / "config" / "suite-state.json").read_text(encoding="utf-8"))
    # Same derivation as scripts/candidate_verifier.py: desktop 1.13.0-1 -> MSI 1.13.0.1.
    return state["desktop_release"]["version"].replace("-", ".")


def check_current_release_versions(root: Path = ROOT) -> list[str]:
    expected = expected_windows_version(root)
    errors: list[str] = []
    for relative in CURRENT_VERSION_FILES:
        path = root / relative
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if not CURRENT_RELEASE_LINE.search(line):
                continue
            wrong = sorted({v for v in RELEASE_VERSION.findall(line) if v != expected})
            if wrong:
                errors.append(
                    f"{relative}:{number}: current release version {', '.join(wrong)} does not match "
                    f"config/suite-state.json desktop_release {expected}"
                )
    return errors


def main() -> int:
    errors: list[str] = []
    errors.extend(check_faq_forbidden_context())
    errors.extend(check_townlight_access_not_public_path())
    errors.extend(check_topology())
    errors.extend(check_current_release_versions())
    for filename in ("USER-MANUAL.md", "USER-MANUAL.txt"):
        manual = (ROOT / filename).read_text(encoding="utf-8")
        for value in ("Townlight Beta 1", "1.8.0.1", "1.3.0.dev4", "1.8.0.dev2", "Station", "Apache-2.0"):
            if value not in manual:
                errors.append(f"{filename}: missing accepted beta identity {value}")
    if not (ROOT / "release/BETA-1-PROVENANCE.json").is_file():
        errors.append("Missing accepted beta artifact: release/BETA-1-PROVENANCE.json")
    # The Suite manual PDF and Word files are published on the website only;
    # their old copy under docs/beta-1/ was removed. Check them in the website
    # checkout when it sits next to this repository.
    site = ROOT.parent / "townlight.github.io"
    if site.is_dir():
        for relative in ("pdf/Townlight-Suite-Manual-Beta-1.pdf", "docx/Townlight-Suite-Manual-Beta-1.docx"):
            if not (site / relative).is_file():
                errors.append(f"Missing published beta artifact on the website: {relative}")

    if errors:
        print("FAIL: docs truth checks failed")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("PASS: docs truth checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
