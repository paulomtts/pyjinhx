"""The stage's zoom as a CSS variable, the group tab that scales with it, and
the stage fit that frames groups, in real chromium.

The engine writes the zoom factor to each stage root as --pjx-graph-zoom on
every paint; the group stylesheet scales the tab from it with clamp(). Both
need computed CSS and d3-zoom's real transform, so every stage is served from
a real origin with the graph, node and group CSS applied.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_controls import PJXGraphControls
from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup
from pyjinhx.builtins.pjx_graph_node import PJXGraphNode
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render
from tests.browser.builtins.pjx_graph import _reconcile_helpers as rh

if TYPE_CHECKING:
    from playwright.sync_api import Page

UI = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins"
ASSET = UI / "pjx_graph" / "pjx_graph.js"
CSS = "".join(
    (UI / name / f"{name}.css").read_text(encoding="utf-8")
    for name in ("pjx_graph", "pjx_graph_node", "pjx_graph_group")
)
URL = "http://pjx.test/"
RECORD = "pjx-graph:flow"
IDENTITY_VIEW = {"x": 0, "y": 0, "k": 1}

# The --pjx-graph-zoom a stage root reads; NaN when it has none.
ZOOM = """id => parseFloat(getComputedStyle(document.getElementById(id))
    .getPropertyValue('--pjx-graph-zoom'))"""

# The scale d3-zoom painted on a stage's own viewport.
SCALE = """id => new DOMMatrix(getComputedStyle(document.querySelector(
    '#' + id + ' > .pjx-graph__canvas > .pjx-graph__viewport')).transform).a"""

# grp's tab: its computed scale ('none' reads as 1), origin and laid-out height.
TAB = """() => {
    const tab = document.querySelector('#g-grp > .pjx-graph__group-tab');
    const style = getComputedStyle(tab);
    return {scale: new DOMMatrix(style.transform).a, origin: style.transformOrigin,
            height: tab.offsetHeight};
}"""


def _group(**kw) -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240."""
    kw.setdefault("title", "Group")
    # Defaults, not keywords, so a test can widen the group (Task 5 passes width=1200).
    for name, value in {"x": 40, "y": 80, "width": 400, "height": 240}.items():
        kw.setdefault(name, value)
    return PJXGraphGroup(id="g-grp", group_id="grp", **kw)


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _members() -> list[PJXGraphNode]:
    """m1 at (80, 120) and m2 at (200, 200), both in grp and inside its box."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]


def _stage(session, nodes=None, group=None, **graph) -> str:
    """Stage g under the flow storage key: grp with its two members by default."""
    if nodes is None:
        nodes = _members()
    if group is None:
        group = _group()
    graph.setdefault("storage_key", "flow")
    layer = PJXGraphNodes(
        id="g-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    return render(PJXGraph(id="g", groups=group, nodes=layer, **graph), session)


def _inner(session) -> str:
    """Stage in, with no groups, under the inner storage key: node x at (10, 10)."""
    node = PJXGraphNode(id="in-x", node_id="x", x=10, y=10, title="X")
    layer = PJXGraphNodes(id="in-nodes", nodes_html=render(node, session))
    return render(PJXGraph(id="in", nodes=layer, storage_key="inner"), session)


def _serve(page: Page, body: str, record: dict | None = None) -> None:
    """Seed record once (an identity view by default), load body, wait for every stage."""
    rh._seed(page, {"view": IDENTITY_VIEW} if record is None else record)
    asset = ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{CSS}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    rh._wait_ready(page)


def _zoom(page: Page, stage_id: str) -> float:
    return page.evaluate(ZOOM, stage_id)


def _scale(page: Page, stage_id: str) -> float:
    return page.evaluate(SCALE, stage_id)


# The zoom variable


def test_the_stage_exposes_its_zoom_as_a_css_variable(page, page_errors, session):
    """Fails if paint stops writing --pjx-graph-zoom, writes it anywhere but
    the stage's own root (the nested stage would read the outer value), or
    writes it only at mount (a later zoom would leave it stale)."""
    rh._seed(page, {"view": {"x": 0, "y": 0, "k": 1.5}}, key="pjx-graph:inner")
    _serve(
        page,
        _stage(session, group=_group(body=_inner(session))),
        record={"view": {"x": 0, "y": 0, "k": 0.5}},
    )
    assert _zoom(page, "g") == 0.5
    # The nested stage has no groups, and still gets its own value.
    assert _zoom(page, "in") == 1.5
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).zoomBy(1)")
    assert _scale(page, "g") == pytest.approx(0.5 * math.sqrt(2))
    assert _zoom(page, "g") == pytest.approx(_scale(page, "g"))
    assert _zoom(page, "in") == 1.5
    assert page_errors == []


# The tab


@pytest.mark.parametrize(("k", "scale"), [(1, 1), (0.84, 1), (0.6, 1.4), (0.4, 1.75)])
def test_the_tab_scales_up_below_84_percent_and_stops_at_1_75(
    page, page_errors, session, k, scale
):
    """Fails if the clamp's bounds or its 0.84 numerator change, or if the tab
    stops growing from its bottom-left corner (it would lift off the box's
    top edge)."""
    _serve(page, _stage(session), record={"view": {"x": 0, "y": 0, "k": k}})
    tab = page.evaluate(TAB)
    assert tab["scale"] == pytest.approx(scale, abs=1e-3)
    x, y = (float(part.removesuffix("px")) for part in tab["origin"].split())
    assert x == 0
    assert y == pytest.approx(tab["height"], abs=1)
    assert page_errors == []


# The stage fit

# Far from every node, so nothing shows until a fit.
FAR_VIEW = {"x": -5000, "y": -5000, "k": 1}


@pytest.mark.parametrize("how", ["call", "control"])
def test_the_stage_fit_and_the_fit_control_frame_a_group(
    page, page_errors, session, how
):
    """Fails if fit() leaves groups out of the box it frames: framed on its one
    member alone, the 1200-wide group would spill past the canvas."""
    stage = _stage(
        session,
        nodes=[_node("m1", 80, 120, group="grp")],
        group=_group(width=1200),
        controls=PJXGraphControls(id="g-controls"),
    )
    _serve(page, stage, record={"view": FAR_VIEW})
    if how == "call":
        page.evaluate("() => pjx.graph.get(document.getElementById('g')).fit()")
    else:
        page.click("#g [data-pjx-graph-fit]")
    canvas = page.locator("#g > .pjx-graph__canvas").bounding_box()
    box = page.locator("#g-grp").bounding_box()
    assert canvas is not None
    assert box is not None
    assert canvas["x"] <= box["x"]
    assert box["x"] + box["width"] <= canvas["x"] + canvas["width"]
    assert canvas["y"] <= box["y"]
    assert box["y"] + box["height"] <= canvas["y"] + canvas["height"]
    assert page_errors == []
