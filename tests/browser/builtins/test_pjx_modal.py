"""The modal's surface resolves from the theme, or from its light fallback without one."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from pyjinhx.client import read_pjx_theme_css

if TYPE_CHECKING:
    from playwright.sync_api import Page

MODAL_CSS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_modal"
    / "pjx_modal.css"
)

BODY = (
    '<dialog id="m" class="pjx-modal">'
    '<div id="box" class="pjx-modal__box">x</div>'
    "</dialog>"
)


def _box_background(page: Page, head: str, html_attrs: str = "") -> str:
    page.set_content(
        f"<html {html_attrs}><head>{head}"
        f"<style>{MODAL_CSS.read_text()}</style></head>"
        f"<body>{BODY}</body></html>"
    )
    page.evaluate("document.getElementById('m').showModal()")
    return page.evaluate(
        "getComputedStyle(document.getElementById('box')).backgroundColor"
    )


def test_modal_box_uses_the_light_fallback_without_a_theme(page: Page):
    assert _box_background(page, head="") == "rgb(255, 255, 255)"


def test_modal_box_follows_the_dark_theme(page: Page):
    page.emulate_media(color_scheme="light")
    theme = f"<style>{read_pjx_theme_css()}</style>"
    background = _box_background(page, head=theme, html_attrs='data-pjx-theme="dark"')
    assert background == "rgb(24, 24, 27)"


def test_the_modal_never_holds_fixed_boxes_inside_it(page: Page):
    """Fails when the open or close animation transforms the dialog.

    A transform on the dialog, even an identity one left by a forwards fill,
    makes it the containing block of every position: fixed box inside it, so
    a portalled panel's viewport coordinates would count from the dialog and
    its overflow would clip the panel.
    """
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(
        f"<html><head><style>{MODAL_CSS.read_text()}</style></head><body>"
        '<dialog id="m" class="pjx-modal"><div class="pjx-modal__box">x</div>'
        '<div id="fixed" style="position: fixed; left: 0; top: 0;'
        ' width: 20px; height: 20px;"></div></dialog></body></html>'
    )
    at_origin = (
        "() => { const r = document.getElementById('fixed').getBoundingClientRect();"
        " return r.left === 0 && r.top === 0; }"
    )
    settle = (
        "Promise.all(document.getElementById('m').getAnimations().map(a => a.finished))"
    )
    page.evaluate("document.getElementById('m').showModal()")
    assert page.evaluate(at_origin), "while opening"
    page.evaluate(settle)
    assert page.evaluate(at_origin), "open"
    page.evaluate(
        "() => { const m = document.getElementById('m');"
        " m.classList.add('pjx-modal--closing');"
        " return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }"
    )
    assert page.evaluate(at_origin), "while closing"


def test_the_modal_slides_down_into_place_as_it_opens(page: Page):
    """Fails when the open animation only fades: the dialog then starts where it ends."""
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(f"<style>{MODAL_CSS.read_text()}</style>{BODY}")
    tops = page.evaluate(
        "() => { const m = document.getElementById('m'); m.showModal();"
        " const [opening] = m.getAnimations(); opening.pause(); opening.currentTime = 0;"
        " const start = m.getBoundingClientRect().top; opening.finish();"
        " return [start, m.getBoundingClientRect().top]; }"
    )
    assert tops[1] - tops[0] == 8  # 0.5rem
