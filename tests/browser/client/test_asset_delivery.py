"""A served cold page in chromium: component scripts run once, per delivery mode.

The app answers through TestClient behind ``page.route``, so the browser loads
the bundle URLs the page links exactly as it would from a server.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pyjinhx.client import bundle as bundle_module
from pyjinhx.client.bundle import build_bundle
from pyjinhx.components.base import BaseComponent
from pyjinhx.config import PjxSettings
from pyjinhx.integrations.fastapi import apply_setup
from pyjinhx.rendering.assets import asset_token

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

ORIGIN = "http://pjx.test"


class ServedCard(BaseComponent):
    pass


@pytest.fixture
def card_js(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    template = tmp_path / "served_card.pjx"
    template.write_text('<div id="{{ id }}" class="served">card</div>')
    css = tmp_path / "served_card.css"
    css.write_text(".served{color:rgb(1, 2, 3)}")
    js = tmp_path / "served_card.js"
    js.write_text("window.cardRuns=(window.cardRuns||0)+1")
    ServedCard.__pjx_descriptor__ = dataclasses.replace(
        ServedCard.__pjx_descriptor__,
        template_path=template,
        css_paths=(css,),
        js_paths=(js,),
    )
    monkeypatch.setattr(bundle_module, "all_assets", lambda: ((css,), (js,)))
    return js


@pytest.fixture
def serve(page: Page, card_js: Path) -> Iterator[Callable[[PjxSettings], Page]]:
    """Load the app's ``/`` into the page, with a strict script CSP on it."""
    clients: list[TestClient] = []

    def load(settings: PjxSettings) -> Page:
        app = FastAPI()
        apply_setup(app, settings)

        @app.get("/")
        def index():
            return ServedCard(id="card")

        client = TestClient(app)
        client.__enter__()
        clients.append(client)

        def forward(route: Route) -> None:
            response = client.get(
                route.request.url.removeprefix(ORIGIN),
                headers={"Accept-Encoding": "identity"},
            )
            headers = dict(response.headers)
            if response.headers["content-type"].startswith("text/html"):
                headers["Content-Security-Policy"] = "script-src 'self'"
            route.fulfill(
                status=response.status_code, headers=headers, body=response.content
            )

        page.route(f"{ORIGIN}/**", forward)
        page.goto(f"{ORIGIN}/")
        page.wait_for_function("() => window.pjx !== undefined")
        return page

    yield load
    for client in clients:
        client.__exit__(None, None, None)


def test_a_bundled_page_runs_under_a_self_only_script_policy(
    serve, page_errors, console_errors
):
    page = serve(PjxSettings(assets="bundle"))

    assert page.evaluate("window.cardRuns") == 1
    assert page.evaluate("typeof window.htmx") == "object"
    color = page.evaluate("getComputedStyle(document.querySelector('.served')).color")
    assert color == "rgb(1, 2, 3)"
    # The page has no <head> of its own; the parser files the leading link there.
    assert page.evaluate(
        "document.head.querySelector('link[rel=stylesheet][href^=\"/_pjx/\"]') !== null"
    )
    assert page_errors == []
    assert console_errors == []


def test_an_inline_page_runs_each_component_script_once(page, card_js):
    app = FastAPI()
    apply_setup(app, PjxSettings())

    @app.get("/")
    def index():
        return ServedCard(id="card")

    with TestClient(app) as client:
        html = client.get("/").text
    page.set_content(html)

    assert page.evaluate("window.cardRuns") == 1
    assert asset_token(card_js) in page.evaluate("pjx.loadedAssets()")


@pytest.fixture
def builtin_assets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bundle every builtin's assets, and nothing other tests registered."""
    from pyjinhx import builtins
    from pyjinhx.rendering.assets import _is_builtin_asset, all_assets

    for name in builtins.__all__:
        getattr(builtins, name)
    css, js = all_assets()
    builtin_only = (
        tuple(path for path in css if _is_builtin_asset(path)),
        tuple(path for path in js if _is_builtin_asset(path)),
    )
    monkeypatch.setattr(bundle_module, "all_assets", lambda: builtin_only)


def _load_bundle(page: Page, minify: bool) -> dict[str, object]:
    bundle = build_bundle(
        PjxSettings(assets="bundle", theme="default", bundle_minify=minify)
    )
    page.set_content("<!DOCTYPE html><html><head></head><body></body></html>")
    page.add_style_tag(content=bundle.css.body.decode("utf-8"))
    page.add_script_tag(content=bundle.js.body.decode("utf-8"))
    # A value holding var() serializes as written, so the space after its
    # commas, and runs of space, are evened out before comparing.
    return page.evaluate(
        """() => ({
            globals: Object.keys(window).sort(),
            rules: Array.from(document.styleSheets[0].cssRules, (r) =>
                r.cssText.replace(/\\s*,\\s*/g, ",").replace(/\\s+/g, " ")
            ),
        })"""
    )


def test_the_minified_builtin_bundle_runs_like_the_readable_one(
    page, builtin_assets, page_errors
):
    readable = _load_bundle(page, minify=False)
    minified = _load_bundle(page, minify=True)

    assert page_errors == []
    assert "pjx" in minified["globals"]
    assert minified == readable
