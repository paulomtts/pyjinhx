"""Edges drawn over their own end nodes, and the wire from a handle inside one.

What is "over" is read from painted pixels, not from the DOM: a line is red, a
selected one blue, a focused one green, and the nodes are pale.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from markupsafe import Markup

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_edges import PJXGraphEdges
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page

UI = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins"
ASSET = (UI / "pjx_graph" / "pjx_graph.js").read_text(encoding="utf-8")
CSS = "".join(
    (UI / name / f"{name}.css").read_text(encoding="utf-8")
    for name in ("pjx_graph", "pjx_graph_node")
)
COLOURS = (
    ":root{--pjx-graph-edge-stroke:#f00;--pjx-graph-edge-width:6px;"
    "--pjx-graph-wire-stroke:#f00;--pjx-graph-selected:#00f;"
    "--pjx-graph-edge-focus:#0f0;--pjx-graph-edge-focus-width:6px;"
    "--pjx-graph-wire-dash:0}"
    ".pjx-graph__canvas{height:500px}"
)
URL = "http://pjx.test/"
OVER = ".pjx-graph__edge-over"


def _window(
    node_id: str,
    x: int,
    y: int,
    width: int = 300,
    height: int = 200,
    handle: str = "",
    body: str = "",
) -> str:
    """A node with an in-port and, when handle is set, an out-port inside it."""
    port = (
        f'<span class="pjx-graph__port" data-pjx-graph-port="out" data-port="step"'
        f' data-side="right" {handle} style="position:absolute;left:40px;'
        f'top:{height // 2 - 6}px"></span>'
        if handle
        else ""
    )
    return (
        f'<div id="{node_id}" class="pjx-graph__node" data-node-id="{node_id}"'
        f' data-x="{x}" data-y="{y}" style="width:{width}px;height:{height}px;'
        f'padding:0;background:#dde">{body}{port}'
        '<span class="pjx-graph__port pjx-graph__port--in" data-pjx-graph-port="in">'
        "</span></div>"
    )


def _a(**kw) -> str:
    return _window("a", 30, 120, handle=kw.pop("handle", "data-plain"), **kw)


B = _window("b", 600, 180, 120, 80)
FRONT = _window("c", 230, 150, 140, 140)


def _edge(**keys: str) -> dict[str, str]:
    return {"id": "e1", "from": "a", "to": "b", "port": "step", **keys}


def _serve(
    page: Page,
    session,
    nodes: list[str],
    edges: list[dict[str, str]],
    css: str = "",
    **graph,
) -> None:
    layer = PJXGraphNodes(id="g-nodes", nodes_html=Markup("".join(nodes)))
    spans = PJXGraphEdges(id="g-edges", edges=edges)
    stage = render(PJXGraph(id="g", nodes=layer, edges=spans, **graph), session)
    html = (
        f"<html><head><style>{CSS}{COLOURS}{css}</style></head>"
        f"<body style='margin:0'>{stage}<script>{ASSET}</script></body></html>"
    )
    page.set_viewport_size({"width": 900, "height": 520})
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_selector("#g[data-pjx-graph-ready]")
    _frames(page)


def _frames(page: Page) -> None:
    page.evaluate(
        "() => new Promise(d => requestAnimationFrame(() => requestAnimationFrame("
        "() => requestAnimationFrame(d))))"
    )


def _colour(page: Page, x: float, y: float) -> tuple[int, int, int]:
    shot = page.screenshot(clip={"x": x - 1, "y": y - 1, "width": 3, "height": 3})
    return tuple(
        page.evaluate(
            """async data => { const image = new Image();
            image.src = 'data:image/png;base64,' + data; await image.decode();
            const canvas = document.createElement('canvas');
            canvas.width = image.width; canvas.height = image.height;
            const context = canvas.getContext('2d'); context.drawImage(image, 0, 0);
            return Array.from(context.getImageData(1, 1, 1, 1).data).slice(0, 3); }""",
            base64.b64encode(shot).decode(),
        )
    )


def _inside(page: Page, node: str, path: str = "path.pjx-graph__edge") -> list:
    """Screen points of the plane's drawn path that fall inside node, off its
    ports and border."""
    return page.evaluate(
        """([node, path]) => {
            const line = document.querySelector('#g svg.pjx-graph__edge-plane ' + path);
            const box = document.getElementById(node).getBoundingClientRect();
            const points = [];
            for (let at = 0; at <= line.getTotalLength(); at += 3) {
                const p = line.getPointAtLength(at).matrixTransform(line.getScreenCTM());
                if (p.x > 1 && p.x < innerWidth - 1 && p.y > 1 && p.y < innerHeight - 1
                    && p.x > box.left + 12 && p.x < box.right - 12
                    && p.y > box.top + 4 && p.y < box.bottom - 4
                    && !document.elementsFromPoint(p.x, p.y).some(
                        el => el.matches('.pjx-graph__port'))) points.push([p.x, p.y]);
            }
            return points;
        }""",
        [node, path],
    )


def _share(
    page: Page, node: str, colour: str = "red", path: str = "path.pjx-graph__edge"
) -> float:
    """The share of the line's stretch inside node that is painted colour."""
    wanted = {"red": (255, 0, 0), "blue": (0, 0, 255), "green": (0, 255, 0)}[colour]
    points = _inside(page, node, path)
    assert len(points) > 5, f"the path barely crosses {node}"
    sample = points[:: max(1, len(points) // 12)]
    hits = sum(
        all(abs(a - b) < 70 for a, b in zip(_colour(page, *p), wanted, strict=True))
        for p in sample
    )
    return hits / len(sample)


def test_an_edge_that_does_not_ask_stays_under_its_node_and_adds_nothing(page, session):
    """Fails if a stage that never asks gets an overlay or any other change to a
    node's markup."""
    _serve(page, session, [_a(), B], [_edge()])

    assert _share(page, "a") == 0
    assert page.locator(OVER).count() == 0
    assert page.evaluate("() => document.getElementById('a').children.length") == 2


@pytest.mark.parametrize(
    ("over", "shown"),
    [("from", (1, 0)), ("to", (0, 1)), ("both", (1, 1))],
)
def test_the_end_the_edge_names_is_the_one_it_is_drawn_over(page, session, over, shown):
    """Fails if data-over is not read per end: the line stays hidden in a node it
    asked for, or shows over one it did not."""
    b = _window("b", 520, 180, 200, 80)
    b = b.replace(
        'data-pjx-graph-port="in">',
        'data-pjx-graph-port="in" data-port="deep" style="position:absolute;left:150px">',
    )
    _serve(page, session, [_a(), b], [_edge(over=over, to_port="deep")])

    assert (_share(page, "a") > 0.9, _share(page, "b") > 0.9) == tuple(map(bool, shown))


def test_a_node_stacked_in_front_still_covers_the_line(page, session):
    """Fails if the stretch is drawn in a layer of its own above every node."""
    _serve(page, session, [_a(), FRONT, B], [_edge(over="from")])

    assert _share(page, "c") == 0
    free = _inside(page, "a")
    assert _colour(page, *free[2]) == (255, 0, 0)


def test_restacking_by_z_index_or_by_order_needs_nothing_else(page, session):
    """Fails if what covers what is worked out by the engine and then kept."""
    _serve(page, session, [_a(), FRONT, B], [_edge(over="from")])
    right = page.evaluate(
        "() => document.getElementById('a').getBoundingClientRect().right"
    )
    # Where both windows are: only there can the copy in a cover c.
    both = [p for p in _inside(page, "c") if p[0] < right - 6]
    assert len(both) > 5
    assert _colour(page, *both[2]) != (255, 0, 0)

    page.evaluate("() => { document.getElementById('a').style.zIndex = '3'; }")
    _frames(page)
    assert _colour(page, *both[2]) == (255, 0, 0)

    page.evaluate("() => { document.getElementById('a').style.zIndex = ''; }")
    _frames(page)
    assert _colour(page, *both[2]) != (255, 0, 0)

    page.evaluate(
        "() => { const a = document.getElementById('a'); a.parentNode.append(a); }"
    )
    _frames(page)
    assert _colour(page, *both[2]) == (255, 0, 0)


def test_a_press_where_the_line_crosses_reaches_what_is_in_the_node(page, session):
    """Fails if the copy takes pointer events: a control under the line is dead."""
    button = (
        '<button id="press" style="position:absolute;left:60px;top:60px;width:230px;'
        'height:90px" onclick="window.pressed = true">x</button>'
    )
    _serve(page, session, [_a(body=button), B], [_edge(over="from")])
    point = next(p for p in _inside(page, "a") if p[0] > 130)
    assert _colour(page, *point) == (255, 0, 0)

    page.mouse.click(*point)

    assert page.evaluate("() => window.pressed") is True


def test_selection_and_state_show_on_the_stretch_over_the_node(page, session):
    """Fails if the copy is not re-marked with the edge it copies."""
    css = ".pjx-graph__edge--hot:not(.pjx-graph__edge--selected){stroke:#0f0}"
    _serve(page, session, [_a(), B], [_edge(over="from", state="hot")], css=css)
    assert _share(page, "a", "green") > 0.9

    page.evaluate("() => pjx.graph.get(document.getElementById('g')).selectEdge('e1')")
    assert _share(page, "a", "blue") > 0.9

    page.evaluate("() => pjx.graph.get(document.getElementById('g')).deselect()")
    assert _share(page, "a", "green") > 0.9


def test_a_focused_edge_is_one_stop_one_name_and_shows_focus_over_the_node(
    page, session
):
    """Fails if the copy is a second tab stop or name, or keeps no focus look."""
    _serve(
        page,
        session,
        [_a(), B],
        [_edge(over="from", label="Reads")],
        focusable_edges=True,
    )

    assert page.locator("[tabindex='0'][data-edge-id='e1']").count() == 1
    assert page.get_by_role("button", name="Reads").count() == 1

    # The edge is the first stop: the plane around it is none.
    page.keyboard.press("Tab")
    _frames(page)
    assert (
        page.evaluate("() => document.activeElement.getAttribute('data-edge-id')")
        == "e1"
    )
    assert _share(page, "a", "green") > 0.9

    page.evaluate("() => pjx.graph.get(document.getElementById('g')).drawEdges()")
    assert _share(page, "a", "green") > 0.9

    page.evaluate("() => document.activeElement.blur()")
    assert _share(page, "a") > 0.9


@pytest.mark.parametrize("labels", ["path", "horizontal"])
def test_the_label_is_copied_over_the_node(page, session, labels):
    """Fails if only the line is copied, so its word is cut at the node."""
    _serve(
        page,
        session,
        [_a(), B],
        [_edge(over="from", label="Reads")],
        edge_labels=labels,
    )

    assert page.locator(f"#a {OVER} text").all_text_contents() == ["Reads"]


def _aligned(page: Page) -> None:
    assert _share(page, "a") > 0.9


def test_the_copy_follows_a_drag_and_a_resize(page, session):
    """Fails if the copy is not redrawn with its edge, or keeps an old box."""
    _serve(page, session, [_a(), B], [_edge(over="from")])
    box = page.locator("#a").bounding_box()
    assert box is not None

    page.mouse.move(box["x"] + 200, box["y"] + 20)
    page.mouse.down()
    page.mouse.move(box["x"] + 240, box["y"] + 60, steps=5)
    _aligned(page)
    page.mouse.up()
    _aligned(page)

    page.evaluate("() => { document.getElementById('a').style.width = '420px'; }")
    _frames(page)
    _aligned(page)
    assert (
        page.evaluate(f"() => document.querySelector('#a > {OVER}').clientWidth") >= 418
    )


@pytest.mark.parametrize("zoom", [-2, 2])
def test_the_copy_stays_on_its_line_through_zoom_and_pan(page, session, zoom):
    """Fails if the copy is placed in screen pixels instead of the node's own."""
    _serve(page, session, [_a(), B], [_edge(over="from")])

    page.evaluate("z => pjx.graph.get(document.getElementById('g')).zoomBy(z)", zoom)
    page.mouse.move(850, 480)
    page.mouse.down()
    page.mouse.move(830, 460, steps=3)
    page.mouse.up()
    _frames(page)

    _aligned(page)


def test_a_port_in_css_scaled_content_starts_the_line_seen_from_it(page, session):
    """Fails if the copy inherits the scale of the content instead of the node."""
    sheet = (
        '<div style="position:absolute;left:0;top:0;width:600px;height:400px;'
        'transform:scale(.5);transform-origin:0 0;background:#fda">'
        '<span class="pjx-graph__port" data-pjx-graph-port="out" data-port="step"'
        ' data-side="right" style="position:absolute;left:80px;top:188px"></span></div>'
    )
    _serve(page, session, [_window("a", 30, 120, body=sheet), B], [_edge(over="from")])

    _aligned(page)


def test_swaps_of_edges_and_nodes_keep_the_copy_right(page, session):
    """Fails if the copy is not rebuilt after the app replaces the edge spans, a
    node's content, or removes the copy as a morph does."""
    _serve(page, session, [_a(), B], [_edge(over="from")])
    asking = page.evaluate("() => document.getElementById('g-edges').innerHTML")

    page.evaluate(
        "() => document.querySelector('[data-pjx-graph-edge]').removeAttribute('data-over')"
    )
    _frames(page)
    assert page.locator(OVER).count() == 0
    assert _share(page, "a") == 0

    page.evaluate(
        "html => { document.getElementById('g-edges').innerHTML = html; }", asking
    )
    _frames(page)
    _aligned(page)

    page.evaluate(f"() => document.querySelector('#a > {OVER}').remove()")
    _frames(page)
    _aligned(page)

    page.evaluate(
        """() => { const a = document.getElementById('a');
            const port = a.querySelector('[data-port=step]').outerHTML;
            a.innerHTML = '<div style="position:relative;height:100%;background:#fda">'
                + '</div>' + port; }"""
    )
    _frames(page)
    _aligned(page)

    page.evaluate(
        f"""() => {{ const a = document.getElementById('a');
            const fresh = a.cloneNode(true);
            fresh.querySelector('{OVER}').remove(); a.replaceWith(fresh); }}"""
    )
    _frames(page)
    _aligned(page)
    assert page.locator(f"#a > {OVER}").count() == 1


def test_a_copy_left_in_restored_markup_is_replaced_not_doubled(page, session):
    """Fails if a copy from a saved page stays beside the one drawn anew."""
    stale = '<svg class="pjx-graph__edge-over" aria-hidden="true"></svg>'
    _serve(page, session, [_a(body=stale), B], [_edge(over="from")])

    assert page.locator(f"#a > {OVER}").count() == 1
    _aligned(page)


def test_drawing_the_copies_does_not_schedule_another_draw(page, session):
    """Fails if the engine reconciles on its own copies, drawing forever."""
    _serve(page, session, [_a(), FRONT, B], [_edge(over="both")])

    draws = page.evaluate(
        """() => new Promise(done => { let n = 0;
            document.addEventListener('pjx:graph:redraw', () => n++);
            setTimeout(() => done(n), 500); })"""
    )

    assert draws == 0


def _wire_from_the_handle(page: Page) -> tuple[float, float]:
    box = page.locator("#a [data-port=step]").bounding_box()
    assert box is not None
    start = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(700, start[1] + 10, steps=8)
    _frames(page)
    return start


@pytest.mark.parametrize("asks", [True, False])
def test_a_wire_from_a_handle_follows_what_the_handle_asks(page, session, asks):
    """Fails if the wire ignores data-over on its handle, or is drawn over a
    node whose handle does not ask."""
    handle = "data-over" if asks else "data-plain"
    _serve(page, session, [_a(handle=handle), B], [])
    wire = "path.pjx-graph__wire"

    _wire_from_the_handle(page)
    shown = _share(page, "a", path=wire)
    assert shown > 0.9 if asks else shown == 0

    page.evaluate("() => pjx.graph.get(document.getElementById('g')).drawEdges()")
    assert page.locator(f"#a {OVER} .pjx-graph__wire").count() == int(asks)

    page.mouse.up()
    _frames(page)
    assert page.locator(OVER).count() == 0


def test_an_end_hidden_in_a_collapsed_group_gets_no_copy(page, session):
    """Fails if the copy is made for a member that is not shown."""
    _serve(page, session, [_a(), B], [_edge(over="both")])

    page.evaluate("() => { document.getElementById('a').style.display = 'none'; }")
    _frames(page)

    assert page.locator(f"#a > {OVER}").count() == 0


def test_two_overlapping_windows_each_show_their_own_line(page, session):
    """Fails if the lines share one level: no single one shows the back window's
    line over it and still keeps it under the front window."""
    front = _window("c", 230, 150, 300, 200, handle="data-plain").replace(
        'data-port="step"', 'data-port="other"'
    )
    edges = [
        _edge(over="from"),
        {"id": "e2", "from": "c", "to": "b", "port": "other", "over": "from"},
    ]
    _serve(page, session, [_a(), front, B], edges)

    assert _share(page, "c", path="path.pjx-graph__edge[data-edge-id=e2]") > 0.9
    covered = _inside(page, "c", "path.pjx-graph__edge[data-edge-id=e1]")
    left = page.evaluate(
        "() => document.getElementById('a').getBoundingClientRect().right"
    )
    assert _colour(page, *next(p for p in covered if p[0] < left - 6)) != (255, 0, 0)


def test_a_graph_nested_in_an_asking_node_draws_once_and_keeps_its_own_lines(
    page, session
):
    """Fails if a nested stage's copies or the outer node's set off draws without
    end, or the outer stage copies the inner stage's lines."""
    inner = render(
        PJXGraph(
            id="in",
            nodes=PJXGraphNodes(
                id="in-nodes",
                nodes_html=Markup(
                    _window("x", 0, 0, 40, 30, handle="data-plain")
                    + _window("y", 120, 40, 40, 30)
                ),
            ),
            edges=PJXGraphEdges(
                id="in-edges",
                edges=[
                    {"id": "n1", "from": "x", "to": "y", "port": "step", "over": "both"}
                ],
            ),
        ),
        session,
    )
    body = (
        f'<div style="position:absolute;left:60px;top:10px;width:220px">{inner}</div>'
    )
    _serve(page, session, [_a(body=body), B], [_edge(over="from")])

    assert page.locator(f"#a > {OVER} [data-edge-id]").count() == 1
    assert page.locator(f"#x > {OVER}").count() == 1
    draws = page.evaluate(
        """() => new Promise(done => { let n = 0;
            document.addEventListener('pjx:graph:redraw', () => n++);
            setTimeout(() => done(n), 500); })"""
    )
    assert draws == 0


def test_a_layer_something_else_took_over_is_left_alone(page, session):
    """Fails if the engine keeps writing into an element a morph rewrote into
    the app's own, or leaves the layer without an id, which is what lets a morph
    match it to an app element."""
    _serve(page, session, [_a(), B], [_edge(over="from")])
    assert page.evaluate(f"() => !!document.querySelector('#a > {OVER}').id")

    page.evaluate(
        f"""() => {{ const taken = document.querySelector('#a > {OVER}');
            taken.setAttribute('class', 'icon'); taken.removeAttribute('style');
            taken.innerHTML = '<circle r="2"></circle>'; }}"""
    )
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).drawEdges()")
    _frames(page)

    assert page.evaluate(
        "() => { const i = document.querySelector('#a > .icon');"
        " return [i.getAttribute('style') || '', i.innerHTML]; }"
    ) == ["", '<circle r="2"></circle>']
    _aligned(page)


def test_a_scrolling_node_gets_no_scroll_room_and_keeps_its_line(page, session):
    """Fails if the layer sticks out past the padding box, giving the node
    scrollbars, or stays where it was when the node scrolls."""
    scrolling = _a().replace(
        "padding:0;", "padding:0;overflow:auto;border:8px solid #99b;"
    )
    _serve(page, session, [scrolling, B], [_edge(over="from")])
    sizes = "() => { const a = document.getElementById('a'); return [a.scrollWidth - a.clientWidth, a.scrollHeight - a.clientHeight]; }"
    assert page.evaluate(sizes) == [0, 0]
    _aligned(page)

    page.evaluate(
        """() => { const filler = document.createElement('div');
            filler.style.height = '600px';
            document.getElementById('a').prepend(filler); }"""
    )
    _frames(page)
    page.evaluate("() => { document.getElementById('a').scrollTop = 120; }")
    _frames(page)

    _aligned(page)


@pytest.mark.parametrize(
    "rule", ["transform:scale(1.2)", "transform:rotate(3deg)", "zoom:1.25"]
)
def test_a_node_with_a_transform_of_its_own_keeps_the_copy_on_its_line(
    page, session, rule
):
    """Fails if the copy is placed by the node's box alone: the node's own
    scale or turn then applies to it twice."""
    _serve(page, session, [_a(), B], [_edge(over="from")], css=f"#a{{{rule}}}")

    _aligned(page)


def test_icon_styles_of_the_app_do_not_reach_the_copy(page, session):
    """Fails if a common reset for icons in a node fills, hides or moves the
    copy."""
    css = (
        ".pjx-graph__node svg path{fill:#000}"
        ".pjx-graph__node svg{display:none;position:static}"
    )
    _serve(page, session, [_a(), B], [_edge(over="from")], css=css)

    _aligned(page)
    assert (
        page.evaluate(
            f"() => getComputedStyle(document.querySelector('{OVER} path')).fill"
        )
        == "none"
    )


def test_an_app_that_keeps_its_own_element_last_does_not_set_off_endless_draws(
    page, session
):
    """Fails if the engine and an app observer move each other's element for
    ever."""
    _serve(page, session, [_a(), B], [_edge(over="from")])

    draws = page.evaluate(
        """() => new Promise(done => { let n = 0;
            document.addEventListener('pjx:graph:redraw', () => n++);
            const a = document.getElementById('a');
            const badge = document.createElement('span');
            new MutationObserver(() => {
                if (a.lastElementChild !== badge) a.append(badge);
            }).observe(a, { childList: true });
            a.append(badge);
            setTimeout(() => done(n), 500); })"""
    )

    assert draws < 4
