"""execute_javascript in a real Chrome: a script that navigates, and a huge value.

The unit tests fake CDP's messages; these check that real Chrome sends one of
them when a script reloads the page or follows a link, and that the cap holds
on a real value.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from tests.live_harness import Sites, data_url, live, sc, with_browser

pytestmark = live

PAGE = "<!doctype html><title>start</title>"
# Real pages: Chrome neither reloads a data: page from script nor lets one navigate
# away (measured: a marker set before location.reload() survived 3 of 3 times).
PAGES = {"/one": "<!doctype html><title>one</title>", "/two": "<!doctype html><title>two</title>"}


async def _scenario(c: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    wait = "await new Promise(r => setTimeout(r, 1500)); return document.title"
    sites = Sites(PAGES)
    try:
        sc(await c.call_tool("navigate", {"url": f"{sites.a}/one", "settle": 1}))
        out["reload"] = await c.call_tool(
            "execute_javascript", {"script": f"location.reload(); {wait}"}
        )
        sc(await c.call_tool("navigate", {"url": f"{sites.a}/one", "settle": 1}))
        out["link"] = await c.call_tool(
            "execute_javascript", {"script": f"location.href = '{sites.a}/two'; {wait}"}
        )
    finally:
        sites.close()
    sc(await c.call_tool("navigate", {"url": data_url(PAGE), "settle": 1}))
    out["after"] = sc(await c.call_tool("execute_javascript", {"script": "return 1 + 1"}))
    out["big"] = sc(
        await c.call_tool(
            "execute_javascript", {"script": "return 'x'.repeat(200000)", "max_chars": 5000}
        )
    )
    return out


@pytest.fixture(scope="module")
def run() -> dict[str, Any]:
    return asyncio.run(with_browser(_scenario))


def _err(r: Any) -> dict[str, Any]:
    assert r.is_error, r.content
    return r.structured_content


def test_a_reload_mid_script_is_a_navigated_error(run: dict[str, Any]) -> None:
    err = _err(run["reload"])
    assert err["code"] == "navigated", err
    assert "location.reload" not in err["error"]


def test_leaving_the_page_mid_script_is_a_navigated_error(run: dict[str, Any]) -> None:
    assert _err(run["link"])["code"] == "navigated"


def test_the_tab_still_works_afterwards(run: dict[str, Any]) -> None:
    assert run["after"]["value"] == 2


def test_a_huge_value_is_truncated_live(run: dict[str, Any]) -> None:
    big = run["big"]
    assert big["truncated"] is True
    assert big["total_chars"] == 200002  # the JSON string, quotes included
    assert len(big["value"]) == 5000
