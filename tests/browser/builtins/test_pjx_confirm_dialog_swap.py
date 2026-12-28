"""An hx-confirm request whose element a swap replaced while the dialog was open.

OK sends the request from the element that took its place only when that
element would send the very same request; otherwise nothing is sent and
`pjx:confirm:stale` fires.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_confirm_dialog import PJXConfirmDialog
from pyjinhx.client import read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

URL = "http://pjx.test/"

CONFIRM_JS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_confirm_dialog"
    / "pjx_confirm_dialog.js"
)

FORM = '<form id="f"><input name="note" value="{note}"></form>'

BUTTON = (
    '<button id="{id}" hx-post="/{url}" hx-swap="none" hx-target="{target}"'
    ' hx-include="#f" hx-vals=\'{vals}\' hx-confirm="Sure?">Delete</button>'
)

SAME = {"id": "del", "url": "delete", "target": "this", "vals": '{"n": 1}'}


def _button(**changes: str) -> str:
    return BUTTON.format(**{**SAME, **changes})


def _serve(page: Page, session: RenderSession) -> list[str]:
    """Load the page and return the list every POST body lands in."""
    posts: list[str] = []
    dialog = render(PJXConfirmDialog(id="cd"), session)
    html = (
        f"<script>{read_vendored_htmx()}</script><script>{CONFIRM_JS.read_text()}</script>"
        f'{FORM.format(note="a")}<div id="slot">{_button()}</div>{dialog}'
    )

    def fulfill(route: Route) -> None:
        if route.request.method == "POST":
            posts.append(
                f"{route.request.url.removeprefix(URL)}?{route.request.post_data}"
            )
            route.fulfill(body="", content_type="text/html")
        else:
            route.fulfill(body=html, content_type="text/html")

    page.route(URL + "**", fulfill)
    page.goto(URL)
    page.evaluate(
        "() => { window.stale = [];"
        " document.addEventListener('pjx:confirm:stale', e =>"
        " stale.push([e.target.id || 'document', e.detail.verb, e.detail.path])); }"
    )
    return posts


def _confirm_after_swap(page: Page, button: str, note: str = "a") -> None:
    """Ask, replace the button (and the included form) while the dialog is open, press OK."""
    page.click("#del")
    page.wait_for_selector("dialog[open]")
    page.evaluate(
        "([form, button]) => { document.getElementById('f').outerHTML = form;"
        " const slot = document.getElementById('slot'); slot.innerHTML = button;"
        " htmx.process(slot); }",
        [FORM.format(note=note), button],
    )
    page.click(".pjx-confirm-dialog__ok")
    # Proving nothing (or nothing more) was sent needs a beat.
    page.wait_for_timeout(300)


def test_ok_sends_once_from_an_identical_replacement(
    page: Page, session: RenderSession
):
    """Fails when OK sends from the element the swap removed: htmx drops a
    request whose element left the page, so nothing is sent at all."""
    posts = _serve(page, session)
    _confirm_after_swap(page, _button())
    assert posts == ["delete?note=a&n=1"]
    assert page.evaluate("stale") == []


@pytest.mark.parametrize(
    ("button", "note", "stale"),
    [
        pytest.param(_button(url="archive"), "a", "del", id="url"),
        pytest.param(_button(vals='{"n": 2}'), "a", "del", id="hx-vals"),
        pytest.param(_button(), "b", "del", id="included-value"),
        pytest.param(_button(target="#slot"), "a", "del", id="target"),
        pytest.param(_button(id="other"), "a", "document", id="other-id"),
        pytest.param("", "a", "document", id="removed"),
    ],
)
def test_ok_sends_nothing_when_the_request_changed(
    page: Page, session: RenderSession, button: str, note: str, stale: str
):
    """Fails when no ``pjx:confirm:stale`` fires: OK then drops the request
    without a word, so the app cannot tell the user."""
    posts = _serve(page, session)
    _confirm_after_swap(page, button, note)
    assert posts == []
    assert page.evaluate("stale") == [[stale, "post", "/delete"]]
