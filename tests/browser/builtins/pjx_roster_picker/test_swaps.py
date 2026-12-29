"""Browser tests for the roster picker across whole-picker and results-page htmx swaps.

Every page loads the committed pjx_roster_picker.js, so these tests exercise
the asset that ships. Each swap is a real htmx.ajax request whose response
is routed: a freshly rendered picker for the whole picker, a rendered chip
(or nothing) for one chip, a results page for the list. The candidates stub
logs each request URL and answers with three people, v0 to v2, whatever
exclude says. An event recorder logs every pjx:roster-picker:* event the
page hears. A swap is awaited on its DOM result; a negative is proven by
letting a beat pass and checking nothing changed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_roster_results import PJXRosterResults
from pyjinhx.rendering.pipeline import render
from tests.browser.builtins.pjx_roster_picker._harness import (
    CLOSED,
    OPEN,
    _has_focus,
    _hidden_rows,
    _hint_hidden,
    _input,
    _pick,
    _picker,
    _settle,
    _state,
)
from tests.browser.builtins.pjx_roster_picker._swaps_helpers import (
    CHIP,
    _chip,
    _close_by_blur,
    _events,
    _exclude,
    _items,
    _open,
    _record_events,
    _serve,
    _swap,
    _validity,
    _values,
    _wait_values,
)

if TYPE_CHECKING:
    from playwright.sync_api import Page

    from pyjinhx.rendering.session import RenderSession


def _focus_in_picker(page: Page, picker_id: str = "p") -> bool:
    """Whether focus is in the picker's search box or its list, wherever the list lives."""
    return page.evaluate(
        """id => {
            const active = document.activeElement;
            return document.querySelector(`#${id} .pjx-roster-picker__search`).contains(active)
                || document.getElementById(`${id}-results`).contains(active);
        }""",
        picker_id,
    )


BEFORE = '<button id="before" type="button">Before</button>'


# roster-picker-open does not bubble, so only a capturing listener on document
# hears it.
COUNT_OPENS = """() => {
    window.opens = 0;
    document.addEventListener('roster-picker-open', () => { window.opens += 1; }, true);
}"""


def _opens(page: Page) -> int:
    return page.evaluate("() => window.opens")


def _active_id(page: Page) -> str:
    return page.evaluate("() => document.activeElement.id")


def _dialog_open(page: Page) -> bool:
    return page.evaluate("() => document.getElementById('dialog').open")


def _tab_in(page: Page) -> None:
    """Tab from the button before the picker into its box and wait for the first search's rows.

    Attached, not visible: a row for a chipped value arrives hidden."""
    page.focus("#before")
    page.keyboard.press("Tab")
    page.wait_for_selector(
        "#p-results [data-pjx-roster-pick]", state="attached", timeout=5000
    )
    page.wait_for_function(
        "() => document.querySelector('#p .pjx-roster-picker__input')"
        ".getAttribute('data-last-query') === ''",
        timeout=5000,
    )


@pytest.mark.parametrize("old_state", ["open", "closed"])
def test_whole_picker_swap_starts_closed_and_agrees_with_its_chips(
    page: Page, session: RenderSession, page_errors: list[str], old_state: str
):
    fresh = _picker(session, items=_items("v1", "v2"), max_items=2, required=True)
    requests = _serve(
        page,
        session,
        _picker(session, items=_items("v0"), max_items=3, required=True),
        swap=fresh,
    )
    if old_state == "open":
        _open(page)
    sent = len(requests)

    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1", "v2"])
    _settle(page)

    counts = page.evaluate(
        """() => [
            document.querySelectorAll('#p').length,
            document.querySelectorAll('#p-results').length,
            document.getElementById('p-results').childElementCount,
        ]"""
    )
    assert counts == [1, 1, 0]
    assert _state(page) == CLOSED
    assert _input(page).is_disabled()
    assert _hint_hidden(page) is False
    assert _validity(page) == "v1,v2"
    assert not _has_focus(_input(page))
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)
    assert len(requests) == sent
    assert page_errors == []


def test_whole_picker_swap_forgets_the_kept_query_and_excludes_new_chips(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(
        page,
        session,
        _picker(session, items=_items("v0")),
        swap=_picker(session, items=_items("v1")),
    )
    _open(page)
    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _settle(page)
    sent = len(requests)

    _open(page)
    # Past the 300 ms debounce, so a second search would have been sent.
    page.wait_for_timeout(500)

    assert len(requests) == sent + 1
    assert _exclude(requests[-1]) == ["v1"]
    assert _hidden_rows(page) == {"v0": False, "v1": True, "v2": False}
    assert page_errors == []


def test_a_pick_in_a_swapped_in_picker_works_without_rebinding(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(
        page,
        session,
        _picker(session, items=_items("v0")),
        swap=_picker(session, items=_items("v1")),
    )
    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _open(page)
    _record_events(page)

    _pick(page, "v0").click()

    assert _values(page) == ["v1", "v0"]
    assert _hidden_rows(page) == {"v0": True, "v1": True, "v2": False}
    assert _state(page) == CLOSED
    assert _events(page) == [
        {"name": "before-pick", "target": "p", "connected": True},
        {"name": "pick", "target": "p", "connected": True},
        {"name": "change", "target": "p", "connected": True},
    ]
    assert page_errors == []


def test_outer_swap_of_an_open_portal_picker_leaves_no_list_on_body(
    page: Page, session: RenderSession, page_errors: list[str]
):
    _serve(
        page,
        session,
        _picker(session, items=_items("v0"), portal=True),
        swap=_picker(session, items=_items("v1"), portal=True),
    )
    # Opened by typing, not focus: a focused box removed by the swap could
    # close the list through focusout and hide a missing cleanup.
    page.evaluate(
        "() => document.querySelector('#p .pjx-roster-picker__input')"
        ".dispatchEvent(new Event('input', { bubbles: true }))"
    )
    page.wait_for_selector(
        "#p-results [data-pjx-roster-pick]", state="attached", timeout=5000
    )
    _settle(page)
    assert page.evaluate(
        "() => document.getElementById('p-results').parentElement === document.body"
    )

    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _settle(page)

    lists = page.evaluate(
        """() => ({
            onBody: document.querySelectorAll('body > .pjx-roster-picker__results').length,
            count: document.querySelectorAll('#p-results').length,
            inPicker: document.getElementById('p').contains(document.getElementById('p-results')),
        })"""
    )
    assert lists == {"onBody": 0, "count": 1, "inPicker": True}
    assert _state(page) == CLOSED
    assert page_errors == []


def test_a_chip_rerendered_with_its_value_keeps_the_selection(
    page: Page, session: RenderSession, page_errors: list[str]
):
    requests = _serve(
        page,
        session,
        _picker(session, items=_items("v0", "v1"), max_items=3, required=True),
        swap=_chip(session, "v0", label="Renamed"),
    )
    _open(page)
    _close_by_blur(page)
    sent = len(requests)
    _record_events(page)

    _swap(page, CHIP.format(value="v0"), "outerHTML")
    page.wait_for_selector("#chip-v0", timeout=5000)
    _settle(page)

    assert _values(page) == ["v0", "v1"]
    assert (
        page.locator("#chip-v0 .pjx-roster-picker__chip-label").inner_text()
        == "Renamed"
    )
    assert _hidden_rows(page) == {"v0": True, "v1": True, "v2": False}
    assert _state(page) == CLOSED
    assert not _input(page).is_disabled()
    assert _hint_hidden(page) is True
    assert _validity(page) == "v0,v1"
    assert _events(page) == []
    assert not _has_focus(_input(page))
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)
    assert len(requests) == sent
    assert page_errors == []


def test_a_results_page_swapped_into_an_open_list_hides_chipped_rows(
    page: Page, session: RenderSession, page_errors: list[str]
):
    results = render(
        PJXRosterResults(picker_id="p", items=_items("v0", "v3", "v4")), session
    )
    _serve(page, session, _picker(session, items=_items("v0")), swap=results)
    _open(page)

    _swap(page, "#p-results", "innerHTML")
    page.wait_for_selector(
        '#p-results [data-value="v3"]', state="attached", timeout=5000
    )
    _settle(page)

    assert _hidden_rows(page) == {"v0": True, "v3": False, "v4": False}
    assert _state(page) == OPEN
    assert _has_focus(_input(page))

    _record_events(page)
    _pick(page, "v3").click()

    assert _values(page) == ["v0", "v3"]
    assert _hidden_rows(page) == {"v0": True, "v3": True, "v4": False}
    assert _state(page) == CLOSED
    assert [event["name"] for event in _events(page)] == [
        "before-pick",
        "pick",
        "change",
    ]
    assert page_errors == []


def test_a_results_page_swapped_into_a_closed_list_stays_closed(
    page: Page, session: RenderSession, page_errors: list[str]
):
    results = render(PJXRosterResults(picker_id="p", items=_items("v0", "v3")), session)
    _serve(page, session, _picker(session, items=_items("v0")), swap=results)

    _swap(page, "#p-results", "innerHTML")
    page.wait_for_selector(
        '#p-results [data-value="v3"]', state="attached", timeout=5000
    )
    _settle(page)

    assert _state(page) == CLOSED
    assert _hidden_rows(page) == {"v0": True, "v3": False}
    assert page_errors == []


def test_a_results_swap_under_a_focused_row_does_not_strand_an_open_list(
    page: Page, session: RenderSession, page_errors: list[str]
):
    results = render(PJXRosterResults(picker_id="p", items=_items("v0", "v3")), session)
    _serve(page, session, _picker(session, items=_items("v0")), swap=results)
    _open(page)
    _input(page).press("ArrowDown")
    assert _has_focus(_pick(page, "v1"))

    _swap(page, "#p-results", "innerHTML")
    page.wait_for_selector(
        '#p-results [data-value="v3"]', state="attached", timeout=5000
    )
    _settle(page)

    assert _state(page) == CLOSED or _focus_in_picker(page)
    page.mouse.click(700, 500)
    _settle(page)
    assert _state(page) == CLOSED
    assert page_errors == []


@pytest.mark.parametrize(
    ("selector", "swap"), [("#p", "outerHTML"), ("#host", "innerHTML")]
)
def test_a_swap_of_the_focused_picker_gives_focus_back_without_opening(
    page: Page,
    session: RenderSession,
    page_errors: list[str],
    selector: str,
    swap: str,
):
    """Fails when the box has no {id}-input id, so focus falls to body, or when
    the focusin of htmx's focus restore opens the new list and searches.

    Focus reaches the box by Tab and the list is closed by Escape, so the test
    leans on nothing but shipped behaviour before the swap. The #host case
    swaps a wrapper around the picker, not the picker root.
    """
    requests = _serve(
        page,
        session,
        BEFORE + f'<div id="host">{_picker(session, items=_items("v0"))}</div>',
        swap=_picker(session, items=_items("v1")),
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")
    assert _state(page) == CLOSED
    opens = _opens(page)
    sent = len(requests)

    _swap(page, selector, swap)
    _wait_values(page, ["v1"])
    _settle(page)
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)

    assert _active_id(page) == "p-input"
    assert _state(page) == CLOSED
    assert _opens(page) == opens
    assert len(requests) == sent
    assert page_errors == []


@pytest.mark.parametrize("portal", [False, True])
def test_a_swap_of_a_focused_open_picker_gives_focus_back_closed(
    page: Page, session: RenderSession, page_errors: list[str], portal: bool
):
    """Fails when only a closed list's restore is kept quiet: the new list
    would open. With portal=True it also fails when the old list is stranded
    on body or the new one is reopened there.
    """
    requests = _serve(
        page,
        session,
        BEFORE + _picker(session, items=_items("v0"), portal=portal),
        swap=_picker(session, items=_items("v1"), portal=portal),
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    assert _state(page) == OPEN
    opens = _opens(page)
    sent = len(requests)

    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _settle(page)
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)

    lists = page.evaluate(
        """() => ({
            onBody: document.querySelectorAll('body > .pjx-roster-picker__results').length,
            count: document.querySelectorAll('#p-results').length,
            inPicker: document.getElementById('p').contains(document.getElementById('p-results')),
        })"""
    )
    assert lists == {"onBody": 0, "count": 1, "inPicker": True}
    assert _active_id(page) == "p-input"
    assert _state(page) == CLOSED
    assert _opens(page) == opens
    assert len(requests) == sent
    assert page_errors == []


@pytest.mark.parametrize("how", ["tab", "click"])
def test_the_restored_box_opens_on_the_next_arrival(
    page: Page, session: RenderSession, page_errors: list[str], how: str
):
    """Fails when the quiet mark outlives the swap: Tab out and back in would
    leave the list closed. The click case pins that a click on the restored
    box still opens it.
    """
    _serve(
        page,
        session,
        BEFORE + _picker(session, items=_items("v0")),
        swap=_picker(session, items=_items("v1")),
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")
    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _settle(page)
    assert _active_id(page) == "p-input"
    opens = _opens(page)

    if how == "tab":
        page.keyboard.press("Shift+Tab")
        assert _active_id(page) == "before"
        page.keyboard.press("Tab")
    else:
        _input(page).click()

    assert _active_id(page) == "p-input"
    assert _state(page) == OPEN
    assert _opens(page) == opens + 1
    assert page_errors == []


def test_an_unswapped_error_response_leaves_the_next_tab_in_opening(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the quiet mark is set in beforeSwap without checking
    shouldSwap: htmx swaps nothing for a 500, so no afterSwap clears it and
    the next Tab into the box stays closed. On the base it fails because the
    box has no id.
    """
    _serve(page, session, BEFORE + _picker(session, items=_items("v0")))
    page.route(
        "http://pjx.test/broken",
        lambda route: route.fulfill(status=500, body="no", content_type="text/html"),
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")

    page.evaluate(
        "() => htmx.ajax('GET', '/broken', { target: '#p', swap: 'outerHTML' })"
        ".catch(() => {})"
    )
    _settle(page)
    assert _active_id(page) == "p-input"
    assert _state(page) == CLOSED
    opens = _opens(page)

    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")

    assert _active_id(page) == "p-input"
    assert _state(page) == OPEN
    assert _opens(page) == opens + 1
    assert page_errors == []


def test_a_swap_inside_a_modal_dialog_gives_focus_back_and_escape_closes_it(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the restore opens the list inside the dialog: the next
    Escape would then close the list and stop there, leaving the dialog open.
    """
    body = (
        f'<dialog id="dialog">{BEFORE}{_picker(session, items=_items("v0"))}</dialog>'
    )
    requests = _serve(page, session, body, swap=_picker(session, items=_items("v1")))
    page.evaluate("() => document.getElementById('dialog').showModal()")
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")
    assert _dialog_open(page) is True
    opens = _opens(page)
    sent = len(requests)

    _swap(page, "#p", "outerHTML")
    _wait_values(page, ["v1"])
    _settle(page)
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)

    assert _active_id(page) == "p-input"
    assert _state(page) == CLOSED
    assert _opens(page) == opens
    assert len(requests) == sent

    page.keyboard.press("Escape")

    assert _dialog_open(page) is False
    assert page_errors == []


@pytest.mark.parametrize("how", ["oob", "htmx.swap"])
def test_an_oob_or_api_swap_of_the_focused_picker_gives_focus_back_without_opening(
    page: Page, session: RenderSession, page_errors: list[str], how: str
):
    """Fails when only a swap that fires htmx:beforeSwap on the picker's
    target is kept quiet: an out-of-band swap and htmx.swap() fire none, so
    htmx's focus restore would open the new list and search.
    """
    new = _picker(session, items=_items("v1"))
    requests = _serve(
        page,
        session,
        BEFORE + _picker(session, items=_items("v0")) + '<div id="out"></div>',
        swap="<span>x</span>" + new.replace('id="p"', 'id="p" hx-swap-oob="true"', 1),
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")
    assert _state(page) == CLOSED
    opens = _opens(page)
    sent = len(requests)

    if how == "oob":
        _swap(page, "#out", "innerHTML")
    else:
        page.evaluate("h => htmx.swap('#p', h, { swapStyle: 'outerHTML' })", new)
    _wait_values(page, ["v1"])
    _settle(page)
    # Past the 300 ms debounce, so an open's search would have been sent.
    page.wait_for_timeout(300)

    assert _active_id(page) == "p-input"
    assert _state(page) == CLOSED
    assert _opens(page) == opens
    assert len(requests) == sent
    assert page_errors == []


def test_a_cancelled_swap_leaves_the_next_tab_in_opening(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the quiet mark is set in htmx:beforeSwap and a later
    listener cancels the swap: no afterSwap clears it, and the next Tab into
    the box stays closed.
    """
    _serve(
        page,
        session,
        BEFORE + _picker(session, items=_items("v0")),
        swap=_picker(session, items=_items("v1")),
    )
    page.evaluate(
        "() => document.addEventListener('htmx:beforeSwap', (e) => {"
        " if (e.detail.requestConfig.path === '/swap') e.detail.shouldSwap = false; })"
    )
    page.evaluate(COUNT_OPENS)
    _tab_in(page)
    page.keyboard.press("Escape")
    _swap(page, "#p", "outerHTML")
    _settle(page)
    assert _values(page) == ["v0"]
    opens = _opens(page)

    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")

    assert _active_id(page) == "p-input"
    assert _state(page) == OPEN
    assert _opens(page) == opens + 1
    assert page_errors == []
