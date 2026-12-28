"""Entering and leaving a group by dropping a node, in real chromium.

A group is a node that contains nodes. Dropping a node with its centre inside
a group's box asks the app with a cancelable before-enter event, then reports
enter; dropping a member with its centre outside its group asks with
before-leave, then reports leave. A canceled ask puts the node back. The
judgement is made on laid-out boxes under d3-zoom's transform with real
pointer events, so every stage is served from a real origin with the graph,
node and group CSS applied. Stages start from a persisted identity view unless
a test says otherwise, so a pointer pixel is a world pixel.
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
GROUP_EVENTS = (
    "group:before-enter",
    "group:enter",
    "group:before-leave",
    "group:leave",
)

# Recorded at dispatch, from before the asset runs.
EVENTS = """window.__events = [];
['move', 'select', 'wire', 'wire-end',
 'group:before-enter', 'group:enter', 'group:before-leave', 'group:leave'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable, bubbles: event.bubbles})));"""

POSITION = """id => {
    const style = document.getElementById(id).style;
    return [style.getPropertyValue('--pjx-graph-node-x'),
            style.getPropertyValue('--pjx-graph-node-y')];
}"""

MEMBER = "data-pjx-graph-group-member"
DROP = "data-pjx-graph-group-drop"

# A mouse pointer event the page did not get from a real device; Chromium's
# mouse is pointer 1.
POINTER = """type => window.dispatchEvent(new PointerEvent(type,
    { pointerId: 1, pointerType: 'mouse', buttons: 0, bubbles: true }))"""
SET_MEMBER = """([node, group]) =>
    pjx.graph.groups.setMember(document.getElementById('g'), node, group)"""

MEMBERS = "group => pjx.graph.groups.members(document.getElementById('g'), group)"

# The message of what a groups call throws, or null when it returns.
REFUSAL = """([root, fn, args]) => {
    try {
        pjx.graph.groups[fn](document.getElementById(root), ...args);
        return null;
    } catch (error) {
        return error.message;
    }
}"""


def _group(**kw) -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240."""
    kw.setdefault("title", "Group")
    return PJXGraphGroup(
        id="g-grp", group_id="grp", x=40, y=80, width=400, height=240, **kw
    )


def _second(x: float = 520, y: float = 80) -> PJXGraphGroup:
    """Group grp2, 320 x 200: right of grp by default."""
    return PJXGraphGroup(
        id="g-grp2", group_id="grp2", x=x, y=y, width=320, height=200, title="Second"
    )


def _both(session, second: PJXGraphGroup | None = None) -> str:
    """grp then grp2, so grp2 is later in document order and painted on top."""
    groups = (_group(), second if second is not None else _second())
    return PJXGraphNodes.join(render(group, session) for group in groups)


def _groups(session, *groups: PJXGraphGroup) -> str:
    """The given groups, rendered in order."""
    return PJXGraphNodes.join(render(group, session) for group in groups)


def _node(node_id: str, x: float, y: float, **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id.upper())
    return PJXGraphNode(id=f"g-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _members() -> list[PJXGraphNode]:
    """m1 at (80, 120) and m2 at (200, 200), both in grp and inside its box."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]


def _free() -> list[PJXGraphNode]:
    """n1 at (600, 100), in no group: right of grp."""
    return [_node("n1", 600, 100)]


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


def _types(page: Page) -> list[str]:
    return [e["type"] for e in _events(page)]


def _position(page: Page, element_id: str) -> list[str]:
    return page.evaluate(POSITION, element_id)


def _record(page: Page) -> dict:
    raw = page.evaluate("key => localStorage.getItem(key)", RECORD)
    assert raw is not None
    return json.loads(raw)


def _member(page: Page, element_id: str) -> str | None:
    return page.locator(f"#{element_id}").get_attribute(MEMBER)


def _center(page: Page, selector: str) -> tuple[int, int]:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return round(box["x"] + box["width"] / 2), round(box["y"] + box["height"] / 2)


def _box(page: Page, selector: str) -> dict:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return box


def _drag(page: Page, at: tuple[int, int], dx: float = 60, dy: float = 40) -> None:
    x, y = at
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=4)
    page.mouse.up()


def _title(element_id: str) -> str:
    return f"#{element_id} .pjx-graph__node-title"


def _drop_centre_at(
    page: Page, element_id: str, at: tuple[int, int]
) -> tuple[int, int]:
    """Drag a node by its title so its centre lands on a screen point; returns the delta."""
    cx, cy = _center(page, f"#{element_id}")
    dx, dy = at[0] - cx, at[1] - cy
    _drag(page, _center(page, _title(element_id)), dx=dx, dy=dy)
    return dx, dy


def _cancel(page: Page, name: str) -> None:
    page.evaluate(
        "name => document.addEventListener('pjx:graph:group:' + name,"
        " (event) => event.preventDefault())",
        name,
    )


def _group_event(kind: str, node: str, group: str) -> dict:
    return {
        "type": f"group:{kind}",
        "detail": {"node": node, "group": group},
        "target": "g",
        "cancelable": kind.startswith("before-"),
        "bubbles": True,
    }


def _move(node: str, x: float, y: float) -> dict:
    return {
        "type": "move",
        "detail": {"id": node, "x": x, "y": y, "moves": [{"id": node, "x": x, "y": y}]},
        "target": "g",
        "cancelable": False,
        "bubbles": True,
    }


def _dropping(page: Page) -> list[str]:
    """Ids of the elements carrying the drop attribute, in document order."""
    return page.evaluate(
        "name => Array.from(document.querySelectorAll('[' + name + ']'), (el) => el.id)",
        DROP,
    )


def _hint(element_id: str) -> str:
    """The group's own hint paragraph, never one of a nested stage."""
    return f"#{element_id} > .pjx-graph__group-body > .pjx-graph__group-hint"


def _hint_hidden(page: Page, element_id: str) -> bool:
    return page.locator(_hint(element_id)).evaluate("el => el.hidden")


def _carry(
    page: Page, element_id: str, pointer: tuple[int, int], at: tuple[int, int]
) -> tuple[int, int]:
    """Move a held element, in steps, so its centre lands on a screen point; returns the pointer."""
    cx, cy = _center(page, f"#{element_id}")
    to = (pointer[0] + at[0] - cx, pointer[1] + at[1] - cy)
    page.mouse.move(*to, steps=4)
    return to


def _hold(page: Page, element_id: str, at: tuple[int, int]) -> tuple[int, int]:
    """Press a node's title and carry its centre to a screen point, still held; returns the pointer."""
    start = _center(page, _title(element_id))
    page.mouse.move(*start)
    page.mouse.down()
    return _carry(page, element_id, start, at)


def _set_member(page: Page, node: str, group: str | None) -> bool:
    return page.evaluate(SET_MEMBER, [node, group])


def _listed(page: Page, group) -> list[str]:
    return page.evaluate(MEMBERS, group)


def _refusal(page: Page, fn: str, *args, root: str = "g") -> str | None:
    return page.evaluate(REFUSAL, [root, fn, list(args)])


def _forget(page: Page) -> None:
    """Clear the recorded events."""
    page.evaluate("() => { window.__events = []; }")


def _everyone(session) -> str:
    """Stage with m1 and m2 in grp, n1 free, and grp2 clear of n1."""
    return _stage(
        session,
        nodes=[*_members(), *_free()],
        group=_groups(session, _group(), _second(x=880)),
    )


def _wire(page: Page, start: tuple[int, int], end: tuple[int, int]) -> None:
    """Press at start, move to end in steps, release."""
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(*end, steps=6)
    page.mouse.up()


def _wired_to_grp(source: str) -> dict:
    return {
        "type": "wire",
        "detail": {
            "from": source,
            "port": "out",
            "to": "grp",
            "kind": "",
            "to_port": "",
        },
        "target": "g",
        "cancelable": False,
        "bubbles": True,
    }


# Enter


def test_a_drop_with_the_centre_inside_fires_before_enter_then_enter(
    page, page_errors, session
):
    """Fails if before-enter, move or enter is not fired, if the order, the
    detail or a flag changes, or if the member attribute is not set."""
    _serve(page, _stage(session, nodes=_free()))
    dx, dy = _drop_centre_at(page, "g-n1", _center(page, "#g-grp"))
    assert _events(page) == [
        _group_event("before-enter", "n1", "grp"),
        _move("n1", 600 + dx, 100 + dy),
        _group_event("enter", "n1", "grp"),
    ]
    assert _member(page, "g-n1") == "grp"
    assert page_errors == []


def test_a_canceled_enter_snaps_the_node_back(page, page_errors, session):
    """Fails if a canceled before-enter is ignored, if the node is not put back,
    or if the click that follows the release is no longer swallowed."""
    _serve(page, _stage(session, nodes=_free()))
    _cancel(page, "before-enter")
    _drop_centre_at(page, "g-n1", _center(page, "#g-grp"))
    assert _types(page) == ["group:before-enter"]
    assert _position(page, "g-n1") == ["600px", "100px"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert _member(page, "g-n1") is None
    assert page_errors == []


# Leave


def _outside_right(page: Page, element_id: str) -> tuple[int, int]:
    """150px right of grp's box, level with the node's centre."""
    box = _box(page, "#g-grp")
    return round(box["x"] + box["width"] + 150), _center(page, f"#{element_id}")[1]


def test_a_member_dropped_outside_fires_before_leave_then_leave(
    page, page_errors, session
):
    """Fails if leaving is not detected, if the order, the detail or a flag
    changes, or if the member attribute stays."""
    _serve(page, _stage(session))
    dx, dy = _drop_centre_at(page, "g-m1", _outside_right(page, "g-m1"))
    assert _events(page) == [
        _group_event("before-leave", "m1", "grp"),
        _move("m1", 80 + dx, 120 + dy),
        _group_event("leave", "m1", "grp"),
    ]
    assert _member(page, "g-m1") is None
    assert page_errors == []


def test_a_canceled_leave_snaps_the_member_back(page, page_errors, session):
    """Fails if a canceled before-leave is ignored, or if the member is not put back."""
    _serve(page, _stage(session))
    _cancel(page, "before-leave")
    _drop_centre_at(page, "g-m1", _outside_right(page, "g-m1"))
    assert _types(page) == ["group:before-leave"]
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert _member(page, "g-m1") == "grp"
    assert page_errors == []


def test_a_member_dropped_into_another_group_leaves_then_enters(
    page, page_errors, session
):
    """Fails if either half is skipped, if the order changes, or if the
    attribute does not end as the second group."""
    _serve(page, _stage(session, group=_both(session)))
    dx, dy = _drop_centre_at(page, "g-m1", _center(page, "#g-grp2"))
    assert _events(page) == [
        _group_event("before-leave", "m1", "grp"),
        _group_event("before-enter", "m1", "grp2"),
        _move("m1", 80 + dx, 120 + dy),
        _group_event("leave", "m1", "grp"),
        _group_event("enter", "m1", "grp2"),
    ]
    assert _member(page, "g-m1") == "grp2"
    assert page_errors == []


def test_a_canceled_enter_into_another_group_fires_no_leave(page, page_errors, session):
    """Fails if a veto of the enter half still lets the leave half commit."""
    _serve(page, _stage(session, group=_both(session)))
    _cancel(page, "before-enter")
    _drop_centre_at(page, "g-m1", _center(page, "#g-grp2"))
    assert _types(page) == ["group:before-leave", "group:before-enter"]
    assert _position(page, "g-m1") == ["80px", "120px"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert _member(page, "g-m1") == "grp"
    assert page_errors == []


# Drops that fire nothing


def test_a_group_dragged_over_a_group_fires_nothing(page, page_errors, session):
    """Fails if the dragged group, or a member it carries, is judged."""
    nodes = [*_members(), _node("m3", 560, 140, group="grp2")]
    _serve(page, _stage(session, nodes=nodes, group=_both(session)))
    gx, gy = _center(page, "#g-grp")
    sx, sy = _center(page, "#g-grp2")
    _drag(
        page, _center(page, "#g-grp2 [data-pjx-graph-group-handle]"), gx - sx, gy - sy
    )
    assert _types(page) == ["move"]
    assert _member(page, "g-m3") == "grp2"
    assert page_errors == []


def test_a_node_overlapping_the_group_with_its_centre_outside_fires_nothing(
    page, page_errors, session
):
    """Fails if the node's box, not its centre, is tested against the group."""
    _serve(page, _stage(session, nodes=_free()))
    box = _box(page, "#g-grp")
    # 30px right of the edge: a node 224px wide still overlaps the box.
    at = (round(box["x"] + box["width"] + 30), _center(page, "#g-grp")[1])
    _drop_centre_at(page, "g-n1", at)
    assert _box(page, "#g-n1")["x"] < box["x"] + box["width"]
    assert _types(page) == ["move"]
    assert _member(page, "g-n1") is None
    assert page_errors == []


def test_a_member_dropped_inside_its_own_group_fires_nothing(
    page, page_errors, session
):
    """Fails if membership is not compared before firing enter."""
    _serve(page, _stage(session))
    _drag(page, _center(page, _title("g-m1")))
    assert _types(page) == ["move"]
    assert _member(page, "g-m1") == "grp"
    assert page_errors == []


# Edge inputs


def test_a_zoomed_stage_judges_the_centre_on_screen(page, page_errors, session):
    """Fails if the centre is computed from world coordinates mixed with screen ones."""
    group = PJXGraphGroup(
        id="g-grp", group_id="grp", x=20, y=20, width=200, height=100, title="Group"
    )
    nodes = [_node("n1", 260, 120), _node("n2", 260, 20)]
    _serve(
        page,
        _stage(session, nodes=nodes, group=group),
        record={"view": {"x": 0, "y": 0, "k": 2}},
    )
    # 240 screen pixels are 120 world pixels: n2's centre ends at world x 252,
    # right of the box's edge at 220. Taken as world pixels it would be 132.
    _drag(page, _center(page, _title("g-n2")), dx=-240, dy=0)
    _drop_centre_at(page, "g-n1", _center(page, "#g-grp"))
    groups = [e for e in _events(page) if e["type"] in GROUP_EVENTS]
    assert groups == [
        _group_event("before-enter", "n1", "grp"),
        _group_event("enter", "n1", "grp"),
    ]
    assert _member(page, "g-n2") is None
    assert page_errors == []


def test_a_member_inside_its_own_group_under_an_overlapping_group_fires_nothing(
    page, page_errors, session
):
    """Fails if the last group holding the centre is judged before the node's own."""
    _serve(page, _stage(session, group=_both(session, _second(x=240, y=160))))
    one, two = _box(page, "#g-grp"), _box(page, "#g-grp2")
    overlap = (
        round((two["x"] + one["x"] + one["width"]) / 2),
        round((two["y"] + one["y"] + one["height"]) / 2),
    )
    _drop_centre_at(page, "g-m1", overlap)
    assert _types(page) == ["move"]
    assert _member(page, "g-m1") == "grp"
    assert page_errors == []


def test_a_free_node_dropped_where_groups_overlap_enters_the_last_one(
    page, page_errors, session
):
    """Fails if the first group holding the centre, not the last, is the target."""
    _serve(
        page,
        _stage(session, nodes=_free(), group=_both(session, _second(x=240, y=160))),
    )
    one, two = _box(page, "#g-grp"), _box(page, "#g-grp2")
    overlap = (
        round((two["x"] + one["x"] + one["width"]) / 2),
        round((two["y"] + one["y"] + one["height"]) / 2),
    )
    _drop_centre_at(page, "g-n1", overlap)
    assert [e["detail"] for e in _events(page, *GROUP_EVENTS)] == [
        {"node": "n1", "group": "grp2"},
        {"node": "n1", "group": "grp2"},
    ]
    assert _member(page, "g-n1") == "grp2"
    assert page_errors == []


def test_a_node_naming_a_group_not_on_the_stage_fires_nothing(
    page, page_errors, session
):
    """Fails if a node naming an absent group is judged as leaving it."""
    _serve(page, _stage(session, nodes=[_node("n1", 600, 100, group="gone")]))
    _drag(page, _center(page, _title("g-n1")))
    assert _types(page) == ["move"]
    assert _member(page, "g-n1") == "gone"
    assert page_errors == []


def test_a_hidden_group_holds_no_centre(page, page_errors, session):
    """Fails if a group with no laid-out box is a target."""
    _serve(page, _stage(session, nodes=_free()))
    at = _center(page, "#g-grp")
    page.evaluate("() => { document.getElementById('g-grp').style.display = 'none'; }")
    _drop_centre_at(page, "g-n1", at)
    assert _types(page) == ["move"]
    assert _member(page, "g-n1") is None
    assert page_errors == []


def test_an_unkeyed_stage_fires_group_events_and_stores_nothing(
    page, page_errors, session
):
    """Fails if group events depend on the storage key."""
    _serve(page, _stage(session, nodes=_free(), storage_key=""))
    _drop_centre_at(page, "g-n1", _center(page, "#g-grp"))
    assert _types(page) == ["group:before-enter", "move", "group:enter"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


# The drop hint


def test_the_drop_hint_shows_only_while_a_node_is_held_over_the_group(
    page, page_errors, session
):
    """Fails if the hint is not set during the drag, stays after the release,
    shows on the node's own group, or shows for a dragged group."""
    groups = _groups(session, _group(drop_hint="Drop here"), _second(x=880))
    _serve(page, _stage(session, nodes=[*_members(), *_free()], group=groups))
    # A member moved inside its own group.
    m1 = _center(page, "#g-m1")
    _hold(page, "g-m1", (m1[0] + 20, m1[1] + 10))
    assert _dropping(page) == []
    page.mouse.up()
    # A free node held over the group, then released.
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    assert page.locator(_hint("g-grp")).is_visible()
    page.mouse.up()
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp")
    assert _member(page, "g-n1") == "grp"
    # A group dragged by its tab over another group.
    tab = _center(page, "#g-grp [data-pjx-graph-group-handle]")
    page.mouse.move(*tab)
    page.mouse.down()
    _carry(page, "g-grp", tab, _center(page, "#g-grp2"))
    assert _dropping(page) == []
    page.mouse.up()
    assert page_errors == []


def test_the_drop_hint_moves_off_when_the_node_leaves_the_group(
    page, page_errors, session
):
    """Fails if a group keeps the attribute or loses hidden after the centre
    moves off it while the node is still held, or if two groups carry it at once."""
    groups = _groups(session, _group(drop_hint="Drop here"), _second(x=880))
    _serve(page, _stage(session, nodes=_free(), group=groups))
    start = _center(page, "#g-n1")
    pointer = _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    pointer = _carry(page, "g-n1", pointer, _center(page, "#g-grp2"))
    assert _dropping(page) == ["g-grp2"]
    assert _hint_hidden(page, "g-grp")
    assert not _hint_hidden(page, "g-grp2")
    _carry(page, "g-n1", pointer, start)
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp")
    assert _hint_hidden(page, "g-grp2")
    page.mouse.up()
    assert _types(page) == ["move"]
    assert page_errors == []


def test_the_drop_hint_goes_when_the_enter_is_canceled(page, page_errors, session):
    """Fails if the hint is cleared only on a drop that enters."""
    _serve(page, _stage(session, nodes=_free(), group=_group(drop_hint="Drop here")))
    _cancel(page, "before-enter")
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    page.mouse.up()
    assert _types(page) == ["group:before-enter"]
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp")
    assert page_errors == []


def test_the_drop_hint_goes_when_the_leave_is_canceled(page, page_errors, session):
    """Fails if a drop vetoed by before-leave leaves the target group marked."""
    _serve(page, _stage(session, group=_groups(session, _group(), _second(x=880))))
    _cancel(page, "before-leave")
    _hold(page, "g-m1", _center(page, "#g-grp2"))
    assert _dropping(page) == ["g-grp2"]
    page.mouse.up()
    assert _types(page) == ["group:before-leave"]
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp2")
    assert page_errors == []


def test_the_drop_hint_goes_when_the_drag_ends_without_a_release(
    page, page_errors, session
):
    """Fails if the hint is cleared only on a pointerup: a pointercancel, or a
    release seen only as a mouse move with no buttons held, must clear it too."""
    _serve(page, _stage(session, nodes=_free(), group=_group(drop_hint="Drop here")))
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    page.evaluate(POINTER, "pointercancel")
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp")
    page.mouse.up()
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    page.evaluate(POINTER, "pointermove")
    assert _dropping(page) == []
    assert _hint_hidden(page, "g-grp")
    page.mouse.up()
    assert page_errors == []


def test_the_drop_hint_goes_when_the_stage_is_dropped_mid_drag(
    page, page_errors, session
):
    """Fails if the hint is cleared only when the gesture ends, so a stage
    removed while a node is held leaves its group marked."""
    _serve(page, _stage(session, nodes=_free(), group=_group(drop_hint="Drop here")))
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    page.evaluate(
        "() => { window.oldGroup = document.getElementById('g-grp');"
        " window.oldRoot = document.getElementById('g'); window.oldRoot.remove(); }"
    )
    page.wait_for_function("() => pjx.graph.get(window.oldRoot) === null", timeout=5000)
    assert page.evaluate("name => window.oldGroup.hasAttribute(name)", DROP) is False
    assert page.evaluate(
        "() => window.oldGroup.querySelector("
        "':scope > .pjx-graph__group-body > .pjx-graph__group-hint').hidden"
    )
    page.mouse.up()
    assert page_errors == []


def test_the_drop_hint_leaves_a_nested_stages_hint_alone(page, page_errors, session):
    """Fails if the hint paragraph is found by a plain descendant search, which
    picks a nested stage's group hint placed earlier in the group's body."""
    inner = render(
        PJXGraph(
            id="inner",
            groups=PJXGraphGroup(
                id="i-grp",
                group_id="igrp",
                x=0,
                y=0,
                width=200,
                height=120,
                title="Inner",
                drop_hint="Inner",
            ),
            nodes=PJXGraphNodes(id="i-nodes"),
        ),
        session,
    )
    group = _group(body=inner, drop_hint="Drop here")
    _serve(page, _stage(session, nodes=_free(), group=group))
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    assert not _hint_hidden(page, "g-grp")
    assert _hint_hidden(page, "i-grp")
    page.mouse.up()
    assert page_errors == []


def test_an_empty_drop_hint_stays_out_of_sight(page, page_errors, session):
    """Fails if the :empty rule is missing, so an unhidden empty hint
    paragraph is displayed."""
    _serve(page, _stage(session, nodes=_free()))
    _hold(page, "g-n1", _center(page, "#g-grp"))
    assert _dropping(page) == ["g-grp"]
    assert not _hint_hidden(page, "g-grp")
    display = page.locator(_hint("g-grp")).evaluate(
        "el => getComputedStyle(el).display"
    )
    assert display == "none"
    page.mouse.up()
    assert page_errors == []


# Membership with no drag


def test_set_member_fires_the_same_events_without_a_drag(page, page_errors, session):
    """Fails if setMember fires other events than a drop does, fires a move,
    moves or stores the node, does not set or remove the member attribute,
    or if members does not list the node."""
    _serve(page, _everyone(session))
    assert _set_member(page, "n1", "grp") is True
    assert _events(page) == [
        _group_event("before-enter", "n1", "grp"),
        _group_event("enter", "n1", "grp"),
    ]
    assert _member(page, "g-n1") == "grp"
    assert _listed(page, "grp") == ["m1", "m2", "n1"]
    _forget(page)
    assert _set_member(page, "n1", None) is True
    assert _events(page) == [
        _group_event("before-leave", "n1", "grp"),
        _group_event("leave", "n1", "grp"),
    ]
    assert _member(page, "g-n1") is None
    _forget(page)
    assert _set_member(page, "m1", "grp2") is True
    assert _events(page) == [
        _group_event("before-leave", "m1", "grp"),
        _group_event("before-enter", "m1", "grp2"),
        _group_event("leave", "m1", "grp"),
        _group_event("enter", "m1", "grp2"),
    ]
    assert _member(page, "g-m1") == "grp2"
    assert _listed(page, "grp") == ["m2"]
    assert _position(page, "g-n1") == ["600px", "100px"]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


def test_a_canceled_set_member_changes_nothing(page, page_errors, session):
    """Fails if a vetoed before-enter or before-leave still fires leave or
    enter, asks before-enter after a vetoed leave, sets the attribute, or
    returns true."""
    _serve(page, _everyone(session))
    _cancel(page, "before-enter")
    assert _set_member(page, "n1", "grp") is False
    assert _types(page) == ["group:before-enter"]
    assert _member(page, "g-n1") is None
    _forget(page)
    _cancel(page, "before-leave")
    assert _set_member(page, "m1", "grp2") is False
    assert _types(page) == ["group:before-leave"]
    assert _member(page, "g-m1") == "grp"
    assert page_errors == []


def test_set_member_to_the_current_group_fires_nothing(page, page_errors, session):
    """Fails if an unchanged membership fires events or returns false."""
    _serve(page, _everyone(session))
    assert _set_member(page, "m1", "grp") is True
    assert _set_member(page, "n1", None) is True
    assert _events(page) == []
    assert _member(page, "g-m1") == "grp"
    assert _member(page, "g-n1") is None
    assert page_errors == []


def test_set_member_clears_a_group_the_stage_does_not_show(page, page_errors, session):
    """Fails if setMember takes the left group from the groups the stage
    shows, as a drop does, so a stale membership cannot be cleared."""
    _serve(page, _stage(session, nodes=[_node("n1", 600, 100, group="gone")]))
    assert _set_member(page, "n1", None) is True
    assert _events(page) == [
        _group_event("before-leave", "n1", "gone"),
        _group_event("leave", "n1", "gone"),
    ]
    assert _member(page, "g-n1") is None
    assert page_errors == []


def test_set_member_listeners_read_the_old_value_and_may_call_it_again(
    page, page_errors, session
):
    """Fails if the attribute is set before enter's listeners run, or if a
    call made from inside a graph event listener breaks the outer one."""
    _serve(page, _everyone(session))
    page.evaluate(
        """member => document.addEventListener('pjx:graph:group:enter', (event) => {
            if (event.detail.node !== 'n1') return;
            window.__seen = document.getElementById('g-n1').getAttribute(member);
            window.__inner = pjx.graph.groups.setMember(
                document.getElementById('g'), 'm1', null);
        })""",
        MEMBER,
    )
    assert _set_member(page, "n1", "grp") is True
    assert page.evaluate("() => [window.__seen, window.__inner]") == [None, True]
    assert _events(page) == [
        _group_event("before-enter", "n1", "grp"),
        _group_event("enter", "n1", "grp"),
        _group_event("before-leave", "m1", "grp"),
        _group_event("leave", "m1", "grp"),
    ]
    assert _member(page, "g-n1") == "grp"
    assert _member(page, "g-m1") is None
    assert page_errors == []


def test_set_member_refuses_a_group_an_unknown_node_or_an_unknown_group(
    page, page_errors, session
):
    """Fails if a bad input does not throw, throws another message, or fires
    an event before throwing."""
    _serve(page, _everyone(session))
    prefix = "pjx.graph.groups.setMember: "
    assert _refusal(page, "setMember", "grp", None) == prefix + '"grp" is a group'
    assert _refusal(page, "setMember", "nope", "grp") == prefix + 'no node "nope"'
    assert _refusal(page, "setMember", "n1", "n1") == prefix + 'no group "n1"'
    assert _refusal(page, "setMember", "n1", "missing") == prefix + 'no group "missing"'
    assert (
        _refusal(page, "setMember", "n1", "grp", root="missing")
        == prefix + "expected a mounted [data-pjx-graph] stage"
    )
    assert (
        _refusal(page, "members", 7)
        == "pjx.graph.groups.members: expected a string group id"
    )
    assert (
        _refusal(page, "members", "grp", root="missing")
        == "pjx.graph.groups.members: expected a mounted [data-pjx-graph] stage"
    )
    assert _events(page) == []
    assert _member(page, "g-n1") is None
    assert page_errors == []


def test_members_lists_only_this_stages_nodes_in_document_order(
    page, page_errors, session
):
    """Fails if members lists a nested stage's node or the group itself, if it
    sorts instead of keeping document order, or if setMember knows a nested
    stage's node."""
    inner = render(
        PJXGraph(
            id="inner",
            nodes=PJXGraphNodes(
                id="i-nodes",
                nodes_html=render(_node("x1", 20, 20, group="grp"), session),
            ),
        ),
        session,
    )
    nodes = [_node("m2", 200, 200, group="grp"), _node("m1", 80, 120, group="grp")]
    _serve(page, _stage(session, nodes=nodes, group=_group(body=inner)))
    page.evaluate(
        "member => document.getElementById('g-grp').setAttribute(member, 'grp')",
        MEMBER,
    )
    assert _listed(page, "grp") == ["m2", "m1"]
    assert _listed(page, "missing") == []
    assert (
        _refusal(page, "setMember", "x1", None)
        == 'pjx.graph.groups.setMember: no node "x1"'
    )
    assert page_errors == []


# A wire on the tab


def test_a_wire_released_on_the_tab_lands_on_the_in_port(page, page_errors, session):
    """Fails if a release on the group's tab reports no wire, a wire to another
    node or in-port, or a wire-end reason other than wired, whether the wire
    comes from outside the group or from one of its members."""
    nodes = [
        _node("m1", 80, 120, group="grp", out_ports=("out",)),
        _node("n1", 600, 100, out_ports=("out",)),
    ]
    _serve(page, _stage(session, nodes=nodes, group=_group(in_port=True)))
    tab = _center(page, "#g-grp .pjx-graph__group-tab")
    _wire(page, _center(page, "#g-n1 [data-pjx-graph-port='out']"), tab)
    _wire(page, _center(page, "#g-m1 [data-pjx-graph-port='out']"), tab)
    assert _events(page, "wire") == [_wired_to_grp("n1"), _wired_to_grp("m1")]
    reasons = [e["detail"]["reason"] for e in _events(page, "wire-end")]
    assert reasons == ["wired", "wired"]
    assert page_errors == []
