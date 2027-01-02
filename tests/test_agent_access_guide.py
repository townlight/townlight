# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The Agent Access guide must name the same parts and tools as the program."""

import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "windows-agent-access.md"
RUNTIME = ROOT / "desktop" / "runtime" / "python-services" / "townlight_runtime"


def _tools():
    spec = importlib.util.spec_from_file_location("agent_tools_for_guide", RUNTIME / "agent_tools.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def table(tools) -> str:
    rows = ["| Part | Look | Draft |", "| :--- | :--- | :--- |"]
    for part, (_module, title) in tools.PARTS.items():
        cells = [", ".join(f"`{tool.name}`" for tool in tools.TOOLS
                           if tool.part == part and tool.access == access) or "None"
                 for access in tools.ACCESS_LEVELS]
        rows.append(f"| {title} | {cells[0]} | {cells[1]} |")
    return "\n".join(rows)


def test_the_guide_lists_every_part_and_tool():
    text = GUIDE.read_text(encoding="utf-8")
    found = re.search(r"<!-- BEGIN AGENT TOOLS[^\n]*-->\n(.*?)\n<!-- END AGENT TOOLS -->", text, re.S)
    assert found and found[1] == table(_tools())


def test_the_guide_uses_the_words_and_the_address_of_the_program():
    text = GUIDE.read_text(encoding="utf-8")
    card = (ROOT / "desktop" / "src" / "agents" / "view.ts").read_text(encoding="utf-8")
    for words in ("Make a Key", "Make Key", "Copy Key", "Copy Setup for an Agent App", "I Saved It", "Stop Key",
                  "Turn On Agent Access", "Turn Off Agent Access", "Show History", "No access", "Look",
                  "Look and save drafts"):
        assert f"**{words}**" in text and words in card, words
    setup = json.loads(re.search(r"```json\n(.*?)```", text, re.S)[1])
    gateway = (RUNTIME / "agent_gateway.py").read_text(encoding="utf-8")
    path = re.search(r'^MCP_PATH = "(.+)"$', gateway, re.M)[1]
    address = re.search(r'^const ADDRESS = "(.+)";$', card, re.M)[1]
    assert setup["mcpServers"]["townlight"]["url"] == address + path
    names = {tool.name for tool in _tools().TOOLS}
    pages = [GUIDE, *(ROOT / name for name in ("README.md", "README.txt", "USER-MANUAL.md", "USER-MANUAL.txt"))]
    for page in pages:
        words = page.read_text(encoding="utf-8")
        examples = re.findall(r"name = '(\w+)'; arguments", words)
        assert examples and set(examples) <= names, page.name
        # The staff sign-in proof is not for scripts. An agent key does this work.
        assert "session_hash" not in words, page.name
