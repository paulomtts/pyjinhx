"""Resizing a group by its handle, in real chromium.

The handle at a group's bottom-right corner drags that corner: the top-left
stays, the size never goes below the group's minimum nor below the box that
holds its members, and the release fires one group:resize event and stores
the box beside the drop override. The gesture is real pointer events over
laid-out boxes, scaled by d3-zoom's transform, and the box is stored in real
localStorage, so every stage is served from a real origin with the graph,
node and group CSS applied. Stages start from a persisted identity view
unless a test says otherwise, so a pointer pixel is a world pixel.
"""

from __future__ import annotations

import json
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

# Recorded at dispatch, from before the asset runs.
EVENTS = """window.__events = [];
['move', 'before-select', 'select', 'deselect', 'group:resize', 'rendered'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));"""

# Painted x, y, width and height; NaN for a part the element has no value for.
BOX = """id => {
    const style = document.getElementById(id).style;
    return ['node-x', 'node-y', 'group-w', 'group-h'].map(
        (name) => parseFloat(style.getPropertyValue('--pjx-graph-' + name)));
}"""

# [left, top, right, bottom] around the elements: painted position plus laid-out size.
MEMBERS = """ids => {
    const boxes = ids.map((id) => {
        const el = document.getElementById(id);
        const x = parseFloat(el.style.getPropertyValue('--pjx-graph-node-x'));
        const y = parseFloat(el.style.getPropertyValue('--pjx-graph-node-y'));
        return [x, y, x + el.offsetWidth, y + el.offsetHeight];
    });
    return [Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])),
            Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3]))];
}"""

GROUPS = (
    """([fn, args]) => pjx.graph.groups[fn](document.getElementById('g'), ...args)"""
)

HANDLE = "#g-grp [data-pjx-graph-group-resize]"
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
    """Seed record once (an identity view by default), record graph events, load body."""
    rh._seed(page, {"view": IDENTITY_VIEW} if record is None else record)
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


def _events(page: Page, *kinds: str) -> list[dict]:
    events = page.evaluate("() => window.__events")
    return [e for e in events if not kinds or e["type"] in kinds]


def _box(page: Page, element_id: str) -> list[float]:
    return page.evaluate(BOX, element_id)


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


def _transform(page: Page) -> str:
    return page.evaluate(
        "() => document.querySelector("
        "'#g > .pjx-graph__canvas > .pjx-graph__viewport').style.transform"
    )


def _groups(page: Page, fn: str, *args):
    """Call pjx.graph.groups[fn] on stage g with args; return what it returned."""
    return page.evaluate(GROUPS, [fn, list(args)])


def _resize(width: float, height: float) -> dict:
    return {
        "type": "group:resize",
        "detail": {"group": "grp", "width": width, "height": height},
        "target": "g",
        "cancelable": False,
    }


# The pin a growth writes on a group; "" while its ports sit at half its height.
PIN = """() => document.getElementById('g-grp').style
    .getPropertyValue('--pjx-graph-group-port-y')"""


def _pin(page: Page) -> str:
    return page.evaluate(PIN)


def _union(box: list[float], members: list[float]) -> list[float]:
    """[x, y, w, h] of the box that holds box ([x, y, w, h]) and members ([l, t, r, b])."""
    x, y, w, h = box
    left, top = min(x, members[0]), min(y, members[1])
    right, bottom = max(x + w, members[2]), max(y + h, members[3])
    return [left, top, right - left, bottom - top]


# The handle resizes the group


def test_the_handle_resizes_and_fires_one_resize_event(page, page_errors, session):
    """Fails if the handle starts a group drag, pans or selects, if the resize
    fires per move or not at all, or if the release stores no size."""
    _serve(page, _stage(session))
    _drag(page, _center(page, HANDLE))
    assert _box(page, "g-grp") == [40, 80, 460, 280]
    assert _box(page, "g-m1")[:2] == [80, 120]
    assert _box(page, "g-m2")[:2] == [200, 200]
    assert _events(page, "group:resize") == [_resize(460, 280)]
    assert _events(page, "move", "before-select", "select", "deselect") == []
    assert _transform(page) == "translate(0px, 0px) scale(1)"
    assert _record(page)["nodes"] == {
        "grp": {"x": 40, "y": 80, "w": 460, "h": 280, "base": {"x": 40, "y": 80}}
    }
    assert page_errors == []


@pytest.mark.parametrize("members", [False, True], ids=["minimum", "members-box"])
def test_resize_stops_at_the_minimum_and_at_the_members_box(
    page, page_errors, session, members
):
    """Fails if the minimum-size clamp or the members'-box clamp is removed."""
    if members:
        # Two members: the box stops at the members' right and bottom.
        _serve(page, _stage(session))
        _, _, right, bottom = page.evaluate(MEMBERS, ["g-m1", "g-m2"])
        expected = [40, 80, right - 40, bottom - 80]
    else:
        # No members: only min_width and min_height bound the box.
        group = _group(min_width=200, min_height=120)
        _serve(page, _stage(session, nodes=[_node("n1", 600, 100)], group=group))
        expected = [40, 80, 200, 120]
    _drag(page, _center(page, HANDLE), dx=-380, dy=-300)
    assert _box(page, "g-grp") == expected
    assert page_errors == []


def test_the_handle_is_scaled_by_zoom(page, page_errors, session):
    """Fails if the pointer delta is not divided by the zoom scale."""
    _serve(page, _stage(session), record={"view": {"x": -400, "y": -400, "k": 2}})
    _drag(page, _center(page, HANDLE))
    assert _box(page, "g-grp") == [40, 80, 430, 260]
    assert _events(page, "group:resize") == [_resize(430, 260)]
    assert page_errors == []


def test_a_short_press_or_a_cancel_changes_nothing(page, page_errors, session):
    """Fails if the slop, the revert on pointercancel or the click swallow is
    removed: the 3 px press would select the group."""
    _serve(page, _stage(session))
    _drag(page, _center(page, HANDLE), dx=3, dy=0)
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    _press(page, _center(page, HANDLE))
    assert _box(page, "g-grp") == [40, 80, 460, 280]
    page.evaluate(
        "() => window.dispatchEvent(new PointerEvent('pointercancel',"
        " { pointerId: 1, bubbles: true }))"
    )
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    page.mouse.up()
    assert _events(page, "group:resize", "before-select", "select") == []
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


def test_resize_without_a_storage_key_fires_and_stores_nothing(
    page, page_errors, session
):
    """Fails if storing the box is not guarded by the storage key."""
    _serve(page, _stage(session, storage_key=""))
    _drag(page, _center(page, HANDLE))
    # An unkeyed stage fits itself on mount, so the growth depends on the fit.
    (event,) = _events(page, "group:resize")
    _, _, width, height = _box(page, "g-grp")
    assert event["detail"] == {"group": "grp", "width": width, "height": height}
    assert width > 400
    assert height > 240
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page.evaluate("() => localStorage.length") == 1
    assert page_errors == []


# Review focus


def test_a_resize_press_leaves_the_selection_alone(page, page_errors, session):
    """Fails if the click after a resize is not swallowed: it would select
    the group again or, released over the canvas, deselect it."""
    _serve(page, _stage(session))
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).select('grp')")
    page.evaluate("() => { window.__events = []; }")
    _drag(page, _center(page, HANDLE))
    _drag(page, _center(page, HANDLE), dx=2, dy=0)
    assert _events(page, "before-select", "select", "deselect") == []
    classes = page.locator("#g-grp").get_attribute("class") or ""
    assert "pjx-graph__node--selected" in classes.split()
    assert page_errors == []


def test_members_above_or_left_bound_only_the_right_and_bottom(
    page, page_errors, session
):
    """Fails if the clamp uses a member's left or top, or if the resize moves
    the group's top-left."""
    _serve(page, _stage(session, nodes=[_node("m0", 60, 100, group="grp")]))
    # A drag runs no reconcile, so the group keeps its box while m0 pokes out.
    _drag(page, _center(page, rh._title("g-m0")), dx=-30, dy=-30)
    assert _box(page, "g-m0")[:2] == [30, 70]
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    _, _, right, bottom = page.evaluate(MEMBERS, ["g-m0"])
    # Read while held: the release's reconcile grows the group to hold m0.
    _press(page, _center(page, HANDLE), dx=-380, dy=-300)
    assert _box(page, "g-grp") == [40, 80, max(160, right - 40), max(96, bottom - 80)]
    page.mouse.up()
    assert page_errors == []


def test_a_member_swapped_mid_resize_waits_for_the_release(page, page_errors, session):
    """Fails if the resize is not bracketed as a gesture: the swap's reconcile
    would run under the pointer, or never run after the release."""
    _serve(page, _stage(session))
    before = len(_events(page, "rendered"))
    _press(page, _center(page, HANDLE))
    rh._mutate(
        page,
        rh._replace("#g-m2", rh._html(session, _node("m2", 200, 200, group="grp"))),
        reconcile="g",
    )
    rh._frames(page, 4)
    assert len(_events(page, "rendered")) == before
    page.mouse.up()
    rh._settle(page, before)
    assert _box(page, "g-grp") == [40, 80, 460, 280]
    assert _events(page, "group:resize") == [_resize(460, 280)]
    assert _box(page, "g-m2")[:2] == [200, 200]
    count = page.evaluate("() => document.querySelectorAll('#g-m2').length")
    assert count == 1
    assert page_errors == []


# The stored size


@pytest.mark.parametrize(
    ("stored", "box", "kept"),
    [
        (
            {"x": 40, "y": 80, "w": 500, "h": 300, "base": {"x": 40, "y": 80}},
            [40, 80, 500, 300],
            True,
        ),
        (
            {"x": 40, "y": 80, "w": 500, "h": 300, "base": {"x": 0, "y": 0}},
            [40, 80, 400, 240],
            False,
        ),
        (
            {"x": 60, "y": 100, "w": "x", "h": 300, "base": {"x": 40, "y": 80}},
            [60, 100, 400, 240],
            True,
        ),
        (
            {"x": 60, "y": 100, "base": {"x": 40, "y": 80}},
            [60, 100, 400, 240],
            True,
        ),
    ],
    ids=["applied", "stale-base", "non-finite-width", "older-record"],
)
def test_a_stored_size_is_applied_on_load_and_dropped_with_a_stale_base(
    page, page_errors, session, stored, box, kept
):
    """Fails if applying an override ignores its w and h, keeps a size whose
    base is stale, or fails on a bad or missing size instead of moving."""
    _serve(
        page, _stage(session), record={"view": IDENTITY_VIEW, "nodes": {"grp": stored}}
    )
    assert _box(page, "g-grp") == box
    assert ("grp" in _record(page)["nodes"]) is kept
    assert page_errors == []


def test_a_swapped_in_group_takes_its_stored_size(page, page_errors, session):
    """Fails if only the mount applies a stored size: a group element the app
    swaps in would show its server size."""
    _serve(page, _stage(session))
    _drag(page, _center(page, HANDLE))
    rh._mutate(page, rh._replace("#g-grp", rh._html(session, _group())), reconcile="g")
    rh._frames(page)
    assert _box(page, "g-grp") == [40, 80, 460, 280]
    assert page_errors == []


def test_a_server_move_drops_the_resized_size(page, page_errors, session):
    """Fails if placing a group leaves its painted size alone: a discarded
    override would leave the stale resized size on screen."""
    _serve(page, _stage(session))
    _drag(page, _center(page, HANDLE))
    rh._mutate(page, rh._set("#g-grp", "data-x", "50"), reconcile="g")
    rh._frames(page)
    assert _box(page, "g-grp") == [50, 80, 400, 240]
    assert "grp" not in _record(page)["nodes"]
    assert page_errors == []


def test_moving_a_resized_group_keeps_its_size(page, page_errors, session):
    """Fails if a tab drag overwrites the group's stored entry with only
    x, y and base, so a reload loses the resized size."""
    _serve(page, _stage(session))
    _drag(page, _center(page, HANDLE))
    _drag(page, _center(page, TAB))
    assert _record(page)["nodes"]["grp"] == {
        "x": 100,
        "y": 120,
        "w": 460,
        "h": 280,
        "base": {"x": 40, "y": 80},
    }
    page.reload()
    _ready(page)
    assert _box(page, "g-grp") == [100, 120, 460, 280]
    assert page_errors == []


# Fit and bounds


def test_fit_takes_padding_per_side(page, page_errors, session):
    """Fails if sides are swapped, a missing side is not 24, or a number is
    not applied to all four."""
    _serve(page, _stage(session))
    left, top, right, bottom = page.evaluate(MEMBERS, ["g-m1", "g-m2"])

    def grown(t: float, r: float, b: float, lt: float) -> dict:
        return {
            "x": left - lt,
            "y": top - t,
            "width": right - left + lt + r,
            "height": bottom - top + t + b,
        }

    padding = {"left": 86, "right": 146, "top": 64, "bottom": 40}
    expected = grown(64, 146, 40, 86)
    assert _groups(page, "fit", "grp", padding) == expected
    assert _groups(page, "bounds", "grp") == expected
    assert _events(page, "group:resize") == [
        _resize(expected["width"], expected["height"])
    ]
    assert _events(page, "move") == []
    assert _record(page)["nodes"]["grp"] == {
        "x": expected["x"],
        "y": expected["y"],
        "w": expected["width"],
        "h": expected["height"],
        "base": {"x": 40, "y": 80},
    }
    assert _box(page, "g-m1")[:2] == [80, 120]
    assert _box(page, "g-m2")[:2] == [200, 200]
    assert _groups(page, "fit", "grp", 10) == grown(10, 10, 10, 10)
    assert _groups(page, "fit", "grp", {"left": 0}) == grown(24, 24, 24, 0)
    assert page_errors == []


def test_fit_on_a_group_without_members_changes_nothing(page, page_errors, session):
    """Fails if a group with no members collapses to its padding, fires
    group:resize or stores anything."""
    _serve(page, _stage(session, nodes=[_node("n1", 600, 100)]))
    box = {"x": 40, "y": 80, "width": 400, "height": 240}
    assert _groups(page, "fit", "grp", 8) == box
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert _events(page, "group:resize") == []
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


THROWN = """call => {
    const root = document.getElementById('g');
    try {
        new Function('root', call)(root);
    } catch (error) {
        return error.message;
    }
    return null;
}"""


@pytest.mark.parametrize(
    ("fn", "call"),
    [
        ("bounds", "pjx.graph.groups.bounds(document.body, 'grp')"),
        ("fit", "pjx.graph.groups.fit(document.body, 'grp')"),
        ("bounds", "pjx.graph.groups.bounds(root, 7)"),
        ("fit", "pjx.graph.groups.fit(root, 7)"),
        ("bounds", "pjx.graph.groups.bounds(root, 'nope')"),
        ("fit", "pjx.graph.groups.fit(root, 'nope')"),
        ("bounds", "pjx.graph.groups.bounds(root, 'm1')"),
        ("fit", "pjx.graph.groups.fit(root, 'm1')"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', null)"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', '8')"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', [8])"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', -1)"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', {top: -1})"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', {left: NaN})"),
        ("fit", "pjx.graph.groups.fit(root, 'grp', Infinity)"),
    ],
)
def test_fit_and_bounds_reject_bad_arguments(page, page_errors, session, fn, call):
    """Fails if any root, group id or padding check is removed, or if a
    rejected call changes the group first."""
    _serve(page, _stage(session))
    message = page.evaluate(THROWN, call)
    assert message is not None
    assert message.startswith(f"pjx.graph.groups.{fn}:")
    if "document.body" in call:
        assert message == (
            f"pjx.graph.groups.{fn}: expected a mounted [data-pjx-graph] stage"
        )
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert _events(page, "group:resize") == []
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


def test_fit_ignores_the_minimum(page, page_errors, session):
    """Fails if fit clamps the box to min_width or min_height."""
    _serve(page, _stage(session, nodes=[_node("m1", 80, 120, group="grp")]))
    left, top, right, bottom = page.evaluate(MEMBERS, ["g-m1"])
    assert bottom - top < 96
    box = {"x": left, "y": top, "width": right - left, "height": bottom - top}
    assert _groups(page, "fit", "grp", 0) == box
    assert _box(page, "g-grp") == [left, top, right - left, bottom - top]
    assert page_errors == []


def test_bounds_reads_the_painted_box(page, page_errors, session):
    """Fails if bounds reads the server's data-x/y/w/h instead of the box
    the user sees."""
    stored = {"x": 60, "y": 100, "w": 500, "h": 300, "base": {"x": 40, "y": 80}}
    _serve(
        page, _stage(session), record={"view": IDENTITY_VIEW, "nodes": {"grp": stored}}
    )
    assert _groups(page, "bounds", "grp") == {
        "x": 60,
        "y": 100,
        "width": 500,
        "height": 300,
    }
    assert page_errors == []


def test_a_fit_during_a_resize_is_overridden_by_the_release(page, page_errors, session):
    """Fails if the release does not write its own size again: the fit's
    size would outlast the gesture the user was still holding."""
    _serve(page, _stage(session))
    _press(page, _center(page, HANDLE))
    left, top, right, bottom = page.evaluate(MEMBERS, ["g-m1", "g-m2"])
    fitted = {"x": left, "y": top, "width": right - left, "height": bottom - top}
    assert _groups(page, "fit", "grp", 0) == fitted
    page.mouse.up()
    assert _box(page, "g-grp") == [left, top, 460, 280]
    assert _events(page, "group:resize") == [
        _resize(fitted["width"], fitted["height"]),
        _resize(460, 280),
    ]
    assert _record(page)["nodes"]["grp"] == {
        "x": left,
        "y": top,
        "w": 460,
        "h": 280,
        "base": {"x": 40, "y": 80},
    }
    assert page_errors == []


# Growth


@pytest.mark.parametrize("source", ["server", "stored", "reconcile"])
def test_a_group_grows_to_hold_a_member_placed_outside_its_box(
    page, page_errors, session, source
):
    """Fails if the growth pass is removed from either the mount path or
    reconcile(), if it reads server instead of painted (stored) positions, if
    it handles only the right and bottom, or if it fires an event or stores."""
    # m1 above and left of the declared box, m2 below and right of it.
    outside = {"m1": (0, 20), "m2": (300, 300)}
    inside = {"m1": (80, 120), "m2": (200, 200)}
    at = outside if source == "server" else inside
    nodes = [_node(i, *xy, group="grp") for i, xy in at.items()]
    record = {"view": IDENTITY_VIEW}
    if source == "stored":
        record["nodes"] = {
            i: {
                "x": outside[i][0],
                "y": outside[i][1],
                "base": {"x": inside[i][0], "y": inside[i][1]},
            }
            for i in outside
        }
    _serve(page, _stage(session, nodes=nodes), record=record)
    if source == "reconcile":
        steps = [
            rh._set(f"#g-{i}", f"data-{axis}", str(value))
            for i, xy in outside.items()
            for axis, value in zip("xy", xy)
        ]
        rh._mutate(page, *steps, reconcile="g")
        rh._frames(page)
    grown = _union([40, 80, 400, 240], page.evaluate(MEMBERS, ["g-m1", "g-m2"]))
    assert grown[:2] == [0, 20]
    assert _box(page, "g-grp") == grown
    x, y, width, height = grown
    assert _groups(page, "bounds", "grp") == {
        "x": x,
        "y": y,
        "width": width,
        "height": height,
    }
    assert _events(page, "group:resize", "move") == []
    assert _record(page) == record
    assert page_errors == []


def test_a_group_does_not_shrink_when_a_member_moves_inward(page, page_errors, session):
    """Fails if growth takes the members' box instead of its union with the
    current box (the roomy group would shrink on load, or when m2 moves back),
    or if a group that already holds its members is written to at all (its
    ports would be pinned)."""
    _serve(page, _stage(session))
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert _pin(page) == ""
    rh._mutate(page, rh._set("#g-m2", "data-x", "400"), reconcile="g")
    rh._frames(page)
    _, _, right, _ = page.evaluate(MEMBERS, ["g-m2"])
    assert right > 440
    assert _box(page, "g-grp") == [40, 80, right - 40, 240]
    rh._mutate(page, rh._set("#g-m2", "data-x", "200"), reconcile="g")
    rh._frames(page)
    assert _box(page, "g-grp") == [40, 80, right - 40, 240]
    assert page_errors == []


def test_a_hidden_member_does_not_grow_its_group(page, page_errors, session):
    """Fails if growth measures members without a layout box: the hidden m9's
    painted position would pull the box out to it."""
    nodes = [_node("m1", 80, 120, group="grp"), _node("m9", 1000, 600, group="grp")]
    hide = "<style>#g-m9 { display: none; }</style>"
    _serve(page, hide + _stage(session, nodes=nodes))
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert page_errors == []


@pytest.mark.parametrize("view", [True, False], ids=["stored-view", "fresh"])
def test_a_stage_that_mounted_hidden_grows_its_groups_when_shown(
    page, page_errors, session, view
):
    """Fails if growth runs only at mount and on a reconcile: a stage mounted
    hidden has no member boxes then, so m2 would hang out of the box once the
    stage shows. Both with a stored view (no fit on show) and without one."""
    nodes = [_node("m1", 80, 120, group="grp"), _node("m2", 300, 300, group="grp")]
    stage = _stage(session, nodes=nodes)
    _serve(
        page,
        f'<div id="wrap" style="display:none">{stage}</div>',
        record={"view": IDENTITY_VIEW} if view else {},
    )
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    page.evaluate("() => { document.getElementById('wrap').style.display = 'block'; }")
    page.wait_for_function(
        "() => document.getElementById('g-grp').style"
        ".getPropertyValue('--pjx-graph-group-port-y') !== ''"
    )
    grown = _union([40, 80, 400, 240], page.evaluate(MEMBERS, ["g-m1", "g-m2"]))
    assert grown[3] > 240
    assert _box(page, "g-grp") == grown
    assert _events(page, "group:resize", "move") == []
    assert page_errors == []


def test_a_stage_mounted_shown_is_not_grown_again_when_resized(
    page, page_errors, session
):
    """Fails if the first-show growth runs on every resize of a stage that
    mounted shown: a member moved out of the box with no reconcile must not
    grow it."""
    _serve(page, _stage(session))
    page.evaluate(
        "() => document.getElementById('g-m2')"
        ".style.setProperty('--pjx-graph-node-y', '400px')"
    )
    page.evaluate("() => { document.getElementById('g').style.width = '600px'; }")
    rh._frames(page, 3)
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert page_errors == []


# Each of grp's own ports: its centre's distance below the group's top.
PORT_DROPS = """() => {
    const group = document.getElementById('g-grp');
    const top = group.getBoundingClientRect().top;
    return Array.from(group.querySelectorAll(':scope > [data-pjx-graph-port]')).map((port) => {
        const r = port.getBoundingClientRect();
        return r.top + r.height / 2 - top;
    });
}"""

# Moves m1 up and m2 down and reconciles, then reads e1's end and the in-port's
# centre in world pixels in the same task, before any observer can redraw.
GROW_AND_READ = """() => {
    document.getElementById('g-m1').setAttribute('data-y', '20');
    document.getElementById('g-m2').setAttribute('data-y', '360');
    pjx.graph.get(document.getElementById('g')).reconcile();
    const origin = document.querySelector(
        '#g > .pjx-graph__canvas > .pjx-graph__viewport').getBoundingClientRect();
    const port = document.querySelector(
        '#g-grp > [data-pjx-graph-port="in"]').getBoundingClientRect();
    const d = document.querySelector('#g > .pjx-graph__canvas > .pjx-graph__viewport'
        + ' > svg.pjx-graph__edge-plane > path.pjx-graph__edge[data-edge-id="e1"]')
        .getAttribute('d');
    const numbers = d.match(/-?\\d+(?:\\.\\d+)?(?:e[-+]?\\d+)?/g).map(Number);
    return {
        end: numbers.slice(-2),
        port: [port.left + port.width / 2 - origin.left,
               port.top + port.height / 2 - origin.top],
    };
}"""


def test_a_grown_group_keeps_its_ports_where_they_were(page, page_errors, session):
    """Fails if the port pin is removed (each port would move to the new half
    height), if an unkeyed edge into the group still ends on the box's left
    middle, or if edges are drawn before the growth in the same pass."""
    group = _group(in_port=True, out_ports=("done",), inner_ports=("each",))
    nodes = [*_members(), _node("src", 600, 400, out_ports=("out",))]
    edges = Markup(
        render(
            PJXGraphEdges(
                id="g-edges",
                edges=[{"id": "e1", "from": "src", "to": "grp", "port": "out"}],
            ),
            session,
        )
    )
    _serve(page, _stage(session, nodes=nodes, group=group, edges=edges))
    assert page.evaluate(PORT_DROPS) == pytest.approx([120, 120, 120], abs=0.5)
    read = page.evaluate(GROW_AND_READ)
    grown = _union([40, 80, 400, 240], page.evaluate(MEMBERS, ["g-m1", "g-m2"]))
    assert grown[1] == 20
    assert grown[1] + grown[3] > 320
    assert _box(page, "g-grp") == grown
    assert page.evaluate(PORT_DROPS) == pytest.approx([120, 120, 120], abs=0.5)
    assert read["end"] == pytest.approx(read["port"], abs=0.5)
    assert page_errors == []


def test_a_grown_group_keeps_its_ports_through_a_later_resize(
    page, page_errors, session
):
    """Fails if a handle resize drops the pin a growth wrote: the ports would
    go back to half the resized group's height."""
    group = _group(in_port=True, out_ports=("done",), inner_ports=("each",))
    _serve(page, _stage(session, group=group))
    rh._mutate(page, rh._set("#g-m1", "data-y", "20"), reconcile="g")
    rh._frames(page)
    assert _box(page, "g-grp") == [40, 20, 400, 300]
    assert page.evaluate(PORT_DROPS) == pytest.approx([120, 120, 120], abs=0.5)
    _drag(page, _center(page, HANDLE))
    assert _box(page, "g-grp") == [40, 20, 460, 340]
    assert page.evaluate(PORT_DROPS) == pytest.approx([120, 120, 120], abs=0.5)
    assert page_errors == []
