"""A hoverable tip can be reached by the pointer; other tips still let it through.

Real Chromium, the shipped stylesheets and controller: with
data-pjx-tooltip-hoverable the pointer must be able to cross the gap onto the
shown tip, inline, portalled or inside a modal dialog, and Escape must still
hide it at once. A shown tip without the flag must not stand in the way of a
graph port.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_node import PJXGraphNode
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page

BUILTINS = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins"

CSS = "".join(
    f"<style>{path.read_text()}</style>"
    for path in (
        BUILTINS / "pjx_tooltip" / "pjx_tooltip.css",
        BUILTINS / "pjx_tooltip_content" / "pjx_tooltip_content.css",
    )
)

VISIBLE = ".pjx-tooltip__tip--visible"


def _tooltip(portal: bool = False, hoverable: bool = True) -> str:
    flags = (" data-pjx-tooltip-portal" if portal else "") + (
        " data-pjx-tooltip-hoverable" if hoverable else ""
    )
    return (
        f'<span id="root" class="pjx-tooltip" data-pjx-tooltip-placement="bottom"{flags}>'
        '<span class="pjx-tooltip__trigger" tabindex="0">hover <b id="bold">me</b></span>'
        '<span id="tip" class="pjx-tooltip__tip" role="tooltip" hidden>'
        "a fairly long tip text</span></span>"
    )


def _load(page: Page, body: str) -> None:
    page.set_viewport_size({"width": 800, "height": 600})
    page.set_content(
        f'{CSS}<body style="margin: 0"><div style="padding: 200px">{body}</div></body>'
    )
    page.add_script_tag(
        content=(BUILTINS / "pjx_tooltip" / "pjx_tooltip.js").read_text()
    )


def _settle(page: Page) -> None:
    # Hiding waits out an 80ms grace period, so give it a beat past that.
    page.wait_for_timeout(250)


def _tip_is_shown(page: Page) -> bool:
    return page.locator(VISIBLE).count() == 1


def _center(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def _show_by_hover(page: Page) -> None:
    page.hover(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.wait_for_timeout(150)  # the fade-in


@pytest.mark.parametrize("portal", [False, True])
def test_the_pointer_can_move_onto_a_hoverable_tip(page: Page, portal: bool):
    """Fails while a hoverable tip ignores the pointer, or while leaving the
    trigger for a portalled tip (no longer inside its root) hides it."""
    _load(page, _tooltip(portal))
    _show_by_hover(page)
    page.mouse.move(*_center(page, "#tip"), steps=8)
    _settle(page)
    assert _tip_is_shown(page)

    # Leaving the tip for the page hides it.
    page.mouse.move(700, 500, steps=4)
    _settle(page)
    assert not _tip_is_shown(page)


def test_the_pointer_resting_in_the_gap_keeps_a_hoverable_tip_open(page: Page):
    """Fails when nothing spans the gap between trigger and tip: a pointer
    resting there is on neither, so the tip hides after the grace period."""
    _load(page, _tooltip())
    _show_by_hover(page)
    trigger = page.locator(".pjx-tooltip__trigger").bounding_box()
    tip = page.locator("#tip").bounding_box()
    assert trigger is not None and tip is not None
    bottom = trigger["y"] + trigger["height"]
    assert tip["y"] > bottom  # placed below, with a gap
    page.mouse.move(
        trigger["x"] + trigger["width"] / 2, (bottom + tip["y"]) / 2, steps=4
    )
    _settle(page)
    assert _tip_is_shown(page)


def test_escape_hides_a_hoverable_tip_under_the_pointer(page: Page):
    """Fails when the pointer cannot stay on a portalled hoverable tip, when
    Escape leaves it open, or when the hidden tip keeps taking the pointer and
    so blocks what lies under it."""
    _load(page, _tooltip(portal=True))
    _show_by_hover(page)
    x, y = _center(page, "#tip")
    page.mouse.move(x, y, steps=8)
    _settle(page)
    assert _tip_is_shown(page)

    page.keyboard.press("Escape")
    _settle(page)
    assert not _tip_is_shown(page)
    assert (
        page.evaluate("getComputedStyle(document.getElementById('tip')).pointerEvents")
        == "none"
    )
    assert (
        page.evaluate("([x, y]) => document.elementFromPoint(x, y).id", [x, y]) != "tip"
    )


def test_the_pointer_can_move_onto_a_hoverable_tip_inside_a_modal_dialog(page: Page):
    """Fails when a hoverable tip portalled into a modal dialog ignores the
    pointer, or when leaving the trigger for it hides it."""
    _load(page, f'<dialog id="host">{_tooltip(portal=True)}</dialog>')
    page.evaluate("document.getElementById('host').showModal()")
    _show_by_hover(page)
    page.mouse.move(*_center(page, "#tip"), steps=8)
    _settle(page)
    assert _tip_is_shown(page)
    assert page.evaluate(
        "document.getElementById('host').contains(document.getElementById('tip'))"
    )


GRAPH_CSS = (BUILTINS / "pjx_graph" / "pjx_graph.css").read_text(encoding="utf-8") + (
    BUILTINS / "pjx_graph_node" / "pjx_graph_node.css"
).read_text(encoding="utf-8")
URL = "http://pjx.test/"
PORT = '#g-n1 [data-pjx-graph-port="out"][data-port="ok"]'

# The ghost wires in stage g's own edge plane.
GHOSTS = """() => document.querySelectorAll('#g > .pjx-graph__canvas'
    + ' > .pjx-graph__viewport > svg.pjx-graph__edge-plane'
    + ' > path.pjx-graph__wire').length"""


def _graph(session) -> str:
    """Stage g with one node holding the out-port ok."""
    node = PJXGraphNode(
        id="g-n1", node_id="n1", x=100, y=100, title="Start", out_ports=("ok",)
    )
    # join() marks the rendered node safe; a plain str would be escaped.
    layer = PJXGraphNodes(
        id="g-nodes", nodes_html=PJXGraphNodes.join([render(node, session)])
    )
    return render(PJXGraph(id="g", nodes=layer), session)


def _serve_with_graph(page: Page, body: str) -> None:
    """Serve body with the tooltip and graph assets from a real origin."""
    graph_js = (BUILTINS / "pjx_graph" / "pjx_graph.js").read_text(encoding="utf-8")
    tooltip_js = (BUILTINS / "pjx_tooltip" / "pjx_tooltip.js").read_text()
    html = (
        f"<html><head>{CSS}<style>{GRAPH_CSS}</style></head>"
        f'<body style="margin: 0">{body}'
        f"<script>{graph_js}</script><script>{tooltip_js}</script></body></html>"
    )
    page.set_viewport_size({"width": 800, "height": 600})
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('[data-pjx-graph]'))
            .every(s => !pjx.graph.get(s) || s.hasAttribute('data-pjx-graph-ready'))""",
        timeout=5000,
    )


def test_a_graph_port_under_a_shown_tip_still_starts_a_wire(
    page: Page, page_errors: list[str], session
):
    """Fails when a shown tip takes pointer events without the hoverable flag:
    the press lands on the tip over the out-port, and no wire starts."""
    tooltip = f'<div style="padding: 20px">{_tooltip(hoverable=False)}</div>'
    _serve_with_graph(page, tooltip + _graph(session))
    # Focus, not hover, so the pointer on the port does not hide the tip.
    page.focus(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.wait_for_timeout(150)  # the fade-in

    x, y = _center(page, PORT)
    # !important, not inline left/top: the controller places the tip again on
    # any scroll, which would move it off the port before the press.
    page.add_style_tag(
        content=f"#tip {{ left: {x - 20}px !important; top: {y - 10}px !important; }}"
    )
    tip = page.locator("#tip").bounding_box()
    assert tip is not None
    assert tip["x"] < x < tip["x"] + tip["width"]
    assert tip["y"] < y < tip["y"] + tip["height"]

    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 80, y, steps=6)
    assert page.evaluate(GHOSTS) == 1
    page.mouse.up()
    assert page_errors == []


@pytest.mark.parametrize("portal", [False, True])
def test_a_click_on_a_link_in_a_hoverable_tip_lands_while_the_trigger_has_focus(
    page: Page, portal: bool
):
    """Fails when the trigger's focusout hides a portalled tip as the press
    moves focus into it: the tip is gone before the click lands."""
    _load(
        page,
        _tooltip(portal).replace(
            "a fairly long tip text",
            'see <a id="link" href="#docs" onclick="window.clicked = true">docs</a>',
        ),
    )
    page.click(".pjx-tooltip__trigger")
    page.wait_for_selector(VISIBLE)
    page.wait_for_timeout(150)  # the fade-in
    page.mouse.move(*_center(page, "#link"), steps=8)
    _settle(page)
    page.mouse.down()
    _settle(page)
    assert _tip_is_shown(page)
    page.mouse.up()
    assert page.evaluate("window.clicked") is True
