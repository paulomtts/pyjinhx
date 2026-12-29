"""Arranging a mounted stage's nodes from the app, in real chromium.

setPositions paints nodes at the world positions the app gives, carries a
group's members as a tab drag does, stores each move as a drop would and
redraws the edges once; hasSavedView tells whether the viewer has a stored
pan/zoom view. Layout, localStorage and pointer events are real, so every
stage is served from a real origin with the graph, node and group CSS
applied. Stages start from a persisted identity view unless a test says
otherwise, so a screen pixel is a world pixel. A document-level recorder
installed before the asset runs logs every graph event a placement could fire.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

import pytest
from markupsafe import Markup

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_edges import PJXGraphEdges
from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup
from pyjinhx.builtins.pjx_graph_node import PJXGraphNode
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render
from tests.browser.builtins.pjx_graph import _reconcile_helpers as rh

if TYPE_CHECKING:
    from playwright.sync_api import Page

GROUP_CSS = (rh.UI / "pjx_graph_group" / "pjx_graph_group.css").read_text(
    encoding="utf-8"
)

VIEWED = {"view": rh.IDENTITY_VIEW}

# Recorded at dispatch, from before the asset runs.
EVENTS = """window.__events = [];
['redraw', 'rendered', 'move', 'group:before-enter', 'group:enter', 'group:before-leave',
 'group:leave', 'group:resize', 'group:collapse', 'before-select', 'select',
 'deselect'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        bubbles: event.bubbles, cancelable: event.cancelable})));"""

REDRAW = {
    "type": "redraw",
    "detail": None,
    "target": "g",
    "bubbles": True,
    "cancelable": False,
}

# Painted x, y, width and height; NaN for a part the element has no value for.
BOX = """id => {
    const style = document.getElementById(id).style;
    return ['node-x', 'node-y', 'group-w', 'group-h'].map(
        (name) => parseFloat(style.getPropertyValue('--pjx-graph-' + name)));
}"""

COLLAPSE = "on => pjx.graph.groups.collapse(document.getElementById('g'), 'grp', on)"

WHOLE = "pjx.graph.setPositions: expected an object of {x, y} by node id"

EDGE = {"id": "e1", "from": "a", "to": "b", "port": "ok"}

GETITEM_THROWS = "Storage.prototype.getItem = () => { throw new Error('denied'); };"


def _entry(node_id: str) -> str:
    return f'pjx.graph.setPositions: "{node_id}" needs a finite x and y'


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _unplaced(session, node: PJXGraphNode) -> Markup:
    """node rendered with no data-x/data-y and no inline position: no server position."""
    html = str(render(node, session))
    return Markup(re.sub(r' (?:data-x|data-y|style)="[^"]*"', "", html, count=3))


def _pair() -> list[PJXGraphNode]:
    """a at (20, 40) with out-port ok, wired by EDGE to b at (400, 40)."""
    return [_node("a", 20, 40, out_ports=("ok",)), _node("b", 400, 40, in_port=True)]


def _group() -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240."""
    return PJXGraphGroup(
        id="g-grp", group_id="grp", x=40, y=80, width=400, height=240, title="Group"
    )


def _members() -> list[PJXGraphNode]:
    """m1 at (80, 120) and m2 at (200, 200), both in grp and inside its box."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]


def _stage(session, nodes, edges=(), group=None, storage_key: str = "flow") -> str:
    """Stage g under storage_key; nodes are components or markup already rendered."""
    parts = [render(n, session) if isinstance(n, PJXGraphNode) else n for n in nodes]
    layer = PJXGraphNodes(id="g-nodes", nodes_html=PJXGraphNodes.join(parts))
    extra = {} if group is None else {"groups": group}
    graph = PJXGraph(
        id="g",
        nodes=layer,
        edges=PJXGraphEdges(id="g-edges", edges=list(edges)),
        storage_key=storage_key,
        **extra,
    )
    return render(graph, session)


def _serve(
    page: Page,
    body: str,
    record: dict | None = VIEWED,
    init: str = "",
    css: str = "",
) -> None:
    """Seed record (nothing when None), run init, record graph events, load body.

    Events of the mount are forgotten, so a test reads only what it caused.
    """
    if record is not None:
        rh._seed(page, record)
    if init:
        page.add_init_script(init)
    page.add_init_script(EVENTS)
    asset = rh.ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{rh.CSS}{GROUP_CSS}{css}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(rh.URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(rh.URL)
    rh._wait_ready(page)
    # A ResizeObserver pass still due from the mount runs before events are cleared.
    rh._frames(page, 4)
    rh._forget(page)


def _set(page: Page, source: str) -> dict:
    """Call setPositions on stage g with source, a JS expression: {value} or {error}."""
    return page.evaluate(
        "() => { try { const value = pjx.graph.get(document.getElementById('g'))"
        f".setPositions({source});"
        " return {value: value === undefined ? 'undefined' : value};"
        " } catch (error) { return {error: error.message}; } }"
    )


def _place(page: Page, positions: dict) -> dict:
    return _set(page, json.dumps(positions))


def _invoke(page: Page, method: str) -> dict:
    """Call an instance method of stage g with no argument: {value} or {error}."""
    return page.evaluate(
        """method => { try {
            return {value: pjx.graph.get(document.getElementById('g'))[method]()};
        } catch (error) { return {error: error.message}; } }""",
        method,
    )


def _events(page: Page) -> list[dict]:
    return page.evaluate("() => window.__events")


def _types(page: Page) -> list[str]:
    return [e["type"] for e in _events(page)]


def _box(page: Page, element_id: str) -> list[float]:
    return page.evaluate(BOX, element_id)


# setPositions


def test_set_positions_places_stores_and_redraws_once(page, page_errors, session):
    """Fails until the instance has setPositions; also fails if it does not paint
    the node exactly, does not store it as a drop, redraws more than once, or
    fires move or rendered."""
    _serve(page, _stage(session, _pair(), edges=[EDGE]))
    before = rh._path(page, "e1")
    assert _place(page, {"b": {"x": 420.5, "y": 160.25}}) == {"value": "undefined"}
    assert rh._position(page, "g-b") == ["420.5px", "160.25px"]
    assert rh._record(page) == {
        "view": rh.IDENTITY_VIEW,
        "nodes": {"b": {"x": 420.5, "y": 160.25, "base": {"x": 400, "y": 40}}},
    }
    assert rh._path(page, "e1") != before
    assert _events(page) == [REDRAW]
    page.reload()
    rh._wait_ready(page)
    assert rh._position(page, "g-b") == ["420.5px", "160.25px"]
    assert page_errors == []


def test_set_positions_ignores_unknown_ids(page, page_errors, session):
    """Fails if an unknown id throws or is stored, or if a call that moves
    nothing still redraws."""
    _serve(page, _stage(session, _pair(), edges=[EDGE]))
    result = _place(page, {"nope": {"x": 1, "y": 2}, "a": {"x": 60, "y": 80}})
    assert result == {"value": "undefined"}
    assert rh._position(page, "g-a") == ["60px", "80px"]
    assert "nope" not in rh._record(page)["nodes"]
    assert _types(page) == ["redraw"]
    rh._forget(page)
    stored = rh._raw(page)
    assert _place(page, {"nope": {"x": 1, "y": 2}}) == {"value": "undefined"}
    assert _set(page, "{}") == {"value": "undefined"}
    assert rh._raw(page) == stored
    assert _events(page) == []
    assert page_errors == []


def test_set_positions_moves_a_group_with_its_members(page, page_errors, session):
    """Fails if setPositions does not carry a group's members, carries them by
    anything but the group's own distance, stores them without their bases, or
    moves a member that has no server position."""
    loose = _unplaced(session, _node("m3", 300, 150, group="grp"))
    _serve(page, _stage(session, [*_members(), loose], group=_group()))
    unmoved = rh._position(page, "g-m3")
    assert _place(page, {"grp": {"x": 100, "y": 130}}) == {"value": "undefined"}
    assert rh._position(page, "g-grp") == ["100px", "130px"]
    assert rh._position(page, "g-m1") == ["140px", "170px"]
    assert rh._position(page, "g-m2") == ["260px", "250px"]
    assert rh._position(page, "g-m3") == unmoved
    assert rh._record(page)["nodes"] == {
        "grp": {"x": 100, "y": 130, "base": {"x": 40, "y": 80}},
        "m1": {"x": 140, "y": 170, "base": {"x": 80, "y": 120}},
        "m2": {"x": 260, "y": 250, "base": {"x": 200, "y": 200}},
    }
    assert _types(page) == ["redraw"]
    assert page_errors == []


def test_a_member_named_in_the_same_call_keeps_its_own_position(
    page, page_errors, session
):
    """Fails if carrying overwrites a member's own entry, which a member listed
    before its group exposes."""
    _serve(page, _stage(session, _members(), group=_group()))
    positions = {"m1": {"x": 500, "y": 500}, "grp": {"x": 100, "y": 130}}
    assert _place(page, positions) == {"value": "undefined"}
    assert rh._position(page, "g-m1") == ["500px", "500px"]
    assert rh._position(page, "g-m2") == ["260px", "250px"]
    assert rh._record(page)["nodes"]["m1"] == {
        "x": 500,
        "y": 500,
        "base": {"x": 80, "y": 120},
    }
    assert page_errors == []


def test_a_member_set_alone_does_not_change_its_group(page, page_errors, session):
    """Fails if setPositions judges membership (a group:* event or a changed
    member attribute) or grows the group around the moved member."""
    _serve(page, _stage(session, _members(), group=_group()))
    box = _box(page, "g-grp")
    assert _place(page, {"m1": {"x": 900, "y": 700}}) == {"value": "undefined"}
    assert rh._position(page, "g-m1") == ["900px", "700px"]
    assert _types(page) == ["redraw"]
    member = page.get_attribute("#g-m1", "data-pjx-graph-group-member")
    assert member == "grp"
    assert _box(page, "g-grp") == box
    assert page_errors == []


def test_set_positions_keeps_a_focused_group_focused(page, page_errors, session):
    """Fails if placing steals focus, or if the next arrow-key move starts from
    a stale position instead of the set one."""
    _serve(page, _stage(session, _members(), group=_group()))
    page.locator("#g-grp").focus()
    assert _place(page, {"grp": {"x": 100, "y": 130}}) == {"value": "undefined"}
    assert page.evaluate("() => document.activeElement.id") == "g-grp"
    page.keyboard.press("ArrowRight")
    assert rh._position(page, "g-grp") == ["110px", "130px"]
    assert rh._position(page, "g-m1") == ["150px", "170px"]
    assert page_errors == []


def test_set_positions_keeps_a_resized_groups_size(page, page_errors, session):
    """Fails if setPositions drops a resized group's stored size."""
    resized = {"x": 60, "y": 100, "w": 500, "h": 300, "base": {"x": 40, "y": 80}}
    record = {"view": rh.IDENTITY_VIEW, "nodes": {"grp": resized}}
    _serve(page, _stage(session, _members(), group=_group()), record=record)
    assert _place(page, {"grp": {"x": 100, "y": 130}}) == {"value": "undefined"}
    assert rh._record(page)["nodes"]["grp"] == {
        "x": 100,
        "y": 130,
        "w": 500,
        "h": 300,
        "base": {"x": 40, "y": 80},
    }
    assert page_errors == []


def test_set_positions_without_a_storage_key_stores_nothing(page, page_errors, session):
    """Fails if storing is not guarded by the storage key, or the move is skipped."""
    _serve(page, _stage(session, _pair(), edges=[EDGE], storage_key=""), record=None)
    assert _place(page, {"b": {"x": 420, "y": 160}}) == {"value": "undefined"}
    assert rh._position(page, "g-b") == ["420px", "160px"]
    assert _types(page) == ["redraw"]
    keys = page.evaluate(
        "() => Object.keys(localStorage).filter((key) => key.startsWith('pjx-graph:'))"
    )
    assert keys == []
    assert page_errors == []


def test_a_node_without_a_server_position_moves_but_is_not_stored(
    page, page_errors, session
):
    """Fails if a node with no data-x/data-y is skipped, or stored without a base."""
    loose = _unplaced(session, _node("loose", 300, 150))
    _serve(page, _stage(session, [_node("a", 20, 40), loose]))
    assert _place(page, {"loose": {"x": 310, "y": 200}}) == {"value": "undefined"}
    assert rh._position(page, "g-loose") == ["310px", "200px"]
    assert "loose" not in rh._record(page).get("nodes", {})
    assert _types(page) == ["redraw"]
    assert page_errors == []


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("null", WHOLE),
        ("[]", WHOLE),
        ("'a'", WHOLE),
        ("42", WHOLE),
        ("undefined", WHOLE),
        ("{a: {x: 5, y: 5}, b: null}", _entry("b")),
        ("{a: {x: 5, y: 5}, b: {x: NaN, y: 0}}", _entry("b")),
        ("{a: {x: 5, y: 5}, b: {x: 0, y: '10'}}", _entry("b")),
        ("{a: {x: 5, y: 5}, b: {x: 0}}", _entry("b")),
        ("{a: {x: 5, y: 5}, nope: {x: Infinity, y: 0}}", _entry("nope")),
    ],
    ids=[
        "null",
        "array",
        "string",
        "number",
        "undefined",
        "entry-null",
        "x-nan",
        "y-string",
        "y-missing",
        "unknown-id-infinite",
    ],
)
def test_set_positions_rejects_bad_input(page, page_errors, session, source, message):
    """Fails if validation is missing, its message is wrong, or a valid entry
    listed before the bad one is applied before validation ends."""
    _serve(page, _stage(session, _pair(), edges=[EDGE]))
    stored = rh._raw(page)
    assert _set(page, source) == {"error": message}
    assert rh._position(page, "g-a") == ["20px", "40px"]
    assert _events(page) == []
    assert rh._raw(page) == stored
    assert page_errors == []


# Review focus


def test_a_drag_held_over_a_set_node_wins_on_its_drop(page, page_errors, session):
    """Fails if setPositions waits for a held drag, or if the drop stores the set
    position instead of where the user's hand left the node."""
    _serve(page, _stage(session, _pair(), edges=[EDGE]))
    x, y = rh._center(page, rh._title("g-b"))
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=6)
    assert _place(page, {"b": {"x": 0, "y": 0}}) == {"value": "undefined"}
    assert rh._position(page, "g-b") == ["0px", "0px"]
    page.mouse.move(x + 70, y + 40, steps=2)
    page.mouse.up()
    assert rh._position(page, "g-b") == ["470px", "80px"]
    assert rh._record(page)["nodes"]["b"] == {
        "x": 470,
        "y": 80,
        "base": {"x": 400, "y": 40},
    }
    assert page_errors == []


def test_a_collapsed_group_carries_its_hidden_members(page, page_errors, session):
    """Fails if carrying skips the members a collapsed group hides, so they show
    in the wrong place once it expands."""
    _serve(page, _stage(session, _members(), group=_group()))
    page.evaluate(COLLAPSE, True)
    assert _place(page, {"grp": {"x": 100, "y": 130}}) == {"value": "undefined"}
    page.evaluate(COLLAPSE, False)
    assert rh._position(page, "g-m1") == ["140px", "170px"]
    assert rh._position(page, "g-m2") == ["260px", "250px"]
    assert page_errors == []


def test_a_nested_stages_node_is_unknown_to_the_outer_stage(page, page_errors, session):
    """Fails if the outer stage finds a node by id anywhere in its viewport:
    the nested stage's node "a" comes first in document order."""
    inner = rh._stage(
        session, [rh._node("a", 10, 10, "in")], "in", edges=[], storage_key="inner"
    )
    rh._seed(page, VIEWED, key="pjx-graph:inner")
    css = (
        "#g-host { width: 700px; } #in { width: 600px; }"
        " #in > .pjx-graph__canvas { min-height: 0; height: 200px; }"
    )
    nodes = [_node("host", 20, 20, icon=Markup(inner)), _node("a", 20, 400)]
    _serve(page, _stage(session, nodes), css=css)
    nested = rh._position(page, "in-a")
    assert _place(page, {"a": {"x": 60, "y": 420}}) == {"value": "undefined"}
    assert rh._position(page, "g-a") == ["60px", "420px"]
    assert rh._position(page, "in-a") == nested
    assert [e["target"] for e in _events(page)] == ["g"]
    assert page_errors == []


@pytest.mark.parametrize(
    ("key", "expected"),
    [("flow", ["420px", "160px"]), ("", ["400px", "40px"])],
    ids=["stored", "unstored"],
)
def test_a_swap_keeps_a_stored_placement_and_drops_an_unstored_one(
    page, page_errors, session, key, expected
):
    """Fails if a placement is not stored as a drop (with a key it must survive
    the node being replaced by the same server markup), or if it outlives the
    element without a key."""
    _serve(page, _stage(session, _pair(), edges=[EDGE], storage_key=key))
    assert _place(page, {"b": {"x": 420, "y": 160}}) == {"value": "undefined"}
    html = str(render(_node("b", 400, 40, in_port=True), session))
    rh._mutate(page, rh._replace("#g-b", html), reconcile="g")
    assert rh._position(page, "g-b") == expected
    assert page_errors == []


def test_an_id_named_like_an_object_member_is_a_plain_id(page, page_errors, session):
    """Fails if ids are looked up through the map's prototype: an empty call would
    then find Object.prototype.constructor for the node "constructor"."""
    _serve(page, _stage(session, [_node("constructor", 20, 40), _node("b", 400, 40)]))
    assert _set(page, "{}") == {"value": "undefined"}
    assert rh._position(page, "g-constructor") == ["20px", "40px"]
    assert _events(page) == []
    result = _place(page, {"constructor": {"x": 60, "y": 80}})
    assert result == {"value": "undefined"}
    assert rh._position(page, "g-constructor") == ["60px", "80px"]
    assert rh._record(page)["nodes"]["constructor"] == {
        "x": 60,
        "y": 80,
        "base": {"x": 20, "y": 40},
    }
    assert page_errors == []


# hasSavedView


@pytest.mark.parametrize(
    ("key", "record", "init", "expected"),
    [
        ("", VIEWED, "", False),
        ("flow", None, "", False),
        ("flow", {"view": {"x": 10, "y": 20, "k": 1.5}}, "", True),
        ("flow", {"view": {"x": 0, "y": 0, "k": 0}}, "", False),
        (
            "flow",
            {"nodes": {"a": {"x": 60, "y": 80, "base": {"x": 20, "y": 40}}}},
            "",
            False,
        ),
        ("flow", VIEWED, GETITEM_THROWS, False),
    ],
    ids=[
        "no-key",
        "no-record",
        "usable-view",
        "zero-scale",
        "only-nodes",
        "storage-throws",
    ],
)
def test_has_saved_view_reads_the_stored_view(
    page, page_errors, session, key, record, init, expected
):
    """Fails until the instance has hasSavedView; also fails if it ignores the
    storage key, accepts a record without a usable view, or throws on a broken
    store."""
    body = _stage(session, _pair(), edges=[EDGE], storage_key=key)
    _serve(page, body, record=record, init=init)
    assert _invoke(page, "hasSavedView") == {"value": expected}
    assert page_errors == []


def test_has_saved_view_turns_true_after_a_pan(page, page_errors, session):
    """Fails if hasSavedView reports only what the mount found, not the view the
    engine saves when a pan ends."""
    _serve(page, _stage(session, [_node("a", 20, 40)]), record={"nodes": {}})
    assert _invoke(page, "hasSavedView") == {"value": False}
    box = page.locator("#g > .pjx-graph__canvas").bounding_box()
    assert box is not None
    # Just inside the bottom-left corner: empty canvas, clear of the node and controls.
    x, y = round(box["x"] + 20), round(box["y"] + box["height"] - 20)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=4)
    page.mouse.up()
    assert _invoke(page, "hasSavedView") == {"value": True}
    assert page_errors == []


def test_a_group_with_no_position_of_its_own_leaves_its_members_alone(
    page, page_errors, session
):
    """Fails when members are carried by a distance that is not a number: each
    would be placed at NaNpx."""
    group = Markup(
        '<div id="g-grp" class="pjx-graph__group" data-node-id="grp"'
        " data-pjx-graph-group></div>"
    )
    _serve(page, _stage(session, _members(), group=group))
    before = page.evaluate(
        "() => ['g-m1', 'g-m2'].map(id => document.getElementById(id).style.cssText)"
    )

    _set(page, "{grp: {x: 100, y: 100}}")

    assert (
        page.evaluate(
            "() => ['g-m1', 'g-m2'].map(id => document.getElementById(id).style.cssText)"
        )
        == before
    )
    assert page_errors == []
