"""A lazy load replaces only itself, whatever target its ancestors set."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from pyjinhx.builtins.pjx_lazy_load import PJXLazyLoad
from pyjinhx.client import read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

URL = "http://pjx.test/"

LAZY_JS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_lazy_load"
    / "pjx_lazy_load.js"
)


def test_a_lazy_load_under_an_hx_target_replaces_only_itself(
    page: Page, session: RenderSession
):
    """Fails when the root does not set ``hx-target="this"``: htmx then inherits
    the container's target and the response replaces the whole container."""
    lazy = render(PJXLazyLoad(id="lz", url=URL + "more", when="load"), session)
    html = (
        f"<script>{read_vendored_htmx()}</script><script>{LAZY_JS.read_text()}</script>"
        f'<div id="box" hx-target="this"><p id="keep">keep me</p>{lazy}</div>'
    )

    def fulfill(route: Route) -> None:
        if route.request.url.endswith("/more"):
            route.fulfill(body='<span id="got">loaded</span>', content_type="text/html")
        else:
            route.fulfill(body=html, content_type="text/html")

    page.route(URL + "**", fulfill)
    page.goto(URL)
    page.wait_for_selector("#got")
    assert page.locator("#keep").count() == 1
    assert page.locator("#lz").count() == 0
