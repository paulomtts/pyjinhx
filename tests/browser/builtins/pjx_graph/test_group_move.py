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

import pytest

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


# The tab drags the group and its members


def test_dragging_the_tab_moves_the_group_and_its_members(page, page_errors, session):
    """Fails if a member is not moved, if more than one move fires, if the
    group is not first in moves, or if an element's override is missing."""
    _serve(page, _stage(session))
    _drag(page, _center(page, TAB))
    assert _position(page, "g-grp") == ["100px", "120px"]
    assert _position(page, "g-m1") == ["140px", "160px"]
    assert _position(page, "g-m2") == ["260px", "240px"]
    assert _events(page, "move") == [
        _move([("grp", 100, 120), ("m1", 140, 160), ("m2", 260, 240)])
    ]
    assert _record(page)["nodes"] == {
        "grp": {"x": 100, "y": 120, "base": {"x": 40, "y": 80}},
        "m1": {"x": 140, "y": 160, "base": {"x": 80, "y": 120}},
        "m2": {"x": 260, "y": 240, "base": {"x": 200, "y": 200}},
    }
    assert page_errors == []


def test_a_press_on_the_group_body_does_not_drag_the_group(page, page_errors, session):
    """Fails if a press anywhere in the group's box but its tab drags the group."""
    _serve(page, _stage(session))
    box = page.locator("#g-grp").bounding_box()
    assert box is not None
    # Bottom left of the box: no member, port or resize handle is there.
    _drag(page, (round(box["x"] + 20), round(box["y"] + box["height"] - 20)))
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _events(page, "move") == []
    assert page_errors == []


def test_a_member_dragged_alone_moves_only_itself(page, page_errors, session):
    """Fails if dragging a member card carries its group or the other members."""
    _serve(page, _stage(session))
    _drag(page, _center(page, _title("g-m1")))
    assert _position(page, "g-m1") == ["140px", "160px"]
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _position(page, "g-m2") == ["200px", "200px"]
    assert _events(page, "move") == [_move([("m1", 140, 160)])]
    assert set(_record(page)["nodes"]) == {"m1"}
    assert page_errors == []


def test_a_cancelled_pointer_puts_the_group_and_its_members_back(
    page, page_errors, session
):
    """Fails if pointercancel leaves any element moved, stores a drop or fires move."""
    _serve(page, _stage(session))
    _press(page, _center(page, TAB))
    assert _position(page, "g-m2") == ["260px", "240px"]
    page.evaluate(
        "() => window.dispatchEvent(new PointerEvent('pointercancel',"
        " { pointerId: 1, bubbles: true }))"
    )
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _position(page, "g-m2") == ["200px", "200px"]
    page.mouse.up()
    assert _events(page, "move") == []
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


# Edge inputs


def test_a_zoomed_stage_moves_every_element_by_the_delta_over_the_scale(
    page, page_errors, session
):
    """Fails if a member moves by the raw pointer delta, or by a differently rounded one."""
    _serve(page, _stage(session), record={"view": {"x": 0, "y": 0, "k": 2}})
    _drag(page, _center(page, TAB), dx=61, dy=41)
    # 61 / 2 and 41 / 2 round to 31 and 21, once, for every element.
    assert _events(page, "move") == [
        _move([("grp", 71, 101), ("m1", 111, 141), ("m2", 231, 221)])
    ]
    assert _position(page, "g-m2") == ["231px", "221px"]
    assert page_errors == []


def test_a_group_with_no_members_moves_alone(page, page_errors, session):
    """Fails if a group with no members fires no move or puts anything else in moves."""
    _serve(page, _stage(session, nodes=[_node("n1", 600, 100)]))
    _drag(page, _center(page, TAB))
    assert _events(page, "move") == [_move([("grp", 100, 120)])]
    assert _position(page, "g-n1") == ["600px", "100px"]
    assert page_errors == []


def test_a_member_without_a_server_position_stays_and_is_not_reported(
    page, page_errors, session
):
    """Fails if a member with no data-x is moved, stored or put in moves."""
    _serve(page, _stage(session))
    _unset(page, "g-m2", "data-x")
    _drag(page, _center(page, TAB))
    assert _position(page, "g-m2") == ["200px", "200px"]
    assert _events(page, "move") == [_move([("grp", 100, 120), ("m1", 140, 160)])]
    assert set(_record(page)["nodes"]) == {"grp", "m1"}
    assert page_errors == []


def test_a_group_without_a_server_position_does_not_drag(page, page_errors, session):
    """Fails if a tab press drags a group that has no data-y."""
    _serve(page, _stage(session))
    _unset(page, "g-grp", "data-y")
    _drag(page, _center(page, TAB))
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _events(page, "move") == []
    assert page_errors == []


def test_an_unkeyed_stage_moves_the_group_and_stores_nothing(
    page, page_errors, session
):
    """Fails if a stage with no storage key stores a drop or leaves a member behind."""
    _serve(page, _stage(session, storage_key=""))
    _drag(page, _center(page, TAB))
    # An unkeyed stage fits itself on mount, so the shift depends on the fit.
    (event,) = _events(page, "move")
    grp, m1, m2 = event["detail"]["moves"]
    assert [grp["id"], m1["id"], m2["id"]] == ["grp", "m1", "m2"]
    shift = (grp["x"] - 40, grp["y"] - 80)
    assert shift != (0, 0)
    assert (m1["x"] - 80, m1["y"] - 120) == shift
    assert _position(page, "g-m1") == [f"{m1['x']}px", f"{m1['y']}px"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


def test_a_zoomed_stage_rounds_the_shift_once_not_each_position(
    page, page_errors, session
):
    """Fails if each element's position is rounded on its own instead of the
    shift being rounded once: a member at a fractional start would land on a
    whole pixel and drift from its group."""
    nodes = [_node("m1", 80.5, 120.5, group="grp")]
    _serve(
        page, _stage(session, nodes=nodes), record={"view": {"x": 0, "y": 0, "k": 2}}
    )
    _drag(page, _center(page, TAB), dx=61, dy=41)
    # The shift is round(61 / 2), round(41 / 2) = (31, 21) for every element.
    assert _events(page, "move") == [_move([("grp", 71, 101), ("m1", 111.5, 141.5)])]
    assert _position(page, "g-m1") == ["111.5px", "141.5px"]
    assert page_errors == []


def test_a_group_at_a_fractional_position_drops_on_whole_pixels(
    page, page_errors, session
):
    """Fails if the group keeps the fraction of its data-x/y after a drop, or
    if its members stop moving by the same distance as the group."""
    group = PJXGraphGroup(
        id="g-grp", group_id="grp", x=40.4, y=80.6, width=400, height=240, title="G"
    )
    _serve(page, _stage(session, group=group))
    _drag(page, _center(page, TAB), dx=38, dy=23)
    # The group lands on round(78.4), round(103.6); the members move by that
    # same (37.6, 23.4).
    (event,) = _events(page, "move")
    moves = event["detail"]["moves"]
    assert [(m["id"], m["x"], m["y"]) for m in moves] == [
        ("grp", 78, 104),
        ("m1", pytest.approx(117.6), pytest.approx(143.4)),
        ("m2", pytest.approx(237.6), pytest.approx(223.4)),
    ]
    assert _position(page, "g-grp") == ["78px", "104px"]
    assert page_errors == []


# The empty area of the box pans


def _empty_point(page: Page) -> tuple[int, int]:
    """Bottom left of grp's box: no member, tab, port or resize handle is there."""
    box = page.locator("#g-grp").bounding_box()
    assert box is not None
    return round(box["x"] + 20), round(box["y"] + box["height"] - 20)


def _transform(page: Page) -> str:
    return page.evaluate(
        "() => document.querySelector("
        "'#g > .pjx-graph__canvas > .pjx-graph__viewport').style.transform"
    )


def test_dragging_the_empty_area_pans_and_moves_nothing(page, page_errors, session):
    """Fails if the group body takes pointer events again, or if the pan
    filter does not accept a press on the group's own box."""
    _serve(page, _stage(session))
    _drag(page, _empty_point(page))
    assert _transform(page) == "translate(60px, 40px) scale(1)"
    # Saved on release, and no node override is stored.
    assert _record(page) == {"view": {"x": 60, "y": 40, "k": 1}}
    assert _position(page, "g-grp") == ["40px", "80px"]
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _position(page, "g-m2") == ["200px", "200px"]
    assert _events(page, "move") == []
    assert _events(page, "before-select", "select", "deselect") == []
    assert page_errors == []


def test_a_click_on_the_empty_area_selects_the_group(page, page_errors, session):
    """Fails if a click on the group's box stops selecting it as a node, or if
    the background judgement is widened to the group (the click would deselect)."""
    _serve(page, _stage(session))
    page.mouse.click(*_empty_point(page))
    events = _events(page, "before-select", "select", "deselect")
    assert [(e["type"], e["detail"]) for e in events] == [
        ("before-select", {"id": "grp"}),
        ("select", {"id": "grp"}),
    ]
    classes = page.locator("#g-grp").get_attribute("class") or ""
    assert "pjx-graph__node--selected" in classes.split()
    assert _transform(page) == "translate(0px, 0px) scale(1)"
    assert page_errors == []
