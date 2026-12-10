"""BUNDLE mode's cold render: the bundle's two tags stand in for every asset."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from pyjinhx.client import bundle as bundle_module
from pyjinhx.client.bundle import current_bundle
from pyjinhx.client.inject import inject_runtime
from pyjinhx.config import PjxSettings, configure_pyjinhx, shutdown_pyjinhx
from pyjinhx.rendering.assets import AssetMode, emit_assets
from pyjinhx.rendering.session import RenderSession, request_scope


@pytest.fixture
def bundled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    css = tmp_path / "box.css"
    css.write_text(".box{color:red}")
    js = tmp_path / "box.js"
    js.write_text("window.box=1")
    monkeypatch.setattr(bundle_module, "all_assets", lambda: ((css,), (js,)))
    configure_pyjinhx(PjxSettings(assets="bundle", theme="default"))
    yield tmp_path
    shutdown_pyjinhx()


def _bundle_session(assets: Path) -> RenderSession:
    session = RenderSession()
    session.css_mode = AssetMode.BUNDLE
    session.js_mode = AssetMode.BUNDLE
    session.css_assets.add(assets / "box.css")
    session.js_assets.add(assets / "box.js")
    return session


def test_configure_publishes_and_shutdown_drops_the_bundle(bundled):
    assert current_bundle() is not None
    shutdown_pyjinhx()
    assert current_bundle() is None


def test_inline_settings_publish_no_bundle():
    configure_pyjinhx(PjxSettings())
    try:
        assert current_bundle() is None
    finally:
        shutdown_pyjinhx()


def test_a_cold_render_puts_the_css_in_the_head_and_the_script_after(bundled):
    bundle = current_bundle()
    assert bundle is not None
    session = _bundle_session(bundled)

    inject_runtime(session)

    assert session.head_tags == (
        f'<link rel="stylesheet" href="{bundle.css.url}">\n'
        f'<link rel="preload" href="{bundle.js.url}" as="script">'
    )
    assert emit_assets(session) == f'<script src="{bundle.js.url}"></script>'
    assert session.theme_style is None
    assert session.delivered_assets == set()


def test_a_fragment_emits_no_asset(bundled):
    session = _bundle_session(bundled)

    inject_runtime(session, "[]")

    assert session.head_tags is None
    assert emit_assets(session) == ""


def test_a_request_scope_follows_the_configured_delivery(bundled):
    with request_scope() as session:
        assert session.css_mode is AssetMode.BUNDLE
        assert session.js_mode is AssetMode.BUNDLE


def test_bundle_mode_without_a_built_bundle_refuses_to_render():
    session = RenderSession()
    session.js_mode = AssetMode.BUNDLE

    with pytest.raises(RuntimeError, match="assets='bundle'"):
        inject_runtime(session)


def test_bundled_js_with_inline_css_keeps_the_inline_runtime_style(bundled):
    bundle = current_bundle()
    assert bundle is not None
    session = RenderSession()
    session.js_mode = AssetMode.BUNDLE

    inject_runtime(session)

    assert session.runtime_script == f'<script src="{bundle.js.url}"></script>'
    assert session.head_tags == (
        f'<link rel="preload" href="{bundle.js.url}" as="script">'
    )
    assert session.runtime_style is not None
    assert session.runtime_style.startswith('<style id="pjx-style">')
    assert session.theme_style is not None
