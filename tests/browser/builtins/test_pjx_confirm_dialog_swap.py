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


def _with(attrs: str) -> str:
    """The button with ``attrs`` added."""
    return _button().replace(" hx-confirm=", f" {attrs} hx-confirm=")


def _serve(page: Page, session: RenderSession, initial: str = "") -> list[str]:
    """Load the page with ``initial`` (the button by default) in the slot, and
    return the list every POST body lands in."""
    posts: list[str] = []
    dialog = render(PJXConfirmDialog(id="cd"), session)
    html = (
        f"<script>{read_vendored_htmx()}</script><script>{CONFIRM_JS.read_text()}</script>"
        f'{FORM.format(note="a")}<div id="slot">{initial or _button()}</div>{dialog}'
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


def _confirm_after_swap(
    page: Page,
    button: str,
    note: str = "a",
    ask: str = "#del",
    ajax: str = "",
    typed: str = "",
) -> None:
    """Click ``ask`` (or run the script ``ajax`` instead), replace the slot (and
    the included form) while the dialog is open, type ``typed`` into the box
    if given, press OK."""
    if ajax:
        page.evaluate(ajax)
    else:
        page.click(ask)
    page.wait_for_selector("dialog[open]")
    page.evaluate(
        "([form, button]) => { document.getElementById('f').outerHTML = form;"
        " const slot = document.getElementById('slot'); slot.innerHTML = button;"
        " htmx.process(slot); }",
        [FORM.format(note=note), button],
    )
    if typed:
        page.fill(".pjx-confirm-dialog__type-input", typed)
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


@pytest.mark.parametrize(
    ("initial", "button"),
    [
        pytest.param("", _with('hx-headers=\'{"X-Item": "2"}\''), id="hx-headers"),
        pytest.param(
            "", _with('data-hx-headers=\'{"X-Item": "2"}\''), id="data-hx-headers"
        ),
        pytest.param("", _with('hx-params="none"'), id="hx-params"),
        pytest.param("", _with('data-hx-params="none"'), id="data-hx-params"),
        pytest.param("", _with('hx-encoding="multipart/form-data"'), id="hx-encoding"),
        pytest.param("", _with("hx-request='{\"timeout\": 1}'"), id="hx-request"),
        pytest.param("", _with('hx-ext="json-enc"'), id="hx-ext"),
        pytest.param(
            "",
            _with('hx-on:htmx:config-request="event.detail.parameters.x = 1"'),
            id="hx-on",
        ),
        pytest.param(
            f"<div>{_button()}</div>",
            '<div data-hx-on--config-request="event.detail.parameters.x = 1">'
            f"{_button()}</div>",
            id="data-hx-on-on-an-ancestor",
        ),
        pytest.param(
            "", _button().replace("Sure?", "Delete everything?"), id="question"
        ),
        pytest.param("", _with("disabled"), id="disabled"),
        pytest.param("", _with("hx-disable"), id="hx-disable"),
        pytest.param(
            f"<div>{_button()}</div>",
            f"<div data-hx-disable>{_button()}</div>",
            id="under-data-hx-disable",
        ),
        pytest.param(
            f"<fieldset>{_button()}</fieldset>",
            f"<fieldset disabled>{_button()}</fieldset>",
            id="in-disabled-fieldset",
        ),
        pytest.param(
            "", _with('data-pjx-confirm-type="delete"'), id="data-pjx-confirm-type"
        ),
    ],
)
def test_ok_sends_nothing_when_the_replacement_differs_in_how_it_sends(
    page: Page, session: RenderSession, initial: str, button: str
):
    """Fails when the comparison only covers id, verb, URL, values, vals,
    target and swap, or leaves out hx-on handlers: a replacement that would
    send other headers, other parameters or another encoding, asks another
    question, or may not send at all is then sent from anyway."""
    posts = _serve(page, session, initial)
    _confirm_after_swap(page, button)
    assert posts == []
    assert page.evaluate("stale") == [["del", "post", "/delete"]]


@pytest.mark.parametrize(
    "button",
    [
        pytest.param(_with('data-pjx-confirm-type="remove"'), id="other-text"),
        pytest.param(_button(), id="typing-removed"),
    ],
)
def test_ok_sends_nothing_when_the_replacement_asks_another_text(
    page: Page, session: RenderSession, button: str
):
    """Fails when requestOf leaves out data-pjx-confirm-type: a replacement
    that asks for another text, or for none, is then sent from anyway."""
    posts = _serve(page, session, _with('data-pjx-confirm-type="delete"'))
    _confirm_after_swap(page, button, typed="delete")
    assert posts == []
    assert page.evaluate("stale") == [["del", "post", "/delete"]]


def test_ok_sends_nothing_when_the_replacement_drops_an_inherited_type(
    page: Page, session: RenderSession
):
    """Fails when requestOf reads data-pjx-confirm-type only from the button:
    a replacement whose inherited hx-confirm no longer asks for the text is
    then sent from anyway."""
    plain = _button().replace(' hx-confirm="Sure?"', "")
    posts = _serve(
        page,
        session,
        f'<div hx-confirm="Sure?" data-pjx-confirm-type="delete">{plain}</div>',
    )
    _confirm_after_swap(page, f'<div hx-confirm="Sure?">{plain}</div>', typed="delete")
    assert posts == []
    assert page.evaluate("stale") == [["del", "post", "/delete"]]


@pytest.mark.parametrize(
    "options",
    [
        pytest.param("values: {n: 5}", id="values"),
        pytest.param("target: '#slot', swap: 'innerHTML'", id="target-and-swap"),
        pytest.param("headers: {'X-Item': '2'}", id="headers"),
        pytest.param("select: 'p'", id="select"),
        pytest.param("handler: () => true", id="handler"),
    ],
)
def test_ok_sends_nothing_when_htmx_ajax_asked_with_its_own_options(
    page: Page, session: RenderSession, options: str
):
    """Fails when the options of an ``htmx.ajax()`` call are dropped on the
    resend: the replacement would send another request than the one the user
    confirmed."""
    posts = _serve(page, session)
    _confirm_after_swap(
        page,
        _button(),
        ajax=f"htmx.ajax('POST', '/delete', {{source: '#del', {options}}})",
    )
    assert posts == []
    assert page.evaluate("stale") == [["del", "post", "/delete"]]


def test_ok_sends_once_when_htmx_ajax_asked_with_only_a_source(
    page: Page, session: RenderSession
):
    """Fails when any ``htmx.ajax()`` request counts as stale, although one
    with no options of its own sends what its element sends."""
    posts = _serve(page, session)
    _confirm_after_swap(
        page, _button(), ajax="htmx.ajax('POST', '/delete', {source: '#del'})"
    )
    assert posts == ["delete?note=a&n=1"]


def test_ok_sends_once_from_a_replacement_asking_the_same_text(
    page: Page, session: RenderSession
):
    """Fails when the htmx:confirm handler does not pass
    data-pjx-confirm-type on (there is no box to type into), or when a
    replacement asking for the same text opens the dialog again or counts as
    stale."""
    asks = _with('data-pjx-confirm-type="delete"')
    posts = _serve(page, session, asks)
    _confirm_after_swap(page, asks, typed="delete")
    assert posts == ["delete?note=a&n=1"]
    assert not page.evaluate("document.getElementById('cd').open")
    assert page.evaluate("stale") == []
