"""PJXPopover(portal=True) reparents the panel to document.body while open.

Mirrors tooltip's portal mechanism (tests/browser/builtins/pjx_tooltip/
test_collision.py) but for popover's click-toggle lifecycle:
rootOf()/triggerFor()/panelForToggle() must keep resolving correctly once
the panel alone has moved, and the app-level hazards described in #1053
(scroll-close, an outside-click false positive from the panel itself, a
host removed while portalled) must be handled generically here instead.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from playwright.sync_api import Page

CONTROLLER = (
    Path(__file__).resolve().parents[4]
    / "pyjinhx"
    / "builtins"
    / "pjx_popover"
    / "pjx_popover.js"
)

# Bare data-pjx-toggle (no explicit panel id), the shape PJXPopoverTrigger
# renders: panelForToggle() must resolve it via root -> panel, which is the
# lookup portal breaks if the panel is simply moved without bookkeeping.
STYLE = """
<style>
  body { margin: 0; }
  .pjx-popover { position: relative; display: inline-block; }
  .pjx-popover__panel { position: absolute; top: calc(100% + 4px); left: 0;
                        width: 200px; height: 150px; }
  .pjx-popover__panel[hidden] { display: none !important; }
  dialog { margin: 0; inset: 40px auto auto 40px; padding: 0; }
</style>
"""

ROOT = """
  <div id="root" class="pjx-popover" data-pjx-popover data-pjx-popover-portal
       style="position: absolute; left: 10px; top: 10px;">
    <button data-pjx-toggle style="width: 100px; height: 30px;">t</button>
    <div id="panel" class="pjx-popover__panel" data-pjx-popover-panel hidden>
      <div id="panel-inner" style="height: 400px; overflow-y: auto;">
        <div style="height: 1000px;">p</div>
      </div>
    </div>
  </div>
"""

PAGE = f"""
{STYLE}
<div id="host">{ROOT}</div>
<!-- Taller than the viewport, so the page itself can scroll. -->
<div style="height: 1000px;"></div>
"""

# A stand-in for PJXDrawer: a clipping box kept transformed by its slide-in
# animation, inside a modal dialog that clips too. The 150px panel under the
# trigger reaches past both.
IN_DRAWER = f"""
{STYLE}
<dialog id="dialog" style="border: 0; width: 300px; height: 200px; overflow: hidden;">
  <div id="box" style="position: absolute; left: 50px; top: 20px; width: 200px;
       height: 100px; overflow: hidden; transform: translateX(0);">{ROOT}</div>
</dialog>
"""

# Buttons around the popover, and one inside its panel, for the keyboard.
KEYBOARD_DIALOG = f"""
{STYLE}
<dialog id="dialog" style="width: 300px; height: 200px;">
  <button id="before">before</button>
  {ROOT.replace('<div style="height: 1000px;">p</div>', '<button id="inside">inside</button>')}
</dialog>
"""

# An app's own transform on the dialog makes it the containing block of
# every fixed box inside it.
TRANSFORMED_DIALOG = f"""
{STYLE}
<dialog id="dialog" style="border: 5px solid; width: 300px; height: 300px;
        transform: translate(10px, 10px);">{ROOT}</dialog>
"""


def _load(page: Page, markup: str = PAGE) -> None:
    page.set_viewport_size({"width": 400, "height": 400})
    page.set_content(markup)
    page.add_script_tag(content=CONTROLLER.read_text())
    if markup != PAGE:
        page.evaluate("document.getElementById('dialog').showModal()")


def _panel_parent_id(page: Page) -> str | None:
    return page.evaluate(
        "document.getElementById('panel').parentElement"
        " && document.getElementById('panel').parentElement.id"
    )


def _wait_two_frames(page: Page) -> None:
    # A scroll event fires on the frame after the scroll, so two frames are
    # enough for any scroll-close to have run.
    page.evaluate(
        "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )


def _panel_rect(page: Page) -> dict[str, float]:
    return page.evaluate(
        "() => { const r = document.getElementById('panel').getBoundingClientRect();"
        " return {left: r.left, top: r.top, right: r.right}; }"
    )


def _trigger_rect(page: Page) -> dict[str, float]:
    return page.evaluate(
        "document.querySelector('[data-pjx-toggle]').getBoundingClientRect().toJSON()"
    )


def test_portal_reparents_the_panel_to_document_body_on_open(page: Page):
    _load(page)
    page.click("[data-pjx-toggle]")
    assert page.evaluate(
        "document.getElementById('panel').parentElement === document.body"
    )


def test_portal_restores_the_panel_to_its_original_parent_on_close(page: Page):
    _load(page)
    page.click("[data-pjx-toggle]")
    page.click("[data-pjx-toggle]")  # close
    assert _panel_parent_id(page) == "root"


def test_bare_toggle_still_finds_the_panel_after_a_portal_round_trip(page: Page):
    # Regression guard: panelForToggle() walks root.querySelector(), which
    # can no longer see a panel moved out to document.body. A second toggle
    # click must still reopen it rather than silently doing nothing.
    _load(page)
    page.click("[data-pjx-toggle]")  # open, portals
    page.click("[data-pjx-toggle]")  # close, restores
    page.click("[data-pjx-toggle]")  # reopen
    assert page.evaluate("document.getElementById('panel').hidden") is False
    assert page.evaluate(
        "document.getElementById('panel').parentElement === document.body"
    )


def test_outside_click_closes_and_restores_a_portalled_popover(page: Page):
    _load(page)
    page.click("[data-pjx-toggle]")
    page.mouse.click(390, 390)  # far corner, outside root and outside panel
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert _panel_parent_id(page) == "root"


def test_click_inside_the_portalled_panel_does_not_close_it(page: Page):
    """Fails when the outside-click check misses the panel, or the panel is off screen.

    Off screen, the click scrolls the panel into view first, and that scroll
    closes it a frame later.
    """
    # Once portalled the panel is no longer a DOM descendant of root, so the
    # naive `rootOf(panel).contains(click target)` outside-check would see
    # this click as outside and close the popover on itself.
    _load(page)
    page.click("[data-pjx-toggle]")
    page.click("#panel-inner")
    _wait_two_frames(page)
    assert page.evaluate("document.getElementById('panel').hidden") is False


def test_the_portalled_panel_opens_right_under_its_trigger(page: Page):
    """Fails when position() leaves a portalled panel on its CSS offsets.

    On body, `top: calc(100% + 4px); left: 0` resolves against the page, not
    the trigger, so the panel lands at the page's bottom-left corner.
    """
    _load(page)
    page.click("[data-pjx-toggle]")
    # Trigger at 10..110 x 10..40; the panel hangs 4px below its left edge.
    assert _panel_rect(page) == {"left": 10, "top": 44, "right": 210}


@pytest.mark.parametrize(
    "align_class", ["pjx-popover--align-end", "pjx-dropdown--align-end"]
)
def test_a_portalled_end_aligned_panel_lines_up_with_the_trigger_end(
    page: Page, align_class: str
):
    """Fails when alignOf() misses the class, or position() ignores the alignment.

    The `--align-end` CSS rule no longer reaches a panel on body, so the
    controller has to right-align it itself, for PJXDropdown's class too.
    """
    _load(page)
    page.evaluate(
        "c => { const root = document.getElementById('root');"
        " root.classList.add(c); root.style.left = '150px'; }",
        align_class,
    )
    page.click("[data-pjx-toggle]")
    # Trigger at 150..250; a 200px panel ending there starts at 50.
    assert _panel_rect(page) == {"left": 50, "top": 44, "right": 250}


def test_escape_closes_and_restores_a_portalled_popover(page: Page):
    _load(page)
    page.click("[data-pjx-toggle]")
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert _panel_parent_id(page) == "root"


def test_scroll_closes_an_open_portalled_popover(page: Page):
    # A portalled trigger's row can scroll out from under a panel fixed at
    # its old measured position; there is no reposition-on-scroll for
    # popovers (unlike tooltip), so the fix is to close instead.
    _load(page)
    page.click("[data-pjx-toggle]")
    page.evaluate("window.scrollTo(0, 1)")
    page.wait_for_timeout(50)
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert _panel_parent_id(page) == "root"


def test_scroll_inside_the_portalled_panel_does_not_close_it(page: Page):
    _load(page)
    page.click("[data-pjx-toggle]")
    page.evaluate("document.getElementById('panel-inner').scrollTop = 50")
    page.wait_for_timeout(50)
    assert page.evaluate("document.getElementById('panel').hidden") is False


def test_removing_the_host_while_portalled_drops_the_orphaned_panel_on_close(
    page: Page,
):
    _load(page)
    page.click("[data-pjx-toggle]")
    assert page.evaluate(
        "document.getElementById('panel').parentElement === document.body"
    )
    page.evaluate("document.getElementById('root').remove()")
    page.keyboard.press("Escape")
    # No parent left to restore into: the panel is dropped rather than kept
    # dangling, attached to a detached tree nobody can see or reach again.
    assert page.evaluate("document.getElementById('panel')") is None


def test_no_portal_leaves_the_panel_in_place(page: Page):
    _load(page)
    page.evaluate(
        "document.getElementById('root').removeAttribute('data-pjx-popover-portal')"
    )
    page.click("[data-pjx-toggle]")
    assert _panel_parent_id(page) == "root"


def test_inside_a_modal_dialog_the_portalled_panel_opens_on_top_of_it(page: Page):
    """Fails when the panel is portalled to document.body.

    Body sits under the dialog's top layer, so the panel would paint behind
    the dialog and its backdrop, where no click can reach it.
    """
    _load(page, IN_DRAWER)
    page.click("[data-pjx-toggle]")
    trigger = _trigger_rect(page)
    assert _panel_rect(page) == {
        "left": trigger["left"],
        "top": trigger["bottom"] + 4,
        "right": trigger["left"] + 200,
    }
    # Below the box (bottom 160) and the dialog (bottom 240), inside the panel.
    assert page.evaluate(
        "document.getElementById('panel').contains(document.elementFromPoint(150, 245))"
    )
    page.click("#panel-inner", position={"x": 50, "y": 140})
    _wait_two_frames(page)
    assert page.evaluate("document.getElementById('panel').hidden") is False


def test_inside_a_transformed_dialog_the_portalled_panel_stays_under_its_trigger(
    page: Page,
):
    """Fails when position() ignores the dialog's transform, or the panel goes to body.

    A transformed dialog re-bases the fixed panel's left/top onto its own
    padding box, so uncorrected viewport coordinates land the panel off to
    the side by the dialog's offset.
    """
    _load(page, TRANSFORMED_DIALOG)
    page.click("[data-pjx-toggle]")
    trigger = _trigger_rect(page)
    assert _panel_rect(page) == {
        "left": trigger["left"],
        "top": trigger["bottom"] + 4,
        "right": trigger["left"] + 200,
    }
    assert page.evaluate(
        "document.getElementById('panel').contains(document.elementFromPoint(150, 200))"
    )


def test_inside_a_dialog_moved_by_translate_the_panel_stays_under_its_trigger(
    page: Page,
):
    """Fails when the containing block is found by looking for ``transform``,
    ``filter`` and ``perspective`` only: ``translate`` holds fixed boxes too."""
    _load(
        page,
        TRANSFORMED_DIALOG.replace(
            "transform: translate(10px, 10px)", "translate: 10px 10px"
        ),
    )
    page.click("[data-pjx-toggle]")
    trigger = _trigger_rect(page)
    assert _panel_rect(page) == {
        "left": trigger["left"],
        "top": trigger["bottom"] + 4,
        "right": trigger["left"] + 200,
    }


@pytest.mark.parametrize(
    "app_css",
    [
        "dialog div:empty { margin-top: 30px; }",
        "dialog div:empty { display: none; }",
    ],
)
def test_app_css_on_empty_divs_does_not_move_the_panel(page: Page, app_css: str):
    """Fails when the empty probe that finds the containing block takes the
    app's styles: a margin moves it, display: none gives it no box."""
    _load(
        page,
        f"<style>{app_css}</style>"
        + TRANSFORMED_DIALOG.replace(
            "transform: translate(10px, 10px)", "translate: 10px 10px"
        ),
    )
    page.click("[data-pjx-toggle]")
    trigger = _trigger_rect(page)
    assert _panel_rect(page) == {
        "left": trigger["left"],
        "top": trigger["bottom"] + 4,
        "right": trigger["left"] + 200,
    }


def test_escape_inside_a_portalled_panel_closes_only_the_popover(page: Page):
    """Fails when Escape is left to reach the dialog, or focus is not handed back.

    The dialog closes on an Escape nobody claimed, so the press that closes
    the popover must stop there; and focus inside the panel would be lost
    when the panel hides, so it goes back to the trigger.
    """
    _load(page, KEYBOARD_DIALOG)
    page.focus("[data-pjx-toggle]")
    page.keyboard.press("Enter")
    page.focus("#inside")
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert page.evaluate("document.getElementById('dialog').open") is True
    assert page.evaluate(
        "document.activeElement === document.querySelector('[data-pjx-toggle]')"
    )
    # With nothing left to close, Escape is the dialog's again.
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('dialog').open") is False
