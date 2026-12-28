"""A tab group keeps one tab selected when an htmx swap replaces tabs inside it,
and nested groups never reach each other."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_tab import PJXTab
from pyjinhx.builtins.pjx_tab_group import PJXTabGroup
from pyjinhx.builtins.pjx_tab_list import PJXTabList
from pyjinhx.builtins.pjx_tab_panel import PJXTabPanel
from pyjinhx.client import read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

URL = "http://pjx.test/"

TABS_JS = (
    Path(__file__).resolve().parents[3]
    / "pyjinhx"
    / "builtins"
    / "pjx_tab_group"
    / "pjx_tab_group.js"
)

STATE = (
    "() => [...document.querySelectorAll('[role=tab]')].map(t =>"
    " [t.id, t.getAttribute('aria-selected'), t.tabIndex])"
)

SHOWN = (
    "() => [...document.querySelectorAll('[role=tabpanel]')]"
    ".filter(p => !p.hidden).map(p => p.id)"
)


def _tabs(
    session: RenderSession,
    prefix: str,
    selected: int = 0,
    wrapper: str = "inner",
    label: str = "Tabs",
) -> str:
    """Two tabs and their panels in a swappable wrapper; tab ``selected`` (1 or 2)
    is rendered selected, none when 0."""
    tabs = "".join(
        render(
            PJXTab(
                id=f"{prefix}{n}",
                panel=f"{prefix}{n}-p",
                selected=n == selected,
                content=f"T{n}",
            ),
            session,
        )
        for n in (1, 2)
    )
    panels = "".join(
        render(
            PJXTabPanel(id=f"{prefix}{n}-p", tab=f"{prefix}{n}", content=f"panel {n}"),
            session,
        )
        for n in (1, 2)
    )
    tablist = render(
        PJXTabList(id=f"{prefix}-list", label=label, content=tabs), session
    )
    return f'<div id="{wrapper}">{tablist}{panels}</div>'


def _level(session: RenderSession, prefix: str, label: str, inside: str) -> str:
    """A group of two tabs whose first panel holds ``inside``."""
    tabs = "".join(
        render(
            PJXTab(id=f"{prefix}{n}", panel=f"{prefix}{n}-p", content=f"T{n}"), session
        )
        for n in (1, 2)
    )
    tablist = render(
        PJXTabList(id=f"{prefix}-list", label=label, content=tabs), session
    )
    panels = render(
        PJXTabPanel(id=f"{prefix}1-p", tab=f"{prefix}1", content=inside), session
    ) + render(
        PJXTabPanel(id=f"{prefix}2-p", tab=f"{prefix}2", content="panel 2"), session
    )
    return render(PJXTabGroup(id=prefix, content=tablist + panels), session)


def _nested_inner(session: RenderSession) -> str:
    """The innermost group's tabs and panels, in the swappable ``#i-wrap``."""
    return _tabs(session, "i", wrapper="i-wrap", label="Inner")


def _serve(page: Page, session: RenderSession, fragments: dict[str, str]) -> None:
    group = render(PJXTabGroup(id="g", content=_tabs(session, "a")), session)
    _open(page, group, fragments)


def _serve_nested(
    page: Page, session: RenderSession, fragments: dict[str, str]
) -> None:
    """Three groups deep: ``i`` sits in panel ``m1-p``, ``m`` in panel ``o1-p``."""
    inner = render(PJXTabGroup(id="i", content=_nested_inner(session)), session)
    middle = _level(session, "m", "Middle", inner)
    _open(page, _level(session, "o", "Outer", middle), fragments)


def _open(page: Page, body: str, fragments: dict[str, str]) -> None:
    """Load ``body`` with htmx and the tab engine, then record every reveal."""
    html = (
        f"<script>{read_vendored_htmx()}</script>{body}"
        f"<script>{TABS_JS.read_text()}</script>"
    )

    def fulfill(route: Route) -> None:
        path = route.request.url.removeprefix(URL)
        route.fulfill(body=fragments.get(path, html), content_type="text/html")

    page.route(URL + "**", fulfill)
    page.goto(URL)
    page.evaluate(
        "() => { window.reveals = [];"
        " document.addEventListener('pjx:reveal', e =>"
        " reveals.push([e.target.id, e.detail.reason])); }"
    )


def _swap(page: Page, path: str, target: str, swap: str) -> None:
    """Swap the response for ``path`` into ``target`` and wait until it settled."""
    page.evaluate(
        """([p, t, s]) => new Promise(done => {
            document.addEventListener('htmx:afterSettle', () =>
                requestAnimationFrame(() => requestAnimationFrame(done)), {once: true});
            htmx.ajax('GET', '/' + p, {target: t, swap: s});
        })""",
        [path, target, swap],
    )


@pytest.mark.parametrize("swap", ["innerHTML", "outerHTML"])
def test_new_tabs_swapped_into_a_group_select_the_first(
    page: Page, session: RenderSession, swap: str
):
    """Fails when only newly swapped-in groups are wired: tabs swapped into a
    group already on the page are left unlinked, with no tab selected and
    every panel hidden."""
    _serve(page, session, {"next": _tabs(session, "b")})
    _swap(page, "next", "#inner", swap)
    assert page.evaluate(STATE) == [["b1", "true", 0], ["b2", "false", -1]]
    assert page.evaluate(SHOWN) == ["b1-p"]
    assert page.evaluate("reveals") == [["b1-p", "api"]]

    page.focus("#b1")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.id") == "b2"
    # Arrows move focus and the roving tabindex; they do not select.
    assert page.evaluate(STATE) == [["b1", "true", -1], ["b2", "false", 0]]


def test_a_swap_keeps_the_selected_tab_when_its_id_comes_back(
    page: Page, session: RenderSession
):
    """Fails when the group does not reselect the tab that was selected before
    the swap: the server renders every tab unselected."""
    _serve(
        page,
        session,
        {"same": _tabs(session, "a"), "inside": '<p id="fresh">fresh</p>'},
    )
    page.click("#a2")
    _swap(page, "same", "#inner", "outerHTML")
    assert page.evaluate(STATE) == [["a1", "false", -1], ["a2", "true", 0]]
    assert page.evaluate(SHOWN) == ["a2-p"]
    assert page.evaluate("reveals") == [["a2-p", "trigger"], ["a2-p", "api"]]

    # A swap inside the shown panel leaves the selection, and its reveal, alone.
    _swap(page, "inside", "#a2-p", "innerHTML")
    assert page.evaluate(SHOWN) == ["a2-p"]
    assert page.evaluate("reveals") == [["a2-p", "trigger"], ["a2-p", "api"]]


def test_new_tabs_swapped_into_a_group_keep_the_tab_rendered_selected(
    page: Page, session: RenderSession
):
    """Fails when tabs swapped into a group on the page are left unlinked."""
    _serve(page, session, {"next": _tabs(session, "b", selected=2)})
    _swap(page, "next", "#inner", "outerHTML")
    assert page.evaluate(STATE) == [["b1", "false", -1], ["b2", "true", 0]]
    assert page.evaluate(SHOWN) == ["b2-p"]


def test_selecting_an_inner_tab_changes_only_the_inner_group(
    page: Page, session: RenderSession
):
    """Fails when a group's tabs include every tab in the document: clicking
    ``i2`` deselects ``o1`` and ``m1``."""
    _serve_nested(page, session, {})
    assert page.evaluate(STATE) == [
        ["o1", "true", 0],
        ["o2", "false", -1],
        ["m1", "true", 0],
        ["m2", "false", -1],
        ["i1", "true", 0],
        ["i2", "false", -1],
    ]
    assert page.evaluate(SHOWN) == ["o1-p", "m1-p", "i1-p"]

    page.click("#i2")
    assert page.evaluate(STATE) == [
        ["o1", "true", 0],
        ["o2", "false", -1],
        ["m1", "true", 0],
        ["m2", "false", -1],
        ["i1", "false", -1],
        ["i2", "true", 0],
    ]
    assert page.evaluate(SHOWN) == ["o1-p", "m1-p", "i2-p"]
    assert page.evaluate("reveals") == [["i2-p", "trigger"]]


def test_selecting_an_outer_tab_leaves_the_nested_group_alone(
    page: Page, session: RenderSession
):
    """Fails when a group's panels include the panels of the groups inside it:
    selecting ``m2`` hides the inner group's shown panel ``i2-p``."""
    _serve_nested(page, session, {})
    page.click("#i2")
    page.click("#m2")
    # The inner group now sits in a hidden panel, so read its attributes, not
    # whether it is visible.
    assert page.evaluate(STATE) == [
        ["o1", "true", 0],
        ["o2", "false", -1],
        ["m1", "false", -1],
        ["m2", "true", 0],
        ["i1", "false", -1],
        ["i2", "true", 0],
    ]
    assert page.evaluate(SHOWN) == ["o1-p", "i2-p", "m2-p"]
    assert page.evaluate("reveals") == [["i2-p", "trigger"], ["m2-p", "trigger"]]


def test_arrows_rove_and_wrap_only_within_the_focused_tablist(
    page: Page, session: RenderSession
):
    """Fails when arrows rove over every tab inside the group: ArrowRight from
    ``m2`` lands on ``i1``."""
    _serve_nested(page, session, {})
    page.focus("#m1")
    for key, focused, m1, m2 in [
        ("ArrowRight", "m2", -1, 0),
        ("ArrowRight", "m1", 0, -1),
        ("ArrowLeft", "m2", -1, 0),
    ]:
        page.keyboard.press(key)
        assert page.evaluate("document.activeElement.id") == focused
        assert page.evaluate(STATE) == [
            ["o1", "true", 0],
            ["o2", "false", -1],
            ["m1", "true", m1],
            ["m2", "false", m2],
            ["i1", "true", 0],
            ["i2", "false", -1],
        ]
    assert page.evaluate(SHOWN) == ["o1-p", "m1-p", "i1-p"]
    assert page.evaluate("reveals") == []


def test_arrows_in_the_innermost_tablist_leave_the_outer_levels_unmoved(
    page: Page, session: RenderSession
):
    """Fails when arrows rove over every tablist tab in the document: ArrowLeft
    from ``i1`` lands on ``m2``."""
    _serve_nested(page, session, {})
    page.focus("#i1")
    for key, focused, i1, i2 in [
        ("ArrowLeft", "i2", -1, 0),
        ("ArrowRight", "i1", 0, -1),
    ]:
        page.keyboard.press(key)
        assert page.evaluate("document.activeElement.id") == focused
        assert page.evaluate(STATE) == [
            ["o1", "true", 0],
            ["o2", "false", -1],
            ["m1", "true", 0],
            ["m2", "false", -1],
            ["i1", "true", i1],
            ["i2", "false", i2],
        ]
    assert page.evaluate(SHOWN) == ["o1-p", "m1-p", "i1-p"]
    assert page.evaluate("reveals") == []


def test_a_swap_inside_the_innermost_group_reselects_only_there(
    page: Page, session: RenderSession
):
    """Fails when a swap refreshes the outermost group around it: the swapped-in
    inner tabs stay unlinked, with none selected and both inner panels hidden."""
    _serve_nested(page, session, {"inner": _nested_inner(session)})
    page.click("#i2")
    # Replace the wrapper, not the group: the group must refresh, not init.
    _swap(page, "inner", "#i-wrap", "outerHTML")
    assert page.evaluate(STATE) == [
        ["o1", "true", 0],
        ["o2", "false", -1],
        ["m1", "true", 0],
        ["m2", "false", -1],
        ["i1", "false", -1],
        ["i2", "true", 0],
    ]
    assert page.evaluate(SHOWN) == ["o1-p", "m1-p", "i2-p"]
    assert page.evaluate("reveals") == [["i2-p", "trigger"], ["i2-p", "api"]]
