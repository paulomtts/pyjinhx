"""window.pjx.rosterPicker's values, open and close, in real chromium with the vendored htmx.

Every page loads the committed pjx_roster_picker.js, so these tests exercise
the asset that ships. An init script counts roster-picker-open and logs each
pjx:roster-picker:change. A thrown error is caught in the page, so it never
becomes a page error. A negative is proven by letting a beat pass and
checking nothing changed.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlsplit

import pytest

from pyjinhx.builtins.pjx_roster_picker import PJXRosterItem, PJXRosterPicker
from pyjinhx.builtins.pjx_roster_results import PJXRosterResults
from pyjinhx.client import read_vendored_htmx
from pyjinhx.rendering.pipeline import render
from tests.browser.builtins.pjx_roster_picker._harness import _hidden_rows

if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page, Route

    from pyjinhx.rendering.session import RenderSession

PICKER_DIR = (
    Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins" / "pjx_roster_picker"
)
CSS = (PICKER_DIR / "pjx_roster_picker.css").read_text(encoding="utf-8")
ASSET = (PICKER_DIR / "pjx_roster_picker.js").read_text(encoding="utf-8")
URL = "http://pjx.test/"
CANDIDATES_URL = "http://pjx.test/candidates"
CANDIDATES = "http://pjx.test/candidates*"
HTMX_TAG = f"<script>{read_vendored_htmx()}</script>"
ASSET_TAG = f"<script>{ASSET}</script>"
OPEN = ("true", False)
CLOSED = ("false", True)
MESSAGE = (
    "pjx.rosterPicker.{name}: expected a roster picker root ([data-pjx-roster-picker])"
)

# Each a JS expression evaluated in the page.
NON_PICKER_ROOTS = ["null", "undefined", "'p'", "document", "document.body"]
INSIDE_ROOTS = [
    "document.querySelector('#p .pjx-roster-picker__input')",
    "document.querySelector('#p [data-pjx-roster-chip]')",
    "document.getElementById('p-results')",
]

# roster-picker-open does not bubble, so only a capturing listener on document
# hears it.
RECORDER = """
window.opens = 0;
window.changes = [];
document.addEventListener('roster-picker-open', () => { window.opens += 1; }, true);
document.addEventListener('pjx:roster-picker:change', (event) => {
    window.changes.push(event.detail.values);
});
"""

# Every pjx:roster-picker:* event by name, in the order the page heard them.
RECORD_NAMES = """() => {
    window.names = [];
    for (const name of ['before-pick', 'pick', 'before-remove', 'remove', 'change']) {
        document.addEventListener(`pjx:roster-picker:${name}`, () => window.names.push(name));
    }
}"""


def _picker(session: RenderSession, picker_id: str = "p", **kwargs: Any) -> str:
    return render(
        PJXRosterPicker(
            id=picker_id, name="members", candidates_url=CANDIDATES_URL, **kwargs
        ),
        session,
    )


def _item(value: str) -> PJXRosterItem:
    return PJXRosterItem(value=value, label=f"Person {value}")


def _serve(
    page: Page,
    session: RenderSession,
    body: str,
    scripts: str = HTMX_TAG + ASSET_TAG,
) -> list[str]:
    """Load body with the CSS and scripts, answer candidates with rows v0-v2, return the request log."""
    items = [_item(f"v{index}") for index in range(3)]
    rows = render(PJXRosterResults(picker_id="p", items=items), session)
    html = f"<html><head><style>{CSS}</style></head><body>{body}{scripts}</body></html>"
    requests: list[str] = []

    def candidates(route: Route) -> None:
        requests.append(route.request.url)
        route.fulfill(body=rows, content_type="text/html")

    page.add_init_script(RECORDER)
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.route(CANDIDATES, candidates)
    page.goto(URL)
    page.wait_for_function("() => window.htmx")
    return requests


def _settle(page: Page) -> None:
    """Let two animation frames and a beat past the 300 ms debounce pass."""
    page.evaluate(
        "() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    # There is no event for "did not fire", so proving a negative needs a beat.
    page.wait_for_timeout(500)


def _input(page: Page, picker_id: str = "p") -> Locator:
    return page.locator(f"#{picker_id} .pjx-roster-picker__input")


def _state(page: Page, picker_id: str = "p") -> tuple[str, bool]:
    """The input's aria-expanded and the mount's hidden, which must agree."""
    expanded, hidden = page.evaluate(
        """id => [
            document.querySelector(`#${id} .pjx-roster-picker__input`).getAttribute('aria-expanded'),
            document.getElementById(`${id}-results`).hidden,
        ]""",
        picker_id,
    )
    return expanded, hidden


def _api(page: Page, name: str, picker_id: str = "p") -> Any:
    """Call pjx.rosterPicker.<name> on the picker root and return its result."""
    return page.evaluate(
        f"id => window.pjx.rosterPicker.{name}(document.getElementById(id))",
        picker_id,
    )


def _opens(page: Page) -> int:
    return page.evaluate("() => window.opens")


def _changes(page: Page) -> list[list[str]]:
    return page.evaluate("() => window.changes")


def _box_has_focus(page: Page, picker_id: str = "p") -> bool:
    return page.evaluate(
        "id => document.activeElement"
        " === document.querySelector(`#${id} .pjx-roster-picker__input`)",
        picker_id,
    )


def _active_id(page: Page) -> str:
    return page.evaluate("() => document.activeElement.id")


def _hint_hidden(page: Page, picker_id: str = "p") -> bool:
    return page.evaluate(
        "id => document.querySelector(`#${id} .pjx-roster-picker__hint`).hidden",
        picker_id,
    )


def _wait_rows(page: Page, picker_id: str = "p") -> None:
    """Wait until the first search's rows are in. Attached: a chipped row is hidden."""
    page.wait_for_selector(
        f"#{picker_id}-results [data-pjx-roster-pick]", state="attached", timeout=5000
    )


def _wait_last_query(page: Page, value: str, picker_id: str = "p") -> None:
    """Wait until the box has recorded a successful search for value."""
    page.wait_for_function(
        "([id, value]) => document.querySelector(`#${id} .pjx-roster-picker__input`)"
        ".getAttribute('data-last-query') === value",
        arg=[picker_id, value],
        timeout=5000,
    )


def _thrown(page: Page, name: str, root_js: str) -> list[Any] | None:
    """[is an Error, message] for what pjx.rosterPicker.<name>(root) threw, or None."""
    return page.evaluate(
        f"""() => {{
            try {{
                window.pjx.rosterPicker.{name}({root_js});
            }} catch (error) {{
                return [error instanceof Error, error.message];
            }}
            return null;
        }}"""
    )


def _pick_by_click(page: Page, value: str, picker_id: str = "p") -> None:
    """Open the list with a click on the box and click value's row."""
    _input(page, picker_id).click()
    page.locator(
        f'#{picker_id}-results [data-pjx-roster-pick][data-value="{value}"]'
    ).click()


def test_values_is_empty_for_an_empty_picker(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session))

    assert _api(page, "values") == []
    assert page_errors == []


def test_values_lists_preselected_chips_in_rendered_order(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, items=[_item("v2"), _item("v0")]))

    assert _api(page, "values") == ["v2", "v0"]
    assert page_errors == []


def test_values_follows_pick_order(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session))

    _pick_by_click(page, "v2")
    _pick_by_click(page, "v0")

    assert _api(page, "values") == ["v2", "v0"]
    assert _changes(page)[-1] == ["v2", "v0"]
    assert page_errors == []


def test_values_drops_a_removed_chip_and_keeps_order(
    page: Page, session: RenderSession, page_errors: list[str]
):
    items = [_item("v0"), _item("v1"), _item("v2")]
    _serve(page, session, _picker(session, items=items))

    page.locator(
        "#p .pjx-roster-picker__chips > [data-pjx-roster-chip]"
        ':has(> input[value="v1"]) [data-pjx-roster-remove]'
    ).click()

    assert _api(page, "values") == ["v0", "v2"]
    assert page_errors == []


def test_values_holds_only_the_latest_pick_with_max_items_one(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, max_items=1))

    _pick_by_click(page, "v0")
    _pick_by_click(page, "v1")

    assert _api(page, "values") == ["v1"]
    assert page_errors == []


def test_values_reports_a_disabled_pickers_chips(
    page: Page, session: RenderSession, page_errors: list[str]
):
    items = [_item("v1"), _item("v0")]
    _serve(page, session, _picker(session, disabled=True, items=items))

    assert _api(page, "values") == ["v1", "v0"]
    assert page_errors == []


def test_values_returns_a_copy(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, items=[_item("v0")]))

    again = page.evaluate(
        """() => {
            const root = document.getElementById('p');
            window.pjx.rosterPicker.values(root).push('intruder');
            return window.pjx.rosterPicker.values(root);
        }"""
    )

    assert again == ["v0"]
    assert page_errors == []


def test_values_skips_a_slot_control_sharing_the_chip_input_class(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, items=[_item("v0")]))
    page.evaluate(
        """() => {
            const nested = document.createElement('input');
            nested.className = 'pjx-roster-picker__chip-input';
            nested.value = 'nested';
            document
                .querySelector('#p [data-pjx-roster-chip] .pjx-roster-picker__chip-row')
                .append(nested);
        }"""
    )

    assert _api(page, "values") == ["v0"]
    assert page_errors == []


def test_values_skips_template_chips_in_result_rows(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, items=[_item("v0")]))

    _input(page).click()
    _wait_rows(page)

    assert _api(page, "values") == ["v0"]
    assert page_errors == []


def test_values_does_not_open_focus_or_announce(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session, items=[_item("v0")]))

    _api(page, "values")
    _settle(page)

    assert _state(page) == CLOSED
    assert page.evaluate("() => document.activeElement === document.body")
    assert _opens(page) == 0
    assert _changes(page) == []
    assert requests == []
    assert page_errors == []


@pytest.mark.parametrize("name", ["values", "open", "close", "focus", "clear"])
@pytest.mark.parametrize("root_js", NON_PICKER_ROOTS)
def test_api_throws_for_a_non_picker_root(
    page: Page, session: RenderSession, page_errors: list[str], name: str, root_js: str
):
    _serve(page, session, _picker(session))

    assert _thrown(page, name, root_js) == [True, MESSAGE.format(name=name)]
    assert page_errors == []


@pytest.mark.parametrize("name", ["values", "open", "close", "focus", "clear"])
@pytest.mark.parametrize("root_js", INSIDE_ROOTS)
def test_api_throws_for_an_element_inside_a_picker(
    page: Page, session: RenderSession, page_errors: list[str], name: str, root_js: str
):
    requests = _serve(page, session, _picker(session, items=[_item("v0")]))

    assert _thrown(page, name, root_js) == [True, MESSAGE.format(name=name)]
    _settle(page)
    # Nothing changed before the throw: the list is still closed and unasked.
    assert _state(page) == CLOSED
    assert requests == []
    assert page_errors == []


def test_open_opens_the_list_and_searches(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session))
    page.evaluate(
        "() => { document.querySelector('#p .pjx-roster-picker__input').value = 'Per'; }"
    )

    with page.expect_request(CANDIDATES, timeout=5000) as request:
        assert _api(page, "open") is True
        assert _state(page) == OPEN
    _settle(page)

    query = parse_qs(urlsplit(request.value.url).query, keep_blank_values=True)
    assert query["q"] == ["Per"]
    assert len(requests) == 1
    assert _opens(page) == 1
    assert page_errors == []


def test_open_leaves_focus_where_it_was(
    page: Page, session: RenderSession, page_errors: list[str]
):
    body = '<button id="trigger" type="button">Add</button>' + _picker(session)
    _serve(page, session, body)
    page.focus("#trigger")

    assert _api(page, "open") is True
    _settle(page)

    assert page.evaluate("() => document.activeElement.id") == "trigger"
    assert _state(page) == OPEN
    assert page_errors == []


def test_open_on_an_open_list_returns_true_and_asks_nothing_more(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session))

    assert _api(page, "open") is True
    assert _api(page, "open") is True
    _settle(page)

    assert _state(page) == OPEN
    assert _opens(page) == 1
    assert len(requests) == 1
    assert page_errors == []


def test_open_after_close_does_not_search_again(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session))

    _api(page, "open")
    _wait_rows(page)
    _wait_last_query(page, "")
    assert _api(page, "close") is True
    assert _api(page, "open") is True
    _settle(page)

    assert _state(page) == OPEN
    assert len(requests) == 1
    assert page.locator("#p-results [data-pjx-roster-pick]").count() == 3
    assert page_errors == []


def test_close_closes_the_list_and_keeps_its_rows(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session))

    _api(page, "open")
    _wait_rows(page)
    assert _api(page, "close") is True

    assert _state(page) == CLOSED
    assert page.locator("#p-results [data-pjx-roster-pick]").count() == 3
    assert page_errors == []


def test_close_on_a_closed_list_returns_true(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session))
    before = page.eval_on_selector("#p", "picker => picker.outerHTML")

    assert _api(page, "close") is True
    _settle(page)

    assert page.eval_on_selector("#p", "picker => picker.outerHTML") == before
    assert _state(page) == CLOSED
    assert requests == []
    assert page_errors == []


def test_open_and_close_move_a_portal_list_to_body_and_home(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session, portal=True))
    where = """() => {
        const mount = document.getElementById('p-results');
        const search = document.querySelector('#p .pjx-roster-picker__search');
        return {
            onBody: mount.parentElement === document.body,
            home: mount.parentElement === search && search.lastElementChild === mount,
        };
    }"""

    assert _api(page, "open") is True
    assert page.evaluate(where) == {"onBody": True, "home": False}
    assert _api(page, "close") is True
    assert page.evaluate(where) == {"onBody": False, "home": True}
    assert _state(page) == CLOSED
    assert page_errors == []


def test_open_and_close_return_false_for_a_disabled_picker(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(
        page, session, _picker(session, disabled=True, items=[_item("v0")])
    )
    before = page.eval_on_selector("#p", "picker => picker.outerHTML")

    assert _api(page, "open") is False
    assert _api(page, "close") is False
    _settle(page)

    assert page.eval_on_selector("#p", "picker => picker.outerHTML") == before
    assert _opens(page) == 0
    assert requests == []
    assert page_errors == []


def test_open_and_close_return_false_without_an_input(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(page, session, _picker(session))
    page.evaluate(
        "() => document.querySelector('#p .pjx-roster-picker__input').remove()"
    )

    assert _api(page, "open") is False
    assert _api(page, "close") is False
    _settle(page)

    assert page.evaluate("() => document.getElementById('p-results').hidden") is True
    assert requests == []
    assert page_errors == []


def test_open_and_close_return_false_at_the_cap(
    page: Page, session: RenderSession, page_errors: list[str]
):
    items = [_item("v0"), _item("v1")]
    requests = _serve(page, session, _picker(session, max_items=2, items=items))

    assert _api(page, "open") is False
    assert _api(page, "close") is False
    _settle(page)

    assert _state(page) == CLOSED
    assert _opens(page) == 0
    assert requests == []
    assert page_errors == []


def test_close_before_the_search_answers_keeps_the_list_closed(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(page, session, _picker(session))

    # The debounced search was already asked for, so it still goes out; its
    # rows must land in the hidden list without opening it.
    with page.expect_request(CANDIDATES, timeout=5000):
        assert _api(page, "open") is True
        assert _api(page, "close") is True
    _wait_rows(page)
    _settle(page)

    assert _state(page) == CLOSED
    assert page_errors == []


def test_api_works_when_the_script_is_loaded_twice(
    page: Page, session: RenderSession, page_errors: list[str]
):
    scripts = HTMX_TAG + ASSET_TAG + ASSET_TAG
    requests = _serve(page, session, _picker(session, items=[_item("v0")]), scripts)

    assert _api(page, "values") == ["v0"]
    assert _api(page, "open") is True
    _settle(page)
    assert _state(page) == OPEN
    assert _opens(page) == 1
    assert len(requests) == 1
    assert _api(page, "close") is True
    assert _state(page) == CLOSED
    assert page_errors == []


@pytest.mark.parametrize("name", ["values", "open", "close", "focus", "clear"])
def test_api_throws_for_a_portaled_list_on_body(
    page: Page, session: RenderSession, page_errors: list[str], name: str
):
    _serve(page, session, _picker(session, portal=True))
    _api(page, "open")

    thrown = _thrown(page, name, "document.getElementById('p-results')")

    assert thrown == [True, MESSAGE.format(name=name)]
    # The list on body is still open and still on body: nothing ran.
    assert _state(page) == OPEN
    assert page.evaluate(
        "() => document.getElementById('p-results').parentElement === document.body"
    )
    assert page_errors == []


def test_focus_puts_focus_in_the_box_without_opening(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when focus is missing, or calls a plain input.focus(): its
    focusin opens the list and searches."""
    requests = _serve(page, session, _picker(session))

    assert _api(page, "focus") is True
    _settle(page)

    assert _box_has_focus(page)
    assert _state(page) == CLOSED
    assert _opens(page) == 0
    assert requests == []
    assert page_errors == []


@pytest.mark.parametrize("portal", [False, True])
def test_focus_on_an_open_list_keeps_it_open(
    page: Page, session: RenderSession, page_errors: list[str], portal: bool
):
    """Fails when focus closes the list, or brings a portaled list home from
    body. The second call pins that a box already focused keeps its focus."""
    requests = _serve(page, session, _picker(session, portal=portal))
    _api(page, "open")
    _wait_rows(page)

    assert _api(page, "focus") is True
    assert _api(page, "focus") is True
    _settle(page)

    assert _box_has_focus(page)
    assert _state(page) == OPEN
    assert _opens(page) == 1
    assert len(requests) == 1
    assert (
        page.evaluate(
            "() => document.getElementById('p-results').parentElement === document.body"
        )
        is portal
    )
    assert page_errors == []


@pytest.mark.parametrize("kind", ["disabled", "full"])
def test_focus_returns_false_and_moves_nothing_for_a_disabled_or_full_picker(
    page: Page, session: RenderSession, page_errors: list[str], kind: str
):
    """Fails when focus skips the usableInput check: a disabled picker has no
    box to focus, and a full picker's disabled box cannot take focus, so the
    call would throw or claim a focus it never gave."""
    props: dict[str, Any] = {
        "disabled": {"disabled": True, "items": [_item("v0")]},
        "full": {"max_items": 2, "items": [_item("v0"), _item("v1")]},
    }[kind]
    body = '<button id="trigger" type="button">Add</button>' + _picker(session, **props)
    requests = _serve(page, session, body)
    page.focus("#trigger")

    assert _api(page, "focus") is False
    _settle(page)

    assert _active_id(page) == "trigger"
    assert _opens(page) == 0
    assert requests == []
    assert page_errors == []


def test_after_focus_a_click_or_a_tab_back_in_opens_the_list(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when focus leaves its quiet mark set after the call: the Tab back
    into the box would then stay closed. The click pins that the box behaves
    as after Escape."""
    body = '<button id="before" type="button">Before</button>' + _picker(session)
    _serve(page, session, body)
    _api(page, "focus")

    _input(page).click()

    assert _state(page) == OPEN
    assert _opens(page) == 1

    page.keyboard.press("Escape")
    page.keyboard.press("Shift+Tab")
    assert _active_id(page) == "before"
    page.keyboard.press("Tab")

    assert _box_has_focus(page)
    assert _state(page) == OPEN
    assert _opens(page) == 2
    assert page_errors == []


def test_focus_inside_a_modal_dialog_leaves_escape_to_the_dialog(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when focus opens the list inside the dialog: the next Escape
    would close the list and stop there, leaving the dialog open."""
    # showModal focuses the dialog's first focusable, so a button goes first
    # to keep the box from being focused (and opened) by the dialog itself.
    body = (
        '<dialog id="dialog"><button id="first" type="button">First</button>'
        f"{_picker(session)}</dialog>"
    )
    requests = _serve(page, session, body)
    page.evaluate("() => document.getElementById('dialog').showModal()")
    assert _active_id(page) == "first"

    assert _api(page, "focus") is True
    _settle(page)

    assert _box_has_focus(page)
    assert _state(page) == CLOSED
    assert _opens(page) == 0
    assert requests == []

    page.keyboard.press("Escape")

    assert page.evaluate("() => document.getElementById('dialog').open") is False
    assert page_errors == []


@pytest.mark.parametrize("portal", [False, True])
def test_clear_empties_the_picker_and_announces_one_change(
    page: Page, session: RenderSession, page_errors: list[str], portal: bool
):
    """Fails when clear is missing, leaves the list open or its rows behind,
    keeps the cleared values out of the next search's rows, fires a remove or
    pick event, or fires change more than once. With portal=True it fails when
    the rows are looked for inside the picker instead of in its list on
    body."""
    _serve(
        page, session, _picker(session, items=[_item("v0"), _item("v1")], portal=portal)
    )
    _api(page, "open")
    _wait_rows(page)
    _wait_last_query(page, "")
    # The chipped rows are hidden on afterSettle, a beat after the request.
    _settle(page)
    assert _hidden_rows(page) == {"v0": True, "v1": True, "v2": False}
    page.evaluate(RECORD_NAMES)

    assert _api(page, "clear") is None

    assert _api(page, "values") == []
    assert page.locator("#p .pjx-roster-picker__chip-input").count() == 0
    assert _hidden_rows(page) == {}
    assert _state(page) == CLOSED
    assert page.evaluate("() => window.names") == ["change"]
    assert _changes(page) == [[]]
    _api(page, "open")
    _wait_rows(page)
    _settle(page)
    assert _hidden_rows(page) == {"v0": False, "v1": False, "v2": False}
    assert page_errors == []


def test_clear_on_an_empty_picker_changes_nothing(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the empty guard is dropped: an empty picker would still
    announce a change."""
    _serve(page, session, _picker(session))
    before = page.eval_on_selector("#p", "picker => picker.outerHTML")

    assert _api(page, "clear") is None
    _settle(page)

    assert page.eval_on_selector("#p", "picker => picker.outerHTML") == before
    assert _changes(page) == []
    assert page_errors == []


def test_clear_from_a_change_listener_announces_once_more_and_stops(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the empty guard is dropped: a listener that clears on every
    change would recurse until the stack overflows."""
    _serve(page, session, _picker(session, items=[_item("v0"), _item("v1")]))
    # Added after the init script's recorder, so the recorder logs each
    # change before this listener reacts to it.
    page.evaluate(
        """() => document.addEventListener('pjx:roster-picker:change', () => {
            window.pjx.rosterPicker.clear(document.getElementById('p'));
        })"""
    )

    page.locator(
        "#p .pjx-roster-picker__chips > [data-pjx-roster-chip]"
        ':has(> input[value="v0"]) [data-pjx-roster-remove]'
    ).click()

    assert _api(page, "values") == []
    assert _changes(page) == [["v1"], []]
    assert page_errors == []


def test_clear_on_a_full_picker_enables_the_box_and_hides_the_hint(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear skips the limit sync: the box would stay disabled and
    the limit hint shown on an empty picker."""
    items = [_item("v0"), _item("v1")]
    _serve(page, session, _picker(session, max_items=2, items=items))
    assert _input(page).is_disabled()
    assert _hint_hidden(page) is False

    _api(page, "clear")

    assert not _input(page).is_disabled()
    assert _hint_hidden(page) is True
    assert _api(page, "open") is True
    assert page_errors == []


def test_clear_makes_the_next_open_search_again(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear keeps data-last-query: the reopen over the same text
    would send nothing, and rows a route left out for the cleared values
    would never come back."""
    requests = _serve(page, session, _picker(session, items=[_item("v0")]))
    _api(page, "open")
    _wait_rows(page)
    _wait_last_query(page, "")
    _api(page, "close")
    _api(page, "clear")

    with page.expect_request(CANDIDATES, timeout=5000) as request:
        assert _api(page, "open") is True
    _settle(page)

    query = parse_qs(urlsplit(request.value.url).query, keep_blank_values=True)
    assert query["exclude"] == [""]
    assert len(requests) == 2
    assert page_errors == []


@pytest.mark.parametrize("where", ["remove", "slot"])
def test_clear_hands_focus_from_a_removed_chip_to_the_box_quietly(
    page: Page, session: RenderSession, page_errors: list[str], where: str
):
    """Fails when focus is not handed back (it would leave with the chip), or
    is handed back with a plain focus() whose focusin opens the list. The slot
    case is an app control inside a chip, not its remove button."""
    requests = _serve(page, session, _picker(session, items=[_item("v0"), _item("v1")]))
    if where == "slot":
        page.evaluate(
            """() => {
                const control = document.createElement('button');
                control.id = 'slot-control';
                control.type = 'button';
                document
                    .querySelector('#p [data-pjx-roster-chip] .pjx-roster-picker__chip-row')
                    .append(control);
            }"""
        )
        page.focus("#slot-control")
    else:
        page.focus("#p [data-pjx-roster-chip] [data-pjx-roster-remove]")

    _api(page, "clear")
    _settle(page)

    assert _box_has_focus(page)
    assert _state(page) == CLOSED
    assert _opens(page) == 0
    assert requests == []
    assert page_errors == []


def test_clear_leaves_focus_outside_the_chips_where_it_was(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear always focuses the search box."""
    body = '<button id="outside" type="button">Outside</button>' + _picker(
        session, items=[_item("v0")]
    )
    _serve(page, session, body)
    page.focus("#outside")

    _api(page, "clear")
    _settle(page)

    assert _active_id(page) == "outside"
    assert _state(page) == CLOSED
    assert _opens(page) == 0
    assert page_errors == []


def test_clear_empties_a_disabled_picker_and_announces_it(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear refuses a disabled picker, as open and close do:
    disabled stops the user, not the app."""
    items = [_item("v0"), _item("v1")]
    _serve(page, session, _picker(session, disabled=True, items=items))

    assert _api(page, "clear") is None

    assert _api(page, "values") == []
    assert page.locator("#p .pjx-roster-picker__chip-input").count() == 0
    assert _changes(page) == [[]]
    assert page_errors == []


# clear() also forgets the search: text, kept rows and anything still on its way.


def _typed(page: Page, session: RenderSession, **kwargs: Any) -> list[str]:
    """A picker with "tab" typed and its rows in, the list open."""
    requests = _serve(page, session, _picker(session, **kwargs))
    _input(page).click()
    _input(page).press_sequentially("tab")
    _wait_last_query(page, "tab")
    return requests


def _search_state(page: Page) -> list[Any]:
    """The box's text, the query its rows answer, the row count and aria-expanded."""
    return page.evaluate(
        """() => { const input = document.querySelector('#p .pjx-roster-picker__input');
            return [input.value, input.getAttribute('data-last-query'),
                    document.getElementById('p-results').childElementCount,
                    input.getAttribute('aria-expanded')]; }"""
    )


@pytest.mark.parametrize("chips", [0, 1], ids=["empty", "with-a-chip"])
def test_clear_forgets_the_typed_text_and_the_rows(
    page: Page, session: RenderSession, page_errors: list[str], chips: int
):
    """Fails when clear keeps the text, data-last-query or the rows: a source
    that changed would show its old rows again, with no search."""
    requests = _typed(page, session, items=[_item("v0")] * chips)

    _api(page, "clear")

    assert _search_state(page) == ["", None, 0, "false"]
    assert len(_changes(page)) == chips
    sent = len(requests)
    assert _api(page, "open") is True
    _settle(page)
    assert len(requests) == sent + 1
    assert page_errors == []


def test_a_late_answer_from_before_clear_fills_nothing(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the answer to a search asked before clear is swapped in, it
    records its query, or cancelling it logs a console error."""
    console: list[str] = []
    page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
    _serve(page, session, _picker(session))
    held: list[Route] = []
    page.unroute(CANDIDATES)
    page.route(CANDIDATES, lambda route: held.append(route))
    with page.expect_request(CANDIDATES, timeout=5000):
        _input(page).click()

    _api(page, "clear")
    rows = render(PJXRosterResults(picker_id="p", items=[_item("v0")]), session)
    held[0].fulfill(body=rows, content_type="text/html")
    _settle(page)

    assert _search_state(page) == ["", None, 0, "false"]
    assert console == []
    assert page_errors == []


def test_a_search_still_waiting_when_clear_is_called_is_never_sent(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear leaves the debounced search to fire: it would fill the
    emptied list after the fact."""
    requests = _serve(page, session, _picker(session))

    page.evaluate(
        """() => { const root = document.getElementById('p');
            window.pjx.rosterPicker.open(root);
            window.pjx.rosterPicker.clear(root); }"""
    )
    _settle(page)

    assert requests == []
    assert _search_state(page) == ["", None, 0, "false"]
    assert page_errors == []


def test_an_open_right_after_clear_still_searches(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear cancels searches asked for after it, such as by the
    time of the request instead of by the order of the asks."""
    requests = _typed(page, session)
    sent = len(requests)

    page.evaluate(
        """() => { const root = document.getElementById('p');
            window.pjx.rosterPicker.clear(root);
            window.pjx.rosterPicker.open(root); }"""
    )
    _settle(page)

    assert len(requests) == sent + 1
    assert _search_state(page)[:3] == ["", "", 1]
    assert page_errors == []


def test_clear_keeps_focus_in_the_picker_when_it_was_on_a_row(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when clear removes the focused row without moving focus first: it
    drops to the page, and in a modal the keyboard user is stranded."""
    _typed(page, session)
    page.keyboard.press("ArrowDown")
    assert not _box_has_focus(page)

    _api(page, "clear")

    assert _box_has_focus(page)
    assert _search_state(page) == ["", None, 0, "false"]
    assert page_errors == []
