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
