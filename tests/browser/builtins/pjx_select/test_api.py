"""window.pjx.select's get, set, open and close, in real chromium.

Every page renders PJXSelect through the shipped template and loads the
committed pjx_select.js, so these tests exercise what ships. An init script
counts the input and change events the native <select> dispatches. A thrown
error is caught in the page, so it never becomes a page error. A negative is
proven by letting a beat pass and checking nothing changed.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from pyjinhx.builtins.pjx_select import PJXSelect, SelectOption
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page

    from pyjinhx.rendering.session import RenderSession

SELECT_DIR = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins" / "pjx_select"
CSS = (SELECT_DIR / "pjx_select.css").read_text(encoding="utf-8")
CONTROLLER = (SELECT_DIR / "pjx_select.js").read_text(encoding="utf-8")
URL = "http://pjx.test/"
MESSAGE = "pjx.select.{name}: expected a select root ([data-pjx-select])"
ROOT = "document.getElementById('s')"
OPEN = ("true", False)
CLOSED = ("false", True)

FRUITS = [
    SelectOption(value="a", label="Apple"),
    SelectOption(value="b", label="Banana"),
    SelectOption(value="c", label="Cherry"),
]
# More than 8 options, so the panel renders its filter box.
MANY = [SelectOption(value=f"v{index}", label=f"Option {index}") for index in range(9)]

# Values that look like other types: a number and the word null.
NUMBERED = [
    SelectOption(value="1", label="One"),
    SelectOption(value="3", label="Three"),
    SelectOption(value="null", label="Nothing"),
]

NAMES = ["get", "set", "open", "close"]
# Each a JS expression evaluated in the page.
NON_ROOTS = ["null", "undefined", "'s'", "document", "document.body"]
INSIDE_ROOTS = [
    "document.querySelector('#s [data-pjx-select-trigger]')",
    "document.querySelector('#s [data-pjx-select-option]')",
    "document.querySelector('#s select')",
]

# Capturing on document hears the native <select> wherever a portal put it;
# the filter box's own input events have an <input> target and are skipped.
RECORDER = """
window.inputs = 0;
window.changes = 0;
document.addEventListener('input', (e) => {
    if (e.target.tagName === 'SELECT') window.inputs += 1;
}, true);
document.addEventListener('change', (e) => {
    if (e.target.tagName === 'SELECT') window.changes += 1;
}, true);
"""

STATE = """() => {
    const root = document.getElementById('s');
    const native = root.querySelector('select');
    const options = [...root.querySelectorAll('[data-pjx-select-option]')];
    return {
        aria: options.map((option) => option.getAttribute('aria-selected')),
        checked: [...root.querySelectorAll('.pjx-select__checkbox')].map((box) => box.checked),
        native: [...native.selectedOptions].map((option) => option.value),
        value: native.value,
        index: native.selectedIndex,
        label: root.querySelector('.pjx-select__label').textContent.trim(),
        chips: root.querySelectorAll('.pjx-chip-input__chip').length,
    };
}"""


def _serve(
    page: Page,
    session: RenderSession,
    *,
    dialog: bool = False,
    extra: str = "",
    **kwargs: Any,
) -> None:
    """Load PJXSelect #s (FRUITS unless options= is given) in #box, after an #outside input.

    extra is more markup placed after #box; dialog wraps everything in a
    <dialog id="dialog"> opened with showModal().
    """
    kwargs.setdefault("options", FRUITS)
    select = render(PJXSelect(id="s", name="fruit", **kwargs), session)
    body = f'<input id="outside"><div id="box">{select}</div>{extra}'
    if dialog:
        body = f'<dialog id="dialog">{body}</dialog>'
    html = (
        f"<html><head><style>{CSS}</style></head>"
        f"<body>{body}<script>{CONTROLLER}</script></body></html>"
    )
    page.add_init_script(RECORDER)
    page.route(
        URL,
        lambda route: route.fulfill(body=html, content_type="text/html; charset=utf-8"),
    )
    page.goto(URL)
    if dialog:
        page.evaluate("() => document.getElementById('dialog').showModal()")


def _api(page: Page, name: str, *args: str) -> Any:
    """Call pjx.select.<name> on #s with args, each a JS expression, and return its result."""
    call = ", ".join([ROOT, *args])
    return page.evaluate(f"() => window.pjx.select.{name}({call})")


def _state(page: Page) -> dict[str, Any]:
    """Every view set() keeps in step: aria-selected, checkboxes, native select, label, chips."""
    return page.evaluate(STATE)


def _panel(page: Page, root_id: str = "s") -> tuple[str, bool]:
    """The trigger's aria-expanded and the panel's hidden, which must agree."""
    expanded, hidden = page.evaluate(
        """id => {
            const root = document.getElementById(id);
            return [
                root.querySelector('[data-pjx-select-trigger]').getAttribute('aria-expanded'),
                root.querySelector('[data-pjx-select-panel]').hidden,
            ];
        }""",
        root_id,
    )
    return expanded, hidden


def _focused(page: Page) -> str:
    """The focused element's id, else its data-value (an option), else its tag name."""
    return page.evaluate(
        "() => { const el = document.activeElement;"
        " return el.id || el.dataset.value || el.tagName; }"
    )


def _counts(page: Page) -> list[int]:
    """How many input and change events the native <select> has dispatched."""
    return page.evaluate("() => [window.inputs, window.changes]")


def _settle(page: Page) -> None:
    """Let two animation frames and a beat pass."""
    page.evaluate(
        "() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    # There is no event for "did not happen", so proving a negative needs a beat.
    page.wait_for_timeout(300)


@pytest.mark.parametrize(("value", "expected"), [("a", "a"), (None, "")])
def test_get_single_returns_the_value_or_an_empty_string(
    page: Page, session: RenderSession, value: str | None, expected: str
):
    """Fails if get returns null/undefined when nothing is selected, or reads anything but the selected option's data-value."""
    _serve(page, session, value=value)
    assert _api(page, "get") == expected


def test_get_multiple_returns_a_fresh_array_in_option_order(
    page: Page, session: RenderSession
):
    """Fails if get returns a shared array, or the single-select string, for a multiple select."""
    _serve(page, session, multiple=True, value=["c", "a"])
    assert _api(page, "get") == ["a", "c"]
    page.evaluate(
        f"() => {{ const got = window.pjx.select.get({ROOT}); got.push('b'); got.reverse(); }}"
    )
    assert _api(page, "get") == ["a", "c"]


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("root", NON_ROOTS + INSIDE_ROOTS)
def test_every_call_throws_on_anything_but_a_select_root(
    page: Page, session: RenderSession, name: str, root: str
):
    """Fails if a call resolves a descendant upward with closest(), or its message drifts."""
    _serve(page, session)
    message = page.evaluate(
        f"""() => {{
            try {{
                window.pjx.select.{name}({root}, 'a');
                return null;
            }} catch (error) {{
                return error.message;
            }}
        }}"""
    )
    assert message == MESSAGE.format(name=name)


def test_set_updates_every_view_before_one_input_and_one_change(
    page: Page, session: RenderSession
):
    """Fails if set dispatches input/change before updating aria-selected and the label, or dispatches them twice."""
    _serve(page, session)
    page.evaluate(
        f"""() => {{
            const root = {ROOT};
            const native = root.querySelector('select');
            const label = () => root.querySelector('.pjx-select__label').textContent.trim();
            window.seen = [];
            native.addEventListener('input', () => window.seen.push(['input', label()]));
            native.addEventListener('change', () => {{
                window.seen.push([window.pjx.select.get(root), label(), native.value]);
            }});
        }}"""
    )
    assert _api(page, "set", "'b'") is None
    assert page.evaluate("() => window.seen") == [
        ["input", "Banana"],
        ["b", "Banana", "b"],
    ]
    assert _counts(page) == [1, 1]
    assert _state(page)["aria"] == ["false", "true", "false"]


def test_set_silent_fires_no_events(page: Page, session: RenderSession):
    """Fails if set ignores { silent: true } and dispatches input/change anyway."""
    _serve(page, session)
    _api(page, "set", "'b'", "{ silent: true }")
    state = _state(page)
    assert state["aria"] == ["false", "true", "false"]
    assert state["native"] == ["b"]
    assert state["value"] == "b"
    assert state["label"] == "Banana"
    _settle(page)
    assert _counts(page) == [0, 0]


def test_set_multiple_updates_checkboxes_chips_and_native(
    page: Page, session: RenderSession
):
    """Fails if set leaves the checkboxes unsynced or does not rebuild the trigger's chip row."""
    _serve(page, session, multiple=True)
    _api(page, "set", "['a', 'c']")
    state = _state(page)
    assert state["aria"] == ["true", "false", "true"]
    assert state["checked"] == [True, False, True]
    assert state["native"] == ["a", "c"]
    assert state["chips"] == 2
    assert _api(page, "get") == ["a", "c"]
    _api(page, "set", "['b']")
    state = _state(page)
    assert state["aria"] == ["false", "true", "false"]
    assert state["checked"] == [False, True, False]
    assert state["native"] == ["b"]
    assert state["chips"] == 0
    assert state["label"] == "Banana"
    assert _counts(page) == [2, 2]


def test_set_multiple_to_nothing_shows_the_placeholder(
    page: Page, session: RenderSession
):
    """Fails if set([]) on a multiple select leaves a chip or a checkbox behind, or empties the label instead of showing the placeholder."""
    _serve(page, session, multiple=True, value=["a", "b"], placeholder="Pick fruit")
    _api(page, "set", "[]")
    state = _state(page)
    assert state["aria"] == ["false", "false", "false"]
    assert state["checked"] == [False, False, False]
    assert state["native"] == []
    assert state["chips"] == 0
    assert state["label"] == "Pick fruit"
    assert _api(page, "get") == []


def test_set_unknown_value_clears_a_single_select(page: Page, session: RenderSession):
    """Fails if the native select falls back to its first option, or the label is emptied instead of showing the placeholder."""
    # Rendered with a match, so the template's synthetic empty option is absent.
    _serve(page, session, value="a")
    _api(page, "set", "'nope'")
    state = _state(page)
    assert state["aria"] == ["false", "false", "false"]
    assert state["value"] == ""
    assert state["index"] == -1
    assert state["native"] == []
    assert state["label"] == "Select…"
    assert _api(page, "get") == ""
    assert _counts(page) == [1, 1]


def test_set_multiple_ignores_values_with_no_option(page: Page, session: RenderSession):
    """Fails if an unmatched or null item in the list breaks the call or selects something."""
    _serve(page, session, multiple=True)
    _api(page, "set", "['a', 'nope', null, undefined]")
    assert _state(page)["aria"] == ["true", "false", "false"]
    assert _api(page, "get") == ["a"]


def test_set_multiple_treats_a_non_list_as_one_item(page: Page, session: RenderSession):
    """Fails if set on a multiple select requires an array and drops a plain value."""
    _serve(page, session, multiple=True, value=["a", "c"])
    _api(page, "set", "'b'")
    assert _api(page, "get") == ["b"]


def test_set_compares_values_as_strings(page: Page, session: RenderSession):
    """Fails if set compares without String() (3 never matches "3"), or lets null match an option whose value is "null"."""
    _serve(page, session, options=NUMBERED)
    _api(page, "set", "3")
    assert _state(page)["aria"] == ["false", "true", "false"]
    assert _api(page, "get") == "3"
    _api(page, "set", "null")
    state = _state(page)
    assert state["aria"] == ["false", "false", "false"]
    assert state["value"] == ""
    _api(page, "set", "'3'")
    _api(page, "set", "undefined")
    assert _api(page, "get") == ""


def test_set_single_select_given_an_array_compares_its_string(
    page: Page, session: RenderSession
):
    """Fails if a single select spreads an array into several picks instead of comparing String(value)."""
    _serve(page, session)
    _api(page, "set", "['a']")
    assert _api(page, "get") == "a"
    _api(page, "set", "['a', 'b']")
    assert _state(page)["aria"] == ["false", "false", "false"]


def test_set_does_not_move_focus(page: Page, session: RenderSession):
    """Fails if set calls focus() or dismiss(), taking focus from wherever it was."""
    _serve(page, session)
    page.focus("#outside")
    _api(page, "set", "'b'")
    _settle(page)
    assert _focused(page) == "outside"
    page.focus("#s-trigger")
    _api(page, "set", "'c'")
    _settle(page)
    assert _focused(page) == "s-trigger"


def test_set_on_an_open_portalled_select_keeps_it_open_in_place(
    page: Page, session: RenderSession
):
    """Fails if set closes the open single select (as a click pick does), unportals it, or repositions it."""
    _serve(page, session, portal=True)
    page.click("#s-trigger")
    page.focus('#s [data-value="a"]')
    before = page.evaluate(f"() => [{ROOT}.style.left, {ROOT}.style.top]")
    _api(page, "set", "'b'")
    _settle(page)
    assert _panel(page) == OPEN
    assert page.evaluate(f"() => {ROOT}.parentElement === document.body")
    assert page.evaluate(f"() => [{ROOT}.style.left, {ROOT}.style.top]") == before
    assert _focused(page) == "a"
    assert _api(page, "get") == "b"


def test_set_clears_the_invalid_mark_only_when_something_is_selected(
    page: Page, session: RenderSession
):
    """Fails if set skips clearInvalid after a real selection, or runs it even when nothing ends up selected."""
    _serve(page, session, required=True)
    page.evaluate(f"() => {ROOT}.querySelector('select').reportValidity()")
    invalid = (
        f"() => {{ const trigger = {ROOT}.querySelector('[data-pjx-select-trigger]');"
        " return [trigger.getAttribute('aria-invalid'),"
        " trigger.classList.contains('pjx-select--invalid')]; }"
    )
    assert page.evaluate(invalid) == ["true", True]
    _api(page, "set", "'nope'")
    assert page.evaluate(invalid) == ["true", True]
    _api(page, "set", "'a'")
    assert page.evaluate(invalid) == [None, False]


def test_set_changes_a_disabled_select(page: Page, session: RenderSession):
    """Fails if set refuses a select carrying data-disabled."""
    _serve(page, session, disabled=True)
    _api(page, "set", "'b'")
    state = _state(page)
    assert state["aria"] == ["false", "true", "false"]
    assert state["native"] == ["b"]
    assert state["label"] == "Banana"
    assert _counts(page) == [1, 1]


def test_set_silent_inside_a_change_listener_does_not_recurse(
    page: Page, session: RenderSession
):
    """Fails if { silent: true } still dispatches change, so a listener that calls set calls itself without end."""
    _serve(page, session)
    page.evaluate(
        f"""() => {{
            const root = {ROOT};
            root.querySelector('select').addEventListener('change', () => {{
                window.pjx.select.set(root, 'c', {{ silent: true }});
            }});
        }}"""
    )
    _api(page, "set", "'b'")
    _settle(page)
    assert _api(page, "get") == "c"
    assert _state(page)["label"] == "Cherry"
    assert _counts(page) == [1, 1]


def test_set_on_a_detached_root_throws_nothing(page: Page, session: RenderSession):
    """Fails if set on a root an htmx swap removed throws, or touches the page instead of the detached node."""
    _serve(page, session)
    result = page.evaluate(
        f"""() => {{
            const root = {ROOT};
            root.remove();
            window.pjx.select.set(root, 'b');
            return [window.pjx.select.get(root), document.querySelectorAll('[data-pjx-select]').length];
        }}"""
    )
    assert result == ["b", 0]


def test_set_selects_an_option_the_filter_hides_and_keeps_it_hidden(
    page: Page, session: RenderSession
):
    """Fails if set clears or re-applies the filter, or skips options the filter hides."""
    _serve(page, session, options=MANY)
    page.click("#s-trigger")
    page.fill("#s-filter", "Option 1")
    _api(page, "set", "'v2'")
    hidden_selected = page.evaluate(
        f"""() => {{
            const option = {ROOT}.querySelector('[data-value="v2"]');
            return [option.hidden, option.getAttribute('aria-selected')];
        }}"""
    )
    assert hidden_selected == [True, "true"]
    assert page.input_value("#s-filter") == "Option 1"
    assert _api(page, "get") == "v2"


def test_open_opens_without_moving_focus(page: Page, session: RenderSession):
    """Fails if the public open focuses the filter box, as the private open does for a user."""
    _serve(page, session, options=MANY)
    page.focus("#outside")
    assert _api(page, "open") is True
    _settle(page)
    assert _panel(page) == OPEN
    assert _focused(page) == "outside"
    assert _api(page, "open") is True
    _settle(page)
    assert _panel(page) == OPEN
    assert _focused(page) == "outside"


def test_open_refuses_a_disabled_select(page: Page, session: RenderSession):
    """Fails if the public open skips the data-disabled guard, or close refuses a disabled select."""
    _serve(page, session, disabled=True)
    assert _api(page, "open") is False
    _settle(page)
    assert _panel(page) == CLOSED
    assert _api(page, "close") is True
    assert _panel(page) == CLOSED


def test_open_leaves_another_open_select_open(page: Page, session: RenderSession):
    """Fails if the public open closes other open selects, as a trigger click does."""
    other = render(PJXSelect(id="t", name="other", options=FRUITS), session)
    _serve(page, session, extra=other)
    page.click("#t-trigger")
    assert _panel(page, "t") == OPEN
    assert _api(page, "open") is True
    _settle(page)
    assert _panel(page) == OPEN
    assert _panel(page, "t") == OPEN


def test_close_brings_a_portalled_select_home_and_leaves_outside_focus(
    page: Page, session: RenderSession
):
    """Fails if the public close skips unportalling or clearing the filter, or takes focus from outside the panel."""
    _serve(page, session, portal=True, options=MANY)
    page.focus("#outside")
    assert _api(page, "open") is True
    assert page.evaluate(f"() => {ROOT}.parentElement === document.body")
    page.evaluate(
        """() => {
            const filter = document.getElementById('s-filter');
            filter.value = 'Option 1';
            filter.dispatchEvent(new Event('input', { bubbles: true }));
        }"""
    )
    assert (
        page.evaluate(
            f"() => {ROOT}.querySelectorAll('[data-pjx-select-option][hidden]').length"
        )
        == 8
    )
    assert _api(page, "close") is True
    _settle(page)
    assert page.evaluate(
        f"() => {ROOT}.parentElement === document.getElementById('box')"
    )
    assert _panel(page) == CLOSED
    assert page.input_value("#s-filter") == ""
    assert (
        page.evaluate(
            f"() => {ROOT}.querySelectorAll('[data-pjx-select-option][hidden]').length"
        )
        == 0
    )
    assert _focused(page) == "outside"
    assert _api(page, "close") is True
    assert _panel(page) == CLOSED


def test_close_moves_focus_from_the_panel_to_the_trigger(
    page: Page, session: RenderSession
):
    """Fails if the public close lets focus in the hidden panel drop to body instead of moving it to the trigger."""
    _serve(page, session)
    page.click("#s-trigger")
    page.focus('#s [data-value="a"]')
    assert _api(page, "close") is True
    _settle(page)
    assert _panel(page) == CLOSED
    assert _focused(page) == "s-trigger"


def test_api_inside_a_modal_dialog(page: Page, session: RenderSession):
    """Fails if set unportals a select inside a modal dialog or moves focus, or close lets focus fall to body there."""
    _serve(page, session, dialog=True, portal=True)
    page.click("#s-trigger")
    page.focus('#s [data-value="a"]')
    _api(page, "set", "'b'")
    _settle(page)
    assert page.evaluate(
        f"() => {ROOT}.parentElement === document.getElementById('dialog')"
    )
    assert _focused(page) == "a"
    assert _api(page, "get") == "b"
    assert _api(page, "close") is True
    _settle(page)
    assert _focused(page) == "s-trigger"
    assert page.evaluate("() => document.getElementById('dialog').open") is True
