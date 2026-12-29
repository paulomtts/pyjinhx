"""Doc-lint: the 1.23.0 changelog entry and the docs describe what 1.23.0 ships.

The changelog and the docs are written by hand, so these check that the entry
has the right sections, that it and the docs name every
new public name, and that its links point at real doc sections.
"""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_CHANGELOG = _ROOT / "CHANGELOG.md"
_DOCS = _ROOT / "docs"
_HEADING = re.compile(r"^## 1\.23\.0 — (?P<title>.+) \(\d{4}-\d{2}-\d{2}\)$")
_H2 = re.compile(r"^## .*$", re.MULTILINE)
_H3 = re.compile(r"^### (.+)$", re.MULTILINE)
_LINK = re.compile(r"\]\((docs/[^)#]+)(?:#([^)]+))?\)")

# The new public names as the docs spell them.
_DOC_NAMES = (
    "request_scope",
    "type_label",
    "data-pjx-confirm-type",
    "data-pjx-type-label",
    "pjx-confirm-dialog__type",
    "pjx-confirm-dialog__type-label",
    "pjx-confirm-dialog__type-input",
    "hoverable",
    "data-pjx-tooltip-hoverable",
    "pjx.select.get",
    "pjx.select.set",
    "pjx.select.open",
    "pjx.select.close",
    "pjx.rosterPicker.focus",
    "pjx.rosterPicker.clear",
    "pjx:close",
    "data-placeholder",
    "-option-{n}",
    "}}-filter",
    "<id>-input",
)
# The same names as the changelog bullets spell them: the derived ids are
# written {id}-..., not in the docs' template or prose spellings.
_ENTRY_NAMES = _DOC_NAMES[:-3] + (
    "{id}-trigger",
    "{id}-filter",
    "{id}-option-{n}",
    "{id}-input",
    "{id}-field",
)


def _entry(text: str | None = None) -> str:
    """The 1.23.0 entry of ``text`` (CHANGELOG.md by default): its heading line
    up to the next ``## `` heading, wherever it stands."""
    if text is None:
        text = _CHANGELOG.read_text(encoding="utf-8")
    headings = list(_H2.finditer(text))
    found = [i for i, m in enumerate(headings) if _HEADING.match(m[0])]
    assert found, "CHANGELOG.md has no ## 1.23.0 — <title> (YYYY-MM-DD) heading"
    [index] = found
    end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
    return text[headings[index].start() : end]


def _subsection(name: str) -> str:
    """The entry's text under ``### name``, up to the next ``###`` heading."""
    entry = _entry()
    assert f"\n### {name}\n" in entry, f"entry has no ### {name} heading"
    body = entry.split(f"\n### {name}\n", 1)[1]
    return body.split("\n### ", 1)[0]


def _docs_text() -> str:
    """Every docs page's text, leaving out specs and plans under docs/superpowers/."""
    pages = [
        path
        for path in sorted(_DOCS.rglob("*.md"))
        if "superpowers" not in path.relative_to(_DOCS).parts
    ]
    return "\n".join(path.read_text(encoding="utf-8") for path in pages)


def _slug(heading: str) -> str:
    """The anchor mkdocs gives a heading: lower case, punctuation dropped, spaces as dashes."""
    words = re.sub(r"[^\w\s-]", "", heading.lower()).strip()
    return re.sub(r"\s+", "-", words)


def test_1_23_0_heading_has_a_short_title():
    """Fails when the ## 1.23.0 heading's title is not two to six words."""
    match = _HEADING.match(_entry().splitlines()[0])
    assert match, "the entry does not start with its ## 1.23.0 heading"
    assert 2 <= len(match["title"].split()) <= 6, f"title is {match['title']!r}"


def test_1_23_0_has_added_fixed_changed():
    """Fails when the 1.23.0 entry's ### headings are not exactly Added, Fixed,
    Changed in that order."""
    found = _H3.findall(_entry())
    assert found == ["Added", "Fixed", "Changed"], f"### headings are {found}"


def test_1_23_0_names_every_new_public_name():
    """Fails when a new public name, spelled whole as in _ENTRY_NAMES, is not in
    the 1.23.0 entry's text."""
    entry = _entry()
    missing = [name for name in _ENTRY_NAMES if name not in entry]
    assert not missing, f"1.23.0 entry does not name {missing}"


def test_changed_names_state_hash_and_picker():
    """Fails when the Changed section of the 1.23.0 entry does not name both
    state_hash() and PJXRosterPicker."""
    changed = _subsection("Changed")
    assert "`state_hash()`" in changed, "Changed does not name state_hash()"
    assert "`PJXRosterPicker`" in changed, "Changed does not name PJXRosterPicker"


def test_every_new_public_name_is_documented():
    """Fails when a name in _DOC_NAMES is in no docs/**/*.md file outside
    docs/superpowers/ (on the base: data-pjx-type-label)."""
    docs = _docs_text()
    missing = [name for name in _DOC_NAMES if name not in docs]
    assert not missing, f"no docs page names {missing}"


def test_1_23_0_links_resolve():
    """Fails when the 1.23.0 entry has no docs/ link, or a docs/ link names a
    file that does not exist or an #anchor that is no heading of that file."""
    links = _LINK.findall(_entry())
    assert links, "1.23.0 entry links no docs page"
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
    as soon as a later release adds its entry above 1.23.0."""
    later = "## 1.24.0 — Later (2027-01-01)\n\n### Added\n- x\n\n"
    text = later + _CHANGELOG.read_text(encoding="utf-8")
    assert _entry(text) == _entry()
    assert _entry(text).startswith("## 1.23.0 ")
