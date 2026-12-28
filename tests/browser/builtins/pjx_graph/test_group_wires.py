"""Connections and cards inside a group, in real chromium.

A group is a node that contains nodes. It is drawn under the edge plane and
the member cards, its ports above the edges, and its body takes no pointer events, so a wire, an edge
click or a card inside its box reaches the thing under the pointer, not the
group. Every stage is served from a real origin with the graph, node and
group CSS applied, from a persisted identity view, so a pointer pixel is a
world pixel.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from markupsafe import Markup

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_edges import PJXGraphEdges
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
['wire', 'move', 'before-select', 'select', 'before-select-edge', 'select-edge',
 'deselect'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));"""

POSITION = """id => {
    const style = document.getElementById(id).style;
    return [style.getPropertyValue('--pjx-graph-node-x'),
            style.getPropertyValue('--pjx-graph-node-y')];
}"""

# The screen point halfway along an edge's hit path in a stage's own plane.
EDGE_POINT = """([stage, id]) => {
    const plane = document.querySelector('#' + stage
        + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane');
    const hit = Array.from(plane.querySelectorAll(':scope > path.pjx-graph__edge-hit'))
        .find((path) => path.getAttribute('data-edge-id') === id);
    const mid = hit.getPointAtLength(hit.getTotalLength() / 2);
    const at = new DOMPoint(mid.x, mid.y).matrixTransform(hit.getScreenCTM());
    return [at.x, at.y];
}"""

# The class of every path a stage's own plane holds for an edge id, in DOM order.
EDGE_CLASSES = """([stage, id]) => Array.from(document.querySelectorAll('#' + stage
    + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane > path'))
    .filter((path) => path.getAttribute('data-edge-id') === id)
    .map((path) => path.getAttribute('class'))"""

PLANE = """id => {
    const plane = document.querySelector('#' + id
        + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane');
    return Array.from(plane.children).map(el => ({
        tag: el.tagName, cls: el.getAttribute('class'), id: el.id,
        d: el.getAttribute('d'), edge: el.getAttribute('data-edge-id'),
        from: el.getAttribute('data-from'), to: el.getAttribute('data-to'),
        state: el.getAttribute('data-state')}));
}"""

CALL = """([id, method, args]) => {
    const instance = pjx.graph.get(document.getElementById(id));
    return instance[method](...args);
}"""

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?")

INNER_PORT = "#g-grp [data-pjx-graph-port][data-inner]"


def _group(**kw) -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240, with the inner out-port each."""
    kw.setdefault("title", "Group")
    kw.setdefault("x", 40)
    kw.setdefault("y", 80)
    kw.setdefault("width", 400)
    kw.setdefault("height", 240)
    kw.setdefault("inner_ports", ("each",))
    return PJXGraphGroup(id="g-grp", group_id="grp", **kw)


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    kw.setdefault("in_port", True)
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _members() -> list[PJXGraphNode]:
    """m1 at (80, 120) and m2 at (200, 200), both in grp and inside its box."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]


def _edges(session, *edges: dict) -> Markup:
    return Markup(render(PJXGraphEdges(id="g-edges", edges=list(edges)), session))


def _stage(session, nodes=None, group=None, edges=None, **graph) -> str:
    """Stage g under the flow storage key: grp with its two members by default."""
    if nodes is None:
        nodes = _members()
    if group is None:
        group = _group()
    if edges is not None:
        graph["edges"] = edges
    graph.setdefault("storage_key", "flow")
    layer = PJXGraphNodes(
        id="g-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    return render(PJXGraph(id="g", groups=group, nodes=layer, **graph), session)


def _serve(page: Page, body: str) -> None:
    """Seed an identity view, record graph events, load body; wait until ready."""
    seed = json.dumps(json.dumps({"view": IDENTITY_VIEW}))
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


def _transform(page: Page) -> str:
    return page.evaluate(
        "() => document.querySelector("
        "'#g > .pjx-graph__canvas > .pjx-graph__viewport').style.transform"
    )


def _center(page: Page, selector: str) -> tuple[int, int]:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return round(box["x"] + box["width"] / 2), round(box["y"] + box["height"] / 2)


def _title(element_id: str) -> str:
    return f"#{element_id} .pjx-graph__node-title"


def _wire(page: Page, start: tuple[int, int], end: tuple[int, int]) -> None:
    """Press at start, move to end in steps, release."""
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(*end, steps=6)
    page.mouse.up()


def _wired(source: str, port: str, target: str) -> dict:
    return {
        "type": "wire",
        "detail": {
            "from": source,
            "port": port,
            "to": target,
            "kind": "",
            "to_port": "",
        },
        "target": "g",
        "cancelable": False,
    }


def _click_edge(page: Page, edge_id: str) -> None:
    x, y = page.evaluate(EDGE_POINT, ["g", edge_id])
    page.mouse.click(x, y)


def _call(page: Page, method: str, *args):
    return page.evaluate(CALL, ["g", method, list(args)])


def _visible(page: Page) -> list[dict]:
    return [
        el
        for el in page.evaluate(PLANE, "g")
        if el["tag"] == "path" and (el["cls"] or "").split()[:1] == ["pjx-graph__edge"]
    ]


def _numbers(d: str) -> list[float]:
    """The eight numbers of 'M x y C x y, x y, x y'."""
    return [float(n) for n in NUMBER.findall(d)]


def _expected(p1: dict, p2: dict) -> list[float]:
    """The engine's curve: control points dx out from each end, horizontally."""
    dx = max(48, abs(p2["x"] - p1["x"]) * 0.5)
    return [
        p1["x"],
        p1["y"],
        p1["x"] + dx,
        p1["y"],
        p2["x"] - dx,
        p2["y"],
        p2["x"],
        p2["y"],
    ]


def _selected(page: Page, element_id: str) -> bool:
    classes = page.locator(f"#{element_id}").get_attribute("class") or ""
    return "pjx-graph__node--selected" in classes.split()


# A wire from the inner port


def test_a_wire_from_an_inner_port_lands_on_a_member(page, page_errors, session):
    """Fails if the group's inner port stops starting a wire, or if the release
    hit-test lands on the group instead of the member (for example if the
    group is stacked above the cards)."""
    _serve(page, _stage(session))
    _wire(page, _center(page, INNER_PORT), _center(page, _title("g-m1")))
    assert _events(page, "wire") == [_wired("grp", "each", "m1")]
    assert _events(page, "move") == []
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _transform(page) == "translate(0px, 0px) scale(1)"
    assert page_errors == []


# An edge over the group's box


def test_a_connection_between_two_members_is_selectable(page, page_errors, session):
    """Fails if the group, or its body, is stacked above the edge plane, or if
    the edge's hit path loses its pointer events."""
    # Wide enough that the edge's midpoint lies on the box between the cards.
    nodes = [
        _node("m1", 80, 120, group="grp", out_ports=("out",)),
        _node("m2", 440, 280, group="grp"),
    ]
    edges = _edges(session, {"id": "e1", "from": "m1", "to": "m2", "port": "out"})
    _serve(
        page,
        _stage(session, nodes=nodes, group=_group(width=640, height=320), edges=edges),
    )
    x, y = page.evaluate(EDGE_POINT, ["g", "e1"])
    box = page.locator("#g-grp").bounding_box()
    assert box is not None
    assert box["x"] < x < box["x"] + box["width"]
    assert box["y"] < y < box["y"] + box["height"]
    _click_edge(page, "e1")
    events = _events(
        page, "before-select", "select", "before-select-edge", "select-edge"
    )
    assert [(e["type"], e["detail"]) for e in events] == [
        ("before-select-edge", {"id": "e1"}),
        ("select-edge", {"id": "e1"}),
    ]
    assert page.evaluate(EDGE_CLASSES, ["g", "e1"]) == [
        "pjx-graph__edge-hit",
        "pjx-graph__edge pjx-graph__edge--selected",
    ]
    assert not _selected(page, "g-grp")
    assert page_errors == []


# An edge from the inner port


def test_a_connection_from_an_inner_port_draws_from_that_port(
    page, page_errors, session
):
    """Fails if the edge start falls back to the group's right middle (the
    inner handle is not found), or if the inner handle stops being found by
    its key."""
    edges = _edges(session, {"id": "e1", "from": "grp", "to": "m1", "port": "each"})
    _serve(page, _stage(session, edges=edges))
    p1 = _call(page, "outAnchor", "grp", "each")
    p2 = _call(page, "inAnchor", "m1")
    # On the left half of the box (40..440 x 80..320), not on its right edge.
    assert 40 < p1["x"] < 240
    assert 80 < p1["y"] < 320
    [line] = _visible(page)
    assert _numbers(line["d"]) == pytest.approx(_expected(p1, p2), abs=0.5)
    assert page_errors == []


# Ports that already have a connection

HIT_NODE = """([x, y]) => {
    const el = document.elementFromPoint(x, y);
    const node = el && el.closest('[data-node-id]');
    return node && node.getAttribute('data-node-id');
}"""


def _wired_stage(session, collapse: bool) -> str:
    """grp with an in-port, the out-port go and the inner port each, each in use."""
    nodes = [*_members(), _node("x", 600, 120, out_ports=("out",))]
    edges = _edges(
        session,
        {"id": "e-in", "from": "x", "to": "grp", "port": "out"},
        {"id": "e-go", "from": "grp", "to": "x", "port": "go"},
        {"id": "e-each", "from": "grp", "to": "m1", "port": "each"},
    )
    group = _group(in_port=True, out_ports=("go",), collapsible=collapse)
    return _stage(session, nodes=nodes, group=group, edges=edges)


def _collapse_grp(page: Page) -> None:
    page.evaluate(
        "() => pjx.graph.groups.collapse(document.getElementById('g'), 'grp', true)"
    )


@pytest.mark.parametrize("collapse", [False, True], ids=["expanded", "collapsed"])
@pytest.mark.parametrize("port", ["go", "each"])
def test_a_wire_starts_from_a_group_port_that_has_a_connection(
    page, page_errors, session, collapse, port
):
    """Fails if the connection drawn from the port lies over it and takes the press."""
    _serve(page, _wired_stage(session, collapse))
    if collapse:
        _collapse_grp(page)
    target = "x" if collapse else "m2"
    _wire(
        page,
        _center(page, f"#g-grp > [data-port='{port}']"),
        _center(page, _title(f"g-{target}")),
    )
    assert _events(page, "wire") == [_wired("grp", port, target)]
    assert _events(page, "select-edge") == []
    assert page_errors == []


@pytest.mark.parametrize("collapse", [False, True], ids=["expanded", "collapsed"])
def test_a_wire_lands_on_a_group_in_port_that_has_a_connection(
    page, page_errors, session, collapse
):
    """Fails if the connection ending on the in-port takes the release, which
    then reports reason 'outside'."""
    _serve(page, _wired_stage(session, collapse))
    if collapse:
        _collapse_grp(page)
    page.evaluate(
        "() => document.addEventListener('pjx:graph:wire-end', (e) =>"
        " window.__events.push({type: 'wire-end', detail: e.detail}))"
    )
    _wire(
        page,
        _center(page, "#g-x [data-pjx-graph-port='out']"),
        _center(page, "#g-grp > [data-pjx-graph-port='in']"),
    )
    assert _events(page, "wire") == [_wired("x", "out", "grp")]
    [end] = _events(page, "wire-end")
    assert end["detail"]["reason"] == "wired"
    assert page_errors == []


def test_a_wire_released_on_a_connection_over_the_box_lands_on_the_group(
    page, page_errors, session
):
    """Fails if the hit path of a connection drawn across the box swallows
    the release instead of the group under it."""
    nodes = [
        _node("m1", 80, 120, group="grp", out_ports=("out",)),
        _node("m2", 440, 280, group="grp"),
        _node("x", 900, 120, out_ports=("out",)),
    ]
    edges = _edges(session, {"id": "e1", "from": "m1", "to": "m2", "port": "out"})
    group = _group(width=640, height=320)
    _serve(page, _stage(session, nodes=nodes, group=group, edges=edges))
    point = page.evaluate(EDGE_POINT, ["g", "e1"])
    assert page.evaluate(HIT_NODE, point) is None
    _wire(page, _center(page, "#g-x [data-pjx-graph-port='out']"), point)
    assert _events(page, "wire") == [_wired("x", "out", "grp")]
    assert page_errors == []


def test_a_connection_away_from_the_ports_still_selects(page, page_errors, session):
    """Fails if lifting the ports lifts the whole group over the edge plane."""
    _serve(page, _wired_stage(session, False))
    _click_edge(page, "e-go")
    assert [e["type"] for e in _events(page, "select-edge")] == ["select-edge"]
    assert page_errors == []


def test_a_card_over_a_group_port_stays_on_top(page, page_errors, session):
    """Fails if a group's port is lifted above the cards as well as the edges."""
    nodes = [*_members(), _node("m3", 400, 170, group="grp")]
    _serve(page, _stage(session, nodes=nodes, group=_group(out_ports=("go",))))
    point = _center(page, "#g-grp > [data-port='go']")
    assert page.evaluate(HIT_NODE, list(point)) == "m3"
    assert page_errors == []


NODE_LAYER_Z = """() => getComputedStyle(
    document.querySelector('.pjx-graph__nodes')).zIndex"""


@pytest.mark.parametrize(
    ("group", "expected"), [(False, "auto"), (True, "2")], ids=["without", "with"]
)
def test_the_node_layer_is_lifted_only_in_a_stage_with_a_group(
    page, session, group, expected
):
    """Fails if the node layer is stacked on every stage, which changes how an
    app's own positioned elements stack against nodes without any group, or if
    it is not stacked over a group's lifted ports."""
    _serve(page, _stage(session, group=_group() if group else ""))
    assert page.evaluate(NODE_LAYER_Z) == expected


def test_a_card_over_a_group_port_stays_on_top_in_a_wrapped_node_layer(page, session):
    """Fails if only a node layer placed directly in the viewport is lifted: an
    app may wrap it, and the group's port then paints over the card."""
    layer = PJXGraphNodes(
        id="g-nodes",
        nodes_html=PJXGraphNodes.join(
            render(node, session)
            for node in [*_members(), _node("m3", 400, 170, group="grp")]
        ),
    )
    wrapped = Markup("<div>{}</div>").format(Markup(render(layer, session)))
    body = render(
        PJXGraph(id="g", groups=_group(out_ports=("go",)), nodes=wrapped), session
    )
    _serve(page, body)
    point = _center(page, "#g-grp > [data-port='go']")
    assert page.evaluate(HIT_NODE, list(point)) == "m3"
