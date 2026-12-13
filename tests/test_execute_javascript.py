"""execute_javascript: navigation mid-script, oversized results, the timeout bound.

From 30 days of session transcripts (2026-12): 32 of its 77 errors were a raw
"ProtocolException: Inspected target navigated or closed", raised when a script
reloads the page or follows a link. It reached the model as an internal error
whose hint said "retry once", and 22 of them came straight after the same error:
retrying ran the navigation again. The message also echoed the whole script.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from mcp import Client
from zendriver.core.connection import ProtocolException

from zendriver_mcp.errors import Code, ZendriverMCPError
from zendriver_mcp.tools import mcp
from zendriver_mcp.tools.utils import MAX_JS_TIMEOUT, UtilityTools

SCRIPT = "location.reload(); await new Promise(r => setTimeout(r, 1500)); return document.title"


def _tools(result: Any) -> UtilityTools:
    tools = UtilityTools.__new__(UtilityTools)

    async def run_js(script: str, timeout: float = 20.0, world: object = None) -> Any:
        if isinstance(result, Exception):
            raise result
        return result

    tools.run_js = run_js  # type: ignore[method-assign]
    return tools


@pytest.mark.parametrize(
    "cdp_message",
    [
        "Inspected target navigated or closed",
        "Execution context was destroyed.",
        "Cannot find context with specified id",
    ],
)
def test_a_script_that_navigates_gets_a_coded_error_that_says_not_to_rerun(
    cdp_message: str,
) -> None:
    exc = ProtocolException({"code": -32000, "message": cdp_message})
    with pytest.raises(ZendriverMCPError) as caught:
        asyncio.run(_tools(exc).execute_javascript(SCRIPT))
    err = caught.value
    assert err.code is Code.NAVIGATED
    assert "location.reload" not in str(err), "the script must not be echoed back"
    assert err.hint and "again" in err.hint and "navigate" in err.hint


def test_other_protocol_errors_still_surface() -> None:
    exc = ProtocolException({"code": -32000, "message": "Object reference chain is too long"})
    with pytest.raises(ProtocolException):
        asyncio.run(_tools(exc).execute_javascript("return 1"))


def test_a_small_value_comes_back_whole() -> None:
    r = asyncio.run(_tools({"a": [1, 2, 3]}).execute_javascript("return x"))
    assert r.value == {"a": [1, 2, 3]}
    assert r.truncated is None


def test_a_large_value_is_cut_at_max_chars_and_says_so() -> None:
    big = ["x" * 50] * 100  # ~5,300 chars of JSON
    r = asyncio.run(_tools(big).execute_javascript("return big", max_chars=1000))
    assert r.truncated is True
    assert r.total_chars == len(json.dumps(big, separators=(",", ":"), ensure_ascii=False))
    assert isinstance(r.value, str) and len(r.value) == 1000
    assert "1000" in r.summary and str(r.total_chars) in r.summary
    assert "max_chars" in r.render()


def test_the_default_cap_keeps_a_result_under_the_clients_output_limit() -> None:
    # Claude Code refuses MCP output over 25,000 tokens; at ~3-4 chars a token the
    # default must stay well under 75,000 characters.
    from zendriver_mcp.tools.utils import JS_RESULT_MAX_CHARS

    assert JS_RESULT_MAX_CHARS <= 50_000


def test_timeout_bounds_are_in_the_schema() -> None:
    async def schema() -> dict:
        async with Client(mcp) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            return tools["execute_javascript"].input_schema

    props = asyncio.run(schema())["properties"]
    assert props["timeout"]["minimum"] == 1
    assert props["timeout"]["maximum"] == MAX_JS_TIMEOUT
    assert props["max_chars"]["minimum"] == 1


def test_the_description_states_the_cap_and_the_navigation_case() -> None:
    async def desc() -> str:
        async with Client(mcp) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            return tools["execute_javascript"].description or ""

    text = asyncio.run(desc())
    assert "truncated" in text
    assert "navigat" in text
