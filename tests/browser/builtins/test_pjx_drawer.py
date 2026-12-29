"""PJXDrawer's layer, and the `pjx:close` event that closes it from the server."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page

DRAWER_CSS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_drawer"
    / "pjx_drawer.css"
)

DRAWER_JS = DRAWER_CSS.with_suffix(".js")

MODAL_JS = DRAWER_CSS.parents[1] / "pjx_modal" / "pjx_modal.js"

DRAWER = '<dialog id="d" class="pjx-drawer pjx-drawer--right">d</dialog>'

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

CLOSED_D = [
    ["pjx:drawer:before-close", "d", "api"],
    ["pjx:drawer:close", "d", "api"],
]


def _load(page: Page, body: str, *scripts: Path) -> None:
    """Show ``body``, run each script in order, and start recording close events."""
    page.set_content(body)
    for script in scripts:
        page.add_script_tag(content=script.read_text())
    page.evaluate(RECORD)


def _open_drawer_z_index(page: Page, app_css: str = "") -> str:
    # The app sheet comes after the drawer sheet, the way an app's own CSS would.
    page.set_content(
        f"<html><head><style>{DRAWER_CSS.read_text()}</style>"
        f"<style>{app_css}</style></head>"
        '<body><dialog id="d" class="pjx-drawer pjx-drawer--right">'
        '<div class="pjx-drawer__box">x</div></dialog></body></html>'
    )
    page.evaluate("document.getElementById('d').showModal()")
    return page.evaluate("getComputedStyle(document.getElementById('d')).zIndex")


def test_drawer_defaults_to_the_overlay_layer(page: Page):
    assert _open_drawer_z_index(page) == "200"


def test_drawer_follows_an_overlay_layer_override(page: Page):
    assert _open_drawer_z_index(page, ":root { --pjx-z-overlay: 210; }") == "210"


def test_drawer_token_wins_over_the_overlay_layer(page: Page):
    app_css = ":root { --pjx-z-overlay: 210; --pjx-drawer-z: 275; }"
    assert _open_drawer_z_index(page, app_css) == "275"


def test_server_close_closes_the_drawer_and_returns_focus_inside_the_modal(
    page: Page,
):
    """Fails when pjx_drawer.js has no `pjx:close` listener, or when the
    listener shuts the drawer without close(): no `pjx:drawer:close` with
    reason "api" fires then."""
    body = (
        '<dialog id="m" class="pjx-modal">'
        '<button id="open-d" data-pjx-open="d">Filters</button></dialog>' + DRAWER
    )
    _load(page, body, MODAL_JS, DRAWER_JS)
    page.evaluate("pjx.modal.open('m')")
    page.focus("#open-d")
    page.keyboard.press("Enter")
    page.wait_for_selector("dialog#d[open]")
    page.evaluate(CLOSE, {"ids": ["d"]})
    page.wait_for_selector("dialog#d:not([open])", state="attached", timeout=2000)
    assert page.evaluate("log") == CLOSED_D
    assert page.evaluate("document.getElementById('m').open")
    assert page.evaluate("document.activeElement.id") == "open-d"


def test_before_close_can_refuse_a_server_close_of_the_drawer(page: Page):
    """Fails when the drawer listener calls dialog.close() itself instead of
    going through close(): no `pjx:drawer:before-close` fires to refuse."""
    _load(page, DRAWER, DRAWER_JS)
    page.evaluate(
        """() => { pjx.drawer.open('d');
        document.addEventListener('pjx:drawer:before-close', e => e.preventDefault()); }"""
    )
    page.evaluate(CLOSE, {"ids": ["d"]})
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == [["pjx:drawer:before-close", "d", "api"]]
    assert page.evaluate("document.getElementById('d').open")


def test_drawer_server_close_skips_ids_it_cannot_close(
    page: Page, page_errors: list[str]
):
    """Fails when the drawer listener throws on a missing element or an odd
    detail, stops at the first id it cannot close, or closes a drawer named
    by a non-string entry (`getElementById(7)` finds `id="7"`)."""
    body = (
        '<div id="plain"></div>'
        '<dialog id="closed-drawer" class="pjx-drawer">c</dialog>'
        '<dialog id="7" class="pjx-drawer">7</dialog>' + DRAWER
    )
    _load(page, body, DRAWER_JS)
    page.evaluate("() => { pjx.drawer.open('7'); pjx.drawer.open('d'); }")
    ids = ["missing", "plain", "closed-drawer", 7, "d", "d"]
    page.evaluate(CLOSE, {"ids": ids})
    page.wait_for_selector("dialog#d:not([open])", state="attached", timeout=2000)
    assert page.evaluate("log") == CLOSED_D
    assert page.evaluate("document.getElementById('7').open")
    assert not page.evaluate("document.getElementById('closed-drawer').open")

    page.evaluate("() => { pjx.drawer.open('d'); log.length = 0; }")
    for detail in (None, {}, {"ids": "d"}, {"value": "d"}):
        page.evaluate(CLOSE, detail)
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == []
    assert page.evaluate("document.getElementById('d').open")
    assert page_errors == []


def test_both_assets_close_each_dialog_once_by_its_own_kind(
    page: Page, page_errors: list[str]
):
    """Fails when the drawer listener lacks its `dialog.pjx-drawer` check: it
    would also fire `pjx:drawer:before-close` on the modal."""
    _load(
        page,
        '<dialog id="m" class="pjx-modal">m</dialog>' + DRAWER,
        MODAL_JS,
        DRAWER_JS,
    )
    page.evaluate("() => { pjx.modal.open('m'); pjx.drawer.open('d'); }")
    page.evaluate(CLOSE, {"ids": ["m", "d"]})
    page.wait_for_selector("dialog#m:not([open])", state="attached", timeout=2000)
    page.wait_for_selector("dialog#d:not([open])", state="attached", timeout=2000)
    page.wait_for_timeout(400)  # a wrong-kind close would finish by now too
    assert sorted(page.evaluate("log")) == sorted(
        [
            ["pjx:modal:before-close", "m", "api"],
            ["pjx:modal:close", "m", "api"],
            *CLOSED_D,
        ]
    )
    assert page_errors == []


def test_loading_the_drawer_script_twice_closes_once(page: Page):
    """Fails when the drawer listener is added before (outside) the
    `if (pjx.drawer) return;` guard: each copy of the script then adds one,
    and a refused close is asked twice."""
    _load(page, DRAWER, DRAWER_JS, DRAWER_JS)
    page.evaluate(
        """() => { pjx.drawer.open('d');
        document.addEventListener('pjx:drawer:before-close', e => e.preventDefault()); }"""
    )
    page.evaluate(CLOSE, {"ids": ["d"]})
    page.wait_for_timeout(400)  # past close()'s 250 ms fallback
    assert page.evaluate("log") == [["pjx:drawer:before-close", "d", "api"]]
