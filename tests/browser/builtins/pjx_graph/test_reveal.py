"""reveal(): show given nodes in the part of the canvas nothing covers, for a
while; restoreView() gives the view from before back. Neither is stored."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from markupsafe import Markup

from pyjinhx.builtins.pjx_graph import PJXGraph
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
URL = "http://pjx.test/"
RECORD = "pjx-graph:flow"

PAIR = [("a", 60, 110, 700, 262), ("b", 1010, 60, 250, 214)]
APART = [("a", 420, 110, 700, 262), ("b", 1360, 60, 250, 214)]
RIGHT = {"right": 420}


def _node(
    node_id: str, x: float, y: float, width: float, height: float, content: str = ""
) -> str:
    return (
        f'<div id="{node_id}" class="pjx-graph__node" data-node-id="{node_id}"'
        f' data-x="{x}" data-y="{y}" style="box-sizing:border-box;width:{width}px;'
        f'height:{height}px;border:0;padding:0">{content}</div>'
    )


def _serve(
    page: Page,
    session,
    nodes=PAIR,
    view=(0, 0, 1),
    size=(1366, 712),
    reduced: bool = True,
) -> None:
    layer = PJXGraphNodes(
        id="g-nodes", nodes_html=Markup("".join(_node(*n) for n in nodes))
    )
    stage = render(PJXGraph(id="g", nodes=layer, storage_key="flow"), session)
    record = json.dumps({"view": dict(zip("xyk", view, strict=True))})
    html = (
        f"<html><head><style>{CSS}.pjx-graph__canvas{{border:0;width:{size[0]}px;"
        f"height:{size[1]}px}}</style></head><body style='margin:0'>{stage}"
        f"<script>localStorage.setItem('{RECORD}', {json.dumps(record)});</script>"
        f"<script>{ASSET}</script></body></html>"
    )
    page.emulate_media(reduced_motion="reduce" if reduced else "no-preference")
    page.set_viewport_size({"width": 1800, "height": 900})
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_selector("#g[data-pjx-graph-ready]")


def _view(page: Page) -> list[float]:
    return page.evaluate(
        """() => { const m = new DOMMatrix(getComputedStyle(
            document.querySelector('#g .pjx-graph__viewport')).transform);
            return [m.e, m.f, m.a]; }"""
    )


def _stored(page: Page) -> dict:
    return page.evaluate(f"() => JSON.parse(localStorage.getItem('{RECORD}')).view")


def _reveal(page: Page, ids=("a", "b"), free=None, pad=28) -> None:
    page.evaluate(
        """([ids, free, pad]) => pjx.graph.get(document.getElementById('g'))
            .reveal(ids, { free: free, pad: pad })""",
        [list(ids), free or RIGHT, pad],
    )


def _restore(page: Page) -> None:
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).restoreView()")


def _shows(page: Page, x: float, y: float, k: float) -> None:
    got = _view(page)
    assert got[:2] == pytest.approx([x, y], abs=0.1)
    assert got[2] == pytest.approx(k, abs=0.0002)


@pytest.mark.parametrize(
    ("size", "free", "nodes", "before", "shown"),
    [
        ((1366, 712), {"right": 420}, PAIR, (0, 0, 1), (-16.5, 195.8, 0.7417)),
        ((1741, 844), {"right": 420}, APART, (0, 60, 1), (-317, 60, 1)),
        ((392, 744), {"bottom": 480}, PAIR, (-290, 70, 0.5), (11.2, 71.5, 0.28)),
        ((1741, 844), {"right": 420}, PAIR, (0, 0, 1), (0, 0, 1)),
    ],
    ids=["zooms-out", "slides", "sheet-below", "already-there"],
)
def test_the_view_shows_the_nodes_in_the_free_part_and_goes_back(
    page, session, size, free, nodes, before, shown
):
    """Fails if the view zooms when a slide would do, moves more than it must,
    centres wrongly after zooming out, or does not return exactly."""
    _serve(page, session, nodes, before, size)

    _reveal(page, free=free)
    _shows(page, *shown)
    assert _stored(page) == dict(zip("xyk", before, strict=True))

    _restore(page)
    assert _view(page) == pytest.approx(list(before), abs=1e-4)
    assert _stored(page) == dict(zip("xyk", before, strict=True))
    assert page.evaluate(
        "() => pjx.graph.get(document.getElementById('g')).hasSavedView()"
    )


def test_nodes_too_wide_for_the_smallest_scale_are_centred_there(page, session):
    """Fails if the view goes below the stage's smallest scale, or aligns an
    edge instead of centring."""
    wide = [("a", 0, 0, 100, 100), ("b", 9900, 0, 100, 100)]
    _serve(page, session, wide)

    _reveal(page)

    x, _, k = _view(page)
    assert k == pytest.approx(0.2)
    assert x == pytest.approx((1366 - 420) / 2 - 0.2 * 5000, abs=0.1)


def test_the_default_room_around_the_nodes_is_that_of_fit(page, session):
    """Fails if pad is not 48 when left out."""
    _serve(page, session)

    page.evaluate(
        """() => pjx.graph.get(document.getElementById('g'))
            .reveal(['a', 'b'], { free: { right: 420 } })"""
    )

    assert _view(page)[2] == pytest.approx((1366 - 420 - 96) / 1200, abs=0.0002)


def test_a_second_reveal_keeps_the_first_view_to_return_to(page, session):
    """Fails if each reveal takes the view it finds as the one to give back."""
    _serve(page, session)

    _reveal(page)
    _reveal(page, ids=["b"], free={"right": 900})
    _restore(page)

    assert _view(page) == pytest.approx([0, 0, 1])


def test_ids_that_are_not_there_are_left_out(page, session):
    """Fails if an unknown id is an error, or with none left something moves or
    is remembered."""
    _serve(page, session)

    _reveal(page, ids=["ghost"])
    assert _view(page) == [0, 0, 1]
    _restore(page)
    assert _view(page) == [0, 0, 1]

    _reveal(page, ids=["ghost", "b"])
    _shows(page, -342, 0, 1)


def test_restore_with_nothing_revealed_does_nothing(page, session):
    """Fails if restoreView moves a view nobody borrowed."""
    _serve(page, session, view=(5, 6, 0.5))

    _restore(page)

    assert _view(page) == pytest.approx([5, 6, 0.5])


def _pan(page: Page) -> None:
    page.mouse.move(600, 650)
    page.mouse.down()
    page.mouse.move(560, 620, steps=4)
    page.mouse.up()


def _wheel(page: Page) -> None:
    page.mouse.move(600, 650)
    page.mouse.wheel(0, -120)
    page.wait_for_timeout(300)


def _zoom_button(page: Page) -> None:
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).zoomBy(1)")


def _fit(page: Page) -> None:
    page.evaluate("() => pjx.graph.get(document.getElementById('g')).fit()")


@pytest.mark.parametrize("move", [_pan, _wheel, _zoom_button, _fit])
def test_a_view_the_person_moved_is_theirs_and_is_stored(page, session, move):
    """Fails if restoreView takes back a view the person changed, or their
    change is not stored."""
    _serve(page, session)
    _reveal(page)
    revealed = _view(page)

    move(page)
    theirs = _view(page)
    assert theirs != pytest.approx(revealed)
    _restore(page)

    assert _view(page) == pytest.approx(theirs)
    assert list(_stored(page).values()) == pytest.approx(theirs, abs=1e-3)


def test_a_press_on_the_background_while_revealed_stores_nothing(page, session):
    """Fails if a click that moves nothing writes the borrowed view."""
    _serve(page, session)
    _reveal(page)
    revealed = _view(page)

    page.mouse.click(600, 650)
    assert _stored(page) == {"x": 0, "y": 0, "k": 1}
    assert _view(page) == pytest.approx(revealed)

    _restore(page)
    assert _view(page) == pytest.approx([0, 0, 1])


def test_a_redraw_and_a_node_that_goes_leave_the_view_and_the_way_back(page, session):
    """Fails if a reconcile reframes, or forgets the view to give back."""
    _serve(page, session)
    _reveal(page)
    revealed = _view(page)

    page.evaluate(
        """() => { document.getElementById('b').remove();
            document.getElementById('a').setAttribute('data-x', '900');
            pjx.graph.get(document.getElementById('g')).reconcile(); }"""
    )
    assert _view(page) == pytest.approx(revealed)

    _restore(page)
    assert _view(page) == pytest.approx([0, 0, 1])


def test_a_canvas_that_changed_size_gets_the_same_centre_back(page, session):
    """Fails if the old x and y are put back on a canvas of another size, which
    shows another part of the graph."""
    _serve(page, session, view=(100, 50, 0.5))
    _reveal(page)

    page.evaluate(
        """() => { const c = document.querySelector('#g .pjx-graph__canvas');
            c.style.width = '966px'; c.style.height = '512px'; }"""
    )
    _restore(page)

    assert _view(page) == pytest.approx([100 - 200, 50 - 100, 0.5])


def test_the_view_glides_and_a_restore_during_the_glide_is_exact(page, session):
    """Fails if the move is instant with motion allowed, or a restore mid-glide
    returns to a point on the way."""
    _serve(page, session, reduced=False)

    _reveal(page)
    page.evaluate(
        "() => new Promise(d => requestAnimationFrame(() => requestAnimationFrame(d)))"
    )
    on_the_way = _view(page)
    assert 0.7418 < on_the_way[2] < 1

    _restore(page)
    page.wait_for_timeout(400)
    assert _view(page) == pytest.approx([0, 0, 1], abs=1e-9)
    assert _stored(page) == {"x": 0, "y": 0, "k": 1}

    _reveal(page)
    page.wait_for_timeout(400)
    _shows(page, -16.5, 195.8, 0.7417)
    assert _stored(page) == {"x": 0, "y": 0, "k": 1}


def test_the_persons_drag_stops_a_glide(page, session):
    """Fails if the glide keeps writing over the view the person is moving."""
    _serve(page, session, reduced=False)
    _reveal(page)

    _pan(page)
    theirs = _view(page)
    page.wait_for_timeout(400)

    assert _view(page) == pytest.approx(theirs)


@pytest.mark.parametrize(
    "call",
    [
        "reveal('a')",
        "reveal([1])",
        "reveal(['a'], { free: { right: -1 } })",
        "reveal(['a'], { free: { right: '4' } })",
        "reveal(['a'], { pad: NaN })",
    ],
)
def test_a_wrong_argument_throws_and_moves_nothing(page, session, call):
    """Fails if a wrong argument is taken for zero or an empty list."""
    _serve(page, session)

    message = page.evaluate(
        f"() => {{ try {{ pjx.graph.get(document.getElementById('g')).{call}; }}"
        " catch (error) { return error.message; } return ''; }"
    )

    assert message.startswith("pjx.graph.reveal:")
    assert _view(page) == [0, 0, 1]


def test_a_reveal_asked_during_a_glide_counts_from_where_it_is_heading(page, session):
    """Fails if the second reveal measures from the view on screen: before the
    glide has moved, a is still inside it, so nothing would change."""
    _serve(page, session, reduced=False)

    page.evaluate(
        """() => { const graph = pjx.graph.get(document.getElementById('g'));
            const options = { free: { right: 420 }, pad: 28 };
            graph.reveal(['b'], options);
            graph.reveal(['a'], options); }"""
    )
    page.wait_for_timeout(400)

    _shows(page, -32, 0, 1)


def test_restoring_on_a_hidden_canvas_puts_the_exact_view_back(page, session):
    """Fails if a canvas with no size is taken for a resized one, which shifts
    the view by half its old size."""
    _serve(page, session)
    _reveal(page)
    hide = "d => { document.getElementById('g').style.display = d; }"

    page.evaluate(hide, "none")
    _restore(page)
    page.evaluate(hide, "")

    assert _view(page) == pytest.approx([0, 0, 1])


@pytest.mark.parametrize("jitter", [0, 2], ids=["no-movement", "a-tremble"])
def test_a_click_that_trembles_is_not_a_pan(page, session, jitter):
    """Fails if a press whose pointer barely moves counts as the person moving
    the view: the borrowed view is then stored and never given back."""
    _serve(page, session)
    _reveal(page)
    revealed = _view(page)

    page.mouse.move(600, 650)
    page.mouse.down()
    page.mouse.move(600 + jitter, 650 + jitter)
    page.mouse.up()

    assert _stored(page) == {"x": 0, "y": 0, "k": 1}
    assert _view(page) == pytest.approx(revealed, abs=3)
    _restore(page)
    assert _view(page) == pytest.approx([0, 0, 1])


def _unframed(session, hidden: bool) -> str:
    """A page whose stage has no stored view; its script reveals at once."""
    layer = PJXGraphNodes(
        id="g-nodes", nodes_html=Markup("".join(_node(*n) for n in PAIR))
    )
    stage = render(PJXGraph(id="g", nodes=layer), session)
    wrap = (
        f'<div id="wrap" style="display:{"none" if hidden else "block"}">{stage}</div>'
    )
    return (
        f"<html><head><style>{CSS}.pjx-graph__canvas{{border:0;width:1366px;"
        f"height:712px}}</style></head><body style='margin:0'>{wrap}"
        f"<script>{ASSET}</script></body></html>"
    )


REVEAL_NOW = """() => pjx.graph.mount(document.getElementById('g'))
    .reveal(['a', 'b'], { free: { right: 420 }, pad: 28 })"""


@pytest.mark.parametrize("hidden", [False, True], ids=["at-mount", "when-shown"])
def test_a_reveal_asked_before_the_first_fit_happens_after_it(page, session, hidden):
    """Fails if the first fit runs over an earlier reveal: the nodes end up under
    whatever covers the canvas."""
    html = _unframed(session, hidden)
    call = "document.getElementById('wrap').style.display = 'block';" if hidden else ""
    html = html.replace(
        "</body>",
        f"<script>window.go = () => {{ {call} ({REVEAL_NOW})(); }};"
        f"{'' if hidden else 'go();'}</script></body>",
    )
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 1800, "height": 900})
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    if hidden:
        page.wait_for_selector("#g[data-pjx-graph-ready]", state="attached")
        page.evaluate("() => go()")
    page.wait_for_selector("#g[data-pjx-graph-ready]")
    page.wait_for_timeout(200)

    x, _, k = _view(page)
    assert k <= (1366 - 420 - 56) / 1200 + 0.0002
    assert x + k * 60 >= 27.9 and x + k * 1260 <= 1366 - 420 - 27.9

    _restore(page)
    fitted = _view(page)
    assert fitted[0] + fitted[2] * 1260 > 1366 - 420


# 890 by 656 is the whole room with RIGHT and pad 28: x 28 to 918, y 28 to 684.
WINDOW = [("w1", 500, 300, 890, 656), ("a", 60, 110, 700, 262)]
SMALL = [("a", 400, 300, 200, 100)]
PANNED = (-200, 50, 0.6)


def _at(page: Page, ids=("w1",), pad=28, **options) -> None:
    page.evaluate(
        """([ids, options]) => pjx.graph.get(document.getElementById('g'))
            .reveal(ids, options)""",
        [list(ids), {"free": RIGHT, "pad": pad, **options}],
    )


def _near(page: Page, x: float, y: float, k: float) -> None:
    got = _view(page)
    assert got[:2] == pytest.approx([x, y], abs=0.5)
    assert got[2] == pytest.approx(k, abs=0.001)


def _exact(page: Page, view) -> None:
    assert _view(page) == pytest.approx(list(view), abs=1e-4)


def _drag(page: Page) -> None:
    """A pan that starts under the window, which covers where _pan presses."""
    page.mouse.move(600, 700)
    page.mouse.down()
    page.mouse.move(560, 670, steps=4)
    page.mouse.up()


@pytest.mark.parametrize("reduced", [True, False], ids=["jumps", "glides"])
def test_a_scale_is_reached_with_the_nodes_in_the_free_part(page, session, reduced):
    """Fails if k is ignored, the nodes miss the room, the view does not come
    back exactly, or the borrowed view is stored."""
    _serve(page, session, WINDOW, PANNED, reduced=reduced)

    _at(page, k=1)
    page.wait_for_timeout(400)
    _near(page, -472, -272, 1)
    assert _view(page)[2] == 1
    assert _stored(page) == dict(zip("xyk", PANNED, strict=True))

    _restore(page)
    page.wait_for_timeout(400)
    _exact(page, PANNED)
    assert _stored(page) == dict(zip("xyk", PANNED, strict=True))


@pytest.mark.parametrize(
    ("asked", "shown"),
    [
        (1, (0, 10, 1)),
        (10, (-500, -340, 2)),
        (0.01, (400, 290, 0.2)),
    ],
    ids=["down-to-full-size", "over-the-largest", "under-the-smallest"],
)
def test_the_middle_of_the_nodes_stays_while_the_scale_changes(
    page, session, asked, shown
):
    """Fails if the scale is taken about another point, or leaves the stage's
    limits."""
    _serve(page, session, SMALL, (-300, -200, 1.6))

    _at(page, ids=["a"], k=asked)
    _near(page, *shown)

    _restore(page)
    _exact(page, (-300, -200, 1.6))


def test_nodes_too_big_for_the_scale_are_centred_smaller(page, session):
    """Fails if nodes that do not fit are left over the edge of the room."""
    _serve(page, session, [("t", 0, 0, 1800, 400)])

    _at(page, ids=["t"], k=1)

    _near(page, 28, 257.1, 890 / 1800)


@pytest.mark.parametrize(
    ("right", "k"), [(420.4, 1), (421, 889 / 890)], ids=["under-half", "a-pixel"]
)
def test_half_a_pixel_over_the_room_still_gets_the_scale(page, session, right, k):
    """Fails if a window sized to the room is shrunk by a fraction of a pixel,
    or a node really too wide is not."""
    _serve(page, session, WINDOW, PANNED)

    _at(page, free={"right": right}, k=1)

    assert _view(page)[2] == (1 if k == 1 else pytest.approx(k, abs=1e-5))


@pytest.mark.parametrize("move", [_drag, _wheel])
@pytest.mark.parametrize("hold", [True, False], ids=["held", "not-held"])
def test_hold_keeps_the_loan_through_the_persons_pan_and_zoom(
    page, session, move, hold
):
    """Fails if hold does not keep the first view through a move by hand, stores
    the borrowed one, or the default no longer gives the view to the person."""
    _serve(page, session, WINDOW, PANNED)
    before = dict(zip("xyk", PANNED, strict=True))
    _at(page, k=1, hold=hold)
    revealed = _view(page)
    assert _stored(page) == before

    move(page)
    theirs = _view(page)
    assert theirs != pytest.approx(revealed)
    if hold:
        assert _stored(page) == before
    else:
        assert list(_stored(page).values()) == pytest.approx(theirs, abs=1e-3)

    _restore(page)
    end = list(PANNED) if hold else theirs
    assert _view(page) == pytest.approx(end, abs=1e-4)
    assert list(_stored(page).values()) == pytest.approx(end, abs=1e-3)


def test_hold_asked_once_lasts_the_loan_and_no_longer(page, session):
    """Fails if a later reveal without hold drops it, or the next loan still
    has it."""
    _serve(page, session, WINDOW, PANNED)
    _at(page, k=1, hold=True)
    _at(page, ids=["a"])
    _drag(page)
    _wheel(page)
    _restore(page)
    _exact(page, PANNED)

    _at(page, k=1)
    _drag(page)
    theirs = _view(page)
    _restore(page)
    assert _view(page) == pytest.approx(theirs)


def test_a_pan_during_a_held_glide_stops_it_and_keeps_the_way_back(page, session):
    """Fails if the glide writes over the person's view, or the pan ends a held
    loan."""
    _serve(page, session, WINDOW, PANNED, reduced=False)
    _at(page, k=1, hold=True)

    _drag(page)
    theirs = _view(page)
    page.wait_for_timeout(400)
    assert _view(page) == pytest.approx(theirs)

    _restore(page)
    page.wait_for_timeout(400)
    _exact(page, PANNED)


def test_hold_ends_when_the_view_is_on_its_way_back(page, session):
    """Fails if a pan during the glide back keeps the loan: the person's view is
    then never stored."""
    _serve(page, session, WINDOW, PANNED, reduced=False)
    _at(page, k=1, hold=True)
    page.wait_for_timeout(400)

    _restore(page)
    _drag(page)
    theirs = _view(page)
    page.wait_for_timeout(400)
    _restore(page)
    page.wait_for_timeout(400)

    assert _view(page) == pytest.approx(theirs)
    assert list(_stored(page).values()) == pytest.approx(theirs, abs=1e-3)


def test_a_second_reveal_at_a_scale_counts_from_where_the_glide_is_heading(
    page, session
):
    """Fails if it measures from the view on screen, or takes that view as the
    one to give back."""
    _serve(page, session, WINDOW, PANNED, reduced=False)

    page.evaluate(
        """() => { const graph = pjx.graph.get(document.getElementById('g'));
            const free = { right: 420 };
            graph.reveal(['w1'], { free: free, pad: 28, k: 1 });
            graph.reveal(['a'], { free: free, pad: 28, k: 0.5 }); }"""
    )
    page.wait_for_timeout(400)
    _near(page, -2, -27, 0.5)

    _restore(page)
    page.wait_for_timeout(400)
    _exact(page, PANNED)


def test_a_reveal_without_a_scale_keeps_the_one_shown(page, session):
    """Fails if a later reveal goes back to the scale from before the loan."""
    _serve(page, session, WINDOW, PANNED)

    _at(page, k=1)
    _at(page, ids=["a"])

    assert _view(page)[2] == 1
    _restore(page)
    _exact(page, PANNED)


@pytest.mark.parametrize(
    ("ids", "free"),
    [(["ghost"], RIGHT), (["w1"], {"right": 2000}), (["w1"], RIGHT)],
    ids=["no-node", "no-room", "hidden"],
)
def test_with_nothing_to_show_a_scale_moves_nothing(page, session, ids, free):
    """Fails if the scale changes, or a loan begins, with no node or no room."""
    _serve(page, session, WINDOW, PANNED)
    if ids == ["w1"] and free == RIGHT:
        page.evaluate("() => { document.getElementById('w1').style.display = 'none'; }")

    _at(page, ids=ids, free=free, k=1, hold=True)
    _exact(page, PANNED)
    _drag(page)
    theirs = _view(page)
    _restore(page)

    assert _view(page) == pytest.approx(theirs)


def test_a_view_already_there_is_still_borrowed(page, session):
    """Fails if no loan begins when nothing has to move: later pans are then not
    undone."""
    _serve(page, session, SMALL)

    _at(page, ids=["a"], k=1, hold=True)
    assert _view(page) == [0, 0, 1]
    _drag(page)
    _restore(page)

    _exact(page, (0, 0, 1))


def test_restoring_twice_ends_the_loan_once(page, session):
    """Fails if a second restore moves again."""
    _serve(page, session, WINDOW, PANNED, reduced=False)
    _at(page, k=1, hold=True)

    _restore(page)
    _restore(page)
    page.wait_for_timeout(400)
    _exact(page, PANNED)
    _drag(page)
    theirs = _view(page)
    _restore(page)

    assert _view(page) == pytest.approx(theirs)


def test_a_stage_inside_a_revealed_node_keeps_its_view(page, session):
    """Fails if the outer stage's scale is written to the inner one."""
    layer = PJXGraphNodes(id="in-nodes", nodes_html=Markup(_node("w1", 10, 10, 50, 50)))
    inner = str(render(PJXGraph(id="in", nodes=layer), session))
    _serve(page, session, [("w1", 500, 300, 890, 656, inner)], PANNED)
    page.wait_for_selector("#in[data-pjx-graph-ready]")
    read = "() => document.querySelector('#in .pjx-graph__viewport').style.transform"
    before = page.evaluate(read)

    _at(page, k=1)
    _near(page, -472, -272, 1)

    assert page.evaluate(read) == before


@pytest.mark.parametrize("later", ["", "graph.reveal(['a', 'b'], room);"])
def test_a_scale_and_hold_asked_before_the_first_fit_are_kept(page, session, later):
    """Fails if the waiting reveal loses its options, or a second one that does
    not name them drops the first one's."""
    ask = f"""const graph = pjx.graph.mount(document.getElementById('g'));
        const room = {{ free: {{ right: 420 }}, pad: 28 }};
        graph.reveal(['a'], {{ ...room, k: 0.5, hold: true }}); {later}"""
    html = _unframed(session, False).replace(
        "</body>", f"<script>{ask}</script></body>"
    )
    page.emulate_media(reduced_motion="reduce")
    page.set_viewport_size({"width": 1800, "height": 900})
    page.route(URL, lambda route: route.fulfill(body=html, content_type="text/html"))
    page.goto(URL)
    page.wait_for_selector("#g[data-pjx-graph-ready]")
    page.wait_for_timeout(200)
    assert _view(page)[2] == 0.5

    _drag(page)
    _restore(page)

    assert _view(page)[2] != 0.5


@pytest.mark.parametrize(
    "option",
    [
        "k: 0",
        "k: -1",
        "k: NaN",
        "k: Infinity",
        "k: '1'",
        "k: null",
        "hold: 'yes'",
        "hold: 1",
    ],
)
def test_a_wrong_scale_or_hold_throws_and_moves_nothing(page, session, option):
    """Fails if a wrong value is taken for left out."""
    _serve(page, session)

    message = page.evaluate(
        "() => { try { pjx.graph.get(document.getElementById('g'))"
        f".reveal(['a'], {{ {option} }}); }}"
        " catch (error) { return error.message; } return ''; }"
    )

    assert message.startswith("pjx.graph.reveal:")
    assert _view(page) == [0, 0, 1]
