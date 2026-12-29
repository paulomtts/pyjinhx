"""pjx.toast(): the dispatch half of the toast API — an L4 host renders it later."""

from __future__ import annotations

import time
from pathlib import Path
from typing import TYPE_CHECKING

import pyjinhx

if TYPE_CHECKING:
    from playwright.sync_api import Page

TOAST_HOST_JS_PATH = (
    Path(pyjinhx.__file__).parent / "builtins" / "pjx_toast_host" / "pjx_toast_host.js"
)

LISTEN = """
() => {
  window.__toasts = [];
  document.addEventListener('pjx:toast', (e) => window.__toasts.push(e.detail));
}
"""


def test_toast_dispatches_a_pjx_toast_event_carrying_the_payload(pjx_page):
    page = pjx_page("<div></div>")
    page.evaluate(LISTEN)
    page.evaluate("pjx.toast({ message: 'saved', variant: 'success', duration: 3000 })")
    assert page.evaluate("window.__toasts") == [
        {"message": "saved", "variant": "success", "duration": 3000}
    ]


def test_toast_event_bubbles_from_document_to_window(pjx_page):
    page = pjx_page("<div></div>")
    page.evaluate(
        "window.__seen = null;"
        "window.addEventListener('pjx:toast', (e) => {"
        "  window.__seen = { onWindow: true, targetIsDocument: e.target === document };"
        "})"
    )
    page.evaluate("pjx.toast({ message: 'hi' })")
    assert page.evaluate("window.__seen") == {
        "onWindow": True,
        "targetIsDocument": True,
    }


def test_toast_without_a_listener_does_not_throw(pjx_page):
    page = pjx_page("<div></div>")
    assert page.evaluate("pjx.toast({ message: 'hi' }), 'ok'") == "ok"


def test_toast_with_no_payload_dispatches_an_empty_detail(pjx_page):
    page = pjx_page("<div></div>")
    page.evaluate(LISTEN)
    page.evaluate("pjx.toast()")
    assert page.evaluate("window.__toasts") == [{}]


def test_toast_renders_a_toast_element_in_the_host(pjx_page):
    page = pjx_page("<div data-pjx-toast-host data-event-name='pjx:toast'></div>")
    page.add_script_tag(content=TOAST_HOST_JS_PATH.read_text(encoding="utf-8"))
    page.evaluate("window.pjx.toast('saved', { level: 'success' })")
    toast = page.locator("[data-pjx-toast-host] .pjx-toast")
    assert toast.count() == 1
    assert "saved" in toast.inner_text()


def test_loading_the_toast_host_twice_renders_one_toast(pjx_page):
    page = pjx_page("<div data-pjx-toast-host data-event-name='pjx:toast'></div>")
    source = TOAST_HOST_JS_PATH.read_text(encoding="utf-8")
    page.add_script_tag(content=source)
    page.add_script_tag(content=source)
    page.evaluate("window.pjx.toast('once')")
    assert page.locator("[data-pjx-toast-host] .pjx-toast").count() == 1


TOAST_HOST_CSS_PATH = TOAST_HOST_JS_PATH.with_suffix(".css")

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

# Records the message of each toast whose hide starts, and counts hide events.
RECORD_HIDES = """() => {
    window.hiding = [];
    window.hides = 0;
    new MutationObserver((records) => records.forEach((r) => {
        if (r.target.classList.contains('pjx-toast--hiding')) {
            hiding.push(r.target.querySelector('.pjx-toast__message').textContent);
        }
    })).observe(document.body, { attributes: true, subtree: true, attributeFilter: ['class'] });
    document.addEventListener('pjx:toasthost:hide', () => { hides += 1; });
}"""


def _toast_page(page: Page) -> Page:
    """A styled top-right host on a paused clock, timers tracked, hides recorded."""
    page.clock.install(time=0)
    page.clock.pause_at(1000)
    # The in/out animations run on real time, not the fake clock.
    page.emulate_media(reduced_motion="reduce")
    page.set_content(
        f"<style>{TOAST_HOST_CSS_PATH.read_text(encoding='utf-8')}</style>"
        "<div class='pjx-toast-host pjx-toast-host--top-right'"
        " data-pjx-toast-host data-event-name='pjx:toast'></div>"
    )
    page.evaluate(TRACK_TIMERS)
    page.add_script_tag(content=TOAST_HOST_JS_PATH.read_text(encoding="utf-8"))
    page.evaluate(RECORD_HIDES)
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


def test_hovered_toast_waits_then_dismisses_after_the_time_that_was_left(page: Page):
    """Fails if a hovered toast still dismisses at its timeout, or if leaving
    it re-arms the full timeout instead of the time that was left."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 1000 })")
    page.clock.run_for(600)
    _point_at(page, ".pjx-toast")
    page.clock.run_for(5000)
    assert page.evaluate("hiding") == []
    page.mouse.move(0, 0)
    page.clock.run_for(399)
    assert page.evaluate("hiding") == []
    page.clock.run_for(2)
    assert page.evaluate("hiding") == ["a"]


def test_focus_on_the_dismiss_button_holds_the_toast(page: Page):
    """Fails if focusin inside the toast does not pause its auto-dismiss."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 1000 })")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "pjx-toast__dismiss"
    page.clock.run_for(5000)
    assert page.evaluate("hiding") == []


def test_toast_resumes_only_when_pointer_and_focus_have_both_left(page: Page):
    """Fails if the pointer leaving resumes the toast while focus is still inside."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 1000 })")
    page.clock.run_for(300)
    _point_at(page, ".pjx-toast")
    page.keyboard.press("Tab")
    page.mouse.move(0, 0)
    page.clock.run_for(5000)
    assert page.evaluate("hiding") == []
    page.evaluate("document.activeElement.blur()")
    page.clock.run_for(699)
    assert page.evaluate("hiding") == []
    page.clock.run_for(2)
    assert page.evaluate("hiding") == ["a"]


def test_focus_moving_inside_the_toast_keeps_it_held(page: Page):
    """Fails if every focusout resumes the toast, even when focus moves to
    another control inside it (that arms a timer for one tick)."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 1000 })")
    page.evaluate(
        "document.querySelector('.pjx-toast').append("
        "Object.assign(document.createElement('button'), { textContent: 'More' }))"
    )
    page.keyboard.press("Tab")
    armed = page.evaluate("armed")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "More"
    assert page.evaluate("armed") == armed
    page.clock.run_for(5000)
    assert page.evaluate("hiding") == []


def test_hovering_one_toast_does_not_hold_another(page: Page):
    """Fails if the pause state is shared by every toast in the host."""
    _toast_page(page)
    page.evaluate(
        "pjx.toast('a', { timeout: 1000 }); pjx.toast('b', { timeout: 1000 })"
    )
    _point_at(page, ".pjx-toast >> nth=0")
    page.clock.run_for(1001)
    assert page.evaluate("hiding") == ["b"]


def test_dismissing_a_hovered_toast_leaves_no_timer_behind(page: Page):
    """Fails if the pointer leaving a toast dismissed while hovered arms a new
    auto-dismiss timer or hides it a second time."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 5000 })")
    _point_at(page, ".pjx-toast__dismiss")
    page.mouse.down()
    page.mouse.up()
    page.mouse.move(0, 0)
    page.clock.run_for(1000)
    assert page.evaluate("live.size") == 0
    assert page.evaluate("hides") == 1


def test_toast_with_timeout_zero_never_dismisses_itself(page: Page):
    """Guards the sticky toast: fails if hover/leave or focus/blur arms a
    timer for a toast that had none."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 0 })")
    _point_at(page, ".pjx-toast")
    page.mouse.move(0, 0)
    page.keyboard.press("Tab")
    page.evaluate("document.activeElement.blur()")
    page.clock.run_for(60000)
    assert page.evaluate("hiding") == []
    assert page.locator(".pjx-toast").count() == 1


def test_dismissing_a_toast_that_is_not_held_clears_its_timer(page: Page):
    """Fails if the dismiss button does not cancel a running auto-dismiss
    timer (dismiss activated without hover or focus, e.g. from script)."""
    _toast_page(page)
    page.evaluate("pjx.toast('a', { timeout: 5000 })")
    page.evaluate("document.querySelector('.pjx-toast__dismiss').click()")
    page.clock.run_for(1000)
    assert page.evaluate("live.size") == 0
    assert page.evaluate("hides") == 1


def test_toast_appearing_under_a_resting_pointer_dismisses_on_time(page: Page):
    """Fails if a toast that shows up under a pointer that never moves is held
    forever: Chromium sends it pointerenter but no pointermove."""
    _toast_page(page)
    page.mouse.move(page.viewport_size["width"] - 40, 40)
    _record_pointerenter(page)
    page.evaluate("pjx.toast('a', { timeout: 1000 })")
    _wait_for_pointerenter(page, ".pjx-toast")
    page.clock.run_for(1001)
    assert page.evaluate("hiding") == ["a"]
