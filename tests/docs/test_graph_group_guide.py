"""Doc-lint: the graph guide documents PJXGraphGroup as built.

The guide's prop table, class table and event list are written by hand, so
these check them against the builtin's fields, template and stylesheet.
"""

import re
from pathlib import Path

from pyjinhx.builtins import PJXGraphGroup

_ROOT = Path(__file__).resolve().parents[2]
_GUIDE = _ROOT / "docs" / "guide" / "graph.md"
# Every component takes these; the guide covers them in one sentence.
_COMMON = {"id", "class_name", "extra_attrs"}
# The first cell of a prop-table row: | `name` |
_PROP_ROW = re.compile(r"^\| `([a-z_]+)` \|", re.MULTILINE)
_NEXT_HEADING = re.compile(r"\n#{1,6} ")
_GROUP_DIR = _ROOT / "pyjinhx" / "builtins" / "pjx_graph_group"
# A group class as the template and stylesheet write it, without the dot.
_GROUP_CLASS = re.compile(r"pjx-graph__group[-a-z]*")
# One class token in a guide table cell: `.pjx-graph__name`
_DOC_CLASS = re.compile(r"`\.(pjx-graph__[-a-z]+)`")


def _section(heading: str) -> str:
    """The guide's text under ``heading``, up to the next heading of any level."""
    guide = _GUIDE.read_text(encoding="utf-8")
    assert f"\n{heading}\n" in guide, f"guide has no {heading!r} heading"
    body = guide.split(f"\n{heading}\n", 1)[1]
    return _NEXT_HEADING.split(body, maxsplit=1)[0]


def test_prop_table_lists_every_group_field():
    """Fails when a row is removed, repeated or reordered in the PJXGraphGroup
    table, when a row names something that is not a field, or when the builtin
    gains a field the table does not list."""
    documented = _PROP_ROW.findall(_section("### PJXGraphGroup"))
    fields = [name for name in PJXGraphGroup.model_fields if name not in _COMMON]
    assert documented == fields


def test_dom_contract_lists_every_group_class():
    """Fails when a .pjx-graph__group* class that the template or stylesheet
    defines has no exact entry in the guide's Classes table, or when the table
    names a group class that neither file defines."""
    shipped = set()
    for name in ("pjx_graph_group.pjx", "pjx_graph_group.css"):
        text = (_GROUP_DIR / name).read_text(encoding="utf-8")
        shipped |= set(_GROUP_CLASS.findall(text))
    assert shipped, "found no group classes in the builtin"
    documented = set(_DOC_CLASS.findall(_section("### Classes")))
    listed = {name for name in documented if name.startswith("pjx-graph__group")}
    assert listed == shipped


def test_move_event_documents_moves():
    """Fails when the pjx:graph:move row of the Event list no longer gives its
    detail as {id, x, y, moves}."""
    rows = [
        line
        for line in _section("### Event list").splitlines()
        if line.startswith("| `pjx:graph:move` |")
    ]
    assert len(rows) == 1
    assert "`{id, x, y, moves}`" in rows[0]
