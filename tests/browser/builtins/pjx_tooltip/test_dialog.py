"""A tooltip nested inside an open `<dialog>` still shows its tip.

Real Chromium, a real `showModal()` dialog, the real shipped controller: the
server-rendered markup lives in test_pjx_tooltip.py, the clamp/flip math in
test_collision.py and the backdrop's lifecycle in
test_backdrop.py — this file owns only what changes when the
trigger's ancestor chain passes through a dialog.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page

CONTROLLER = (
    Path(__file__).resolve().parents[4]
    / "pyjinhx"
    / "builtins"
    / "pjx_tooltip"
    / "pjx_tooltip.js"
)

# The tip declarations mirror pjx_tooltip.css so the computed-style
# assertions below exercise the same visibility/opacity transition the shipped
# stylesheet ships, without pulling the whole token-dependent file in.
STYLE = """
<style>
  body { margin: 0; }
  dialog#host { margin: 0; padding: 0; border: none;
                width: 400px; height: 300px; overflow: clip;
                transform: translateX(0); }
  .pjx-tooltip { position: absolute; left: 120px; top: 140px; }
  .pjx-tooltip__trigger { display: block; width: 40px; height: 30px; }
  .pjx-tooltip__tip { position: fixed; left: 0; top: 0; box-sizing: border-box;
                      width: 120px; height: 40px;
                      visibility: hidden; opacity: 0;
                      transition: opacity 0.12s ease, visibility 0.12s; }
  .pjx-tooltip__tip.pjx-tooltip__tip--visible { visibility: visible; opacity: 1; }
  .pjx-tooltip__tip[hidden] { display: block; }
</style>
"""

DIALOG = (
    STYLE
    + """
<dialog id="host">
  <div id="root" class="pjx-tooltip" data-pjx-tooltip-placement="top">
    <button class="pjx-tooltip__trigger">t</button>
    <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
  </div>
</dialog>
"""
)

CLIPPED = (
    STYLE
    + """
<dialog id="host">
  <div id="box" style="position: absolute; left: 0; top: 0;
       width: 200px; height: 200px; overflow: hidden;">
    <div id="root" class="pjx-tooltip" data-pjx-tooltip-placement="top">
      <button class="pjx-tooltip__trigger">t</button>
      <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
    </div>
  </div>
</dialog>
"""
)

# A faithful stand-in for PJXDrawer: pjx_drawer.css animates .pjx-drawer__box
# with `animation-fill-mode: forwards`, so the box keeps a transform after the
# slide settles, and it is offset from the viewport origin. That transform makes
# the box the containing block for the position: fixed tip.
TRANSFORMED = (
    STYLE
    + """
<dialog id="host">
  <div id="box" style="position: absolute; left: 200px; top: 100px;
       width: 200px; height: 200px; overflow: hidden;
       transform: translateX(0);">
    <div id="root" class="pjx-tooltip" data-pjx-tooltip-placement="top"
         style="left: 40px; top: 60px;">
      <button class="pjx-tooltip__trigger">t</button>
      <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
    </div>
  </div>
</dialog>
"""
)

# portal=True in a dialog with a border and an app's own transform, which
# makes it the containing block of the fixed tip. The tip under the trigger
# reaches past the dialog's bottom edge; overflow is visible, since a dialog
# that holds the tip would also clip it.
PORTALLED = (
    STYLE
    + """
<dialog id="host" style="inset: 40px auto auto 40px; width: 200px; height: 100px;
        border: 5px solid; transform: translate(10px, 10px); overflow: visible;">
  <div id="root" class="pjx-tooltip" data-pjx-tooltip-portal
       data-pjx-tooltip-placement="bottom" style="left: 60px; top: 60px;">
    <button class="pjx-tooltip__trigger">t</button>
    <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
  </div>
</dialog>
"""
)

# A drawer sliding in: the box's animation moves the trigger for 300ms after
# the tip is first placed, and leaves no transform behind.
SLIDING = (
    STYLE
    + """
<style>
  @keyframes slide-in { from { transform: translateX(300px); } to { transform: none; } }
</style>
<dialog id="host" style="transform: none;">
  <div id="box" style="position: absolute; left: 200px; top: 100px;
       width: 200px; height: 200px; animation: slide-in 300ms;">
    <div id="root" class="pjx-tooltip" data-pjx-tooltip-portal
         data-pjx-tooltip-placement="bottom" style="left: 40px; top: 60px;">
      <button class="pjx-tooltip__trigger">t</button>
      <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
    </div>
  </div>
</dialog>
"""
)

WITH_BACKDROP = (
    STYLE
    + """
<style>
  .pjx-tooltip__backdrop { position: fixed; inset: 0; pointer-events: none; }
  .pjx-tooltip__backdrop[hidden] { display: block; visibility: hidden; }
</style>
<dialog id="host">
  <div id="root" class="pjx-tooltip" data-pjx-tooltip-placement="top">
    <span class="pjx-tooltip__backdrop" data-pjx-tooltip-backdrop hidden></span>
    <button class="pjx-tooltip__trigger">t</button>
    <div id="tip" class="pjx-tooltip__tip" hidden>tip</div>
  </div>
</dialog>
"""
)

COMPUTED = (
    "() => { const cs = getComputedStyle(document.getElementById('tip'));"
    " return {visibility: cs.visibility, opacity: cs.opacity}; }"
)

RECT = (
    "() => { const r = document.getElementById('tip').getBoundingClientRect();"
    " return {left: r.left, top: r.top, right: r.right, bottom: r.bottom}; }"
)

BACKDROP = (
    "() => { const b = document.querySelector('.pjx-tooltip__backdrop');"
    " return {shown: b.classList.contains('pjx-tooltip__backdrop--visible'),"
    " hidden: b.hasAttribute('hidden')}; }"
)


def _open_modal(page: Page, markup: str) -> None:
    """Load the markup, wire the real controller, open the dialog modally."""
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(markup)
    page.add_script_tag(content=CONTROLLER.read_text())
    page.evaluate("document.getElementById('host').showModal()")
    # showModal() autofocuses the dialog's first focusable descendant, which in
    # every fixture here is the tooltip trigger itself: that autofocus fires
    # 'focusin' and calls show() before the test's own hover/focus ever runs,
    # racing the test's explicit trigger of show() and making outcomes
    # order-dependent (confirmed empirically: without this, the forced-throw
    # regression test below passes nondeterministically on unfixed code).
    # Blur it and let hide()'s timers settle so the explicit action below is
    # what actually exercises show().
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(150)


def test_hovering_a_trigger_inside_a_modal_dialog_shows_the_tip(page: Page):
    _open_modal(page, DIALOG)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    assert page.evaluate(
        "document.getElementById('tip').classList.contains('pjx-tooltip__tip--visible')"
    )


def test_the_tip_inside_a_modal_dialog_actually_paints(page: Page):
    # The class alone proves nothing: pjx_tooltip.css keeps the tip at
    # visibility: hidden; opacity: 0 until the visible class wins, so assert
    # the settled computed style rather than the class a second time.
    _open_modal(page, DIALOG)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    page.wait_for_timeout(200)
    assert page.evaluate(COMPUTED) == {"visibility": "visible", "opacity": "1"}


def test_focusing_a_trigger_inside_a_modal_dialog_shows_the_tip(page: Page):
    _open_modal(page, DIALOG)
    page.focus(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    assert page.evaluate(
        "document.getElementById('tip').classList.contains('pjx-tooltip__tip--visible')"
    )


def test_a_measurement_failure_degrades_position_not_visibility(page: Page):
    # place() runs in the same rAF callback that adds the visible class, and a
    # throw in a rAF callback is swallowed by the browser: whatever a dialog
    # does to measurement, it must never be able to leave the tip hidden with
    # its hidden attribute already removed.
    _open_modal(page, DIALOG)
    page.evaluate(
        "() => { const t = document.querySelector('.pjx-tooltip__trigger');"
        " t.getBoundingClientRect = () => { throw new Error('measurement'); }; }"
    )
    page.evaluate(
        "() => document.querySelector('.pjx-tooltip__trigger')"
        ".dispatchEvent(new MouseEvent('mouseover', {bubbles: true}))"
    )
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    assert page.evaluate("!document.getElementById('tip').hasAttribute('hidden')")


def test_a_clipping_box_inside_the_dialog_still_bounds_the_tip(page: Page):
    # The drawer clips its own box (pjx_drawer.css), so the dialog case has to
    # keep honouring a clipping ancestor rather than escaping to the viewport:
    # the trigger sits at 120..160 x 140..170 inside a 200x200 clip box, and a
    # 120px tip centred on it would run to x=200 exactly at the box's edge.
    _open_modal(page, CLIPPED)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    box = page.evaluate(RECT)
    assert box["left"] == 72  # box right (200) - tip (120) - padding (8)
    assert box["top"] == 94  # trigger top (140) - tip (40) - gap (6)
    assert box["right"] <= 200
    assert box["bottom"] <= 200


def test_a_transformed_box_inside_the_dialog_does_not_throw_the_tip_off_screen(
    page: Page,
):
    # place() computes viewport coordinates, but a transformed ancestor makes
    # itself the containing block for the fixed tip, so those coordinates get
    # re-based onto the box and the tip lands a boxRect away from where it
    # belongs — off-screen entirely for a right-hand drawer.
    _open_modal(page, TRANSFORMED)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    box = page.evaluate(RECT)
    # Trigger at 240..280 x 160..190; a 120px tip centred on it wants x=200,
    # which the box's left padding pushes to 208; y = 160 - 40 (tip) - 6 (gap).
    assert box["left"] == 208
    assert box["top"] == 114
    # Inside the clipping box (200..400 x 100..300), hence on screen at all.
    assert box["right"] <= 400
    assert box["bottom"] <= 300


def test_a_non_modal_open_dialog_behaves_the_same(page: Page):
    # Nothing here may depend on the top layer: a plain `open` dialog is not in
    # it, and must show the tip exactly as showModal() does.
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(DIALOG)
    page.add_script_tag(content=CONTROLLER.read_text())
    page.evaluate("document.getElementById('host').setAttribute('open', '')")
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    assert page.evaluate(
        "document.getElementById('tip').classList.contains('pjx-tooltip__tip--visible')"
    )


def test_the_tip_hides_and_reshows_inside_the_dialog(page: Page):
    _open_modal(page, DIALOG)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")

    # Still inside the dialog (0..400 x 0..300), clear of the root — so the
    # mouseout is a real in-dialog move, not a jump onto the inert backdrop.
    page.mouse.move(380, 20)
    page.wait_for_selector(".pjx-tooltip__tip--visible", state="detached")
    assert page.evaluate("document.getElementById('tip').hasAttribute('hidden')")

    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    assert page.evaluate("!document.getElementById('tip').hasAttribute('hidden')")


def test_closing_the_dialog_mid_show_does_not_block_the_next_tooltip(page: Page):
    # show() parks the open tip in activeTip/activeRoot/activeBackdrop. Closing
    # the dialog out from under a visible tip must not strand that state, or the
    # next tooltip on the page would be shown against a detached predecessor.
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(
        DIALOG
        + """
<div id="outside" class="pjx-tooltip" data-pjx-tooltip-placement="top"
     style="left: 500px; top: 400px;">
  <button id="outside-trigger" class="pjx-tooltip__trigger">o</button>
  <div id="outside-tip" class="pjx-tooltip__tip" hidden>outside</div>
</div>
"""
    )
    page.add_script_tag(content=CONTROLLER.read_text())
    page.evaluate("document.getElementById('host').showModal()")
    page.hover("#root .pjx-tooltip__trigger")
    page.wait_for_selector("#tip.pjx-tooltip__tip--visible")

    page.evaluate("document.getElementById('host').close()")
    page.hover("#outside-trigger")
    page.wait_for_selector("#outside-tip.pjx-tooltip__tip--visible")
    assert page.evaluate(
        "!document.getElementById('outside-tip').hasAttribute('hidden')"
    )


def test_the_backdrop_opens_and_closes_with_the_tip_inside_the_dialog(page: Page):
    # The tip's visible class and the backdrop's are added in the same rAF
    # callback, so the dialog fix has to carry both or neither.
    _open_modal(page, WITH_BACKDROP)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__backdrop--visible")
    assert page.evaluate(BACKDROP) == {"shown": True, "hidden": False}

    page.mouse.move(380, 20)
    page.wait_for_selector(".pjx-tooltip__tip--visible", state="detached")
    assert page.evaluate(BACKDROP) == {"shown": False, "hidden": True}


def test_a_portalled_tip_inside_a_modal_dialog_shows_on_top_by_its_trigger(
    page: Page,
):
    """Fails when the tip is portalled to document.body, or the dialog's border is ignored.

    Body sits under the dialog's top layer, so the tip would paint behind
    it. In the dialog, the tip's left/top count from the dialog's padding
    box, inside its 5px border.
    """
    _open_modal(page, PORTALLED)
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    trigger = page.evaluate(
        "document.querySelector('.pjx-tooltip__trigger').getBoundingClientRect().toJSON()"
    )
    box = page.evaluate(RECT)
    assert box["left"] == trigger["left"] + 20 - 60  # centred: trigger 40px, tip 120px
    assert box["top"] == trigger["bottom"] + 6
    # Dialog bottom: 40 + 10 + 100 + 2 * 5 = 160.
    assert box["bottom"] > 160
    assert page.evaluate(
        "document.getElementById('tip').contains(document.elementFromPoint(100, 175))"
    )


def test_a_tip_shown_while_a_drawer_slides_in_ends_up_by_its_trigger(page: Page):
    """Fails when the tip is not placed again once the slide's animation ends.

    showModal() focuses the first control, often a tooltip trigger, while the
    drawer box is still sliding in, so the first placement measures a trigger
    that has not arrived yet; a portalled tip does not move with the box.
    """
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(SLIDING)
    page.add_script_tag(content=CONTROLLER.read_text())
    page.evaluate("document.getElementById('host').showModal()")
    page.wait_for_selector(".pjx-tooltip__tip--visible")
    page.evaluate(
        "Promise.all(document.getElementById('box').getAnimations().map(a => a.finished))"
    )
    page.evaluate(
        "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )
    # Trigger at 240..280 x 160..190; the 120px tip centres under it.
    box = page.evaluate(RECT)
    assert box["left"] == 200
    assert box["top"] == 196
