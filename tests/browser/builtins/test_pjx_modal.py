"""PJXModal's look, and the `pjx:close` event that closes it from the server."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from pyjinhx.client import read_pjx_theme_css, read_vendored_htmx

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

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

MODAL_JS = MODAL_CSS.with_suffix(".js")

URL = "http://pjx.test/"

DIALOG = '<dialog id="m" class="pjx-modal">m</dialog>'

# Records every modal and drawer close event as [type, target id, reason].
RECORD = """() => {
    window.log = [];
    for (const kind of ['modal', 'drawer']) {
        for (const verb of ['before-close', 'close']) {
            document.addEventListener(`pjx:${kind}:${verb}`,
                e => log.push([e.type, e.target.id, e.detail.reason]));
        }
    }
}"""

CLOSE = "detail => window.dispatchEvent(new CustomEvent('pjx:close', {detail}))"

CLOSED_M = [
    ["pjx:modal:before-close", "m", "api"],
    ["pjx:modal:close", "m", "api"],
]


def _load(page: Page, body: str, *scripts: Path) -> None:
    """Show ``body``, run each script in order, and start recording close events."""
    page.set_content(body)
    for script in scripts:
        page.add_script_tag(content=script.read_text())
    page.evaluate(RECORD)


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


def test_a_success_header_closes_the_modal_and_focus_returns_to_its_opener(
    page: Page,
):
    """Fails when nothing listens for `pjx:close` on window, or when the
    listener shuts the dialog without close(): no `pjx:modal:close` with
    reason "api" fires then."""
    html = (
        f"<script>{read_vendored_htmx()}</script>"
        f"<script>{MODAL_JS.read_text()}</script>"
        '<button id="opener" data-pjx-open="m">Edit</button><div id="out"></div>'
        '<dialog id="m" class="pjx-modal" data-pjx-remove-on-close>'
        '<button id="save" hx-post="/save" hx-target="#out">Save</button></dialog>'
    )
    header = json.dumps({"pjx:close": {"ids": ["m"]}})

    def fulfill(route: Route) -> None:
        if route.request.method == "POST":
            route.fulfill(
                body="Saved.",
                content_type="text/html",
                headers={"HX-Trigger-After-Settle": header},
            )
        else:
            route.fulfill(body=html, content_type="text/html")

    page.route(URL + "**", fulfill)
    page.goto(URL)
    page.evaluate(RECORD)
    page.focus("#opener")
    page.keyboard.press("Enter")
    page.wait_for_selector("dialog#m[open]")
    page.click("#save")
    page.wait_for_selector("#m", state="detached", timeout=2000)
    assert page.evaluate("log") == CLOSED_M
    assert page.text_content("#out") == "Saved."
    assert page.evaluate("document.activeElement.id") == "opener"


def test_before_close_can_refuse_a_server_close(page: Page):
    """Fails when the listener calls dialog.close() itself instead of going
    through close(): no `pjx:modal:before-close` fires, so nothing can refuse."""
    _load(page, DIALOG, MODAL_JS)
    page.evaluate(
        """() => { pjx.modal.open('m');
        document.addEventListener('pjx:modal:before-close', e => e.preventDefault()); }"""
    )
    page.evaluate(CLOSE, {"ids": ["m"]})
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == [["pjx:modal:before-close", "m", "api"]]
    assert page.evaluate("document.getElementById('m').open")


def test_server_close_skips_ids_it_cannot_close(page: Page, page_errors: list[str]):
    """Fails when the listener throws on a missing element or an odd detail,
    stops at the first id it cannot close, or closes a dialog named by a
    non-string entry (`getElementById(7)` finds `id="7"`)."""
    body = (
        '<div id="plain"></div>'
        '<dialog id="closed-modal" class="pjx-modal">c</dialog>'
        '<dialog id="7" class="pjx-modal">7</dialog>' + DIALOG
    )
    _load(page, body, MODAL_JS)
    page.evaluate("() => { pjx.modal.open('7'); pjx.modal.open('m'); }")
    ids = ["missing", "plain", "closed-modal", 7, "m", "m"]
    page.evaluate(CLOSE, {"ids": ids})
    page.wait_for_selector("dialog#m:not([open])", state="attached", timeout=2000)
    assert page.evaluate("log") == CLOSED_M
    assert page.evaluate("document.getElementById('7').open")
    assert not page.evaluate("document.getElementById('closed-modal').open")

    page.evaluate("() => { pjx.modal.open('m'); log.length = 0; }")
    for detail in (None, {}, {"ids": "m"}, {"value": "m"}):
        page.evaluate(CLOSE, detail)
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == []
    assert page.evaluate("document.getElementById('m').open")
    assert page_errors == []


def test_the_modal_leaves_a_drawer_id_alone(page: Page, page_errors: list[str]):
    """Fails when the listener lacks its `dialog.pjx-modal` check: close()
    never checks the class, so it would close any open dialog by id."""
    _load(page, '<dialog id="d" class="pjx-drawer">d</dialog>', MODAL_JS)
    page.evaluate("document.getElementById('d').showModal()")
    page.evaluate(CLOSE, {"ids": ["d"]})
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == []
    assert page.evaluate("document.getElementById('d').open")
    assert page_errors == []


def test_a_modal_swapped_in_after_load_still_closes(page: Page):
    """Fails when the listener collects the modals once, when the script
    loads, instead of looking each id up when `pjx:close` fires.

    The event comes from body while the open animation still runs, the way
    htmx fires it when the response swapped its requester away.
    """
    _load(page, f"<style>{MODAL_CSS.read_text()}</style>", MODAL_JS)
    page.evaluate(
        """html => { document.body.insertAdjacentHTML('beforeend', html);
        pjx.modal.open('m');
        document.body.dispatchEvent(new CustomEvent('pjx:close',
            {bubbles: true, detail: {ids: ['m']}})); }""",
        DIALOG,
    )
    page.wait_for_selector("dialog#m:not([open])", state="attached", timeout=2000)
    assert page.evaluate("log") == CLOSED_M


def test_loading_the_modal_script_twice_closes_once(page: Page):
    """Fails when the listener is added before (outside) the
    `if (pjx.modal) return;` guard: each copy of the script then adds one,
    and a refused close is asked twice."""
    _load(page, DIALOG, MODAL_JS, MODAL_JS)
    page.evaluate(
        """() => { pjx.modal.open('m');
        document.addEventListener('pjx:modal:before-close', e => e.preventDefault()); }"""
    )
    page.evaluate(CLOSE, {"ids": ["m"]})
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == [["pjx:modal:before-close", "m", "api"]]
