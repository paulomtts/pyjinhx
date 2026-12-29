"""Keyboard access to the edges of a stage with focusable_edges, in real chromium.

With the stage marker on, each drawn edge's visible path is a tab stop that
Enter and Space select through the click's own sequence, named for assistive
technology and marked pressed while selected; its decoration is hidden. With
the marker off nothing changes. Focus, key events, computed styles and
attributes written at draw time exist only in a real DOM, so every stage is
served from a real origin with the graph CSS applied and starts from a
persisted identity view, where nodes sit at their data coordinates.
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
IDENTITY = json.dumps({"view": {"x": 0, "y": 0, "k": 1}})
FOCUS_ATTRS = ["tabindex", "role", "aria-label", "aria-pressed", "aria-hidden"]

# Recorded at dispatch, from before the asset runs. The keydown listener is on
# the document, so it runs after the stage's own and sees whether it was taken.
# __plane and __edge find a stage's own plane, and an edge's visible path in it.
SETUP = """window.__events = [];
['before-select', 'select', 'before-select-edge', 'select-edge', 'deselect', 'move'].forEach(
    (name) => document.addEventListener('pjx:graph:' + name, (event) => window.__events.push({
        type: name, detail: event.detail, target: event.target.id,
        cancelable: event.cancelable})));
window.__keys = [];
document.addEventListener('keydown', (event) => window.__keys.push(
    {key: event.key, prevented: event.defaultPrevented}));
window.__plane = (stage) => document.querySelector('#' + stage
    + ' > .pjx-graph__canvas > .pjx-graph__viewport > svg.pjx-graph__edge-plane');
window.__edge = (stage, id) => Array.from(
    window.__plane(stage).querySelectorAll(':scope > path.pjx-graph__edge'))
    .find((path) => path.getAttribute('data-edge-id') === id) || null;"""

# The screen point halfway along an edge's hit path in a stage's own plane.
EDGE_POINT = """([stage, id]) => {
    const hit = Array.from(window.__plane(stage).querySelectorAll(
        ':scope > path.pjx-graph__edge-hit'))
        .find((path) => path.getAttribute('data-edge-id') === id);
    const mid = hit.getPointAtLength(hit.getTotalLength() / 2);
    const at = new DOMPoint(mid.x, mid.y).matrixTransform(hit.getScreenCTM());
    return [at.x, at.y];
}"""

# Calls an instance method; a throw comes back as its message.
CALL = """([stage, method, args]) => {
    try {
        const value = pjx.graph.get(document.getElementById(stage))[method](...args);
        return {value: value === undefined ? null : value};
    } catch (error) {
        return {error: error.message};
    }
}"""

# The FOCUS_ATTRS an element carries, by name.
PICK = """(el, names) => Object.fromEntries(names.filter((n) => el.hasAttribute(n))
    .map((n) => [n, el.getAttribute(n)]))"""


def _node(node_id: str, x: float, y: float, stage_id: str = "g", **kw) -> PJXGraphNode:
    kw.setdefault("title", node_id)
    return PJXGraphNode(id=f"{stage_id}-{node_id}", node_id=node_id, x=x, y=y, **kw)


def _pair(stage_id: str = "g", **kw) -> list[PJXGraphNode]:
    """Nodes a and b on one line, so an edge from a to b lies inside the canvas.
    kw goes to a only, so out_ports=("ok",) gives a a port to wire from."""
    return [_node("a", 10, 10, stage_id, **kw), _node("b", 330, 10, stage_id)]


def _edge(edge_id: str, src: str = "a", dst: str = "b", **keys: str) -> dict[str, str]:
    return {"id": edge_id, "from": src, "to": dst, **keys}


def _edges(session, *edges: dict[str, str], stage_id: str = "g") -> Markup:
    layer = PJXGraphEdges(id=f"{stage_id}-edges", edges=list(edges))
    return Markup(render(layer, session))


def _stage(session, nodes: list, stage_id: str = "g", edges=None, **graph) -> str:
    """Stage stage_id under the flow storage key; focusable_edges is on unless given."""
    if edges is not None:
        graph["edges"] = edges
    graph.setdefault("storage_key", "flow")
    graph.setdefault("focusable_edges", True)
    layer = PJXGraphNodes(
        id=f"{stage_id}-nodes",
        nodes_html=PJXGraphNodes.join(render(node, session) for node in nodes),
    )
    return render(PJXGraph(id=stage_id, nodes=layer, **graph), session)


def _around(stage: str) -> str:
    """The stage between two buttons, so Tab has somewhere to come from and go to."""
    return (
        f'<button id="before">before</button>{stage}<button id="after">after</button>'
    )


def _serve(page: Page, body: str, css: str = "") -> None:
    """Seed an identity view, record events and keys, load body; wait until ready."""
    page.add_init_script(
        f"localStorage.setItem({json.dumps(RECORD)}, {json.dumps(IDENTITY)});"
    )
    page.add_init_script(SETUP)
    asset = ASSET.read_text(encoding="utf-8")
    html = (
        f"<html><head><style>{CSS}{css}</style></head>"
        f"<body>{body}<script>{asset}</script></body></html>"
    )
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_function(
        """() => Array.from(document.querySelectorAll('[data-pjx-graph]'))
            .every(s => !pjx.graph.get(s) || s.hasAttribute('data-pjx-graph-ready'))""",
        timeout=5000,
    )


def _events(page: Page, *kinds: str) -> list[dict]:
    events = page.evaluate("() => window.__events")
    return [e for e in events if not kinds or e["type"] in kinds]


def _forget(page: Page) -> None:
    page.evaluate("() => { window.__events = []; window.__keys = []; }")


def _keys(page: Page, key: str) -> list[bool]:
    """Whether each keydown of key seen on the document was prevented, in order."""
    keys = page.evaluate("() => window.__keys")
    return [k["prevented"] for k in keys if k["key"] == key]


def _ev(kind: str, edge_id: str, target: str = "g") -> dict:
    return {
        "type": kind,
        "detail": {"id": edge_id},
        "target": target,
        "cancelable": kind.startswith("before-"),
    }


def _veto(page: Page, kind: str) -> None:
    page.evaluate(
        "kind => document.addEventListener('pjx:graph:' + kind,"
        " (event) => event.preventDefault())",
        kind,
    )


def _attrs(page: Page, edge_id: str, stage_id: str = "g") -> dict[str, str]:
    """The FOCUS_ATTRS the visible path of edge_id carries, by name."""
    return page.evaluate(
        f"([stage, id, names]) => ({PICK})(window.__edge(stage, id), names)",
        [stage_id, edge_id, FOCUS_ATTRS],
    )


def _plane_attrs(page: Page, stage_id: str = "g") -> list[dict]:
    """Every element of the stage's own plane, in DOM order: class and FOCUS_ATTRS."""
    return page.evaluate(
        f"""([stage, names]) => Array.from(window.__plane(stage).children).map(
            (el) => ({{cls: el.getAttribute('class'), attrs: ({PICK})(el, names)}}))""",
        [stage_id, FOCUS_ATTRS],
    )


def _wire_attrs(page: Page) -> dict[str, str] | None:
    """The FOCUS_ATTRS of stage g's wire ghost, or None when there is none."""
    return page.evaluate(
        f"""(names) => {{
            const wire = window.__plane('g').querySelector(':scope > path.pjx-graph__wire');
            return wire ? ({PICK})(wire, names) : null;
        }}""",
        FOCUS_ATTRS,
    )


def _hold_wire(page: Page) -> None:
    """Press node a's out-port ok and drag past the slop, without releasing."""
    box = page.locator(
        '#g-a [data-pjx-graph-port="out"][data-port="ok"]'
    ).bounding_box()
    assert box is not None
    x, y = round(box["x"] + box["width"] / 2), round(box["y"] + box["height"] / 2)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 120, steps=6)


def _tab_from(page: Page, selector: str = "#before") -> None:
    page.focus(selector)
    page.keyboard.press("Tab")


def _focused(page: Page) -> dict:
    """The focused element's id, data-edge-id and class."""
    return page.evaluate(
        """() => { const a = document.activeElement;
            return {id: a.id, edge: a.getAttribute('data-edge-id'),
                    cls: a.getAttribute('class')}; }"""
    )


def _focus_edge(page: Page, edge_id: str, stage_id: str = "g") -> None:
    page.evaluate(
        "([stage, id]) => window.__edge(stage, id).focus()", [stage_id, edge_id]
    )


def _click_edge(page: Page, edge_id: str, stage_id: str = "g") -> None:
    x, y = page.evaluate(EDGE_POINT, [stage_id, edge_id])
    page.mouse.click(x, y)


def _call(page: Page, method: str, *args, stage_id: str = "g") -> dict:
    return page.evaluate(CALL, [stage_id, method, list(args)])


# Drawing


def test_off_writes_no_focus_markup_and_tab_skips_edges(page, page_errors, session):
    """Fails if the engine writes tabindex, role, aria-label, aria-pressed or
    aria-hidden on a drawn path, label or wire ghost without the stage marker,
    which would also make Tab stop on an edge."""
    edges = _edges(session, _edge("e1", label="go"))
    stage = _stage(
        session, _pair(out_ports=("ok",)), edges=edges, focusable_edges=False
    )
    _serve(page, _around(stage))
    assert (
        page.evaluate("() => window.__plane('g').getAttribute('aria-hidden')") == "true"
    )
    assert _plane_attrs(page) == [
        {"cls": "pjx-graph__edge-hit", "attrs": {}},
        {"cls": "pjx-graph__edge", "attrs": {}},
        {"cls": "pjx-graph__edge-label", "attrs": {}},
    ]
    _tab_from(page)
    assert _focused(page)["id"] == "after"
    _hold_wire(page)
    assert _wire_attrs(page) == {}
    page.mouse.up()
    assert page_errors == []


NAMED = [
    _edge("e1", aria_label="Retry path", label="retry"),
    _edge("e2", label="go"),
    _edge("e3"),
    _edge("e4", aria_label='<b>"x"</b> & y'),
]


@pytest.mark.parametrize(
    ("edge_id", "name"),
    [
        ("e1", "Retry path"),
        ("e2", "go"),
        ("e3", "Edge from a to b"),
        ("e4", '<b>"x"</b> & y'),
    ],
    ids=["aria-label", "label", "ends", "markup"],
)
def test_accessible_name_prefers_aria_label_then_label_then_ends(
    page, page_errors, session, edge_id, name
):
    """Fails if the visible path is not a button tab stop, or its aria-label
    does not take data-aria-label first, then data-label, then "Edge from
    <from> to <to>", or a name with markup is parsed instead of set as text."""
    _serve(page, _stage(session, _pair(), edges=_edges(session, *NAMED)))
    assert _attrs(page, edge_id) == {
        "tabindex": "0",
        "role": "button",
        "aria-label": name,
        "aria-pressed": "false",
    }
    assert page_errors == []


@pytest.mark.parametrize("mode", ["path", "horizontal"])
def test_decoration_is_hidden_when_on(page, page_errors, session, mode):
    """Fails if the template keeps the plane hidden, or the engine leaves the
    hit path, the label text in either label mode, or the wire ghost without
    aria-hidden="true" once the plane is exposed."""
    edges = _edges(session, _edge("e1", label="go"))
    stage = _stage(session, _pair(out_ports=("ok",)), edges=edges, edge_labels=mode)
    _serve(page, stage)
    assert (
        page.evaluate("() => window.__plane('g').hasAttribute('aria-hidden')") is False
    )
    decoration = [el for el in _plane_attrs(page) if el["cls"] != "pjx-graph__edge"]
    assert decoration == [
        {"cls": "pjx-graph__edge-hit", "attrs": {"aria-hidden": "true"}},
        {"cls": "pjx-graph__edge-label", "attrs": {"aria-hidden": "true"}},
    ]
    _hold_wire(page)
    assert _wire_attrs(page) == {"aria-hidden": "true"}
    page.mouse.up()
    assert page_errors == []


def test_an_edge_with_an_empty_id_is_not_a_tab_stop(page, page_errors, session):
    """Fails if an edge with an empty id gets tabindex, role, aria-label or
    aria-pressed, or its hit path is left exposed."""
    span = '<span hidden data-pjx-graph-edge data-edge-id="" data-from="a" data-to="b"></span>'
    edges = Markup(span) + _edges(session, _edge("e1"))
    _serve(page, _around(_stage(session, _pair(), edges=edges)))
    assert _attrs(page, "") == {}
    hits = [
        el["attrs"] for el in _plane_attrs(page) if el["cls"] == "pjx-graph__edge-hit"
    ]
    assert hits == [{"aria-hidden": "true"}, {"aria-hidden": "true"}]
    _tab_from(page)
    assert _focused(page)["edge"] == "e1"
    assert page_errors == []


def test_aria_pressed_follows_the_selection(page, page_errors, session):
    """Fails if mark() toggles the selected class without aria-pressed, or a
    redraw does not put aria-pressed="true" back on the selected edge."""
    _serve(
        page, _stage(session, _pair(), edges=_edges(session, _edge("e1"), _edge("e2")))
    )

    def pressed() -> list[str]:
        return [_attrs(page, e)["aria-pressed"] for e in ("e1", "e2")]

    _click_edge(page, "e1")
    assert pressed() == ["true", "false"]
    _call(page, "drawEdges")
    assert pressed() == ["true", "false"]
    _click_edge(page, "e2")
    assert pressed() == ["false", "true"]
    _call(page, "select", "a")
    assert pressed() == ["false", "false"]
    _click_edge(page, "e1")
    _call(page, "deselect")
    assert pressed() == ["false", "false"]
    assert page_errors == []


def test_changing_data_aria_label_redraws_the_name(page, page_errors, session):
    """Fails if data-aria-label is not in the engine's WATCHED list, so a change
    to it on a span does not redraw the edge with the new name."""
    edges = _edges(session, _edge("e1", aria_label="Old"))
    _serve(page, _stage(session, _pair(), edges=edges))
    page.evaluate(
        """() => document.querySelector('#g-edges [data-edge-id="e1"]')
            .setAttribute('data-aria-label', 'New')"""
    )
    page.wait_for_function(
        "() => window.__edge('g', 'e1').getAttribute('aria-label') === 'New'",
        timeout=2000,
    )
    assert page_errors == []


def test_the_marker_is_read_at_each_draw(page, page_errors, session):
    """Fails if the engine reads data-pjx-graph-focusable-edges once at mount
    instead of at each draw."""
    edges = _edges(session, _edge("e1"))
    _serve(page, _stage(session, _pair(), edges=edges, focusable_edges=False))
    assert _attrs(page, "e1") == {}
    page.evaluate(
        "() => document.getElementById('g')"
        ".setAttribute('data-pjx-graph-focusable-edges', '')"
    )
    _call(page, "drawEdges")
    assert _attrs(page, "e1")["tabindex"] == "0"
    page.evaluate(
        "() => document.getElementById('g')"
        ".removeAttribute('data-pjx-graph-focusable-edges')"
    )
    _call(page, "drawEdges")
    assert _attrs(page, "e1") == {}
    assert page_errors == []


# Keys


def test_tab_reaches_an_edge_and_enter_selects_it(page, page_errors, session):
    """End to end. Fails if the visible path is not a named button tab stop,
    Enter does not run the click's sequence, the key is not prevented, the
    selected path lacks the selected class or aria-pressed="true", or focus
    leaves the edge."""
    edges = _edges(session, _edge("e1"), _edge("e2"))
    _serve(page, _around(_stage(session, _pair(), edges=edges)))
    _tab_from(page)
    assert _focused(page)["edge"] == "e1"
    assert _attrs(page, "e1") == {
        "tabindex": "0",
        "role": "button",
        "aria-label": "Edge from a to b",
        "aria-pressed": "false",
    }
    page.keyboard.press("Enter")
    assert _events(page) == [_ev("before-select-edge", "e1"), _ev("select-edge", "e1")]
    assert _focused(page)["edge"] == "e1"
    assert _focused(page)["cls"] == "pjx-graph__edge pjx-graph__edge--selected"
    assert _attrs(page, "e1")["aria-pressed"] == "true"
    assert _keys(page, "Enter") == [True]
    _forget(page)
    page.keyboard.press("Enter")
    assert _events(page) == []
    assert page_errors == []


def test_space_selects_and_is_prevented(page, page_errors, session):
    """Fails if Space is not handled like Enter, or its keydown is not
    prevented, which would scroll the page."""
    _serve(page, _stage(session, _pair(), edges=_edges(session, _edge("e1"))))
    _focus_edge(page, "e1")
    page.keyboard.press("Space")
    assert _events(page) == [_ev("before-select-edge", "e1"), _ev("select-edge", "e1")]
    assert _keys(page, " ") == [True]
    assert page_errors == []


def test_a_vetoed_before_select_edge_selects_nothing_by_key(page, page_errors, session):
    """Fails if the key handler selects without going through choose(), so a
    canceled before-select-edge is ignored, or a vetoed key is not prevented."""
    _serve(page, _stage(session, _pair(), edges=_edges(session, _edge("e1"))))
    _veto(page, "before-select-edge")
    _focus_edge(page, "e1")
    page.keyboard.press("Enter")
    assert _events(page) == [_ev("before-select-edge", "e1")]
    assert _focused(page)["cls"] == "pjx-graph__edge"
    assert _attrs(page, "e1")["aria-pressed"] == "false"
    assert _keys(page, "Enter") == [True]
    assert page_errors == []


def test_a_key_selection_replaces_a_node_selection(page, page_errors, session):
    """Fails if the key path bypasses choose(), so the node keeps its selected
    class or a deselect fires between the node and the edge."""
    _serve(page, _stage(session, _pair(), edges=_edges(session, _edge("e1"))))
    _call(page, "select", "a")
    _forget(page)
    _focus_edge(page, "e1")
    page.keyboard.press("Enter")
    assert _events(page) == [_ev("before-select-edge", "e1"), _ev("select-edge", "e1")]
    assert (
        page.evaluate(
            "() => document.querySelectorAll('.pjx-graph__node--selected').length"
        )
        == 0
    )
    assert page_errors == []


def test_modified_and_foreign_keys_are_left_alone(page, page_errors, session):
    """Fails if the handler selects on Ctrl+Enter or Meta+Enter, or takes an
    arrow key (plain, Shift or Alt) on a focused edge."""
    _serve(page, _stage(session, _pair(), edges=_edges(session, _edge("e1"))))
    _focus_edge(page, "e1")
    for key in (
        "Control+Enter",
        "Meta+Enter",
        "ArrowRight",
        "Shift+ArrowRight",
        "Alt+ArrowRight",
    ):
        page.keyboard.press(key)
    assert _events(page) == []
    assert _keys(page, "Enter") == [False, False]
    assert _keys(page, "ArrowRight") == [False, False, False]
    assert _focused(page)["edge"] == "e1"
    assert page_errors == []


NESTED_CSS = (
    "#g-a { width: 700px; } #in { width: 600px; }"
    " #in > .pjx-graph__canvas { min-height: 0; height: 200px; }"
)


def test_a_nested_stage_edge_key_is_left_to_the_nested_stage(
    page, page_errors, session
):
    """Fails if Enter on the inner stage's edge does not select it in the inner
    stage, or also selects or fires in the outer stage. The inner handler
    prevents the key first, so the outer stage's own-plane check is a second
    guard that this test cannot isolate; the test pins the observable result."""
    inner_edges = _edges(session, _edge("e1"), stage_id="in")
    inner = _stage(session, _pair("in"), "in", edges=inner_edges)
    outer = [_node("a", 20, 20, icon=Markup(inner)), _node("b", 800, 20)]
    _serve(page, _stage(session, outer, edges=_edges(session, _edge("e1"))), NESTED_CSS)
    _focus_edge(page, "e1", "in")
    page.keyboard.press("Enter")
    assert _events(page) == [
        _ev("before-select-edge", "e1", "in"),
        _ev("select-edge", "e1", "in"),
    ]
    assert page.evaluate("() => window.__edge('g', 'e1').getAttribute('class')") == (
        "pjx-graph__edge"
    )
    assert page_errors == []


def test_inside_a_modal_dialog_tab_enter_and_escape_work(page, page_errors, session):
    """Fails if an edge cannot be reached by Tab inside a modal dialog, Enter
    does not select it there, or the handler takes Escape so the dialog stays
    open."""
    stage = _stage(session, _pair(), edges=_edges(session, _edge("e1")))
    body = (
        f'<dialog id="d"><button id="before">before</button>{stage}</dialog>'
        "<script>document.getElementById('d').showModal();</script>"
    )
    _serve(page, body, "#d { width: 640px; }")
    _tab_from(page)
    assert _focused(page)["edge"] == "e1"
    page.keyboard.press("Enter")
    assert _events(page) == [_ev("before-select-edge", "e1"), _ev("select-edge", "e1")]
    page.keyboard.press("Escape")
    assert page.evaluate("() => document.getElementById('d').open") is False
    assert _keys(page, "Escape") == [False]
    assert page_errors == []


# Focus across redraws


def test_focus_survives_a_redraw(page, page_errors, session):
    """Fails if drawAll does not find the focused edge again by its id and
    focus the new path before pjx:graph:redraw fires, or the restored path
    loses its selected class or aria-pressed="true"."""
    _serve(
        page, _stage(session, _pair(), edges=_edges(session, _edge("e1"), _edge("e2")))
    )
    _focus_edge(page, "e2")
    page.keyboard.press("Enter")
    page.evaluate(
        """() => {
            window.__seen = [];
            document.getElementById('g').addEventListener('pjx:graph:redraw', () => {
                const a = document.activeElement;
                window.__seen.push([a.getAttribute('data-edge-id'), a.getAttribute('class')]);
            });
            window.__old = document.activeElement;
            document.querySelector('#g-edges [data-edge-id="e2"]')
                .setAttribute('data-state', 'busy');
        }"""
    )
    page.wait_for_function("() => window.__seen.length > 0", timeout=2000)
    assert page.evaluate("() => window.__seen[0]") == [
        "e2",
        "pjx-graph__edge pjx-graph__edge--busy pjx-graph__edge--selected",
    ]
    assert page.evaluate("() => document.activeElement !== window.__old") is True
    assert _attrs(page, "e2")["aria-pressed"] == "true"
    page.evaluate(
        """() => { window.__old = document.activeElement;
            pjx.graph.get(document.getElementById('g')).drawEdges(); }"""
    )
    assert page.evaluate("() => document.activeElement !== window.__old") is True
    assert _focused(page)["edge"] == "e2"
    assert page_errors == []


def test_a_removed_focused_edge_drops_focus_without_error(page, page_errors, session):
    """Fails if the restore throws, or focuses some other edge, when the
    focused edge is no longer drawn after the redraw."""
    _serve(
        page, _stage(session, _pair(), edges=_edges(session, _edge("e1"), _edge("e2")))
    )
    _focus_edge(page, "e1")
    page.evaluate(
        "() => document.querySelector('#g-edges [data-edge-id=\"e1\"]').remove()"
    )
    page.wait_for_function("() => window.__edge('g', 'e1') === null", timeout=2000)
    assert page.evaluate("() => document.activeElement === document.body") is True
    assert page_errors == []


def test_a_redraw_never_steals_focus(page, page_errors, session):
    """Fails if the restore focuses an edge when no edge of this stage had
    focus before the redraw."""
    _serve(page, _around(_stage(session, _pair(), edges=_edges(session, _edge("e1")))))
    page.focus("#after")
    _call(page, "drawEdges")
    page.evaluate(
        """() => document.querySelector('#g-edges [data-edge-id="e1"]')
            .setAttribute('data-state', 'busy')"""
    )
    page.wait_for_function(
        "() => window.__edge('g', 'e1').classList.contains('pjx-graph__edge--busy')",
        timeout=2000,
    )
    assert _focused(page)["id"] == "after"
    assert page_errors == []


def test_a_focused_group_keeps_its_keys_and_focus_with_focusable_edges(
    page, page_errors, session
):
    """Fails if the edge key handler takes the arrows from a focused group, or
    the redraw the group's move causes puts focus on an edge."""
    group = PJXGraphGroup(
        id="g-grp", group_id="grp", x=40, y=80, width=400, height=240, title="Group"
    )
    nodes = [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]
    edges = _edges(session, _edge("e1", "m1", "m2"))
    _serve(page, _stage(session, nodes, edges=edges, groups=group))
    page.focus("#g-grp")
    page.keyboard.press("ArrowRight")
    assert [e["detail"]["id"] for e in _events(page, "move")] == ["grp"]
    assert _keys(page, "ArrowRight") == [True]
    assert _focused(page)["id"] == "g-grp"
    assert page_errors == []


# Styling

STROKE = """([stage, id]) => {
    const s = getComputedStyle(window.__edge(stage, id));
    return [s.stroke, s.strokeWidth];
}"""


def test_the_focused_edge_shows_the_focus_stroke(page, page_errors, session):
    """Fails if pjx_graph.css has no :focus-visible rule for the visible edge
    taking --pjx-graph-edge-focus and --pjx-graph-edge-focus-width with their
    light fallbacks, or the selected stroke overrides it on a focused edge."""
    edges = _edges(session, _edge("e1"), _edge("e2"))
    _serve(page, _around(_stage(session, _pair(), edges=edges)))
    _tab_from(page)
    assert page.evaluate(STROKE, ["g", "e1"]) == ["rgb(63, 63, 70)", "3px"]
    assert page.evaluate(STROKE, ["g", "e2"]) == ["rgb(228, 228, 231)", "1.5px"]
    page.keyboard.press("Enter")
    assert page.evaluate(STROKE, ["g", "e1"]) == ["rgb(63, 63, 70)", "3px"]
    assert page_errors == []


def test_focusable_edges_turned_on_at_runtime_are_exposed(page, session):
    """Fails when only the template drops the edge plane's aria-hidden: edges
    made tab stops later would be hidden from a screen reader."""
    edges = _edges(session, _edge("e1"))
    _serve(page, _stage(session, _pair(), edges=edges, focusable_edges=False))
    plane = "#g svg.pjx-graph__edge-plane"
    assert page.get_attribute(plane, "aria-hidden") == "true"

    page.evaluate(
        """() => { const root = document.getElementById('g');
            root.setAttribute('data-pjx-graph-focusable-edges', '');
            pjx.graph.get(root).drawEdges(); }"""
    )

    assert page.get_attribute(plane, "aria-hidden") is None
