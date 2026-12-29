"""The confirm dialog in a real browser: its colours and spacing resolve from the theme, or from its light fallbacks without one, and a confirm can ask the user to type a text before OK works."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from playwright.sync_api import expect

from pyjinhx.builtins.pjx_confirm_dialog import PJXConfirmDialog
from pyjinhx.client import read_pjx_theme_css, read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

CONFIRM_CSS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_confirm_dialog"
    / "pjx_confirm_dialog.css"
)

BODY = (
    '<dialog id="d" class="pjx-confirm-dialog">'
    '<div id="card" class="pjx-confirm-dialog__card">'
    '<p id="message" class="pjx-confirm-dialog__message">Sure?</p>'
    '<div class="pjx-confirm-dialog__actions">'
    '<button type="button" class="pjx-confirm-dialog__cancel">Cancel</button>'
    '<button id="ok" type="button" class="pjx-confirm-dialog__ok">Confirm</button>'
    "</div>"
    "</div>"
    "</dialog>"
)

TYPE_BODY = BODY.replace(
    "Sure?</p>",
    "Sure?</p>"
    '<div class="pjx-confirm-dialog__type">'
    '<label id="type-label" class="pjx-confirm-dialog__type-label"'
    ' for="type-input">Type go to confirm</label>'
    '<input id="type-input" class="pjx-confirm-dialog__type-input" type="text">'
    "</div>",
)


def _open(
    page: Page, head: str = "", html_attrs: str = "", after: str = "", body: str = BODY
) -> None:
    page.set_content(
        f"<html {html_attrs}><head>{head}"
        f"<style>{CONFIRM_CSS.read_text()}</style>{after}</head>"
        f"<body>{body}</body></html>"
    )
    page.evaluate("document.getElementById('d').showModal()")


def _style(page: Page, element_id: str, prop: str) -> str:
    return page.evaluate(
        f"getComputedStyle(document.getElementById('{element_id}')).{prop}"
    )


def _theme() -> str:
    return f"<style>{read_pjx_theme_css()}</style>"


def test_confirm_dialog_uses_the_light_fallback_without_a_theme(page: Page):
    _open(page)
    assert _style(page, "d", "backgroundColor") == "rgb(255, 255, 255)"
    assert _style(page, "message", "color") == "rgb(24, 24, 27)"


def test_confirm_dialog_follows_the_dark_theme(page: Page):
    page.emulate_media(color_scheme="light")
    _open(page, head=_theme(), html_attrs='data-pjx-theme="dark"')
    assert _style(page, "d", "backgroundColor") == "rgb(24, 24, 27)"
    assert _style(page, "message", "color") == "rgb(244, 244, 245)"


def test_confirm_dialog_card_padding_uses_the_spacing_fallbacks(page: Page):
    _open(page)
    assert _style(page, "card", "padding") == "20px 24px"


def test_confirm_dialog_danger_button_keeps_its_colour(page: Page):
    _open(page)
    page.evaluate(
        "document.getElementById('ok').classList.add('pjx-confirm-dialog__ok--danger')"
    )
    assert _style(page, "ok", "backgroundColor") == "rgb(179, 38, 30)"
    assert _style(page, "ok", "color") == "rgb(255, 255, 255)"


def test_confirm_dialog_danger_button_keeps_its_colour_in_dark_theme(page: Page):
    page.emulate_media(color_scheme="light")
    _open(page, head=_theme(), html_attrs='data-pjx-theme="dark"')
    page.evaluate(
        "document.getElementById('ok').classList.add('pjx-confirm-dialog__ok--danger')"
    )
    assert _style(page, "ok", "backgroundColor") == "rgb(179, 38, 30)"
    assert _style(page, "ok", "color") == "rgb(255, 255, 255)"


def test_confirm_dialog_component_token_override_wins(page: Page):
    override = "<style>:root { --pjx-confirm-dialog-bg: rgb(1, 2, 3); }</style>"
    _open(page, head=_theme(), after=override)
    assert _style(page, "d", "backgroundColor") == "rgb(1, 2, 3)"


def test_type_box_uses_the_light_fallbacks_without_a_theme(page: Page):
    """Fails when the box has no rules, or its rules use a theme token with
    no light fallback."""
    _open(page, body=TYPE_BODY)
    assert _style(page, "type-input", "borderTopColor") == "rgb(228, 228, 231)"
    assert _style(page, "type-label", "color") == "rgb(24, 24, 27)"


# ── Typed confirmation ──

URL = "http://pjx.test/"

CONFIRM_JS = CONFIRM_CSS.with_suffix(".js")

ASK = (
    "(opts) => { window.result = 'pending';"
    " pjx.confirm('Remove it?', opts).then((r) => { window.result = r; }); }"
)

OK = ".pjx-confirm-dialog__ok"
CANCEL = ".pjx-confirm-dialog__cancel"
BOX = ".pjx-confirm-dialog__type"
INPUT = ".pjx-confirm-dialog__type-input"

HANDWRITTEN = (
    '<dialog class="pjx-confirm-dialog" data-pjx-dialog="confirm">'
    '<p class="pjx-confirm-dialog__message"></p>'
    '<button type="button" class="pjx-confirm-dialog__cancel">Cancel</button>'
    '<button type="button" class="pjx-confirm-dialog__ok">OK</button>'
    "</dialog>"
)


def _mount(
    page: Page, session: RenderSession, body: str = "", dialog: str = "", **kw: str
) -> list[str]:
    """Serve htmx, the confirm script and stylesheet, ``body`` and ``dialog``
    (a rendered PJXConfirmDialog(id="cd", **kw) by default), and return the
    list every POST lands in."""
    posts: list[str] = []
    dialog = dialog or render(PJXConfirmDialog(id="cd", **kw), session)
    html = (
        f"<html><head><style>{CONFIRM_CSS.read_text()}</style>"
        f"<script>{read_vendored_htmx()}</script>"
        f"<script>{CONFIRM_JS.read_text()}</script></head>"
        f"<body>{body}{dialog}</body></html>"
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
    # A box that never appears should fail in seconds, not after 30.
    page.set_default_timeout(5000)
    return posts


def _ask(page: Page, **opts: str) -> None:
    """Call pjx.confirm('Remove it?', opts); window.result stays 'pending'
    until it resolves."""
    page.evaluate(ASK, opts)


def _result(page: Page) -> bool:
    """Wait for the pending pjx.confirm() and return what it resolved to."""
    page.wait_for_function("window.result !== 'pending'")
    return page.evaluate("window.result")


def _is_open(page: Page) -> bool:
    return page.evaluate("document.querySelector('dialog').open")


@pytest.mark.parametrize("typed", ["Delete", "delete ", "delet", "deletee"])
def test_ok_stays_disabled_until_the_text_matches_exactly(
    page: Page, session: RenderSession, typed: str
):
    """Fails when OK is not gated on ``input.value === text``: a comparison
    that trims, ignores case or accepts a prefix enables OK here."""
    _mount(page, session)
    _ask(page, type="delete")
    page.fill(INPUT, typed)
    expect(page.locator(OK)).to_be_disabled()
    page.fill(INPUT, "delete")
    expect(page.locator(OK)).to_be_enabled()


def test_enter_confirms_only_when_the_text_matches(page: Page, session: RenderSession):
    """Fails when the input has no Enter handler, or one that does not check
    the match."""
    _mount(page, session)
    _ask(page, type="go")
    page.fill(INPUT, "g")
    page.press(INPUT, "Enter")
    page.wait_for_timeout(100)
    assert _is_open(page)
    assert page.evaluate("window.result") == "pending"
    page.fill(INPUT, "go")
    page.press(INPUT, "Enter")
    assert _result(page) is True
    assert not _is_open(page)


def test_the_box_is_cleared_on_every_open(page: Page, session: RenderSession):
    """Fails when confirm() does not empty the input before it opens the
    dialog: a value left in the box while it was closed then shows up."""
    _mount(page, session)
    _ask(page, type="go")
    page.fill(INPUT, "go")
    page.click(CANCEL)
    assert _result(page) is False
    page.evaluate(f"document.querySelector('{INPUT}').value = 'go'")
    _ask(page, type="go")
    expect(page.locator(INPUT)).to_have_value("")
    expect(page.locator(OK)).to_be_disabled()


@pytest.mark.parametrize("how", ["escape", "cancel"])
def test_escape_and_cancel_resolve_false_while_typing(
    page: Page, session: RenderSession, how: str
):
    """Fails when focus in the input keeps Escape from closing the dialog, or
    when Cancel resolves like OK."""
    _mount(page, session)
    _ask(page, type="go")
    page.fill(INPUT, "go")
    if how == "escape":
        page.press(INPUT, "Escape")
    else:
        page.click(CANCEL)
    assert _result(page) is False
    assert not _is_open(page)


def test_a_confirm_without_type_shows_no_box(page: Page, session: RenderSession):
    """Fails when the box shows on a plain confirm, when CSS overrides its
    [hidden], or when done() leaves the box shown, filled, or OK disabled for
    the next confirm."""
    _mount(page, session)
    _ask(page)
    expect(page.locator(BOX)).to_be_hidden()
    expect(page.locator(OK)).to_be_enabled()
    page.click(CANCEL)
    assert _result(page) is False
    _ask(page, type="go")
    expect(page.locator(BOX)).to_be_visible()
    page.fill(INPUT, "go")
    page.click(OK)
    assert _result(page) is True
    _ask(page)
    expect(page.locator(BOX)).to_be_hidden()
    expect(page.locator(INPUT)).to_have_value("")
    expect(page.get_by_role("textbox")).to_have_count(0)
    expect(page.locator(OK)).to_be_enabled()


def test_type_label_prop_sets_the_label(page: Page, session: RenderSession):
    """Fails when the script ignores the dialog's data-pjx-type-label."""
    _mount(page, session, type_label="Write {text} here")
    _ask(page, type="go")
    expect(page.get_by_label("Write go here")).to_be_visible()


def test_the_text_is_shown_literally_in_the_label(page: Page, session: RenderSession):
    """Fails when the label is built with innerHTML (a <b> element appears),
    or with String.replace given a replacement string (`$&` turns into the
    matched `{text}`)."""
    _mount(page, session)
    _ask(page, type="$&<b>x</b>")
    label = page.text_content(".pjx-confirm-dialog__type-label")
    assert label == "Type $&<b>x</b> to confirm"
    expect(page.locator("#cd b")).to_have_count(0)
    page.fill(INPUT, "$&<b>x</b>")
    expect(page.locator(OK)).to_be_enabled()


def test_the_keyboard_never_reaches_a_disabled_ok(page: Page, session: RenderSession):
    """Fails when OK is held back by anything but the disabled attribute: Tab
    then stops on it. Also fails when focus on open does not go to the
    input."""
    _mount(page, session)
    _ask(page, type="go")
    page.keyboard.press("Tab")
    expect(page.locator(CANCEL)).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator(OK)).not_to_be_focused()
    page.fill(INPUT, "go")
    page.focus(OK)
    page.keyboard.press("Enter")
    assert _result(page) is True


def test_a_second_typed_confirm_uses_its_own_text(page: Page, session: RenderSession):
    """Fails when the first confirm's listeners outlive it: Enter on the first
    text then closes the second dialog."""
    _mount(page, session)
    _ask(page, type="one")
    page.click(CANCEL)
    assert _result(page) is False
    _ask(page, type="two")
    expect(page.get_by_label("Type two to confirm")).to_be_focused()
    page.fill(INPUT, "one")
    expect(page.locator(OK)).to_be_disabled()
    page.press(INPUT, "Enter")
    page.wait_for_timeout(100)
    assert _is_open(page)
    assert page.evaluate("window.result") == "pending"
    page.fill(INPUT, "two")
    page.press(INPUT, "Enter")
    assert _result(page) is True


def test_the_dialog_stays_named_by_its_message(page: Page, session: RenderSession):
    """Fails when the input has no accessible name from its label, or when
    the box takes over the dialog's name."""
    _mount(page, session)
    _ask(page, type="go")
    expect(page.get_by_role("dialog", name="Remove it?")).to_be_visible()
    expect(page.get_by_role("textbox", name="Type go to confirm")).to_be_focused()


def test_a_dialog_without_an_id_still_labels_its_input(
    page: Page, session: RenderSession
):
    """Fails when a dialog without an id does not give its input the id
    pjx-confirm-type, or leaves it unlabelled."""
    _mount(page, session, dialog=HANDWRITTEN)
    _ask(page, type="go")
    expect(page.get_by_label("Type go to confirm")).to_have_id("pjx-confirm-type")
    expect(page.get_by_label("Type go to confirm")).to_be_focused()


def test_typed_hx_confirm_sends_only_after_the_text_is_typed(
    page: Page, session: RenderSession
):
    """Fails when the htmx:confirm handler does not pass data-pjx-confirm-type
    on, or when the input is not labelled or not focused on open."""
    posts = _mount(
        page,
        session,
        body=(
            '<button id="del" hx-post="/delete" hx-swap="none" hx-confirm="Sure?"'
            ' data-pjx-confirm-danger data-pjx-confirm-type="delete">Delete</button>'
        ),
    )
    page.click("#del")
    assert _is_open(page)
    expect(page.get_by_label("Type delete to confirm")).to_be_focused()
    expect(page.locator(OK)).to_be_disabled()
    page.get_by_label("Type delete to confirm").fill("delete")
    expect(page.locator(OK)).to_be_enabled()
    with page.expect_response("**/delete"):
        page.click(OK)
    # Proving nothing more was sent needs a beat.
    page.wait_for_timeout(300)
    assert len(posts) == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            '<div hx-confirm="Sure?" data-pjx-confirm-type="delete">'
            '<button id="del" hx-post="/delete" hx-swap="none">Delete</button></div>',
            id="type-beside-the-inherited-hx-confirm",
        ),
        pytest.param(
            '<div data-hx-confirm="Sure?" data-pjx-confirm-type="delete">'
            '<button id="del" hx-post="/delete" hx-swap="none">Delete</button></div>',
            id="type-beside-an-inherited-data-hx-confirm",
        ),
        pytest.param(
            '<div hx-confirm="Sure?"><button id="del" hx-post="/delete"'
            ' hx-swap="none" data-pjx-confirm-type="delete">Delete</button></div>',
            id="type-on-the-button-under-an-inherited-hx-confirm",
        ),
    ],
)
def test_typed_confirm_works_with_an_inherited_hx_confirm(
    page: Page, session: RenderSession, body: str
):
    """Fails when the text to type is read only from the button that sends:
    a type set beside an inherited hx-confirm is then skipped and the request
    goes out without it being typed."""
    posts = _mount(page, session, body=body)
    page.click("#del")
    assert _is_open(page)
    expect(page.locator(BOX)).to_be_visible()
    expect(page.locator(OK)).to_be_disabled()
    page.fill(INPUT, "delete")
    with page.expect_response("**/delete"):
        page.click(OK)
    page.wait_for_timeout(300)
    assert len(posts) == 1


def test_empty_type_asks_for_nothing(page: Page, session: RenderSession):
    """Fails at the typed button when the htmx:confirm handler does not pass
    data-pjx-confirm-type on; fails at the empty one when an empty string
    counts as text to type."""
    _mount(
        page,
        session,
        body=(
            '<button id="typed" hx-post="/a" hx-swap="none" hx-confirm="Sure?"'
            ' data-pjx-confirm-type="go">A</button>'
            '<button id="plain" hx-post="/b" hx-swap="none" hx-confirm="Sure?"'
            ' data-pjx-confirm-type="">B</button>'
        ),
    )
    page.click("#typed")
    expect(page.locator(BOX)).to_be_visible()
    page.click(CANCEL)
    page.click("#plain")
    assert _is_open(page)
    expect(page.locator(BOX)).to_be_hidden()
    expect(page.locator(OK)).to_be_enabled()


def test_typed_data_confirm_form_submits_only_after_typing(
    page: Page, session: RenderSession
):
    """Fails when the data-confirm submit handler does not pass
    data-pjx-confirm-type on."""
    posts = _mount(
        page,
        session,
        body=(
            '<form data-confirm="Sure?" data-pjx-confirm-type="go" method="post"'
            ' action="/save"><input name="n" value="1">'
            '<button id="save">Save</button></form>'
        ),
    )
    page.click("#save")
    expect(page.locator(BOX)).to_be_visible()
    expect(page.locator(OK)).to_be_disabled()
    page.fill(INPUT, "go")
    with page.expect_navigation():
        page.click(OK)
    assert posts == ["save?n=1"]


def test_a_long_text_wraps_inside_the_card(page: Page, session: RenderSession):
    """Fails when the label does not wrap a long text or the input does not
    fill the box: the dialog then scrolls sideways or the input sits narrower
    than the box."""
    _mount(page, session)
    _ask(page, type="x" * 300)
    scroll, client, box, field = page.evaluate(
        "() => { const d = document.getElementById('cd');"
        " return [d.scrollWidth, d.clientWidth,"
        " d.querySelector('.pjx-confirm-dialog__type').clientWidth,"
        " d.querySelector('.pjx-confirm-dialog__type-input').offsetWidth]; }"
    )
    assert scroll <= client
    assert field == box


def test_the_box_turns_off_autofill_and_spellcheck(page: Page, session: RenderSession):
    """Fails when the input is built without autocomplete="off" or
    spellcheck="false"."""
    _mount(page, session)
    _ask(page, type="go")
    expect(page.locator(INPUT)).to_have_attribute("autocomplete", "off")
    expect(page.locator(INPUT)).to_have_attribute("spellcheck", "false")


def test_enter_during_composition_does_not_confirm(page: Page, session: RenderSession):
    """Fails when the Enter handler does not skip ``event.isComposing``: the
    Enter that commits an IME composition then confirms."""
    _mount(page, session)
    _ask(page, type="go")
    page.fill(INPUT, "go")
    page.evaluate(
        f"document.querySelector('{INPUT}').dispatchEvent(new KeyboardEvent("
        "'keydown', {key: 'Enter', isComposing: true, bubbles: true}))"
    )
    page.wait_for_timeout(100)
    assert _is_open(page)
    assert page.evaluate("window.result") == "pending"


def test_a_confirm_asked_as_the_last_one_resolves_stays_open(
    page: Page, session: RenderSession
):
    """Fails when the close event of the confirm that just resolved, which
    the browser fires a task later, also resolves the next one."""
    _mount(page, session)
    page.evaluate(
        "() => { window.result = 'pending';"
        " pjx.confirm('First?').then(() => pjx.confirm('Second?', {type: 'go'}))"
        ".then((r) => { window.result = r; }); }"
    )
    page.click(CANCEL)
    page.wait_for_timeout(100)
    assert _is_open(page)
    expect(page.locator(BOX)).to_be_visible()
    assert page.evaluate("window.result") == "pending"
