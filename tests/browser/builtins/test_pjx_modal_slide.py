"""A portalled panel opened while PJXModal slides in ends up next to its trigger.

The modal slides by moving the fixed dialog, so a panel placed at viewport
coordinates mid-slide is left behind by its trigger. Each case opens the
panel with the slide paused at its start, lets it end, and compares the
panel with one opened after the slide.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_modal import PJXModal
from pyjinhx.builtins.pjx_popover import PJXPopover
from pyjinhx.builtins.pjx_popover_panel import PJXPopoverPanel
from pyjinhx.builtins.pjx_popover_trigger import PJXPopoverTrigger
from pyjinhx.builtins.pjx_roster_picker import PJXRosterItem, PJXRosterPicker
from pyjinhx.builtins.pjx_roster_results import PJXRosterResults
from pyjinhx.builtins.pjx_select import PJXSelect
from pyjinhx.client import read_pjx_theme_css, read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

URL = "http://pjx.test/"

BUILTINS = (
    PJXModal,
    PJXPopover,
    PJXPopoverTrigger,
    PJXPopoverPanel,
    PJXSelect,
    PJXRosterPicker,
)

RECTS = """([anchor, floating]) => [anchor, floating].map(s => {
    const r = document.querySelector(s).getBoundingClientRect();
    return [Math.round(r.left), Math.round(r.top)];
})"""


def _popover(session: RenderSession) -> str:
    content = render(PJXPopoverTrigger(content="Menu"), session) + render(
        PJXPopoverPanel(content="panel text"), session
    )
    return render(PJXPopover(id="m", portal=True, content=content), session)


def _select(session: RenderSession) -> str:
    options = [{"value": "a", "label": "Apple"}, {"value": "b", "label": "Banana"}]
    return render(PJXSelect(id="s", name="s", portal=True, options=options), session)


def _roster(session: RenderSession) -> str:
    return render(
        PJXRosterPicker(id="p", name="p", candidates_url=URL + "search", portal=True),
        session,
    )


CASES = {
    "popover": (_popover, "#m [data-pjx-toggle]", "[data-pjx-popover-panel]"),
    "select": (_select, "[data-pjx-select-trigger]", "[data-pjx-select-panel]"),
    "roster": (_roster, "#p .pjx-roster-picker__input", "#p-results"),
}


def _serve(page: Page, session: RenderSession, kind: str) -> None:
    build, _, _ = CASES[kind]
    inner = f'<div style="padding: 40px">{build(session)}</div>'
    dialog = render(PJXModal(id="dlg", content=inner), session)
    rows = render(
        PJXRosterResults(picker_id="p", items=[PJXRosterItem(value="v", label="V")]),
        session,
    )
    css = [read_pjx_theme_css()]
    js = [read_vendored_htmx()]
    for cls in BUILTINS:
        css += [path.read_text() for path in cls.__pjx_descriptor__.css_paths]
        js += [path.read_text() for path in cls.__pjx_descriptor__.js_paths]
    html = (
        "".join(f"<style>{sheet}</style>" for sheet in css)
        + f'<body style="margin: 0">{dialog}'
        + "".join(f"<script>{script}</script>" for script in js)
        + "</body>"
    )

    def fulfill(route: Route) -> None:
        body = rows if "search" in route.request.url else html
        route.fulfill(body=body, content_type="text/html")

    page.set_viewport_size({"width": 800, "height": 600})
    page.route(URL + "**", fulfill)
    page.goto(URL)


def _open_panel(page: Page, kind: str) -> None:
    _, anchor, _ = CASES[kind]
    page.click(anchor)
    if kind == "roster":
        page.wait_for_selector("#p-results [data-pjx-roster-pick]")


def _two_frames(page: Page) -> None:
    page.evaluate(
        "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )


def _finish_the_slide(page: Page) -> None:
    page.evaluate(
        "Promise.all(document.getElementById('dlg').getAnimations()"
        ".map(a => { a.finish(); return a.finished; }))"
    )
    _two_frames(page)


@pytest.mark.parametrize("kind", list(CASES))
def test_a_panel_opened_mid_slide_ends_up_next_to_its_trigger(
    page: Page, session: RenderSession, kind: str
):
    """Fails when the panel is not placed again once the modal's slide ends:
    it stays where the trigger was when the slide began."""
    _, anchor, floating = CASES[kind]

    _serve(page, session, kind)
    page.evaluate("document.getElementById('dlg').showModal()")
    _finish_the_slide(page)
    _open_panel(page, kind)
    _two_frames(page)
    settled = page.evaluate(RECTS, [anchor, floating])

    _serve(page, session, kind)
    page.evaluate(
        "() => { const d = document.getElementById('dlg'); d.showModal();"
        " d.getAnimations().forEach(a => { a.pause(); a.currentTime = 0; }); }"
    )
    _open_panel(page, kind)
    _finish_the_slide(page)
    assert page.evaluate(RECTS, [anchor, floating]) == settled
