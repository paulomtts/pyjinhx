"""PJXNotification's auto-dismiss waits while the notification is being read."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page

NOTIFICATION_JS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_notification"
    / "pjx_notification.js"
)
NOTIFICATION_CSS = NOTIFICATION_JS.with_suffix(".css")

# Keeps every live timer id in `window.live` (added on set, dropped on clear or
# when the callback runs) and counts every setTimeout call in `window.armed`.
TRACK_TIMERS = """() => {
    window.live = new Set();
    window.armed = 0;
    const set = window.setTimeout;
    const clear = window.clearTimeout;
    window.setTimeout = (fn, ms) => {
        const id = set(() => { live.delete(id); fn(); }, ms);
        live.add(id);
        armed += 1;
        return id;
    };
    window.clearTimeout = (id) => { live.delete(id); clear(id); };
}"""

RECORD_HIDES = """() => {
    window.log = [];
    document.addEventListener('pjx:notification:before-hide', (e) => log.push(e.target.id));
}"""


def _notification(timeout: int = 1000, content: str = "Saved") -> str:
    """The markup PJXNotification renders, auto-shown, top-right."""
    return (
        '<div class="pjx-notification pjx-notification--top-right" id="n"'
        f' data-timeout="{timeout}" data-pjx-autoshow role="status" aria-live="polite">'
        f'<div class="pjx-notification__content">{content}</div>'
        '<button type="button" class="pjx-notification__close" data-pjx-close'
        ' aria-label="Dismiss">&#x2715;</button></div>'
    )


def _load(page: Page, body: str) -> Page:
    """Show ``body`` on a paused clock, track timers, then run the script."""
    page.clock.install(time=0)
    page.clock.pause_at(1000)
    # The in/out animations run on real time, not the fake clock.
    page.emulate_media(reduced_motion="reduce")
    page.set_content(f"<style>{NOTIFICATION_CSS.read_text()}</style>{body}")
    page.evaluate(TRACK_TIMERS)
    page.evaluate(RECORD_HIDES)
    page.add_script_tag(content=NOTIFICATION_JS.read_text())
    return page


def _point_at(page: Page, selector: str) -> None:
    """Move the pointer onto ``selector`` and wait until a ``pointermove`` on it ran: under
    load the first move can be handled before the element is on screen, and miss it."""
    target = page.locator(selector)
    target.evaluate(
        "el => { window.arrived = false;"
        " el.addEventListener('pointermove', () => { arrived = true; }, { once: true }); }"
    )
    for nudge in range(40):
        box = target.bounding_box()
        assert box is not None
        page.mouse.move(
            box["x"] + box["width"] / 2 + nudge % 2, box["y"] + box["height"] / 2
        )
        if page.evaluate("arrived"):
            return
        time.sleep(0.05)
    raise AssertionError(f"the pointer never reached {selector}")


def _record_pointerenter(page: Page) -> None:
    """Record every element that gets ``pointerenter`` from here on in ``window.entered``."""
    page.evaluate(
        "window.entered = []; document.addEventListener('pointerenter',"
        " (e) => entered.push(e.target), true)"
    )


def _wait_for_pointerenter(page: Page, selector: str) -> None:
    """Wait until ``selector``, shown under a resting pointer, got the
    ``pointerenter`` Chromium sends it without any pointermove."""
    for _ in range(40):
        if page.locator(selector).evaluate("el => entered.includes(el)"):
            return
        time.sleep(0.05)
    raise AssertionError(f"{selector} never got pointerenter")


def test_hovered_notification_waits_then_hides_after_the_time_that_was_left(
    page: Page,
):
    """Fails if a hovered notification still hides at its timeout, or if
    leaving it re-arms the full timeout instead of the time that was left."""
    _load(page, _notification())
    page.clock.run_for(600)
    _point_at(page, "#n")
    page.clock.run_for(5000)
    assert page.evaluate("log") == []
    page.mouse.move(0, 0)
    page.clock.run_for(399)
    assert page.evaluate("log") == []
    page.clock.run_for(2)
    assert page.evaluate("log") == ["n"]


def test_focus_on_the_close_button_holds_the_notification(page: Page):
    """Fails if focusin inside the notification does not pause its auto-dismiss."""
    _load(page, _notification())
    page.keyboard.press("Tab")
    assert (
        page.evaluate("document.activeElement.className") == "pjx-notification__close"
    )
    page.clock.run_for(5000)
    assert page.evaluate("log") == []


def test_notification_resumes_only_when_pointer_and_focus_have_both_left(
    page: Page,
):
    """Fails if the pointer leaving resumes the notification while focus is
    still inside it."""
    _load(page, _notification())
    page.clock.run_for(300)
    _point_at(page, "#n")
    page.keyboard.press("Tab")
    page.mouse.move(0, 0)
    page.clock.run_for(5000)
    assert page.evaluate("log") == []
    page.evaluate("document.activeElement.blur()")
    page.clock.run_for(699)
    assert page.evaluate("log") == []
    page.clock.run_for(2)
    assert page.evaluate("log") == ["n"]


def test_focus_moving_inside_the_notification_keeps_it_held(page: Page):
    """Fails if every focusout resumes the notification, even when focus moves
    from its content to its close button (that arms a timer for one tick)."""
    _load(page, _notification(content="<button>More</button>"))
    page.keyboard.press("Tab")
    armed = page.evaluate("armed")
    page.keyboard.press("Tab")
    assert (
        page.evaluate("document.activeElement.className") == "pjx-notification__close"
    )
    assert page.evaluate("armed") == armed
    page.clock.run_for(5000)
    assert page.evaluate("log") == []


def test_focus_holds_a_notification_inside_a_modal_dialog(page: Page):
    """Fails if the pause listeners do not reach a notification inside an open
    showModal() dialog."""
    _load(page, f'<dialog id="d"><button>First</button>{_notification()}</dialog>')
    page.evaluate("document.getElementById('d').showModal()")
    page.keyboard.press("Tab")
    assert (
        page.evaluate("document.activeElement.className") == "pjx-notification__close"
    )
    page.clock.run_for(5000)
    assert page.evaluate("log") == []


def test_closing_a_hovered_notification_leaves_no_timer_behind(page: Page):
    """Guards the close path: fails if the pointer leaving a notification that
    was closed while hovered arms a new timer or hides it a second time."""
    _load(page, _notification(timeout=5000))
    _point_at(page, ".pjx-notification__close")
    page.mouse.down()
    page.mouse.up()
    page.mouse.move(0, 0)
    page.clock.run_for(10000)
    assert page.evaluate("log") == ["n"]
    assert page.evaluate("live.size") == 0
    assert page.locator("#n.pjx-notification--visible").count() == 0


def test_notification_with_timeout_zero_never_hides_itself(page: Page):
    """Guards the sticky notification: fails if hover/leave or focus/blur arms
    a timer for a notification that had none."""
    _load(page, _notification(timeout=0))
    _point_at(page, "#n")
    page.mouse.move(0, 0)
    page.keyboard.press("Tab")
    page.evaluate("document.activeElement.blur()")
    page.clock.run_for(60000)
    assert page.evaluate("log") == []
    assert page.locator("#n.pjx-notification--visible").count() == 1


def test_showing_again_starts_with_the_full_timeout(page: Page):
    """Fails if show() keeps the pointer state or the remaining time from a
    notification that was hidden while hovered."""
    _load(page, _notification())
    page.clock.run_for(600)
    _point_at(page, "#n")
    page.evaluate("pjx.notification.hide('n')")
    page.clock.run_for(1000)
    page.evaluate("pjx.notification.show('n')")
    page.clock.run_for(999)
    assert page.evaluate("log") == ["n"]
    page.clock.run_for(2)
    assert page.evaluate("log") == ["n", "n"]


def test_pointer_leaving_a_hidden_notification_arms_no_timer(page: Page):
    """Fails if arm() lets the pointer leaving a notification that has
    finished hiding arm a timer for it (it only checks for the hiding class)."""
    _load(page, _notification(timeout=5000))
    _point_at(page, "#n")
    page.evaluate("pjx.notification.hide('n')")
    page.clock.run_for(1000)
    assert page.locator("#n.pjx-notification--visible").count() == 0
    page.mouse.move(0, 0)
    assert page.evaluate("live.size") == 0


def test_notification_appearing_under_a_resting_pointer_hides_on_time(page: Page):
    """Fails if a notification that shows up under a pointer that never moves
    is held forever: Chromium sends it pointerenter but no pointermove."""
    # No slide-in: the hover test must find the notification where it lands.
    _load(
        page, _notification().replace(" data-pjx-autoshow", ' style="animation: none"')
    )
    page.evaluate("pjx.notification.show('n')")
    # Chromium sends no pointerenter to an element first shown under a pointer
    # resting on the bare page, but does after it was hovered and hidden and
    # the hover went back to the body.
    _point_at(page, "#n")
    page.locator("#n").evaluate(
        "el => { window.left = false;"
        " el.addEventListener('pointerleave', () => { left = true; }, { once: true }); }"
    )
    page.evaluate("pjx.notification.hide('n')")
    page.clock.run_for(1000)
    page.wait_for_function("left")
    _record_pointerenter(page)
    page.evaluate("pjx.notification.show('n')")
    _wait_for_pointerenter(page, "#n")
    page.clock.run_for(1001)
    assert page.evaluate("log") == ["n", "n"]
