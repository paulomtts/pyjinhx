"""Edge drawing in real chromium: which edges a stage draws, their bezier
geometry and fan, the DOM they produce, their CSS and pjx:graph:rendered.

Every endpoint is a measured anchor, so stages are served from a real origin
with the graph CSS applied. Stages that check geometry start from a persisted
identity view, so nothing depends on the fit.
"""

from __future__ import annotations

import json
import math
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
CSS = (UI / "pjx_graph" / "pjx_graph.css").read_text(encoding="utf-8") + (
    UI / "pjx_graph_node" / "pjx_graph_node.css"
).read_text(encoding="utf-8")
URL = "http://pjx.test/"
RECORD = "pjx-graph:flow"
IDENTITY = {"view": {"x": 0, "y": 0, "k": 1}}
# App semantic tokens the graph tokens default to; the test page has no theme.
THEME = ":root { --pjx-color-border: rgb(10, 20, 30); --pjx-color-text-muted: rgb(40, 50, 60); }"

# What a stage's own plane holds, in DOM order.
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

STYLE = """([id, selector]) => {
    const s = getComputedStyle(document.querySelector('#' + id + ' ' + selector));
    return {fill: s.fill, stroke: s.stroke, width: s.strokeWidth,
            events: s.pointerEvents, size: s.fontSize};
}"""

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?")


def _node(node_id: str, x: float, y: float, stage_id: str = "g", **kw) -> PJXGraphNode:
    return PJXGraphNode(id=f"{stage_id}-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _stage(session, nodes: list, stage_id: str = "g", edges=None, **graph) -> str:
    if edges is not None:
        graph["edges"] = PJXGraphEdges(id=f"{stage_id}-edges", edges=edges)
    layer = PJXGraphNodes(
        id=f"{stage_id}-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    return render(PJXGraph(id=stage_id, nodes=layer, **graph), session)


def _serve(page: Page, body: str, css: str = "") -> None:
    """Load body with the graph CSS (then css) and the asset; wait until every stage is ready."""
    asset = ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{CSS}{css}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    _wait_ready(page)


def _wait_ready(page: Page) -> None:
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('[data-pjx-graph]'))
            .every(s => !pjx.graph.get(s) || s.hasAttribute('data-pjx-graph-ready'))""",
        timeout=5000,
    )


def _seed(page: Page, record: dict, key: str = RECORD) -> None:
    """Store record under key before the page's own scripts run."""
    page.add_init_script(
        f"localStorage.setItem({json.dumps(key)}, {json.dumps(json.dumps(record))});"
    )


def _edge(edge_id: str, src: str, dst: str, **kw: str) -> dict[str, str]:
    return {"id": edge_id, "from": src, "to": dst, **kw}


def _trio(stage_id: str = "g") -> list[PJXGraphNode]:
    return [
        _node("a", 20, 40, stage_id, title="A", out_ports=("ok", "fail")),
        _node("b", 400, 40, stage_id, title="B", in_port=True),
        _node("c", 400, 260, stage_id, title="C", in_port=True),
    ]


def _plane(page: Page, stage_id: str = "g") -> list[dict]:
    return page.evaluate(PLANE, stage_id)


def _visible(page: Page, stage_id: str = "g") -> list[dict]:
    return [
        el
        for el in _plane(page, stage_id)
        if el["tag"] == "path" and (el["cls"] or "").split()[:1] == ["pjx-graph__edge"]
    ]


def _call(page: Page, method: str, *args, stage_id: str = "g"):
    return page.evaluate(CALL, [stage_id, method, list(args)])


def _numbers(d: str) -> list[float]:
    """The eight numbers of 'M x y C x y, x y, x y'."""
    return [float(n) for n in NUMBER.findall(d)]


def _expected(p1: dict, p2: dict, offset: float = 0.0) -> list[float]:
    dx = max(48, abs(p2["x"] - p1["x"]) * 0.5)
    length = math.hypot(p2["x"] - p1["x"], p2["y"] - p1["y"]) or 1
    nx = -(p2["y"] - p1["y"]) / length * offset
    ny = (p2["x"] - p1["x"]) / length * offset
    return [
        p1["x"],
        p1["y"],
        p1["x"] + dx + nx,
        p1["y"] + ny,
        p2["x"] - dx + nx,
        p2["y"] + ny,
        p2["x"],
        p2["y"],
    ]


# Which edges and in what DOM


def test_each_edge_draws_a_hit_path_then_its_visible_path(page, page_errors, session):
    _seed(page, IDENTITY)
    edges = [
        _edge("e1", "a", "b"),
        _edge("e2", "a", "c", port="fail"),
        _edge("e3", "b", "c"),
    ]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    plane = _plane(page)
    assert [(el["tag"], el["cls"], el["edge"]) for el in plane] == [
        ("path", "pjx-graph__edge-hit", "e1"),
        ("path", "pjx-graph__edge", "e1"),
        ("path", "pjx-graph__edge-hit", "e2"),
        ("path", "pjx-graph__edge", "e2"),
        ("path", "pjx-graph__edge-hit", "e3"),
        ("path", "pjx-graph__edge", "e3"),
    ]
    assert [
        (el["edge"], el["from"], el["to"], el["state"]) for el in _visible(page)
    ] == [
        ("e1", "a", "b", ""),
        ("e2", "a", "c", ""),
        ("e3", "b", "c", ""),
    ]
    for hit, line in zip(plane[0::2], plane[1::2], strict=True):
        assert hit["d"] == line["d"]
    assert page_errors == []


# Geometry


def test_paths_run_from_the_out_anchor_to_the_in_anchor(page, page_errors, session):
    _seed(page, IDENTITY)
    edges = [_edge("named", "a", "b", port="fail"), _edge("bare", "a", "c")]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    named, bare = _visible(page)
    fail = _call(page, "outAnchor", "a", "fail")
    default = _call(page, "outAnchor", "a")
    assert fail != pytest.approx(default, abs=0.5)
    for line, p1, p2 in [
        (named, fail, _call(page, "inAnchor", "b")),
        (bare, default, _call(page, "inAnchor", "c")),
    ]:
        numbers = _numbers(line["d"])
        assert numbers[:2] == pytest.approx([p1["x"], p1["y"]], abs=0.5)
        assert numbers[-2:] == pytest.approx([p2["x"], p2["y"]], abs=0.5)
    assert page_errors == []


def test_control_points_follow_the_bezier_formula(page, page_errors, session):
    _seed(page, IDENTITY)
    nodes = [
        _node("a", 20, 40, title="A"),
        _node("b", 700, 40, title="B"),
        _node("c", 300, 260, title="C"),
    ]
    edges = [_edge("long", "a", "b"), _edge("short", "a", "c")]
    _serve(page, _stage(session, nodes, edges=edges, storage_key="flow"))
    p1 = _call(page, "outAnchor", "a")
    long_line, short_line = _visible(page)
    for line, to in [(long_line, "b"), (short_line, "c")]:
        p2 = _call(page, "inAnchor", to)
        assert _numbers(line["d"]) == pytest.approx(_expected(p1, p2), abs=0.5)
    long_numbers = _numbers(long_line["d"])
    short_numbers = _numbers(short_line["d"])
    # Half the span when that is wider than 48, 48 when the span is short.
    assert long_numbers[2] - long_numbers[0] == pytest.approx(
        (long_numbers[6] - long_numbers[0]) / 2, abs=0.5
    )
    assert long_numbers[2] - long_numbers[0] > 48
    assert short_numbers[2] - short_numbers[0] == pytest.approx(48, abs=0.5)
    assert page_errors == []


def test_a_self_loop_uses_the_same_formula(page, page_errors, session):
    _seed(page, IDENTITY)
    nodes = [_node("a", 100, 80, title="A")]
    _serve(
        page,
        _stage(session, nodes, edges=[_edge("loop", "a", "a")], storage_key="flow"),
    )
    [line] = _visible(page)
    expected = _expected(_call(page, "outAnchor", "a"), _call(page, "inAnchor", "a"))
    assert _numbers(line["d"]) == pytest.approx(expected, abs=0.5)
    assert page_errors == []


# Skipped edges


def test_edges_to_unknown_or_hidden_nodes_are_skipped(
    page, page_errors, console_errors, session
):
    _seed(page, IDENTITY)
    hidden = render(_node("h", 400, 260, title="H"), session).replace(
        'style="', 'style="display:none;', 1
    )
    shown = "".join(
        render(node, session)
        for node in [_node("a", 20, 40, title="A"), _node("b", 400, 40, title="B")]
    )
    layer = PJXGraphNodes(id="g-nodes", nodes_html=Markup(shown + hidden))
    edges = render(
        PJXGraphEdges(
            id="g-edges",
            edges=[
                _edge("ghost", "a", "nope"),
                _edge("ok", "a", "b"),
                _edge("hidden", "h", "b"),
            ],
        ),
        session,
    )
    # Hand-written spans: without data-to, without data-from, without
    # data-edge-id, with an empty data-edge-id, and without port/state/label.
    raw = (
        '<span hidden data-pjx-graph-edge data-edge-id="raw" data-from="a"></span>'
        '<span hidden data-pjx-graph-edge data-edge-id="raw" data-to="b"></span>'
        '<span hidden data-pjx-graph-edge data-from="a" data-to="b"></span>'
        '<span hidden data-pjx-graph-edge data-edge-id="" data-from="b"'
        ' data-to="a"></span>'
        '<span hidden data-pjx-graph-edge data-edge-id="plain" data-from="b"'
        ' data-to="b"></span>'
    )
    _serve(
        page,
        render(
            PJXGraph(
                id="g", nodes=layer, edges=Markup(str(edges) + raw), storage_key="flow"
            ),
            session,
        ),
    )
    assert [(el["edge"], el["state"]) for el in _visible(page)] == [
        ("ok", ""),
        ("", ""),
        ("plain", ""),
    ]
    assert console_errors == []
    assert page_errors == []


# CSS


def test_edge_and_hit_path_styles_come_from_tokens(page, page_errors, session):
    _seed(page, IDENTITY)
    nodes = [_node("a", 20, 40, title="A"), _node("b", 400, 40, title="B")]
    other = [_node("a", 20, 40, "h", title="A"), _node("b", 400, 40, "h", title="B")]
    edges = [_edge("e1", "a", "b")]
    css = THEME + "#h { --pjx-graph-edge-stroke: rgb(1, 2, 3); }"
    _serve(
        page,
        _stage(session, nodes, edges=edges, storage_key="flow")
        + _stage(session, other, "h", edges=edges),
        css,
    )
    line = page.evaluate(STYLE, ["g", "path.pjx-graph__edge"])
    hit = page.evaluate(STYLE, ["g", "path.pjx-graph__edge-hit"])
    assert (line["fill"], line["stroke"], line["width"], line["events"]) == (
        "none",
        "rgb(10, 20, 30)",
        "1.5px",
        "none",
    )
    assert (hit["fill"], hit["stroke"], hit["width"], hit["events"]) == (
        "none",
        "rgba(0, 0, 0, 0)",
        "14px",
        "stroke",
    )
    assert (
        page.evaluate(STYLE, ["h", "path.pjx-graph__edge"])["stroke"] == "rgb(1, 2, 3)"
    )
    assert page_errors == []


# Fan

# b sits below and right of a, so the normal has both an x and a y part.
FAN_NODES = [("a", 20, 40), ("b", 400, 160), ("c", 400, 320)]


def _fan_nodes(stage_id: str = "g") -> list[PJXGraphNode]:
    return [_node(n, x, y, stage_id, title=n) for n, x, y in FAN_NODES]


def test_parallel_edges_fan_out_around_the_unfanned_path(page, page_errors, session):
    _seed(page, IDENTITY)
    three = [_edge("e1", "a", "b"), _edge("e2", "a", "b"), _edge("e3", "a", "b")]
    _serve(
        page,
        _stage(session, _fan_nodes(), edges=three, storage_key="flow")
        + _stage(session, _fan_nodes("h"), "h", edges=[_edge("e1", "a", "b")]),
    )
    p1 = _call(page, "outAnchor", "a")
    p2 = _call(page, "inAnchor", "b")
    lines = _visible(page)
    for line, offset in zip(lines, (-26, 0, 26), strict=True):
        assert _numbers(line["d"]) == pytest.approx(_expected(p1, p2, offset), abs=0.5)
    # The middle one is exactly a lone edge, endpoints included.
    [single] = _visible(page, "h")
    assert _numbers(lines[1]["d"]) == pytest.approx(_numbers(single["d"]), abs=0.5)
    for line in lines:
        assert _numbers(line["d"])[:2] == pytest.approx([p1["x"], p1["y"]], abs=0.5)
        assert _numbers(line["d"])[-2:] == pytest.approx([p2["x"], p2["y"]], abs=0.5)
    assert page_errors == []


def test_opposite_edges_share_one_fan_and_other_pairs_stay_unfanned(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    edges = [_edge("ab", "a", "b"), _edge("ba", "b", "a"), _edge("ac", "a", "c")]
    _serve(page, _stage(session, _fan_nodes(), edges=edges, storage_key="flow"))
    ab, ba, ac = _visible(page)
    out_a = _call(page, "outAnchor", "a")
    assert _numbers(ab["d"]) == pytest.approx(
        _expected(out_a, _call(page, "inAnchor", "b"), -13), abs=0.5
    )
    assert _numbers(ba["d"]) == pytest.approx(
        _expected(_call(page, "outAnchor", "b"), _call(page, "inAnchor", "a"), 13),
        abs=0.5,
    )
    assert _numbers(ac["d"]) == pytest.approx(
        _expected(out_a, _call(page, "inAnchor", "c")), abs=0.5
    )
    assert page_errors == []


# State and label

LABELS = """id => Array.from(document.querySelectorAll('#' + id
        + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane > text'))
    .map(text => {
        const along = text.querySelector('textPath');
        const target = document.getElementById(along.getAttribute('href').slice(1));
        return {cls: text.getAttribute('class'), edge: text.getAttribute('data-edge-id'),
                text: along.textContent, offset: along.getAttribute('startOffset'),
                anchor: along.getAttribute('text-anchor'),
                elements: text.querySelectorAll('*').length,
                target: target && target.getAttribute('data-edge-id'),
                targetClass: target && target.getAttribute('class'),
                stage: target && target.closest('[data-pjx-graph]').id};
    })"""


def _labels(page: Page, stage_id: str = "g") -> list[dict]:
    return page.evaluate(LABELS, stage_id)


def test_the_state_becomes_a_class_modifier_when_it_is_one_token(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    edges = [
        _edge("f", "a", "b", state="failed"),
        _edge("n", "a", "c"),
        _edge("s", "b", "c", state="very bad"),
    ]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    assert [(el["edge"], el["cls"], el["state"]) for el in _visible(page)] == [
        ("f", "pjx-graph__edge pjx-graph__edge--failed", "failed"),
        ("n", "pjx-graph__edge", ""),
        ("s", "pjx-graph__edge", "very bad"),
    ]
    assert page_errors == []


def _label(edge: str, text: str, stage: str = "g") -> dict:
    return {
        "cls": "pjx-graph__edge-label",
        "edge": edge,
        "text": text,
        "offset": "50%",
        "anchor": "middle",
        "elements": 1,
        "target": edge,
        "targetClass": "pjx-graph__edge",
        "stage": stage,
    }


def test_a_label_follows_its_path_as_literal_text(page, page_errors, session):
    _seed(page, IDENTITY)
    edges = [
        _edge("l", "a", "b", label="Retry"),
        _edge("m", "a", "c", label="<b>&"),
        _edge("x", "b", "c"),
    ]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    assert _labels(page) == [_label("l", "Retry"), _label("m", "<b>&")]
    assert page.evaluate("() => document.querySelectorAll('svg b').length") == 0
    assert [(el["tag"], el["edge"]) for el in _plane(page)] == [
        ("path", "l"),
        ("path", "l"),
        ("text", "l"),
        ("path", "m"),
        ("path", "m"),
        ("text", "m"),
        ("path", "x"),
        ("path", "x"),
    ]
    assert page_errors == []


def test_path_ids_are_unique_across_stages_reusing_edge_ids(page, page_errors, session):
    _seed(page, IDENTITY)
    edges = [_edge("zz1", "a", "b", label="one"), _edge("zz2", "a", "c", label="two")]
    _serve(
        page,
        _stage(session, _trio(), edges=edges, storage_key="flow")
        + _stage(session, _trio("h"), "h", edges=edges),
    )
    ids = page.evaluate(
        "() => Array.from(document.querySelectorAll('[id]'), el => el.id)"
    )
    assert len(ids) == len(set(ids))
    paths = [el["id"] for stage in ("g", "h") for el in _visible(page, stage)]
    assert len(paths) == 4
    assert all(path_id and "zz" not in path_id for path_id in paths)
    assert _labels(page) == [_label("zz1", "one"), _label("zz2", "two")]
    assert _labels(page, "h") == [_label("zz1", "one", "h"), _label("zz2", "two", "h")]
    assert page_errors == []


def test_markup_characters_in_ids_states_and_labels_stay_inert(
    page, page_errors, console_errors, session
):
    _seed(page, IDENTITY)
    odd = "<i>&'] x"
    edges = [_edge(odd, "a", "b", state="<i>&']", label=odd)]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    [line] = _visible(page)
    assert (line["edge"], line["state"], line["cls"]) == (
        odd,
        "<i>&']",
        "pjx-graph__edge pjx-graph__edge--<i>&']",
    )
    # The state is one token, so it is also the modifier on the label's target.
    assert _labels(page) == [
        {**_label(odd, odd), "targetClass": "pjx-graph__edge pjx-graph__edge--<i>&']"}
    ]
    assert page.evaluate("() => document.querySelectorAll('i').length") == 0
    assert console_errors == []
    assert page_errors == []


def test_label_styles_come_from_tokens_and_an_app_state_rule_wins(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    nodes = [_node("a", 20, 40, title="A"), _node("b", 400, 40, title="B")]
    edges = [_edge("e1", "a", "b", state="failed", label="Retry")]
    # App CSS loads after the builtin's; same specificity, so it wins.
    css = THEME + ".pjx-graph__edge--failed { stroke: rgb(200, 0, 0); }"
    _serve(page, _stage(session, nodes, edges=edges, storage_key="flow"), css)
    assert page.evaluate(STYLE, ["g", "path.pjx-graph__edge"])["stroke"] == (
        "rgb(200, 0, 0)"
    )
    label = page.evaluate(STYLE, ["g", "text.pjx-graph__edge-label"])
    assert (label["fill"], label["size"], label["events"]) == (
        "rgb(40, 50, 60)",
        "12px",
        "none",
    )
    assert page_errors == []


# Horizontal labels

HORIZONTAL = """id => Array.from(document.querySelectorAll('#' + id
        + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane > text'))
    .map(text => ({cls: text.getAttribute('class'), edge: text.getAttribute('data-edge-id'),
        text: text.textContent, children: text.childElementCount,
        transform: text.getAttribute('transform'), rotate: text.getAttribute('rotate'),
        anchor: text.getAttribute('text-anchor'),
        baseline: text.getAttribute('dominant-baseline'),
        x: Number(text.getAttribute('x')), y: Number(text.getAttribute('y'))}))"""


def _horizontal(page: Page, stage_id: str = "g") -> dict[str, dict]:
    """The stage's label texts by edge id."""
    return {label["edge"]: label for label in page.evaluate(HORIZONTAL, stage_id)}


def _middle(d: str) -> list[float]:
    """The point at t = 0.5 of 'M x y C x y, x y, x y'."""
    x0, y0, x1, y1, x2, y2, x3, y3 = _numbers(d)
    return [(x0 + 3 * x1 + 3 * x2 + x3) / 8, (y0 + 3 * y1 + 3 * y2 + y3) / 8]


def _paths(page: Page, stage_id: str = "g") -> dict[str, str]:
    """The visible paths' d by edge id."""
    return {el["edge"]: el["d"] for el in _visible(page, stage_id)}


def _at(label: dict) -> list[float]:
    return [label["x"], label["y"]]


def _press(page: Page, selector: str, dx: float = 60, dy: float = 40) -> None:
    """Press on the centre of selector and move by (dx, dy) without releasing."""
    box = page.locator(selector).bounding_box()
    assert box is not None
    x = round(box["x"] + box["width"] / 2)
    y = round(box["y"] + box["height"] / 2)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=4)


def test_horizontal_labels_sit_upright_on_the_middle_of_each_curve(
    page, page_errors, session
):
    """Fails if the horizontal branch is missing (a textPath appears), if the
    label is rotated, if it is placed at the start or the chord midpoint
    instead of the bezier's t = 0.5 point, or if it is written as markup."""
    _seed(page, IDENTITY)
    edges = [
        _edge("l", "a", "b", label="Retry"),
        _edge("m", "a", "c", label="<b>&"),
        _edge("r", "b", "a", label="Back"),
        _edge("x", "b", "c"),
    ]
    _serve(
        page,
        _stage(
            session,
            _trio(),
            edges=edges,
            storage_key="flow",
            edge_labels="horizontal",
        ),
    )
    labels = _horizontal(page)
    paths = _paths(page)
    assert sorted(labels) == ["l", "m", "r"]
    for edge, text in [("l", "Retry"), ("m", "<b>&"), ("r", "Back")]:
        label = labels[edge]
        assert label["cls"] == "pjx-graph__edge-label"
        assert label["text"] == text
        assert label["children"] == 0
        assert label["transform"] is None
        assert label["rotate"] is None
        assert label["anchor"] == "middle"
        assert label["baseline"] == "central"
        assert _at(label) == pytest.approx(_middle(paths[edge]), abs=0.5)
    # The right-to-left edge's middle is not its start, so a label left at
    # the start point would fail above.
    assert _middle(paths["r"]) != pytest.approx(_numbers(paths["r"])[:2], abs=0.5)
    assert page.evaluate("() => document.querySelectorAll('svg b').length") == 0
    assert page.evaluate("() => document.querySelectorAll('svg textPath').length") == 0
    assert [(el["tag"], el["edge"]) for el in _plane(page)] == [
        ("path", "l"),
        ("path", "l"),
        ("text", "l"),
        ("path", "m"),
        ("path", "m"),
        ("text", "m"),
        ("path", "r"),
        ("path", "r"),
        ("text", "r"),
        ("path", "x"),
        ("path", "x"),
    ]
    assert page_errors == []


def test_a_horizontal_label_follows_its_edge_while_a_node_is_dragged(
    page, page_errors, session
):
    """Fails if horizontal labels are positioned once, at mount, and not
    again on every redraw during and after a drag."""
    _seed(page, IDENTITY)
    edges = [_edge("l", "a", "b", label="Retry")]
    _serve(
        page,
        _stage(
            session,
            _trio(),
            edges=edges,
            storage_key="flow",
            edge_labels="horizontal",
        ),
    )
    before = _at(_horizontal(page)["l"])
    _press(page, "#g-b .pjx-graph__node-title")
    held = _at(_horizontal(page)["l"])
    assert held == pytest.approx(_middle(_paths(page)["l"]), abs=0.5)
    assert held != pytest.approx(before, abs=0.5)
    page.mouse.up()
    assert _at(_horizontal(page)["l"]) == pytest.approx(
        _middle(_paths(page)["l"]), abs=0.5
    )
    assert len(_horizontal(page)) == 1
    assert page_errors == []


def test_an_unknown_edge_labels_attribute_falls_back_to_path_labels(
    page, page_errors, console_errors, session
):
    """Fails if the engine treats any present data-pjx-graph-edge-labels
    value as horizontal instead of only the exact word horizontal."""
    _seed(page, IDENTITY)
    edges = [_edge("l", "a", "b", label="Retry")]
    _serve(
        page,
        _stage(
            session,
            _trio(),
            edges=edges,
            storage_key="flow",
            extra_attrs={"data-pjx-graph-edge-labels": "sideways"},
        ),
    )
    assert _labels(page) == [_label("l", "Retry")]
    assert console_errors == []
    assert page_errors == []


def test_a_horizontal_self_loop_label_sits_on_its_curve(page, page_errors, session):
    """Fails if a self-loop's label is skipped, rotated, or not placed on its
    own curve's t = 0.5 point."""
    _seed(page, IDENTITY)
    nodes = [_node("a", 100, 80, title="A")]
    edges = [_edge("loop", "a", "a", label="Again")]
    _serve(
        page,
        _stage(
            session, nodes, edges=edges, storage_key="flow", edge_labels="horizontal"
        ),
    )
    label = _horizontal(page)["loop"]
    assert (label["text"], label["children"], label["transform"]) == ("Again", 0, None)
    assert _at(label) == pytest.approx(_middle(_paths(page)["loop"]), abs=0.5)
    assert page_errors == []


def test_fanned_horizontal_labels_each_sit_on_their_own_curve(
    page, page_errors, session
):
    """Fails if a fanned edge's label is placed on the unfanned curve (both
    labels on one point) instead of on its own fanned curve."""
    _seed(page, IDENTITY)
    edges = [_edge("e1", "a", "b", label="one"), _edge("e2", "a", "b", label="two")]
    _serve(
        page,
        _stage(
            session,
            _fan_nodes(),
            edges=edges,
            storage_key="flow",
            edge_labels="horizontal",
        ),
    )
    labels = _horizontal(page)
    paths = _paths(page)
    for edge in ("e1", "e2"):
        assert _at(labels[edge]) == pytest.approx(_middle(paths[edge]), abs=0.5)
    assert _at(labels["e1"]) != pytest.approx(_at(labels["e2"]), abs=1)
    assert page_errors == []


def test_drawing_edges_twice_keeps_one_horizontal_label_per_edge(
    page, page_errors, session
):
    """Fails if drawAll appends horizontal labels without removing the old
    ones, so a second drawEdges() duplicates them."""
    _seed(page, IDENTITY)
    edges = [_edge("l", "a", "b", label="Retry"), _edge("m", "a", "c", label="Go")]
    _serve(
        page,
        _stage(
            session,
            _trio(),
            edges=edges,
            storage_key="flow",
            edge_labels="horizontal",
        ),
    )
    first = _horizontal(page)
    _call(page, "drawEdges")
    _call(page, "drawEdges")
    texts = page.evaluate(HORIZONTAL, "g")
    assert sorted(label["edge"] for label in texts) == ["l", "m"]
    second = _horizontal(page)
    for edge in ("l", "m"):
        assert _at(second[edge]) == pytest.approx(_at(first[edge]), abs=0.5)
    assert page_errors == []


def test_a_horizontal_label_moves_with_its_edge_when_a_group_collapses(
    page, page_errors, session
):
    """Fails if a collapse redraws the edge on the group's border but leaves
    its horizontal label where the old curve's middle was."""
    _seed(page, IDENTITY)
    group = PJXGraphGroup(
        id="g-grp",
        group_id="grp",
        x=40,
        y=80,
        width=300,
        height=200,
        title="Group",
        collapsible=True,
    )
    nodes = [
        _node("m1", 80, 140, title="M1", group="grp"),
        _node("out", 600, 120, title="Out", in_port=True),
    ]
    edges = [_edge("e1", "m1", "out", label="Next")]
    css = (UI / "pjx_graph_group" / "pjx_graph_group.css").read_text(encoding="utf-8")
    _serve(
        page,
        _stage(
            session,
            nodes,
            edges=edges,
            storage_key="flow",
            groups=group,
            edge_labels="horizontal",
        ),
        css,
    )
    before = _at(_horizontal(page)["e1"])
    page.evaluate(
        "() => document.querySelector('#g-grp [data-pjx-graph-group-collapse]').click()"
    )
    page.wait_for_function(
        "() => document.getElementById('g-grp')"
        ".hasAttribute('data-pjx-graph-group-collapsed')",
        timeout=5000,
    )
    after = _horizontal(page)["e1"]
    assert _at(after) == pytest.approx(_middle(_paths(page)["e1"]), abs=0.5)
    assert _at(after) != pytest.approx(before, abs=0.5)
    assert after["children"] == 0
    assert page_errors == []


def test_an_edge_dashes_through_the_dash_token_on_its_state_class(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    edges = [
        _edge("plain", "a", "b"),
        _edge("link", "a", "c", state="attachment"),
    ]
    css = THEME + ".pjx-graph__edge--attachment { --pjx-graph-edge-dash: 4 4; }"
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"), css)
    dashes = page.evaluate(
        """() => Object.fromEntries(Array.from(document.querySelectorAll(
            '#g path.pjx-graph__edge')).map(el => [el.getAttribute('data-edge-id'),
            getComputedStyle(el).strokeDasharray]))"""
    )
    assert dashes == {"plain": "none", "link": "4px, 4px"}
    assert page_errors == []


# pjx:graph:rendered and redraws

# Recorded at dispatch, so each entry says what was true when the event fired.
RENDERED = """window.rendered = [];
document.addEventListener('pjx:graph:rendered', (event) => window.rendered.push({
    id: event.target.id,
    ready: event.target.hasAttribute('data-pjx-graph-ready'),
    edges: event.target.querySelectorAll(':scope > .pjx-graph__canvas'
        + ' > .pjx-graph__viewport > svg > path.pjx-graph__edge').length,
    bubbles: event.bubbles, cancelable: event.cancelable, detail: event.detail}));"""


def _listen(page: Page) -> None:
    """Record every pjx:graph:rendered reaching document, from before the asset runs."""
    page.add_init_script(RENDERED)


def _rendered(page: Page) -> list[dict]:
    return page.evaluate("() => window.rendered")


def _fired(stage_id: str, edges: int) -> dict:
    return {
        "id": stage_id,
        "ready": False,
        "edges": edges,
        "bubbles": True,
        "cancelable": False,
        "detail": None,
    }


def test_rendered_fires_once_per_stage_after_drawing_and_before_ready(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    _listen(page)
    restored = _stage(
        session,
        _trio(),
        edges=[_edge("e1", "a", "b"), _edge("e2", "a", "c")],
        storage_key="flow",
    )
    fresh = _stage(session, _trio("f"), "f", edges=[_edge("e1", "a", "b")])
    _serve(page, restored + fresh)
    assert sorted(_rendered(page), key=lambda r: r["id"]) == [
        _fired("f", 1),
        _fired("g", 2),
    ]
    assert page_errors == []


def test_draw_edges_redraws_without_duplicates_and_fires_each_time(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    _listen(page)
    edges = [_edge("e1", "a", "b", label="L"), _edge("e2", "a", "c")]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    before = _plane(page)
    page.evaluate(
        """() => document.querySelector('#g .pjx-graph__edge-plane')
            .insertAdjacentHTML('beforeend', '<rect id="app-owned"></rect>')"""
    )
    assert _call(page, "drawEdges") is None
    assert _call(page, "drawEdges") is None
    assert [el for el in _plane(page) if el["id"] != "app-owned"] == before
    assert page.locator("#app-owned").count() == 1
    assert len(_rendered(page)) == 3
    page.evaluate("() => pjx.graph.mount(document.getElementById('g'))")
    assert len(_rendered(page)) == 3
    assert len(_visible(page)) == 2
    assert page_errors == []


def test_a_stage_without_edges_fires_rendered_and_is_ready(page, page_errors, session):
    _listen(page)
    bare = _stage(session, _trio())
    empty = _stage(session, _trio("h"), "h", edges=[])
    _serve(page, bare + empty)
    assert _plane(page) == []
    assert _plane(page, "h") == []
    assert sorted(r["id"] for r in _rendered(page)) == ["g", "h"]
    assert page.evaluate(
        "() => ['g', 'h'].every(id =>"
        " document.getElementById(id).hasAttribute('data-pjx-graph-ready'))"
    )
    assert page_errors == []


def test_a_nested_stage_draws_its_own_edges_into_its_own_plane(
    page, page_errors, session
):
    _seed(page, IDENTITY)
    # Same node and edge ids inside and out, so reading the other stage's
    # spans would draw a second edge.
    inner_nodes = [
        _node("a", 10, 10, "in", title="A"),
        _node("b", 300, 10, "in", title="B"),
    ]
    inner = _stage(session, inner_nodes, "in", edges=[_edge("inner", "a", "b")])
    outer_nodes = [
        _node("a", 40, 40, title="A", icon=Markup(inner)),
        _node("b", 700, 300, title="B"),
    ]
    _serve(
        page,
        _stage(
            session, outer_nodes, edges=[_edge("outer", "a", "b")], storage_key="flow"
        ),
    )
    assert [el["edge"] for el in _visible(page)] == ["outer"]
    assert [el["edge"] for el in _visible(page, "in")] == ["inner"]
    assert page_errors == []


def test_pan_and_zoom_leave_every_path_unchanged(page, page_errors, session):
    _seed(page, IDENTITY)
    edges = [_edge("e1", "a", "b"), _edge("e2", "a", "c"), _edge("e3", "b", "c")]
    _serve(page, _stage(session, _trio(), edges=edges, storage_key="flow"))
    before = [el["d"] for el in _plane(page)]
    box = page.locator("#g > .pjx-graph__canvas").bounding_box()
    assert box is not None
    # Empty canvas, right of every node and edge.
    x, y = round(box["x"] + 900), round(box["y"] + 200)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=4)
    page.mouse.up()
    page.mouse.wheel(0, -100)
    page.wait_for_function(
        """() => new DOMMatrix(getComputedStyle(
            document.querySelector('#g .pjx-graph__viewport')).transform).a > 1.01"""
    )
    assert [el["d"] for el in _plane(page)] == before
    assert page_errors == []


def test_a_stage_that_never_lays_out_still_renders_and_is_ready(
    page, page_errors, console_errors, session
):
    _listen(page)
    stage = _stage(session, _trio(), edges=[_edge("e1", "a", "b")])
    _serve(page, f'<div style="display:none">{stage}</div>')
    assert _plane(page) == []
    assert [r["id"] for r in _rendered(page)] == ["g"]
    assert page.evaluate(
        "() => document.getElementById('g').hasAttribute('data-pjx-graph-ready')"
    )
    assert console_errors == []
    assert page_errors == []


def test_a_stage_removed_before_its_draw_is_dropped_undrawn(
    page, page_errors, console_errors, session
):
    _serve(page, "")
    page.evaluate(
        """html => {
            document.body.insertAdjacentHTML('beforeend', html);
            const el = document.getElementById('g');
            pjx.graph.mount(el);
            el.remove();
            window.removed = el;
        }""",
        _stage(session, _trio(), edges=[_edge("e1", "a", "b")]),
    )
    # Past the ten frames a stage that never lays out waits before it draws.
    page.evaluate(
        """() => new Promise((done) => {
            const tick = (left) => left ? requestAnimationFrame(() => tick(left - 1)) : done();
            tick(15);
        })"""
    )
    assert page.evaluate("() => pjx.graph.get(window.removed) === null")
    assert not page.evaluate(
        "() => window.removed.hasAttribute('data-pjx-graph-ready')"
    )
    assert page.evaluate("() => window.removed.querySelectorAll('path').length") == 0
    assert console_errors == []
    assert page_errors == []
