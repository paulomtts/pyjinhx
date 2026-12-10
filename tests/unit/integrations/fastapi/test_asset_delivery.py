"""What a live FastAPI response carries of a component's assets, per delivery.

INLINE: each asset once, inline. BUNDLE: two tags on a cold page and nothing
anywhere else, with the bundles served at their digest URLs.
"""

import dataclasses
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pyjinhx.client import bundle as bundle_module
from pyjinhx.client.bundle import AssetBundle, current_bundle
from pyjinhx.components.base import BaseComponent
from pyjinhx.config import PjxSettings
from pyjinhx.integrations.fastapi import _accepts_gzip, apply_setup
from pyjinhx.rendering.assets import asset_token

MOUNTED = {"X-PJX-Mounted": "[]", "X-PJX-Assets": "[]", "HX-Request": "true"}


class DeliveryCard(BaseComponent):
    pass


class DeliveryPage(BaseComponent):
    pass


PAGE = (
    "<!DOCTYPE html><html><head><title>t</title></head>"
    "<body><main>page</main></body></html>"
)


@pytest.fixture
def card_assets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    template = tmp_path / "delivery_card.pjx"
    template.write_text('<div id="{{ id }}" class="card">card</div>')
    css = tmp_path / "delivery_card.css"
    css.write_text(".card{color:red}")
    js = tmp_path / "delivery_card.js"
    js.write_text("window.cardRuns=(window.cardRuns||0)+1")
    DeliveryCard.__pjx_descriptor__ = dataclasses.replace(
        DeliveryCard.__pjx_descriptor__,
        template_path=template,
        css_paths=(css,),
        js_paths=(js,),
    )
    page = tmp_path / "delivery_page.pjx"
    page.write_text(PAGE)
    DeliveryPage.__pjx_descriptor__ = dataclasses.replace(
        DeliveryPage.__pjx_descriptor__, template_path=page
    )
    monkeypatch.setattr(bundle_module, "all_assets", lambda: ((css,), (js,)))
    return tmp_path


def _app(settings: PjxSettings) -> FastAPI:
    app = FastAPI()
    apply_setup(app, settings)

    @app.get("/page")
    def page():
        return DeliveryPage()

    # A catch-all, so a bundle request reaching it would render the card.
    @app.get("/{anything:path}")
    def catch_all():
        return DeliveryCard(id="card")

    return app


@pytest.fixture
def inline_client(card_assets: Path) -> Iterator[TestClient]:
    with TestClient(_app(PjxSettings())) as client:
        yield client


@pytest.fixture
def bundle_client(card_assets: Path) -> Iterator[TestClient]:
    with TestClient(_app(PjxSettings(assets="bundle"))) as client:
        yield client


def _bundle() -> AssetBundle:
    bundle = current_bundle()
    assert bundle is not None
    return bundle


def test_inline_cold_page_carries_each_asset_once(inline_client, card_assets):
    page = inline_client.get("/").text

    assert page.count(".card{color:red}") == 1
    assert page.count("window.cardRuns=") == 1
    # The closing ">" tells a fragment from pjx.js's own mention of the marker.
    assert 'hx-swap-oob="beforeend:head">' not in page
    token = asset_token(card_assets / "delivery_card.js")
    assert f'<script data-pjx-asset="{token}">' in page


def test_inline_fragment_carries_each_asset_once(inline_client):
    fragment = inline_client.get("/", headers=MOUNTED).text

    assert fragment.count(".card{color:red}") == 1
    assert fragment.count("window.cardRuns=") == 1


def test_inline_fragment_omits_nothing_the_client_lacks(inline_client):
    """The double-send fix drops only the second copy: the one copy stays."""
    fragment = inline_client.get("/", headers=MOUNTED).text

    assert "<style" in fragment
    assert "<script" in fragment


def test_bundle_cold_document_links_the_css_in_its_head(bundle_client):
    bundle = _bundle()
    page = bundle_client.get("/page").text

    assert page == (
        "<!DOCTYPE html><html><head><title>t</title>"
        f'<link rel="stylesheet" href="{bundle.css.url}">\n'
        f'<link rel="preload" href="{bundle.js.url}" as="script">\n'
        "</head><body><main>page</main></body></html>"
        f'<script src="{bundle.js.url}"></script>'
    )


def test_bundle_cold_page_without_a_head_links_the_css_ahead_of_it(bundle_client):
    bundle = _bundle()
    page = bundle_client.get("/").text

    assert page == (
        f'<link rel="stylesheet" href="{bundle.css.url}">\n'
        f'<link rel="preload" href="{bundle.js.url}" as="script">\n'
        '<div id="card" class="card">card</div>'
        f'<script src="{bundle.js.url}"></script>'
    )


def test_inline_cold_document_keeps_its_head_untouched(inline_client):
    page = inline_client.get("/page").text

    assert page.startswith(f"{PAGE}<style")


def test_bundle_fragment_carries_no_asset(bundle_client):
    fragment = bundle_client.get("/", headers=MOUNTED).text

    assert fragment == '<div id="card" class="card">card</div>'


def test_bundle_is_served_gzipped_and_immutable(bundle_client):
    bundle = _bundle()
    response = bundle_client.get(bundle.js.url, headers={"Accept-Encoding": "gzip"})

    assert response.status_code == 200
    assert response.headers["content-encoding"] == "gzip"
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert response.headers["vary"] == "Accept-Encoding"
    assert response.headers["content-type"] == "text/javascript; charset=utf-8"
    assert response.content == bundle.js.body
    assert "window.cardRuns=" in response.text


def test_bundle_is_served_plain_to_a_client_without_gzip(bundle_client):
    bundle = _bundle()
    response = bundle_client.get(
        bundle.css.url, headers={"Accept-Encoding": "identity"}
    )

    assert response.status_code == 200
    assert "content-encoding" not in response.headers
    assert response.headers["content-type"] == "text/css; charset=utf-8"
    assert response.content == bundle.css.body


def test_a_stale_digest_is_not_found(bundle_client):
    bundle = _bundle()

    response = bundle_client.get(bundle.js.url.replace(bundle.js.digest, "0" * 16))

    assert response.status_code == 404


def test_a_css_digest_under_the_js_name_is_not_found(bundle_client):
    bundle = _bundle()

    response = bundle_client.get(f"/_pjx/bundle.{bundle.css.digest}.js")

    assert response.status_code == 404


def test_an_inline_app_serves_no_bundle_route(inline_client):
    route_paths = [getattr(route, "path", "") for route in inline_client.app.routes]

    assert not any(path.startswith("/_pjx/") for path in route_paths)


@pytest.mark.parametrize(
    ("header", "accepted"),
    [
        ("gzip", True),
        ("gzip, deflate, br", True),
        ("br, GZIP;q=0.5", True),
        ("*", True),
        ("gzip;q=0", False),
        ("identity", False),
        ("", False),
        ("gzip;q=nope", False),
    ],
)
def test_accept_encoding_parsing(header: str, accepted: bool):
    assert _accepts_gzip(header) is accepted
