"""Collapsing and expanding a group, in real chromium.

A collapsible group has a button on its tab. Pressing it shows the box at the
size of a node, hides its members and draws their connections to the box's
border; pressing it again puts everything back. Every stage is served from a
real origin with the graph, node and group CSS applied, from a persisted
identity view, so a pointer pixel is a world pixel.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_edges import PJXGraphEdges
from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup
from pyjinhx.builtins.pjx_graph_node import PJXGraphNode
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render
from tests.browser.builtins.pjx_graph._reconcile_helpers import (
    _frames,
    _html,
    _layer,
    _mutate,
    _raw,
    _record,
    _rendered,
    _replace,
    _seed,
    _settle,
)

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
['group:collapse', 'group:resize', 'move', 'rendered', 'select', 'select-edge'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));"""

BUTTON = "#g-grp [data-pjx-graph-group-collapse]"

POSITION = """id => {
    const style = document.getElementById(id).style;
    return [style.getPropertyValue('--pjx-graph-node-x'),
            style.getPropertyValue('--pjx-graph-node-y')];
}"""

# One inline custom property of an element.
VAR = """([id, name]) => document.getElementById(id).style.getPropertyValue(name)"""

# An element's screen box.
RECT = """id => {
    const r = document.getElementById(id).getBoundingClientRect();
    return [r.x, r.y, r.width, r.height];
}"""

# Every visible path in stage g's own plane, by edge id, with its computed dash.
PATHS = """() => Object.fromEntries(Array.from(document.querySelectorAll(
    '#g > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane'
    + ' > path.pjx-graph__edge'))
    .map((path) => [path.getAttribute('data-edge-id'), {
        d: path.getAttribute('d'),
        from: path.getAttribute('data-from'), to: path.getAttribute('data-to'),
        cls: path.getAttribute('class'),
        anchored: path.hasAttribute('data-pjx-graph-anchored'),
        dash: getComputedStyle(path).strokeDasharray}]))"""

# The screen point halfway along an edge's hit path in stage g's own plane.
EDGE_POINT = """id => {
    const plane = document.querySelector(
        '#g > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane');
    const hit = Array.from(plane.querySelectorAll(':scope > path.pjx-graph__edge-hit'))
        .find((path) => path.getAttribute('data-edge-id') === id);
    const mid = hit.getPointAtLength(hit.getTotalLength() / 2);
    const at = new DOMPoint(mid.x, mid.y).matrixTransform(hit.getScreenCTM());
    return [at.x, at.y];
}"""

CALL = """([id, method, args]) => {
    const instance = pjx.graph.get(document.getElementById(id));
    return instance[method](...args);
}"""

NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?")

# m1→out on m1's port each (the group's inner port has the same key),
# out→m2 on out's port next, and m1→m2 inside the group.
EDGES = [
    {"id": "e1", "from": "m1", "to": "out", "port": "each"},
    {"id": "e2", "from": "out", "to": "m2", "port": "next"},
    {"id": "e3", "from": "m1", "to": "m2", "port": "each"},
]


def _group(**kw) -> PJXGraphGroup:
    """Collapsible group grp at (40, 80), 400 x 240, with the inner out-port each."""
    kw.setdefault("title", "Group")
    kw.setdefault("x", 40)
    kw.setdefault("y", 80)
    kw.setdefault("width", 400)
    kw.setdefault("height", 240)
    kw.setdefault("inner_ports", ("each",))
    kw.setdefault("collapsible", True)
    return PJXGraphGroup(id="g-grp", group_id="grp", **kw)


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    kw.setdefault("in_port", True)
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _nodes(*extra: PJXGraphNode) -> list[PJXGraphNode]:
    """m1 (out-port each) and m2 inside grp; out (out-port next) to its right;
    below under its box; then extra."""
    return [
        _node("m1", 80, 120, group="grp", out_ports=("each",)),
        _node("m2", 200, 200, group="grp"),
        _node("out", 640, 120, out_ports=("next",)),
        _node("below", 40, 360),
        *extra,
    ]


def _stage(session, nodes=None, group=None, edges=None, storage_key="flow") -> str:
    """Stage g under storage_key (flow; "" stores nothing): grp, _nodes() and
    EDGES by default."""
    if nodes is None:
        nodes = _nodes()
    if group is None:
        group = _group()
    if edges is None:
        edges = EDGES
    layer = PJXGraphNodes(
        id="g-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    return render(
        PJXGraph(
            id="g",
            groups=group,
            nodes=layer,
            edges=PJXGraphEdges(id="g-edges", edges=edges),
            storage_key=storage_key,
        ),
        session,
    )


def _serve(page: Page, body: str, record: dict | None = None) -> None:
    """Seed record (an identity view by default) on the first load only,
    record graph events, load body; wait until ready."""
    _seed(page, {"view": IDENTITY_VIEW} if record is None else record)
    page.add_init_script(EVENTS)
    asset = ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{CSS}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    _ready(page)


def _ready(page: Page) -> None:
    page.wait_for_function(
        "() => document.getElementById('g').hasAttribute('data-pjx-graph-ready')",
        timeout=5000,
    )


def _reload(page: Page) -> None:
    """Reload the page; the seed is not written again, the event log starts empty."""
    page.reload()
    _ready(page)


def _events(page: Page, *kinds: str) -> list[dict]:
    events = page.evaluate("() => window.__events")
    return [e for e in events if not kinds or e["type"] in kinds]


def _position(page: Page, element_id: str) -> list[str]:
    return page.evaluate(POSITION, element_id)


def _var(page: Page, element_id: str, name: str) -> str:
    return page.evaluate(VAR, [element_id, name])


def _hidden(page: Page, element_id: str) -> bool:
    return page.evaluate("id => document.getElementById(id).hidden", element_id)


def _collapsed(page: Page) -> bool:
    return page.evaluate(
        "() => document.getElementById('g-grp')"
        ".hasAttribute('data-pjx-graph-group-collapsed')"
    )


def _expanded(page: Page) -> str | None:
    return page.locator(BUTTON).get_attribute("aria-expanded")


def _click(page: Page) -> None:
    """Press grp's collapse button."""
    page.locator(BUTTON).click()


def _paths(page: Page) -> dict[str, dict]:
    return page.evaluate(PATHS)


def _call(page: Page, method: str, *args):
    return page.evaluate(CALL, ["g", method, list(args)])


def _collapse(page: Page, args: str, root: str = "document.getElementById('g')"):
    """Call pjx.graph.groups.collapse(root, args) with JavaScript argument
    source; {"value": ...} or {"error": message, "plain": is a plain Error}."""
    return page.evaluate(
        f"""() => {{
            try {{
                return {{value: pjx.graph.groups.collapse({root}, {args})}};
            }} catch (error) {{
                return {{error: error.message, plain: error.constructor === Error}};
            }}
        }}"""
    )


def _transform(page: Page) -> str:
    return page.evaluate(
        "() => document.querySelector("
        "'#g > .pjx-graph__canvas > .pjx-graph__viewport').style.transform"
    )


def _numbers(d: str) -> list[float]:
    """The eight numbers of 'M x y C x y, x y, x y'."""
    return [float(n) for n in NUMBER.findall(d)]


def _curve(p1: list[float], p2: list[float], offset: float) -> list[float]:
    """The engine's curve out of p1's right side into p2's left side, with its
    control points moved offset along the normal (a fanned edge)."""
    reach = max(48, abs(p2[0] - p1[0]) * 0.5)
    length = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) or 1
    nx = -(p2[1] - p1[1]) / length * offset
    ny = (p2[0] - p1[0]) / length * offset
    return [
        p1[0],
        p1[1],
        p1[0] + reach + nx,
        p1[1] + ny,
        p2[0] - reach + nx,
        p2[1] + ny,
        p2[0],
        p2[1],
    ]


def _point(anchor: dict) -> list[float]:
    return [anchor["x"], anchor["y"]]


def test_collapse_hides_members_and_reanchors_their_connections(
    page, page_errors, session
):
    """Fails if the button stops collapsing; if a member stays shown; if the box
    keeps its expanded size or moves; if the edge between two members is still
    drawn; if a member's end is looked up on the group's own port of the same
    key (each) instead of the border; if the re-anchored edges lose their mark
    or dash; if fanning counts the original ids instead of the resolved ones;
    if data-from/data-to are rewritten; if the press drags or pans; or if the
    event is missing, repeated or cancelable."""
    _serve(page, _stage(session))
    _click(page)
    assert _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    assert not _hidden(page, "g-out")
    assert _collapsed(page)
    assert _expanded(page) == "false"
    group = _call(page, "box", "grp")
    assert group["width"] == pytest.approx(_call(page, "box", "out")["width"], abs=0.5)
    assert group["height"] == pytest.approx(64, abs=0.5)
    assert [group["x"], group["y"]] == pytest.approx([40, 80], abs=0.5)
    paths = _paths(page)
    assert sorted(paths) == ["e1", "e2"]
    right = [group["x"] + group["width"], group["y"] + group["height"] / 2]
    left = [group["x"], group["y"] + group["height"] / 2]
    # Two edges now join grp and out, so they fan: e1 first at -13, e2 at +13.
    assert _numbers(paths["e1"]["d"]) == pytest.approx(
        _curve(right, _point(_call(page, "inAnchor", "out")), -13), abs=0.5
    )
    assert _numbers(paths["e2"]["d"]) == pytest.approx(
        _curve(_point(_call(page, "outAnchor", "out", "next")), left, 13), abs=0.5
    )
    for edge, ends in (("e1", ("m1", "out")), ("e2", ("out", "m2"))):
        assert paths[edge]["anchored"]
        assert paths[edge]["dash"] != "none"
        assert (paths[edge]["from"], paths[edge]["to"]) == ends
    assert _events(page, "group:collapse") == [
        {
            "type": "group:collapse",
            "detail": {"group": "grp", "collapsed": True},
            "target": "g",
            "cancelable": False,
        }
    ]
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _transform(page) == "translate(0px, 0px) scale(1)"
    assert _events(page, "move") == []
    assert page_errors == []


def _snapshot(page: Page) -> dict:
    """Every visible path's d, grp's screen box and its size variables."""
    return {
        "paths": {edge: path["d"] for edge, path in _paths(page).items()},
        "rect": page.evaluate(RECT, "g-grp"),
        "size": [
            _var(page, "g-grp", "--pjx-graph-group-w"),
            _var(page, "g-grp", "--pjx-graph-group-h"),
        ],
    }


def test_expand_restores_everything(page, page_errors, session):
    """Fails if expanding leaves a member hidden; shows m3, which the app hid
    itself; changes grp's box or size variables (for example if collapse
    writes them); leaves an edge re-anchored or dashed or moved; drops the
    selected edge's class on a redraw; or misreports the state in the button
    or the events."""
    _serve(page, _stage(session, nodes=_nodes(_node("m3", 80, 240, group="grp"))))
    page.evaluate("() => { document.getElementById('g-m3').hidden = true; }")
    # The app vetoes node selection, so pressing the button keeps e1 selected.
    page.evaluate(
        "() => document.addEventListener('pjx:graph:before-select',"
        " (event) => event.preventDefault())"
    )
    x, y = page.evaluate(EDGE_POINT, "e1")
    page.mouse.click(x, y)
    _frames(page, 2)
    before = _snapshot(page)
    assert "pjx-graph__edge--selected" in _paths(page)["e1"]["cls"].split()
    _click(page)
    assert "pjx-graph__edge--selected" in _paths(page)["e1"]["cls"].split()
    assert _hidden(page, "g-m3")
    _click(page)
    _frames(page, 2)
    assert _snapshot(page) == before
    assert not _hidden(page, "g-m1")
    assert not _hidden(page, "g-m2")
    assert _hidden(page, "g-m3")
    assert not any(path["anchored"] for path in _paths(page).values())
    assert "pjx-graph__edge--selected" in _paths(page)["e1"]["cls"].split()
    assert not _collapsed(page)
    assert _expanded(page) == "true"
    assert [e["detail"] for e in _events(page, "group:collapse")] == [
        {"group": "grp", "collapsed": True},
        {"group": "grp", "collapsed": False},
    ]
    assert page_errors == []


def test_other_nodes_keep_their_place(page, page_errors, session):
    """Fails if collapsing or expanding moves or resizes a node that is not a
    member: out (right of the box) and below (under it) keep their painted
    position and their screen box."""
    _serve(page, _stage(session))

    def places() -> list:
        return [
            (_position(page, element_id), page.evaluate(RECT, element_id))
            for element_id in ("g-out", "g-below")
        ]

    before = places()
    _click(page)
    _frames(page, 2)
    assert places() == before
    _click(page)
    _frames(page, 2)
    assert places() == before
    assert page_errors == []


def test_a_grown_groups_own_ports_sit_on_the_collapsed_box(page, page_errors, session):
    """Fails if the collapsed rule stops overriding --pjx-graph-group-port-y, or
    reaches past the group's direct port children: the group's own port,
    pinned where growth put it, would hang below the small box, and its edge
    with it."""
    # m1's bottom passes the box's (320), so the mount grows grp and pins its ports.
    nodes = [_node("m1", 80, 300, group="grp"), _node("out", 640, 120)]
    edges = [{"id": "e1", "from": "grp", "to": "out", "port": "done"}]
    _serve(
        page,
        _stage(session, nodes=nodes, group=_group(out_ports=("done",)), edges=edges),
    )
    assert _var(page, "g-grp", "--pjx-graph-group-port-y") != ""
    _click(page)
    group = _call(page, "box", "grp")
    start = _call(page, "outAnchor", "grp", "done")
    # The port's centre sits on the padding box's edge, one border inside the
    # box, so the tolerance must exceed 1px.
    assert start["y"] == pytest.approx(group["y"] + group["height"] / 2, abs=1.5)
    assert start["x"] == pytest.approx(group["x"] + group["width"], abs=1.5)
    line = _paths(page)["e1"]
    assert _numbers(line["d"])[:2] == pytest.approx(_point(start), abs=0.5)
    assert not line["anchored"]
    assert line["dash"] == "none"
    assert page_errors == []


def test_anchors_hold_when_zoomed(page, page_errors, session):
    """Fails if a border anchor is read from raw client pixels instead of world
    ones: zoomed out, the re-anchored end would land off the box."""
    _serve(page, _stage(session))
    _call(page, "zoomBy", -1)
    _click(page)
    group = _call(page, "box", "grp")
    assert group["width"] == pytest.approx(_call(page, "box", "out")["width"], abs=0.5)
    paths = _paths(page)
    assert _numbers(paths["e1"]["d"])[:2] == pytest.approx(
        [group["x"] + group["width"], group["y"] + group["height"] / 2], abs=0.5
    )
    assert _numbers(paths["e2"]["d"])[-2:] == pytest.approx(
        [group["x"], group["y"] + group["height"] / 2], abs=0.5
    )
    assert page_errors == []


def test_a_swap_keeps_the_group_collapsed(page, page_errors, session):
    """Fails if reconcile() forgets to re-apply the collapse: the fresh group
    would show expanded with aria-expanded="true", the fresh members would
    show, and m1's edge would be drawn plain to m1; or if the re-apply fires
    a group:collapse event."""
    _serve(page, _stage(session))
    _click(page)
    before = _rendered(page)
    _mutate(
        page,
        _replace("#g-grp", _html(session, _group())),
        _replace("#g-nodes", _html(session, _layer(session, _nodes()))),
        reconcile="g",
    )
    _settle(page, before)
    assert _collapsed(page)
    assert _expanded(page) == "false"
    assert _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    paths = _paths(page)
    assert sorted(paths) == ["e1", "e2"]
    assert paths["e1"]["anchored"]
    assert paths["e1"]["dash"] != "none"
    assert len(_events(page, "group:collapse")) == 1
    assert page_errors == []


def test_a_collapsed_group_ignores_the_resize_keys(page, page_errors, session):
    """Fails if resizeByKey loses its guard for a collapsed group: Shift plus
    ArrowRight would grow the hidden expanded size and report a resize. Also
    fails if the guard blocks the plain arrows, which still move the group."""
    _serve(page, _stage(session))
    _click(page)
    width = _var(page, "g-grp", "--pjx-graph-group-w")
    page.locator("#g-grp").focus()
    page.keyboard.press("Shift+ArrowRight")
    assert _var(page, "g-grp", "--pjx-graph-group-w") == width
    assert _events(page, "group:resize") == []
    page.keyboard.press("ArrowRight")
    assert _position(page, "g-grp") == ["50px", "80px"]
    assert page_errors == []


def test_a_member_that_leaves_shows_again(page, page_errors, session):
    """Fails if the re-apply keeps hiding a node the engine hid after it has
    left the collapsed group, or if it stops hiding the members that stay;
    m1's edges then follow it out of the box."""
    _serve(page, _stage(session))
    _click(page)
    page.evaluate(
        "() => pjx.graph.groups.setMember(document.getElementById('g'), 'm1', null)"
    )
    _call(page, "reconcile")
    assert not _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    paths = _paths(page)
    assert not paths["e1"]["anchored"]
    assert paths["e3"]["anchored"]
    assert page_errors == []


def test_collapse_survives_a_reload(page, page_errors, session):
    """Fails if a press does not write the collapsed ids into the stage's
    record; if the mount does not read them; if it applies them after the
    edges are drawn or after ready (e1/e2 drawn plain at ready, e3 drawn);
    if the restore fires a group:collapse event; if the write drops the
    seeded view; or if expanding does not remove the id."""
    _serve(page, _stage(session))
    _click(page)
    record = _record(page)
    assert record["collapsed"] == ["grp"]
    assert record["view"] == IDENTITY_VIEW
    _reload(page)
    assert _collapsed(page)
    assert _expanded(page) == "false"
    assert _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    paths = _paths(page)
    assert sorted(paths) == ["e1", "e2"]
    for edge in ("e1", "e2"):
        assert paths[edge]["anchored"]
        assert paths[edge]["dash"] != "none"
    assert _events(page, "group:collapse") == []
    _click(page)
    _reload(page)
    assert not _collapsed(page)
    assert _expanded(page) == "true"
    assert not _hidden(page, "g-m1")
    assert sorted(_paths(page)) == ["e1", "e2", "e3"]
    assert _record(page)["collapsed"] == []
    assert page_errors == []


@pytest.mark.parametrize(
    ("record", "restored", "after_press"),
    [
        ({"view": IDENTITY_VIEW, "collapsed": "grp"}, False, ["grp"]),
        (
            {"view": IDENTITY_VIEW, "collapsed": [1, None, "gone", "grp"]},
            True,
            ["gone"],
        ),
        ({"collapsed": ["grp"]}, True, []),
    ],
    ids=["not-a-list", "mixed-entries", "no-view"],
)
def test_a_broken_collapsed_field_is_ignored(
    page, page_errors, session, record, restored, after_press
):
    """Fails if a collapsed field that is not a list, or a non-string entry,
    throws or blocks the mount; if a string entry next to them is not used;
    if an id naming no group breaks the restore or is dropped on the next
    write; or if a record with no view (the stage frames itself) restores
    the collapse after the edges are drawn."""
    _serve(page, _stage(session), record=record)
    assert _collapsed(page) is restored
    assert _expanded(page) == ("false" if restored else "true")
    assert _hidden(page, "g-m1") is restored
    assert sorted(_paths(page)) == (["e1", "e2"] if restored else ["e1", "e2", "e3"])
    _click(page)
    assert _record(page)["collapsed"] == after_press
    assert page_errors == []


def test_no_storage_key_stores_no_collapse(page, page_errors, session):
    """Fails if the collapse write ignores an empty storage key, for example
    by writing under pjx-graph:null; only the seeded record may exist."""
    _serve(page, _stage(session, storage_key=""))
    _click(page)
    assert _collapsed(page)
    stored = page.evaluate(
        """() => Object.keys(localStorage).filter((k) => k.startsWith('pjx-graph:'))
            .map((k) => [k, JSON.parse(localStorage.getItem(k))])"""
    )
    assert dict(stored) == {RECORD: {"view": IDENTITY_VIEW}}
    assert page_errors == []


def test_a_storage_that_throws_still_collapses(page, page_errors, session):
    """Fails if the collapse write reaches localStorage outside the engine's
    guarded writeRecord: a setItem that throws would then stop the press
    before the event and leave a page error."""
    _serve(page, _stage(session))
    page.evaluate(
        "() => { Storage.prototype.setItem = () => { throw new Error('full'); }; }"
    )
    _click(page)
    assert _collapsed(page)
    assert _hidden(page, "g-m1")
    assert [e["detail"] for e in _events(page, "group:collapse")] == [
        {"group": "grp", "collapsed": True}
    ]
    assert page_errors == []


def test_the_collapse_call_works_like_the_button(page, page_errors, session):
    """Fails if groups.collapse is not registered; if it takes another path
    than the button (no event, no storage write, no edge redraw); returns
    the wrong value; fires or writes on a no-op; accepts a non-boolean, a
    plain node or a non-string id; changes anything before it throws; or if
    a later view write drops the stored collapse."""
    _serve(page, _stage(session))
    seeded = _raw(page)
    stage = "document.getElementById('g')"
    bad = [
        ("'gone', true", stage),
        ("'out', true", stage),
        ("5, true", stage),
        ("'grp', 1", stage),
        ("'grp', 'true'", stage),
        ("'grp', undefined", stage),
        ("'grp', true", "document.body"),
    ]
    for args, root in bad:
        result = _collapse(page, args, root)
        assert result["error"].startswith("pjx.graph.groups.collapse: "), args
        assert result["plain"], args
    assert not _collapsed(page)
    assert not _hidden(page, "g-m1")
    assert _events(page, "group:collapse") == []
    assert _raw(page) == seeded

    assert _collapse(page, "'grp', true") == {"value": True}
    assert _collapsed(page)
    assert _expanded(page) == "false"
    assert _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    paths = _paths(page)
    assert sorted(paths) == ["e1", "e2"]
    assert paths["e1"]["anchored"]
    assert _events(page, "group:collapse") == [
        {
            "type": "group:collapse",
            "detail": {"group": "grp", "collapsed": True},
            "target": "g",
            "cancelable": False,
        }
    ]
    assert _record(page) == {"view": IDENTITY_VIEW, "collapsed": ["grp"]}
    written = _raw(page)

    assert _collapse(page, "'grp', true") == {"value": False}
    assert len(_events(page, "group:collapse")) == 1
    assert _raw(page) == written

    _call(page, "zoomBy", -1)
    record = _record(page)
    assert record["view"] != IDENTITY_VIEW
    assert record["collapsed"] == ["grp"]

    assert _collapse(page, "'grp', false") == {"value": True}
    assert not _collapsed(page)
    assert _expanded(page) == "true"
    assert not _hidden(page, "g-m1")
    assert sorted(_paths(page)) == ["e1", "e2", "e3"]
    assert [e["detail"] for e in _events(page, "group:collapse")] == [
        {"group": "grp", "collapsed": True},
        {"group": "grp", "collapsed": False},
    ]
    assert _record(page)["collapsed"] == []
    assert page_errors == []


def test_the_call_collapses_a_group_without_a_button(page, page_errors, session):
    """Fails if groups.collapse needs the collapse button: a group rendered
    without collapsible has none, and its box, members and edges must
    collapse all the same."""
    _serve(page, _stage(session, group=_group(collapsible=False)))
    assert page.locator(BUTTON).count() == 0
    assert _collapse(page, "'grp', true") == {"value": True}
    assert _collapsed(page)
    assert _hidden(page, "g-m1")
    assert sorted(_paths(page)) == ["e1", "e2"]
    assert len(_events(page, "group:collapse")) == 1
    assert _record(page)["collapsed"] == ["grp"]
    assert page_errors == []


# Membership changes while a group is collapsed: no reconcile follows them.


def _set_member(page: Page, node: str, group: str | None) -> None:
    page.evaluate(
        "([node, group]) => pjx.graph.groups.setMember("
        "document.getElementById('g'), node, group)",
        [node, group],
    )


def _drag_onto(page: Page, element_id: str, target_id: str) -> None:
    """Drag a card by its title so its centre lands on target's centre."""
    card = page.locator(f"#{element_id}").bounding_box()
    target = page.locator(f"#{target_id}").bounding_box()
    assert card is not None and target is not None
    grab = page.locator(f"#{element_id} .pjx-graph__node-title").bounding_box()
    assert grab is not None
    x, y = grab["x"] + grab["width"] / 2, grab["y"] + grab["height"] / 2
    dx = target["x"] + target["width"] / 2 - (card["x"] + card["width"] / 2)
    dy = target["y"] + target["height"] / 2 - (card["y"] + card["height"] / 2)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=8)
    page.mouse.up()


def test_set_member_out_of_a_collapsed_group_shows_the_node(page, page_errors, session):
    """Fails if setMember leaves the collapse as it was: m1 would stay hidden
    and its edge e1 drawn on the box until something reconciles."""
    _serve(page, _stage(session))
    _click(page)
    _set_member(page, "m1", None)
    assert not _hidden(page, "g-m1")
    assert _hidden(page, "g-m2")
    paths = _paths(page)
    assert not paths["e1"]["anchored"]
    assert paths["e3"]["anchored"]
    assert page_errors == []


def test_set_member_into_a_collapsed_group_hides_the_node(page, page_errors, session):
    """Fails if setMember leaves the collapse as it was: out would stay shown
    and its edges drawn to it, though both ends now lie in the box."""
    _serve(page, _stage(session))
    _click(page)
    _set_member(page, "out", "grp")
    assert _hidden(page, "g-out")
    assert _paths(page) == {}
    assert page_errors == []


def test_set_member_into_an_expanded_group_keeps_the_node_shown(
    page, page_errors, session
):
    """Fails if the re-sync hides a member of a group that is not collapsed."""
    _serve(page, _stage(session))
    _set_member(page, "out", "grp")
    assert not _hidden(page, "g-out")
    assert not any(path["anchored"] for path in _paths(page).values())
    assert page_errors == []


def test_a_drop_into_a_collapsed_group_hides_the_node(page, page_errors, session):
    """Fails if a drop that joins a collapsed group leaves the node shown on
    top of the box."""
    _serve(page, _stage(session))
    _click(page)
    _drag_onto(page, "g-below", "g-grp")
    assert page.get_attribute("#g-below", "data-pjx-graph-group-member") == "grp"
    assert _hidden(page, "g-below")
    assert page_errors == []


def test_a_drop_from_another_group_into_a_collapsed_one_hides_the_node(
    page, page_errors, session
):
    """Fails if a drop that leaves one group for a collapsed one leaves the
    node shown, or its edges drawn to it instead of the box."""
    other = PJXGraphGroup(
        id="g-side", group_id="side", x=480, y=200, width=300, height=160, title="Side"
    )
    nodes = [*_nodes()[:3], _node("below", 500, 240, group="side")]
    edges = [*EDGES, {"id": "e4", "from": "below", "to": "out"}]
    groups = render(_group(), session) + render(other, session)
    layer = PJXGraphNodes(
        id="g-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    body = render(
        PJXGraph(
            id="g",
            groups=groups,
            nodes=layer,
            edges=PJXGraphEdges(id="g-edges", edges=edges),
            storage_key="flow",
        ),
        session,
    )
    _serve(page, body)
    _click(page)
    _drag_onto(page, "g-below", "g-grp")
    assert page.get_attribute("#g-below", "data-pjx-graph-group-member") == "grp"
    assert _hidden(page, "g-below")
    assert _paths(page)["e4"]["anchored"]
    assert page_errors == []


def test_a_drop_out_of_an_expanded_group_keeps_the_node_shown(
    page, page_errors, session
):
    """Fails if the re-sync after a drop hides a node that left a group."""
    _serve(page, _stage(session))
    _drag_onto(page, "g-m1", "g-below")
    assert page.get_attribute("#g-m1", "data-pjx-graph-group-member") is None
    assert not _hidden(page, "g-m1")
    assert page_errors == []


# A group the server renders without collapsible


def test_a_group_swapped_in_without_its_button_shows_expanded(
    page, page_errors, session
):
    """Fails if a collapse the user made is applied to a group the server now
    renders with collapsible=False: it would stay collapsed with no button to
    expand it. The collapse is forgotten, so it does not come back either."""
    _serve(page, _stage(session))
    _click(page)
    before = _rendered(page)
    _mutate(
        page,
        _replace("#g-grp", _html(session, _group(collapsible=False))),
        reconcile="g",
    )
    _settle(page, before)
    assert not _collapsed(page)
    assert not _hidden(page, "g-m1")
    assert not _hidden(page, "g-m2")
    assert not any(path["anchored"] for path in _paths(page).values())
    assert _record(page)["collapsed"] == []
    before = _rendered(page)
    _mutate(page, _replace("#g-grp", _html(session, _group())), reconcile="g")
    _settle(page, before)
    assert not _collapsed(page)
    assert _expanded(page) == "true"
    assert page_errors == []


@pytest.mark.parametrize("collapsible", [False, True])
def test_a_stored_collapse_applies_only_to_a_group_with_a_button(
    page, page_errors, session, collapsible
):
    """Fails if a stored collapse is applied at mount to a group with no
    button, or no longer applied to one that has it."""
    _serve(
        page,
        _stage(session, group=_group(collapsible=collapsible)),
        record={"view": IDENTITY_VIEW, "collapsed": ["grp"]},
    )
    assert _collapsed(page) is collapsible
    assert _hidden(page, "g-m1") is collapsible
    assert _record(page)["collapsed"] == (["grp"] if collapsible else [])
    assert page_errors == []


def test_a_call_keeps_a_group_without_a_button_collapsed_over_a_reconcile(
    page, page_errors, session
):
    """Fails if a reconcile expands a group the app collapsed by call: the
    group is the same element, so the app's choice holds."""
    _serve(page, _stage(session, group=_group(collapsible=False)))
    assert _collapse(page, "'grp', true") == {"value": True}
    _call(page, "reconcile")
    assert _collapsed(page)
    assert _hidden(page, "g-m1")
    assert _collapse(page, "'grp', false") == {"value": True}
    assert not _collapsed(page)
    assert not _hidden(page, "g-m1")
    assert page_errors == []


# The button only collapses


SELECTS = """() => { window.__selects = [];
    ['before-select', 'select'].forEach((name) => document.addEventListener(
        'pjx:graph:' + name, (event) => window.__selects.push([name, event.detail.id])));
}"""


def _selects(page: Page) -> list:
    return page.evaluate("() => window.__selects")


def _group_selected(page: Page) -> bool:
    classes = page.locator("#g-grp").get_attribute("class") or ""
    return "pjx-graph__node--selected" in classes.split()


@pytest.mark.parametrize("key", ["Enter", " "], ids=["enter", "space"])
def test_the_button_keys_collapse_without_selecting(page, page_errors, session, key):
    """Fails if the click a key makes on the button also selects the group,
    one way or the other."""
    _serve(page, _stage(session))
    page.evaluate(SELECTS)
    page.locator(BUTTON).focus()
    page.keyboard.press(key)
    assert _collapsed(page)
    page.keyboard.press(key)
    assert not _collapsed(page)
    assert len(_events(page, "group:collapse")) == 2
    assert _selects(page) == []
    assert not _group_selected(page)
    assert page_errors == []


def test_a_click_on_the_button_collapses_without_selecting(page, page_errors, session):
    """Fails if a press on the button also selects the group, collapsing or
    expanding; or if the rest of the tab stops selecting it."""
    _serve(page, _stage(session))
    page.evaluate(SELECTS)
    _click(page)
    assert _collapsed(page)
    _click(page)
    assert not _collapsed(page)
    assert _selects(page) == []
    assert not _group_selected(page)
    page.locator("#g-grp .pjx-graph__group-title").click()
    assert _selects(page) == [["before-select", "grp"], ["select", "grp"]]
    assert _group_selected(page)
    assert page_errors == []
