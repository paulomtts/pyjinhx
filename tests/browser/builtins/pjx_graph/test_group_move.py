"""Dragging a group by its tab, in real chromium.

A group is a node that contains nodes: its tab drags it together with every
node of the stage that names it, and the release reports all of them in one
move event. The drag is real pointer events over laid-out boxes, scaled by
d3-zoom's transform, and the drop is stored in real localStorage, so every
stage is served from a real origin with the graph, node and group CSS
applied. Stages start from a persisted identity view unless a test says
otherwise, so a pointer pixel is a world pixel.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup
from pyjinhx.builtins.pjx_graph_node import PJXGraphNode
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render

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

# Recorded at dispatch, from before the asset runs.
EVENTS = """window.__events = [];
['move', 'before-select', 'select', 'deselect'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));"""

POSITION = """id => {
    const style = document.getElementById(id).style;
    return [style.getPropertyValue('--pjx-graph-node-x'),
            style.getPropertyValue('--pjx-graph-node-y')];
}"""

TAB = "#g-grp [data-pjx-graph-group-handle]"


def _group(**kw) -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240."""
    kw.setdefault("title", "Group")
    return PJXGraphGroup(
        id="g-grp", group_id="grp", x=40, y=80, width=400, height=240, **kw
    )


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _members() -> list[PJXGraphNode]:
    """m1 at (80, 120) and m2 at (240, 200), both in grp."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 240, 200, group="grp")]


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


def _serve(page: Page, body: str, record: dict | None = None) -> None:
    """Seed record (an identity view by default), record graph events, load body."""
    seed = json.dumps(json.dumps({"view": IDENTITY_VIEW} if record is None else record))
    page.add_init_script(f"localStorage.setItem({json.dumps(RECORD)}, {seed});")
    page.add_init_script(EVENTS)
    asset = ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{CSS}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_function(
        "() => document.getElementById('g').hasAttribute('data-pjx-graph-ready')",
        timeout=5000,
    )


def _events(page: Page, *kinds: str) -> list[dict]:
    events = page.evaluate("() => window.__events")
    return [e for e in events if not kinds or e["type"] in kinds]


def _position(page: Page, element_id: str) -> list[str]:
    return page.evaluate(POSITION, element_id)


def _record(page: Page) -> dict:
    raw = page.evaluate("key => localStorage.getItem(key)", RECORD)
    assert raw is not None
    return json.loads(raw)


def _center(page: Page, selector: str) -> tuple[int, int]:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return round(box["x"] + box["width"] / 2), round(box["y"] + box["height"] / 2)


def _press(page: Page, at: tuple[int, int], dx: float = 60, dy: float = 40) -> None:
    """Press at a point and move by (dx, dy) without releasing."""
    x, y = at
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=4)


def _drag(page: Page, at: tuple[int, int], dx: float = 60, dy: float = 40) -> None:
    _press(page, at, dx, dy)
    page.mouse.up()


def _title(element_id: str) -> str:
    return f"#{element_id} .pjx-graph__node-title"


def _unset(page: Page, element_id: str, name: str) -> None:
    """Remove an attribute from a mounted element; the engine reads it at the press."""
    page.evaluate(
        "([id, name]) => document.getElementById(id).removeAttribute(name)",
        [element_id, name],
    )


def _move(moves: list[tuple[str, float, float]]) -> dict:
    """The move event whose top level is the first entry of moves."""
    first_id, first_x, first_y = moves[0]
    return {
        "type": "move",
        "detail": {
            "id": first_id,
            "x": first_x,
            "y": first_y,
            "moves": [{"id": i, "x": x, "y": y} for i, x, y in moves],
        },
        "target": "g",
        "cancelable": False,
    }


# Plain nodes


def test_a_plain_node_move_event_now_carries_itself_in_moves(
    page, page_errors, session
):
    """Fails if moves is absent for a plain node or holds anything but that node."""
    _serve(page, _stage(session, nodes=[_node("n1", 100, 100)], group=""))
    _drag(page, _center(page, _title("g-n1")))
    assert _events(page, "move") == [_move([("n1", 160, 140)])]
    assert page_errors == []
