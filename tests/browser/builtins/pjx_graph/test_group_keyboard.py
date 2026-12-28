"""Moving and resizing a focused group from the keyboard, in real chromium.

The arrow keys move a focused group, with the members a tab drag carries, by
10 world pixels a press (1 with Alt), stored and reported exactly as a tab
drop by the same distance. Shift plus the arrows resize it within the same
bound as its handle. Keys pressed anywhere but on the group element itself,
with Ctrl or Meta, already prevented, or while a pointer gesture is held are
left alone. Members are described by their group's title. Focus, key events,
layout and localStorage are real, so every stage is served from a real origin
with the graph, node and group CSS applied. Stages start from a persisted
identity view unless a test says otherwise, so a screen pixel is a world pixel.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from markupsafe import Markup

from pyjinhx.builtins.pjx_graph import PJXGraph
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

# Recorded at dispatch, from before the asset runs. The keydown listener is on
# the document, so it runs after the stage's own and sees whether it was taken.
EVENTS = """window.__events = [];
['move', 'group:resize', 'group:before-enter', 'group:enter', 'group:before-leave',
 'group:leave', 'select', 'deselect', 'rendered'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));
window.__keys = [];
document.addEventListener('keydown', (event) => window.__keys.push(
    {key: event.key, prevented: event.defaultPrevented}));"""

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


def _stage(session, nodes=None, group=None, with_group=True, **graph) -> str:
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
    groups = group if with_group else ""
    return render(PJXGraph(id="g", groups=groups, nodes=layer, **graph), session)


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
    page.wait_for_function(
        "() => document.getElementById('g').hasAttribute('data-pjx-graph-ready')",
        timeout=5000,
    )


def _events(page: Page, *kinds: str) -> list[dict]:
    events = page.evaluate("() => window.__events")
    return [e for e in events if not kinds or e["type"] in kinds]


def _keys(page: Page) -> list[dict]:
    """Every arrow keydown seen on the document: {key, prevented}. A chord such
    as Shift+ArrowLeft also presses its modifier, which is left out here."""
    keys = page.evaluate("() => window.__keys")
    return [key for key in keys if key["key"].startswith("Arrow")]


def _clear(page: Page) -> None:
    page.evaluate("() => { window.__events = []; window.__keys = []; }")


def _box(page: Page, element_id: str) -> list[float]:
    return page.evaluate(BOX, element_id)


def _record(page: Page) -> dict:
    raw = page.evaluate("key => localStorage.getItem(key)", RECORD)
    assert raw is not None
    return json.loads(raw)


def _focus(page: Page, selector: str) -> None:
    page.locator(selector).focus()


def _active(page: Page) -> str:
    return page.evaluate("() => document.activeElement.id")


def _center(page: Page, selector: str) -> tuple[int, int]:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return round(box["x"] + box["width"] / 2), round(box["y"] + box["height"] / 2)


def _groups(page: Page, fn: str, *args):
    """Call pjx.graph.groups[fn] on stage g with args; return what it returned."""
    return page.evaluate(GROUPS, [fn, list(args)])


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


def _resize(width: float, height: float) -> dict:
    return {
        "type": "group:resize",
        "detail": {"group": "grp", "width": width, "height": height},
        "target": "g",
        "cancelable": False,
    }


MEMBERSHIP = ("group:before-enter", "group:enter", "group:before-leave", "group:leave")


# Arrow keys move the group


def test_arrow_keys_move_the_group_with_its_members(page, page_errors, session):
    """Fails if the keydown handler is missing, the members are not carried, the
    10 px step or the 1 px Alt step is wrong, nothing is stored, a move judges
    membership or selects, or the group loses focus."""
    _serve(page, _stage(session))
    _focus(page, "#g-grp")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Alt+ArrowRight")
    assert _box(page, "g-grp") == [51, 90, 400, 240]
    assert _box(page, "g-m1")[:2] == [91, 130]
    assert _box(page, "g-m2")[:2] == [211, 210]
    assert _events(page, "move") == [
        _move([("grp", 50, 80), ("m1", 90, 120), ("m2", 210, 200)]),
        _move([("grp", 50, 90), ("m1", 90, 130), ("m2", 210, 210)]),
        _move([("grp", 51, 90), ("m1", 91, 130), ("m2", 211, 210)]),
    ]
    assert _record(page)["nodes"] == {
        "grp": {"x": 51, "y": 90, "base": {"x": 40, "y": 80}},
        "m1": {"x": 91, "y": 130, "base": {"x": 80, "y": 120}},
        "m2": {"x": 211, "y": 210, "base": {"x": 200, "y": 200}},
    }
    assert _events(page, *MEMBERSHIP, "select", "deselect", "group:resize") == []
    assert [key["prevented"] for key in _keys(page)] == [True, True, True]
    assert _active(page) == "g-grp"
    assert page_errors == []


def test_a_key_step_is_in_world_pixels_at_any_zoom(page, page_errors, session):
    """Fails if the key step is divided by or multiplied with the zoom scale."""
    _serve(page, _stage(session), record={"view": {"x": -400, "y": -400, "k": 2}})
    _focus(page, "#g-grp")
    page.keyboard.press("ArrowRight")
    assert _box(page, "g-grp")[:2] == [50, 80]
    (event,) = _events(page, "move")
    assert (event["detail"]["x"], event["detail"]["y"]) == (50, 80)
    assert page_errors == []


def test_keys_the_group_does_not_own_move_nothing(page, page_errors, session):
    """Fails if the handler matches the group by closest() instead of the target
    itself (the input, handle and member cases), takes plain nodes, ignores
    Ctrl or Meta, ignores an app's preventDefault(), or moves a group with no server
    position."""
    m1 = _node(
        "m1", 80, 120, group="grp", icon=Markup('<input aria-label="Name" value="ab">')
    )
    plain = _node("n1", 600, 100, extra_attrs={"tabindex": "0"})
    _serve(page, _stage(session, nodes=[m1, _members()[1], plain]))

    def unmoved(case: str, prevented: bool | None = False) -> None:
        assert _events(page, "move", "group:resize") == [], case
        assert _box(page, "g-grp") == [40, 80, 400, 240], case
        assert _box(page, "g-m1")[:2] == [80, 120], case
        assert _box(page, "g-n1")[:2] == [600, 100], case
        if prevented is not None:
            assert _keys(page)[-1] == {"key": "ArrowRight", "prevented": prevented}, (
                case
            )

    _focus(page, "#g-m1 input")
    page.keyboard.press("ArrowRight")
    unmoved("an input inside a member")

    _focus(page, HANDLE)
    page.keyboard.press("ArrowRight")
    unmoved("the focused resize button")

    _focus(page, "#g-n1")
    page.keyboard.press("ArrowRight")
    unmoved("a plain node with its own tabindex")

    _focus(page, "#g-grp")
    page.keyboard.press("Control+ArrowRight")
    unmoved("Ctrl held on the focused group")

    page.keyboard.press("Meta+ArrowRight")
    unmoved("Meta held on the focused group")

    page.evaluate(
        "() => document.getElementById('g-grp').addEventListener("
        "'keydown', (event) => event.preventDefault(), { once: true })"
    )
    page.keyboard.press("ArrowRight")
    unmoved("an app listener already prevented the key", prevented=None)

    page.evaluate("() => document.getElementById('g-grp').removeAttribute('data-x')")
    rh._frames(page)
    _focus(page, "#g-grp")
    page.keyboard.press("ArrowRight")
    unmoved("a group with no server position")
    assert page_errors == []


def test_arrow_keys_do_nothing_while_a_pointer_drag_is_held(page, page_errors, session):
    """Fails if the keyboard path does not wait for a held gesture: the key
    would move the group under the drag, and the release would report it."""
    _serve(page, _stage(session))
    x, y = _center(page, rh._title("g-m1"))
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=4)
    page.evaluate("() => document.getElementById('g-grp').focus()")
    page.keyboard.press("ArrowRight")
    page.mouse.up()
    assert _events(page, "move") == [_move([("m1", 140, 160)])]
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert _box(page, "g-m2")[:2] == [200, 200]
    assert _keys(page)[-1] == {"key": "ArrowRight", "prevented": False}
    assert page_errors == []


# Shift plus the arrow keys resize the group


def test_shift_arrows_resize_it(page, page_errors, session):
    """Fails if Shift+arrow does not resize, moves the top-left, skips the
    store or the event, ignores the members' bound, fires at the bound, or
    stops taking a key held against the bound (the page would scroll)."""
    _serve(page, _stage(session))
    _focus(page, "#g-grp")
    page.keyboard.press("Shift+ArrowRight")
    assert _box(page, "g-grp") == [40, 80, 410, 240]
    assert _events(page, "group:resize") == [_resize(410, 240)]
    assert _record(page)["nodes"] == {
        "grp": {"x": 40, "y": 80, "w": 410, "h": 240, "base": {"x": 40, "y": 80}}
    }
    page.keyboard.press("Shift+ArrowDown")
    assert _box(page, "g-grp") == [40, 80, 410, 250]
    assert _events(page, "group:resize") == [_resize(410, 240), _resize(410, 250)]

    _, _, right, _ = page.evaluate(MEMBERS, ["g-m1", "g-m2"])
    bound = max(160, right - 40)
    assert bound < 400, "the members must bind below the starting width"
    widths = []
    width = 410
    while width > bound:
        width = max(bound, width - 10)
        widths.append(width)
    _clear(page)
    for _ in range(len(widths) + 1):
        page.keyboard.press("Shift+ArrowLeft")
    assert _events(page, "group:resize") == [_resize(w, 250) for w in widths]
    assert _box(page, "g-grp") == [40, 80, bound, 250]
    assert [key["prevented"] for key in _keys(page)] == [True] * (len(widths) + 1)
    assert _record(page)["nodes"]["grp"]["w"] == bound
    assert _events(page, "move") == []
    assert page_errors == []


def test_a_group_that_is_not_resizable_ignores_shift_arrows(page, page_errors, session):
    """Fails if the keyboard resize skips the check for the group's handle."""
    _serve(page, _stage(session, group=_group(resizable=False)))
    _focus(page, "#g-grp")
    page.keyboard.press("Shift+ArrowRight")
    assert _box(page, "g-grp") == [40, 80, 400, 240]
    assert _events(page, "group:resize", "move") == []
    assert _keys(page) == [{"key": "ArrowRight", "prevented": False}]
    assert _record(page) == {"view": IDENTITY_VIEW}
    assert page_errors == []


# Members are described by their group's title


def _described(page: Page, element_id: str) -> str | None:
    return page.locator(f"#{element_id}").get_attribute("aria-describedby")


def test_members_are_described_by_the_group_title(page, page_errors, session):
    """Fails if the title has no id, the pass does not run on mount or on a
    reconcile, changeGroup does not update it, a node naming a group this
    stage does not show is described, or writing it schedules a reconcile."""
    nodes = _members() + [
        _node("n1", 600, 100),
        _node("n2", 600, 300, group="ghost"),
    ]
    _serve(page, _stage(session, nodes=nodes))
    assert _described(page, "g-m1") == "g-grp-title"
    assert _described(page, "g-m2") == "g-grp-title"
    title = page.evaluate("() => document.getElementById('g-grp-title').textContent")
    assert title == "Group"
    assert _described(page, "g-n1") is None
    assert _described(page, "g-n2") is None
    assert _described(page, "g-grp") is None
    rendered = len(_events(page, "rendered"))
    rh._frames(page, 4)
    assert len(_events(page, "rendered")) == rendered

    assert _groups(page, "setMember", "m1", None) is True
    assert _described(page, "g-m1") is None
    assert _groups(page, "setMember", "n1", "grp") is True
    assert _described(page, "g-n1") == "g-grp-title"

    swapped = rh._html(session, _node("n2", 600, 300, group="grp"))
    rh._mutate(page, rh._replace("#g-n2", swapped), reconcile="g")
    assert _described(page, "g-n2") == "g-grp-title"
    assert page_errors == []


def test_an_apps_own_aria_describedby_is_kept(page, page_errors, session):
    """Fails if the engine writes over or removes a value it did not write,
    whether the app rendered it or set it after the engine wrote its own."""
    m1 = _node("m1", 80, 120, group="grp", extra_attrs={"aria-describedby": "own"})
    _serve(page, _stage(session, nodes=[m1, _members()[1]]))
    assert _described(page, "g-m1") == "own"
    assert _described(page, "g-m2") == "g-grp-title"
    assert _groups(page, "setMember", "m1", None) is True
    assert _described(page, "g-m1") == "own"

    page.evaluate(
        "() => document.getElementById('g-m2').setAttribute('aria-describedby', 'mine')"
    )
    assert _groups(page, "setMember", "m2", None) is True
    assert _described(page, "g-m2") == "mine"
    assert page_errors == []


def test_a_stage_without_groups_takes_no_key_and_writes_no_description(
    page, page_errors, session
):
    """Fails if a stage with no groups takes an arrow key or describes a node
    that names a group it does not show."""
    nodes = [
        _node("n1", 80, 120, extra_attrs={"tabindex": "0"}),
        _node("n2", 400, 120, group="ghost"),
    ]
    _serve(page, _stage(session, nodes=nodes, with_group=False))
    assert _described(page, "g-n1") is None
    assert _described(page, "g-n2") is None
    _focus(page, "#g-n1")
    page.keyboard.press("ArrowRight")
    assert _keys(page) == [{"key": "ArrowRight", "prevented": False}]
    assert _events(page, "move") == []
    assert _box(page, "g-n1")[:2] == [80, 120]
    assert page_errors == []
