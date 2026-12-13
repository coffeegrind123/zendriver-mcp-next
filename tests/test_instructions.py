"""The server instructions: short enough to survive, and only real tool names."""

from __future__ import annotations

import re

from zendriver_mcp.instructions import INSTRUCTIONS
from zendriver_mcp.tools import CATALOG
from zendriver_mcp.tools.catalog import META

# Claude Code truncates instructions at 4,096 characters; keep headroom.
LIMIT = 3500


def test_instructions_fit() -> None:
    assert len(INSTRUCTIONS) <= LIMIT, len(INSTRUCTIONS)


def test_every_tool_named_exists() -> None:
    known = set(CATALOG) | set(META)
    named = set(re.findall(r"\b([a-z]+(?:_[a-z]+)+)\b", INSTRUCTIONS))
    # Words with underscores that are not tool names: codes and arguments.
    not_tools = {"stale_id", "element_obscured", "target_blank", "dialog_open", "only_changed"}
    missing = sorted(n for n in named - not_tools if n not in known)
    assert not missing, f"instructions name tools that do not exist: {missing}"


def test_the_server_sends_them() -> None:
    from zendriver_mcp.tools import mcp

    assert mcp.instructions == INSTRUCTIONS


def test_the_loop_starts_with_start_browser() -> None:
    # Transcripts (2026-12): 32 errors were "Browser not started" / "No page loaded".
    loop = next(line for line in INSTRUCTIONS.splitlines() if line.startswith("Loop:"))
    assert loop.index("start_browser") < loop.index("navigate")


def test_describe_tool_is_named_next_to_search_tools() -> None:
    assert "describe_tool" in INSTRUCTIONS
    assert INSTRUCTIONS.index("search_tools") < INSTRUCTIONS.index("describe_tool")
