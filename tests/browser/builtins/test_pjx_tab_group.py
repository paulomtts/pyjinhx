"""A tab group keeps one tab selected when an htmx swap replaces tabs inside it."""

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


def _tabs(session: RenderSession, prefix: str, selected: int = 0) -> str:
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
    tablist = render(PJXTabList(id=f"{prefix}-list", content=tabs), session)
    return f'<div id="inner">{tablist}{panels}</div>'


def _serve(page: Page, session: RenderSession, fragments: dict[str, str]) -> None:
    group = render(PJXTabGroup(id="g", content=_tabs(session, "a")), session)
    html = (
        f"<script>{read_vendored_htmx()}</script>{group}"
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
