"""execute_javascript: a script whose page navigates away mid-run.

From 30 days of session transcripts (2026-12): 32 of its 77 errors were a raw
"ProtocolException: Inspected target navigated or closed", raised when a script
reloads the page or follows a link. It reached the model as an internal error
whose hint said "retry once", and 22 of them came straight after the same error:
retrying ran the navigation again. The message also echoed the whole script.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from zendriver.core.connection import ProtocolException

from zendriver_mcp.errors import Code, ZendriverMCPError
from zendriver_mcp.tools.utils import UtilityTools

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
