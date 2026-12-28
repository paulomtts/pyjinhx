"""An open tip can be dismissed with Escape and hovered without vanishing.

Real Chromium, the shipped stylesheet and controller: the pointer must be able
to move from the trigger onto the tip, and Escape must hide the tip without
the pointer or focus moving.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from playwright.sync_api import Page

BUILTINS = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins"

CSS = "".join(
    f"<style>{path.read_text()}</style>"
    for path in (
        BUILTINS / "pjx_tooltip" / "pjx_tooltip.css",
        BUILTINS / "pjx_tooltip_content" / "pjx_tooltip_content.css",
    )
)

VISIBLE = ".pjx-tooltip__tip--visible"


def _tooltip(portal: bool = False) -> str:
    flag = " data-pjx-tooltip-portal" if portal else ""
    return (
        f'<span id="root" class="pjx-tooltip" data-pjx-tooltip-placement="bottom"{flag}>'
        '<span class="pjx-tooltip__trigger" tabindex="0">hover <b id="bold">me</b></span>'
        '<span id="tip" class="pjx-tooltip__tip" role="tooltip" hidden>'
        "a fairly long tip text</span></span>"
    )


def _load(page: Page, body: str) -> None:
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(
        f'{CSS}<body style="margin: 0"><div style="padding: 200px">{body}</div></body>'
    )
    page.add_script_tag(
        content=(BUILTINS / "pjx_tooltip" / "pjx_tooltip.js").read_text()
    )


def _settle(page: Page) -> None:
    # Hiding waits out an 80ms grace period, so give it a beat past that.
    page.wait_for_timeout(250)


def _tip_is_shown(page: Page) -> bool:
    return page.locator(VISIBLE).count() == 1


@pytest.mark.parametrize("how", ["hover", "focus"])
def test_escape_hides_the_open_tip(page: Page, how: str):
    """Fails when Escape leaves the tip open: only moving the pointer away or
    blurring the trigger hid it."""
    _load(page, _tooltip())
    if how == "hover":
        page.hover(".pjx-tooltip__trigger")
    else:
        page.focus(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.keyboard.press("Escape")
    _settle(page)
    assert not _tip_is_shown(page)


def test_a_dismissed_tip_stays_hidden_while_the_pointer_stays(page: Page):
    """Fails when Escape does not hide the tip, or when moving onto another part
    of the same trigger brings it straight back."""
    _load(page, _tooltip())
    page.hover(".pjx-tooltip__trigger", position={"x": 5, "y": 5})
    page.wait_for_selector(VISIBLE)
    page.keyboard.press("Escape")
    page.hover("#bold")
    _settle(page)
    assert not _tip_is_shown(page)

    # Leaving and coming back shows it again.
    page.mouse.move(700, 500)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)


def test_the_first_escape_in_a_modal_closes_only_the_tip(page: Page):
    """Fails when Escape does not hide the tip, or when the same press also
    closes the dialog around it."""
    _load(page, f'<dialog id="host">{_tooltip()}</dialog>')
    page.evaluate("document.getElementById('host').showModal()")
    page.focus(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)

    page.keyboard.press("Escape")
    _settle(page)
    assert not _tip_is_shown(page)
    assert page.evaluate("document.getElementById('host').open")

    page.keyboard.press("Escape")
    assert not page.evaluate("document.getElementById('host').open")


@pytest.mark.parametrize("portal", [False, True])
def test_the_pointer_can_move_onto_the_tip(page: Page, portal: bool):
    """Fails while the tip ignores the pointer, or while leaving the trigger for
    a portalled tip (no longer inside the tooltip root) hides it."""
    _load(page, _tooltip(portal))
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.wait_for_timeout(150)  # the fade-in
    box = page.locator("#tip").bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    _settle(page)
    assert _tip_is_shown(page)

    # Leaving the tip for the page hides it.
    page.mouse.move(700, 500, steps=4)
    _settle(page)
    assert not _tip_is_shown(page)


def test_a_tip_dismissed_while_focused_shows_again_after_focus_leaves(page: Page):
    """Fails when a dismissal outlives the focus it was made under: tabbing
    away and then hovering the trigger shows nothing."""
    _load(page, _tooltip() + '<button id="away">away</button>')
    page.focus(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.keyboard.press("Escape")
    page.focus("#away")
    _settle(page)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
