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

NAMES = ["get"]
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
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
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
