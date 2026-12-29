"""Doc-lint: the 1.24.0 changelog entry and the docs describe what 1.24.0 ships.

The changelog and the docs are written by hand, so these check that the entry
has the right sections, sits in the right place and names every new public
name, and that its links point at real doc sections.
"""

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_CHANGELOG = _ROOT / "CHANGELOG.md"
_GRAPH_GUIDE = _ROOT / "docs" / "guide" / "graph.md"
_COMPONENTS = _ROOT / "docs" / "components.md"
_HEADING = re.compile(r"^## 1\.24\.0 — (?P<title>.+) \(\d{4}-\d{2}-\d{2}\)$")
_H2 = re.compile(r"^## .*$", re.MULTILINE)
_H3 = re.compile(r"^### (.+)$", re.MULTILINE)
_LINK = re.compile(r"\]\((docs/[^)#]+)(?:#([^)]+))?\)")
# pyjinhx is domain-blind: an entry names no PR, PR number or card id. A hex
# colour such as #3f3f46 does not match, because a letter follows its digits.
_TRACKER_REF = re.compile(r"\bPR\b|#\d+\b|\bN\d+\.\d+\b")

# The new public names that the Graph guide and the components page must name.
_DOC_NAMES = (
    "edge_labels",
    "data-pjx-graph-edge-labels",
    "focusable_edges",
    "data-pjx-graph-focusable-edges",
    "data-aria-label",
    "--pjx-graph-edge-focus",
    "--pjx-graph-edge-focus-width",
    "zoom_in_icon",
    "zoom_out_icon",
    "fit_icon",
    "back_icon",
    "close_icon",
    "data-pjx-graph-no-select",
    "pjx:graph:redraw",
    "pjx:graph:deselect",
    "selectEdge",
    "setPositions",
    "hasSavedView",
)
# aria_label and extra already occur in components.md for other components, so
# a per-page check on them proves nothing; only the entry is checked for them
# and for the event and selector names that only the entry spells out.
_ENTRY_NAMES = _DOC_NAMES + (
    "aria_label",
    "extra",
    "pjx:graph:before-select-edge",
    "pjx:graph:select-edge",
    ".pjx-graph__edge:focus-visible",
)


def _entry(text: str | None = None) -> str:
    """The 1.24.0 entry of ``text`` (CHANGELOG.md by default): its heading line
    up to the next ``## `` heading, wherever it stands."""
    if text is None:
        text = _CHANGELOG.read_text(encoding="utf-8")
    headings = list(_H2.finditer(text))
    found = [i for i, m in enumerate(headings) if _HEADING.match(m[0])]
    assert found, "CHANGELOG.md has no ## 1.24.0 — <title> (YYYY-MM-DD) heading"
    assert len(found) == 1, f"CHANGELOG.md has {len(found)} ## 1.24.0 headings"
    [index] = found
    end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
    return text[headings[index].start() : end]


def _subsection(name: str) -> str:
    """The entry's text under ``### name``, up to the next ``###`` heading."""
    entry = _entry()
    assert f"\n### {name}\n" in entry, f"entry has no ### {name} heading"
    body = entry.split(f"\n### {name}\n", 1)[1]
    return body.split("\n### ", 1)[0]


def _slug(heading: str) -> str:
    """The anchor mkdocs gives a heading: lower case, punctuation dropped, spaces as dashes."""
    words = re.sub(r"[^\w\s-]", "", heading.lower()).strip()
    return re.sub(r"\s+", "-", words)


def test_1_24_0_heading_has_a_short_title():
    """Fails when the ## 1.24.0 heading's title is not two to six words."""
    match = _HEADING.match(_entry().splitlines()[0])
    assert match, "the entry does not start with its ## 1.24.0 heading"
    assert 2 <= len(match["title"].split()) <= 6, f"title is {match['title']!r}"


def test_1_24_0_has_added_and_changed():
    """Fails when the 1.24.0 entry's ### headings are not exactly Added then
    Changed, for example when a Fixed heading is added."""
    found = _H3.findall(_entry())
    assert found == ["Added", "Changed"], f"### headings are {found}"


def test_1_24_0_names_every_new_public_name():
    """Fails when a new public name in _ENTRY_NAMES is not in the 1.24.0
    entry's text."""
    entry = _entry()
    missing = [name for name in _ENTRY_NAMES if name not in entry]
    assert not missing, f"1.24.0 entry does not name {missing}"


def test_changed_names_the_deselect_reason():
    """Fails when the Changed section does not name pjx:graph:deselect, its old
    null detail, the reason values, and what a listener must now read."""
    changed = _subsection("Changed")
    for text in (
        "pjx:graph:deselect",
        "null",
        "reason",
        '"background"',
        '"api"',
        "event.detail.reason",
    ):
        assert text in changed, f"Changed does not name {text}"


def test_1_24_0_links_resolve():
    """Fails when the 1.24.0 entry links no docs/ page or not the Graph guide,
    or a docs/ link names a file that does not exist or an #anchor that is no
    heading of that file."""
    links = _LINK.findall(_entry())
    assert links, "1.24.0 entry links no docs page"
    assert "docs/guide/graph.md" in {path for path, _ in links}, (
        "1.24.0 entry does not link docs/guide/graph.md"
    )
    for path, anchor in links:
        page = _ROOT / path
        assert page.is_file(), f"{path} does not exist"
        if anchor:
            headings = re.findall(
                r"^#{1,6} (.+)$", page.read_text(encoding="utf-8"), re.MULTILINE
            )
            slugs = {_slug(heading) for heading in headings}
            assert anchor in slugs, f"{path} has no heading for #{anchor}"


def test_the_entry_is_found_below_a_later_release():
    """Fails if _entry() takes the first ## heading: the test file then breaks
    as soon as a later release adds its entry above 1.24.0."""
    later = "## 1.25.0 — Later (2027-01-01)\n\n### Added\n- x\n\n"
    text = later + _CHANGELOG.read_text(encoding="utf-8")
    assert _entry(text) == _entry()
    assert _entry(text).startswith("## 1.24.0 ")


def test_entry_finder_reports_a_duplicate_heading():
    """Fails when _entry() does not name the count of 1.24.0 headings in a
    changelog that has the entry twice."""
    text = _CHANGELOG.read_text(encoding="utf-8")
    doubled = _entry() + text
    with pytest.raises(AssertionError, match="has 2 ## 1.24.0 headings"):
        _entry(doubled)


def test_1_24_0_sits_directly_above_1_23_0():
    """Fails when the next ## heading after the 1.24.0 entry is not the
    1.23.0 heading."""
    text = _CHANGELOG.read_text(encoding="utf-8")
    entry = _entry(text)
    after = text[text.index(entry) + len(entry) :]
    assert after.startswith("## 1.23.0 — "), (
        f"the 1.24.0 entry is followed by {after.splitlines()[0]!r}"
    )


def test_1_24_0_names_no_tracker_reference():
    """Fails when the 1.24.0 entry names a PR, a PR number or a card id."""
    found = _TRACKER_REF.findall(_entry())
    assert not found, f"1.24.0 entry names {found}"


def test_new_graph_names_are_in_the_graph_guide():
    """Fails when a name in _DOC_NAMES is not in docs/guide/graph.md (on the
    base: data-pjx-graph-edge-labels)."""
    guide = _GRAPH_GUIDE.read_text(encoding="utf-8")
    missing = [name for name in _DOC_NAMES if name not in guide]
    assert not missing, f"docs/guide/graph.md does not name {missing}"


def test_new_graph_names_are_in_components():
    """Fails when a name in _DOC_NAMES is not in docs/components.md (on the
    base: all of them)."""
    components = _COMPONENTS.read_text(encoding="utf-8")
    missing = [name for name in _DOC_NAMES if name not in components]
    assert not missing, f"docs/components.md does not name {missing}"


def test_edge_labels_row_sits_above_focusable_edges_row():
    """Fails when the DOM-contract Attributes table of docs/guide/graph.md has
    no data-pjx-graph-edge-labels row directly above the
    data-pjx-graph-focusable-edges row."""
    lines = _GRAPH_GUIDE.read_text(encoding="utf-8").splitlines()
    rows = [
        i
        for i, line in enumerate(lines)
        if line.startswith("| `data-pjx-graph-edge-labels` | Stage root |")
    ]
    assert len(rows) == 1, f"found {len(rows)} data-pjx-graph-edge-labels rows"
    below = lines[rows[0] + 1]
    assert below.startswith("| `data-pjx-graph-focusable-edges` | Stage root |"), (
        f"the row is followed by {below!r}"
    )
