"""PJXSelect — ``portal`` reparents the whole root to escape a clipping ancestor.

Unlike PJXTooltip's tip (a sibling of its trigger), the select's panel is a
*child* of its root, so moving the whole root — not just the panel — keeps
the panel's absolute positioning relative to it unchanged and every
``.closest('[data-pjx-select]')`` lookup resolving wherever it lands.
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
    / "pjx_select"
    / "pjx_select.js"
)

STYLE = """
<style>
  body { margin: 0; }
  .pjx-select { position: relative; display: inline-block; }
  .pjx-select__panel { position: absolute; top: calc(100% + 4px); left: 0; }
  .pjx-select__panel[hidden] { display: none !important; }
  dialog { margin: 0; inset: 40px auto auto 40px; padding: 0; }
</style>
"""

ROOT = """
  <div id="root" class="pjx-select" data-pjx-select data-name="fruit" PORTAL>
    <select name="fruit" hidden>
      <option value="a">Apple</option>
      <option value="b">Banana</option>
    </select>
    <button type="button" class="pjx-select__trigger" data-pjx-select-trigger
            aria-haspopup="listbox" aria-expanded="false">
      <span class="pjx-select__label">Select…</span>
    </button>
    <div id="panel" class="pjx-select__panel" data-pjx-select-panel hidden role="listbox">
      <button type="button" class="pjx-select__option" data-pjx-select-option
              data-value="a" aria-selected="false" role="option">Apple</button>
      <button type="button" class="pjx-select__option" data-pjx-select-option
              data-value="b" aria-selected="false" role="option">Banana</button>
    </div>
  </div>
"""

# A narrow, clipping ancestor around the select: the #1054 scenario (a drawer,
# a scrollable list, a modal) that clips an unportalled panel.
BOXED = f"""
<div id="box" style="position: relative; width: 60px; height: 60px; overflow: hidden;">
{ROOT}
</div>
"""

PORTAL = BOXED.replace("PORTAL", "data-pjx-select-portal")
NO_PORTAL = BOXED.replace(" PORTAL", "")

# A stand-in for PJXDrawer: a clipping box kept transformed by its slide-in
# animation, inside a modal dialog that clips too. The open panel hangs below
# both.
IN_DRAWER = f"""
<dialog id="dialog" style="border: 0; width: 300px; height: 60px; overflow: hidden;">
  <div id="box" style="position: absolute; left: 50px; top: 10px; width: 120px;
       height: 40px; overflow: hidden; transform: translateX(0);">{ROOT}</div>
</dialog>
""".replace("PORTAL", "data-pjx-select-portal")

# An app's own transform on the dialog makes it the containing block of
# every fixed box inside it, the portalled root included.
TRANSFORMED_DIALOG = f"""
<dialog id="dialog" style="border: 5px solid; width: 300px; height: 200px;
        transform: translate(10px, 10px);">{ROOT}</dialog>
""".replace("PORTAL", "data-pjx-select-portal")

TRIGGER_RECT = "document.querySelector('[data-pjx-select-trigger]').getBoundingClientRect().toJSON()"

# Is the Banana option the topmost element at its own centre?
BANANA_ON_TOP = """() => {
    const option = document.querySelector('[data-value="b"]');
    const r = option.getBoundingClientRect();
    return option.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
}"""


def _load(page: Page, markup: str) -> None:
    page.set_content(STYLE + markup)
    page.add_script_tag(content=CONTROLLER.read_text())
    if "<dialog" in markup:
        page.evaluate("document.getElementById('dialog').showModal()")


def test_without_portal_the_root_stays_put_while_open(page: Page):
    _load(page, NO_PORTAL)
    page.click("[data-pjx-select-trigger]")
    assert page.evaluate(
        "document.getElementById('root').parentElement === document.getElementById('box')"
    )


def test_portal_reparents_the_whole_root_to_document_body_while_open(page: Page):
    _load(page, PORTAL)
    page.click("[data-pjx-select-trigger]")
    assert page.evaluate(
        "document.getElementById('root').parentElement === document.body"
    )


def test_portal_restores_the_root_to_its_original_parent_on_close(page: Page):
    _load(page, PORTAL)
    page.click("[data-pjx-select-trigger]")
    page.click("body")  # clicking outside closes the select
    assert page.evaluate(
        "document.getElementById('root').parentElement === document.getElementById('box')"
    )


def test_portal_keeps_the_trigger_visually_in_place(page: Page):
    _load(page, PORTAL)
    before = page.evaluate(
        "document.querySelector('[data-pjx-select-trigger]').getBoundingClientRect().toJSON()"
    )
    page.click("[data-pjx-select-trigger]")
    after = page.evaluate(
        "document.querySelector('[data-pjx-select-trigger]').getBoundingClientRect().toJSON()"
    )
    assert after["left"] == before["left"]
    assert after["top"] == before["top"]


def test_clicking_an_option_still_selects_it_after_reparenting(page: Page):
    # Regression guard for the live-DOM-containment lookups (rootOf/partsOf):
    # they must still resolve correctly once the root is no longer a
    # descendant of its original parent.
    _load(page, PORTAL)
    page.click("[data-pjx-select-trigger]")
    page.click('[data-pjx-select-option][data-value="b"]')
    assert (
        page.evaluate(
            "document.querySelector('[data-value=\"b\"]').getAttribute('aria-selected')"
        )
        == "true"
    )
    assert page.evaluate("document.getElementById('panel').hidden") is True
    # And it closed back into its original parent, not stranded on body.
    assert page.evaluate(
        "document.getElementById('root').parentElement === document.getElementById('box')"
    )


def test_inside_a_modal_dialog_the_portalled_select_opens_on_top_of_it(page: Page):
    """Fails when the root is portalled to document.body.

    Body sits under the dialog's top layer, so the trigger and panel would
    paint behind the dialog and its backdrop, where no click can reach them.
    """
    _load(page, IN_DRAWER)
    before = page.evaluate(TRIGGER_RECT)
    page.click("[data-pjx-select-trigger]")
    assert page.evaluate(TRIGGER_RECT) == before
    # The options hang below the box and the dialog, which both clip.
    assert page.evaluate(BANANA_ON_TOP) is True
    page.click('[data-pjx-select-option][data-value="b"]')
    assert (
        page.evaluate(
            "document.querySelector('[data-value=\"b\"]').getAttribute('aria-selected')"
        )
        == "true"
    )


def test_inside_a_transformed_dialog_the_portalled_trigger_stays_in_place(
    page: Page,
):
    """Fails when portalRoot() ignores the dialog's transform, or the root goes to body.

    A transformed dialog re-bases the fixed root's left/top onto its own
    padding box, so uncorrected viewport coordinates shift the trigger by
    the dialog's offset.
    """
    _load(page, TRANSFORMED_DIALOG)
    before = page.evaluate(TRIGGER_RECT)
    page.click("[data-pjx-select-trigger]")
    assert page.evaluate(TRIGGER_RECT) == before
    assert page.evaluate(BANANA_ON_TOP) is True


def test_the_keyboard_drives_a_portalled_select_inside_a_modal_dialog(page: Page):
    """Fails when the root is portalled to document.body.

    Outside the modal dialog the root is inert: its options cannot take
    focus, so the arrow keys have nowhere to go.
    """
    _load(page, IN_DRAWER)
    page.focus("[data-pjx-select-trigger]")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.dataset.value") == "b"
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert page.evaluate(
        "document.activeElement === document.querySelector('[data-pjx-select-trigger]')"
    )
    # Escape closed the select only, not the dialog around it.
    assert page.evaluate("document.getElementById('dialog').open") is True
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    assert page.evaluate(
        "document.querySelector('.pjx-select__label').textContent"
    ) == ("Apple")


# The select between two paragraphs, inside a modal dialog.
IN_FLOW = f"""
<dialog id="dialog" style="width: 300px;"><p>above</p>{ROOT}<p>below</p></dialog>
""".replace("PORTAL", "data-pjx-select-portal")

FOCUS_IN_ROOT = "document.getElementById('root').contains(document.activeElement)"


def test_a_select_opened_by_mouse_in_a_dialog_keeps_focus(page: Page):
    """Fails when moving the root into and out of the dialog drops focus to
    the page: Escape then closes the whole dialog instead of the panel."""
    _load(page, IN_FLOW)
    page.click("[data-pjx-select-trigger]")
    assert page.evaluate(FOCUS_IN_ROOT) is True

    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('panel').hidden") is True
    assert page.evaluate("document.getElementById('dialog').open") is True
    assert page.evaluate(FOCUS_IN_ROOT) is True


def test_picking_an_option_by_mouse_in_a_dialog_leaves_focus_on_the_trigger(
    page: Page,
):
    """Fails when the picked option, hidden with the panel, takes focus down
    with it: focus falls to the page and the next Escape closes the dialog."""
    _load(page, IN_FLOW)
    page.click("[data-pjx-select-trigger]")
    page.click('[data-pjx-select-option][data-value="b"]')
    assert page.evaluate(
        "document.activeElement === document.querySelector('[data-pjx-select-trigger]')"
    )


@pytest.mark.parametrize(
    "swap",
    [
        "document.getElementById('wrap').innerHTML = '<p id=\"fresh\">fresh</p>'",
        (
            "document.getElementById('wrap').outerHTML ="
            ' \'<div id="wrap"><p id="fresh">fresh</p></div>\''
        ),
    ],
)
def test_a_select_whose_place_was_swapped_away_is_dropped_on_close(
    page: Page, page_errors: list[str], swap: str
):
    """Fails when closing puts the root back next to siblings a swap removed:
    the move throws and the select stays on the page, an orphan."""
    _load(
        page,
        '<dialog id="dialog" style="width: 300px; height: 300px"><div id="wrap">'
        f"<p>above</p>{ROOT}<p>below</p></div></dialog>".replace(
            "PORTAL", "data-pjx-select-portal"
        ),
    )
    page.click("[data-pjx-select-trigger]")
    page.evaluate(swap)
    page.click("#fresh")
    assert page.evaluate("document.querySelectorAll('[data-pjx-select]').length") == 0
    assert page_errors == []


@pytest.mark.parametrize("markup", [PORTAL, NO_PORTAL], ids=["portal", "in-place"])
def test_picking_an_option_leaves_focus_where_a_change_handler_put_it(
    page: Page, markup: str
):
    """Fails when the trigger is focused after a pick whatever has focus: an
    app that moves focus on ``change`` has it taken back."""
    _load(page, markup + '<input id="next">')
    page.evaluate(
        "() => document.addEventListener('change',"
        " () => document.getElementById('next').focus())"
    )
    page.click("[data-pjx-select-trigger]")
    page.click('[data-pjx-select-option][data-value="b"]')
    assert page.evaluate("document.activeElement.id") == "next"


def test_a_select_in_a_detached_region_goes_back_to_its_place_on_close(page: Page):
    """Fails when the root is dropped because its place is off the page rather
    than gone: an app that detaches a region and puts it back loses the select."""
    _load(page, '<div id="host">' + PORTAL + '</div><p id="elsewhere">x</p>')
    page.click("[data-pjx-select-trigger]")
    page.evaluate(
        "() => { window.held = document.getElementById('host'); window.held.remove(); }"
    )
    page.click("#elsewhere")
    assert page.evaluate("window.held.querySelectorAll('#root').length") == 1
