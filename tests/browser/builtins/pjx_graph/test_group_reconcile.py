"""A group and its members after a re-render, in real chromium.

The app swaps in fresh markup for the group and the nodes layer with the
same server positions; the drop the user made by the group's tab must hold,
and the stage must hold one element per node id.
"""

from __future__ import annotations

from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup
from tests.browser.builtins.pjx_graph._reconcile_helpers import (
    UI,
    _center,
    _drag,
    _html,
    _keyed,
    _layer,
    _mutate,
    _node,
    _position,
    _rendered,
    _replace,
    _serve,
    _settle,
)

GROUP_CSS = (UI / "pjx_graph_group" / "pjx_graph_group.css").read_text(encoding="utf-8")

TAB = "#g-grp [data-pjx-graph-group-handle]"

# Every data-node-id in stage g, with how often it appears.
NODE_IDS = """() => {
    const counts = {};
    document.querySelectorAll('#g [data-node-id]').forEach((el) => {
        const id = el.getAttribute('data-node-id');
        counts[id] = (counts[id] || 0) + 1;
    });
    return counts;
}"""


def _group() -> PJXGraphGroup:
    """Group grp at (40, 80), 400 x 240."""
    return PJXGraphGroup(
        id="g-grp", group_id="grp", x=40, y=80, width=400, height=240, title="Group"
    )


def _members() -> list:
    """m1 at (80, 120) and m2 at (200, 200), both in grp and inside its box."""
    return [_node("m1", 80, 120, group="grp"), _node("m2", 200, 200, group="grp")]


def test_a_rerender_keeps_positions_and_duplicates_nothing(page, page_errors, session):
    """Fails if a re-render snaps the group or a member back to its server
    position, or leaves a stale copy of any of them in the stage."""
    _serve(page, _keyed(session, _members(), edges=[], groups=_group()), css=GROUP_CSS)
    x, y = _center(page, TAB)
    _drag(page, (x, y), (x + 60, y + 40))
    before = _rendered(page)
    _mutate(
        page,
        _replace("#g-grp", _html(session, _group())),
        _replace("#g-nodes", _html(session, _layer(session, _members()))),
        reconcile="g",
    )
    _settle(page, before)
    assert _position(page, "g-grp") == ["100px", "120px"]
    assert _position(page, "g-m1") == ["140px", "160px"]
    assert _position(page, "g-m2") == ["260px", "240px"]
    assert page.evaluate(NODE_IDS) == {"grp": 1, "m1": 1, "m2": 1}
    assert page_errors == []
