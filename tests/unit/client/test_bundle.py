"""BUNDLE mode's build: what goes in each file, in what order, under what name."""

from __future__ import annotations

import gzip
from pathlib import Path

import pytest

from pyjinhx.client import bundle as bundle_module
from pyjinhx.client import (
    read_loading_indicator_js,
    read_page_loader_js,
    read_pjx_runtime,
    read_pjx_style_css,
    read_pjx_theme_css,
    read_vendored_htmx,
)
from pyjinhx.client.bundle import BUNDLE_URL_PREFIX, build_bundle
from pyjinhx.config import PjxSettings
from pyjinhx.document.template_blocks import InlineAsset

BUILTINS = Path(bundle_module.__file__).resolve().parents[1] / "builtins"
BUILTIN_CSS = BUILTINS / "pjx_button" / "pjx_button.css"


@pytest.fixture
def app_assets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Point the build at a fixed asset set: two app files of each kind, an
    inline block of each kind, and one real builtin stylesheet.

    Fixed rather than read off every class the test process imported, whose
    descriptors point at other tests' temporary files.
    """
    files = {
        "a.css": ".a{color:red}",
        "z.css": ".z{color:blue}",
        "a.js": "window.a=1",
        "z.js": "window.z=1",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    card = tmp_path / "card.pjx"
    card.write_text(
        "<div>card</div>\n{#css\n.card{color:green}\n#}\n{#js\nwindow.card=1\n#}\n"
    )
    css = (
        tmp_path / "z.css",
        InlineAsset(card, "css"),
        tmp_path / "a.css",
        BUILTIN_CSS,
    )
    js = (tmp_path / "z.js", InlineAsset(card, "js"), tmp_path / "a.js")
    monkeypatch.setattr(bundle_module, "all_assets", lambda: (css, js))
    return tmp_path


def _text(body: bytes) -> str:
    return body.decode("utf-8")


# Unminified, so each part reads as written and can be found by its source text.
READABLE = PjxSettings(assets="bundle", bundle_minify=False)


def test_js_starts_with_the_runtime_in_inject_order(app_assets):
    js = _text(build_bundle(READABLE).js.body)

    order = [
        js.index(read_vendored_htmx()),
        js.index(read_pjx_runtime()),
        js.index(read_loading_indicator_js()),
        js.index(read_page_loader_js()),
        js.index("window.a=1"),
    ]
    assert order == sorted(order)
    assert js.startswith("/* htmx */\n")


def test_component_js_follows_the_runtime_in_path_order(app_assets):
    js = _text(build_bundle(READABLE).js.body)

    assert js.index("window.a=1") < js.index("window.card=1") < js.index("window.z=1")


def test_every_js_part_ends_with_a_statement_break(app_assets):
    js = _text(build_bundle(READABLE).js.body)

    assert "window.a=1\n;\n" in js


def test_css_puts_the_runtime_style_then_builtin_then_app(app_assets):
    css = _text(build_bundle(READABLE).css.body)

    order = [
        css.index(read_pjx_style_css()),
        css.index(BUILTIN_CSS.read_text()),
        css.index(".a{color:red}"),
        css.index(".card{color:green}"),
        css.index(".z{color:blue}"),
    ]
    assert order == sorted(order)


def test_the_theme_sheet_leads_the_css_only_when_the_theme_is_on(app_assets):
    without = _text(build_bundle(READABLE).css.body)
    themed = _text(build_bundle(READABLE.merge(theme="default")).css.body)

    assert read_pjx_theme_css() not in without
    assert themed.index(read_pjx_theme_css()) < themed.index(read_pjx_style_css())


def test_inline_block_bodies_are_in_the_bundles(app_assets):
    bundle = build_bundle(READABLE)

    assert "/* card.pjx#css */\n.card{color:green}" in _text(bundle.css.body)
    assert "/* card.pjx#js */\nwindow.card=1" in _text(bundle.js.body)


def test_part_labels_name_the_file_not_its_directory(app_assets):
    bundle = build_bundle(READABLE)

    assert str(app_assets) not in _text(bundle.css.body)
    assert str(app_assets) not in _text(bundle.js.body)


def test_extra_files_go_before_and_after_pyjinhx_content(app_assets):
    for name, text in {
        "vendor.js": "window.vendor=1",
        "late.js": "window.late=1",
        "reset.css": ".reset{}",
        "site.css": ".site{}",
    }.items():
        (app_assets / name).write_text(text)
    bundle = build_bundle(
        PjxSettings(
            assets="bundle",
            bundle_minify=False,
            bundle_js_before=(app_assets / "vendor.js",),
            bundle_js_after=(str(app_assets / "late.js"),),
            bundle_css_before=(app_assets / "reset.css",),
            bundle_css_after=(app_assets / "site.css",),
        )
    )
    js = _text(bundle.js.body)
    css = _text(bundle.css.body)

    assert js.index("window.vendor=1") < js.index(read_vendored_htmx())
    assert js.index("window.z=1") < js.index("window.late=1")
    assert css.index(".reset{}") < css.index(read_pjx_style_css())
    assert css.index(".z{color:blue}") < css.index(".site{}")


def test_bundles_are_minified_by_default(app_assets):
    (app_assets / "a.js").write_text("// note\nwindow.a = 1;\n")
    (app_assets / "a.css").write_text("/* note */\n.a {\n  color: red;\n}\n")
    bundle = build_bundle(PjxSettings(assets="bundle"))
    js = _text(bundle.js.body)
    css = _text(bundle.css.body)

    assert "window.a=1;" in js
    assert ".a{color:red;}" in css
    assert "note" not in js + css
    assert "/* htmx */" not in js
    readable = build_bundle(READABLE)
    assert len(bundle.js.body) < len(readable.js.body)
    assert len(bundle.css.body) < len(readable.css.body)


def test_an_unminified_bundle_keeps_each_part_as_written(app_assets):
    (app_assets / "a.js").write_text("// note\nwindow.a = 1;\n")
    js = _text(build_bundle(READABLE).js.body)

    assert "/* a.js */\n// note\nwindow.a = 1;\n" in js


def test_a_missing_extra_file_fails_the_build(app_assets):
    with pytest.raises(OSError):
        build_bundle(
            PjxSettings(assets="bundle", bundle_js_after=(app_assets / "gone.js",))
        )


def test_the_digest_is_stable_across_builds(app_assets):
    first = build_bundle(PjxSettings(assets="bundle"))
    second = build_bundle(PjxSettings(assets="bundle"))

    assert first == second


def test_the_digest_changes_with_the_content(app_assets):
    before = build_bundle(PjxSettings(assets="bundle"))
    (app_assets / "a.js").write_text("window.a=2")
    after = build_bundle(PjxSettings(assets="bundle"))

    assert after.js.digest != before.js.digest
    assert after.css.digest == before.css.digest


def test_the_url_carries_the_digest_and_kind(app_assets):
    bundle = build_bundle(PjxSettings(assets="bundle"))

    assert bundle.js.url == f"{BUNDLE_URL_PREFIX}{bundle.js.digest}.js"
    assert bundle.css.url == f"{BUNDLE_URL_PREFIX}{bundle.css.digest}.css"
    assert bundle.js.media_type == "text/javascript; charset=utf-8"
    assert bundle.css.media_type == "text/css; charset=utf-8"


def test_the_gzipped_body_decompresses_to_the_body(app_assets):
    bundle = build_bundle(PjxSettings(assets="bundle"))

    assert gzip.decompress(bundle.js.gzipped) == bundle.js.body
    assert gzip.decompress(bundle.css.gzipped) == bundle.css.body
    assert len(bundle.js.gzipped) < len(bundle.js.body)
