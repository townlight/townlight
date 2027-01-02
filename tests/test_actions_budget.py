# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The cost check for workflows finds real waste and accepts the workflows that we have."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "policy" / "check_actions_budget.py"
sys.path.insert(0, str(SCRIPT.parent))
spec = importlib.util.spec_from_file_location("check_actions_budget", SCRIPT)
budget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(budget)

GROUP = """concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
"""


def check(text, name="checks.yml"):
    return budget.validate_workflow(Path(name), text)


def test_the_workflows_of_this_repository_keep_the_rules():
    for path in budget._all_workflows():
        if path.name != "update-keeper.yml":  # It runs four times a day. Only Scott can accept that.
            assert check(path.read_text(encoding="utf-8"), path.name) == [], path.name


def test_waste_is_found():
    assert check("on:\n  pull_request:\n")  # No concurrency.
    assert check("on:\n  pull_request:\n  push:\n    branches: [main]\n" + GROUP)
    assert check("on:\n  pull_request:\n" + GROUP + "jobs:\n  a:\n    runs-on: windows-latest\n")
    assert check("on:\n  schedule:\n    - cron: '0 1 * * *'\n" + GROUP)
    for versions in ("['3.12', '3.13']", "\n          - '3.12'\n          - '3.13'"):
        assert check("on:\n  pull_request:\n" + GROUP + f"matrix:\n        python-version: {versions}\n")
    for days in ("", "          retention-days: 70\n"):
        assert check("on:\n  pull_request:\n" + GROUP
                     + "steps:\n      - uses: actions/upload-artifact@v7\n        with:\n" + days)


def test_good_workflows_pass():
    assert check("on:\n  workflow_dispatch:\n") == []
    assert check("on:\n  pull_request:\n" + GROUP
                 + "steps:\n      - uses: actions/upload-artifact@v7\n        with:\n          retention-days: 7\n") == []
