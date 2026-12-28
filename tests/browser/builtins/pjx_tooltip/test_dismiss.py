"""An open tip can be dismissed with Escape, and never stands in the pointer's way.

Real Chromium, the shipped stylesheet and controller: Escape must hide the tip
without the pointer or focus moving, and a shown tip must not take clicks
meant for what lies under it.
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


def _stacked(portal: bool) -> str:
    """Two icon buttons, one above the other, each with a tip on top."""
    flag = " data-pjx-tooltip-portal" if portal else ""
    return "".join(
        f'<div><span class="pjx-tooltip" data-pjx-tooltip-placement="top"{flag}>'
        f'<button id="{name}" class="pjx-tooltip__trigger" style="width: 32px;'
        f' height: 32px; margin: 2px 0" onclick="window.clicked = this.id">+</button>'
        f'<span class="pjx-tooltip__tip" role="tooltip" hidden>{name} tip</span>'
        "</span></div>"
        for name in ("upper", "lower")
    )


@pytest.mark.parametrize("portal", [False, True])
def test_a_shown_tip_does_not_block_the_button_under_it(page: Page, portal: bool):
    """Fails when a shown tip takes pointer events: moving up from the lower
    button lands on its tip, which stays open over the upper button and takes
    its click."""
    _load(page, _stacked(portal))
    lower = page.locator("#lower").bounding_box()
    upper = page.locator("#upper").bounding_box()
    assert lower is not None and upper is not None
    x = lower["x"] + lower["width"] / 2
    page.mouse.move(x, lower["y"] + lower["height"] / 2)
    page.wait_for_selector(VISIBLE)
    page.wait_for_timeout(150)  # the fade-in
    page.mouse.move(x, upper["y"] + upper["height"] / 2, steps=10)
    page.mouse.down()
    page.mouse.up()
    assert page.evaluate("window.clicked") == "upper"
