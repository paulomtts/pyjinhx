"""PJXGraphGroup — a graph node that contains nodes: fields, DOM contract, escaping."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from pyjinhx.builtins.pjx_graph_group import PJXGraphGroup, pjx_graph_group
from pyjinhx.rendering.pipeline import render

REQUIRED = {
    "group_id": "g",
    "x": 10,
    "y": 20.5,
    "width": 420,
    "height": 220,
    "title": "Group",
}


def _group(**kwargs) -> PJXGraphGroup:
    base = {"id": "grp", **REQUIRED}
    base.update(kwargs)
    return PJXGraphGroup(**base)  # type: ignore[arg-type]


def _html(session, **kwargs) -> str:
    return render(_group(**kwargs), session)


def _root(parse_html, html):
    (root,) = parse_html(html)
    return root


def _ports(root, direction: str):
    return [
        element
        for element in root.descendants()
        if element.attrs.get("data-pjx-graph-port") == direction
    ]


def _with_class(root, class_name: str):
    return [element for element in root.descendants() if class_name in element.classes]


def test_the_group_renders_its_box_ports_and_labels(session, parse_html):
    """Fails if the root tag, its size attributes or style, the in-port, the outer
    or inner out-port markers, or the port labels change; also fails if whole
    numbers print with a trailing ``.0``."""
    html = _html(
        session,
        in_port=True,
        out_ports=("out",),
        inner_ports=("each",),
        port_labels={"out": "Done", "each": "Next"},
    )
    root = _root(parse_html, html)
    assert root.tag == "section"
    assert root.attrs["data-node-id"] == "g"
    assert "data-pjx-graph-group" in root.attrs
    assert root.attrs["data-x"] == "10"
    assert root.attrs["data-y"] == "20.5"
    assert root.attrs["data-w"] == "420"
    assert root.attrs["data-h"] == "220"
    assert root.attrs["style"].startswith(
        "--pjx-graph-node-x:10px;--pjx-graph-node-y:20.5px;"
        "--pjx-graph-group-w:420px;--pjx-graph-group-h:220px;"
    )
    assert len(_ports(root, "in")) == 1
    outer = [port for port in _ports(root, "out") if "data-inner" not in port.attrs]
    inner = [port for port in _ports(root, "out") if "data-inner" in port.attrs]
    assert [port.attrs["data-port"] for port in outer] == ["out"]
    assert [port.attrs["data-port"] for port in inner] == ["each"]
    assert "data-side" not in outer[0].attrs
    assert inner[0].attrs["data-side"] == "right"
    for port in outer + inner:
        (label,) = port.children
        assert label.classes == ["pjx-graph__group-port-label"]
    assert (
        'data-port="out"><span class="pjx-graph__group-port-label">Done</span></span>'
        in html
    )
    assert (
        'data-port="each" data-inner data-side="right">'
        '<span class="pjx-graph__group-port-label">Next</span></span>'
    ) in html


@pytest.mark.parametrize(
    ("field", "minimum"), [("width", "min_width"), ("height", "min_height")]
)
def test_a_size_below_the_minimum_is_refused(field, minimum):
    """Fails if the size check is removed or compares the wrong field; the equal
    case fails if the check becomes strict (``<=``)."""
    with pytest.raises(
        ValidationError, match=f"{field} must not be less than {minimum}"
    ):
        _group(**{field: 99, minimum: 100})
    assert getattr(_group(**{field: 100, minimum: 100}), field) == 100


def test_a_colour_with_a_semicolon_is_refused():
    """Fails if the colour validator is removed."""
    with pytest.raises(ValidationError, match="color must not contain ';'"):
        _group(color="red;x")


def test_an_empty_group_id_is_refused():
    """Fails if ``group_id`` drops its ``min_length=1`` constraint."""
    with pytest.raises(ValidationError, match="group_id"):
        _group(group_id="")


def test_a_port_without_a_label_is_empty_and_a_stray_label_is_dropped(
    session, parse_html
):
    """Fails if an unlabelled port renders a label element, or if a label whose
    key is not a declared out-port renders anywhere."""
    html = _html(session, out_ports=("out",), port_labels={"other": "Stray"})
    root = _root(parse_html, html)
    (port,) = _ports(root, "out")
    assert port.children == []
    assert "Stray" not in html


def test_port_keys_must_be_unique_across_outer_and_inner_ports():
    """Fails if the port-key check looks at each tuple on its own."""
    with pytest.raises(ValidationError, match="port keys must be unique"):
        _group(out_ports=("a",), inner_ports=("a",))


def test_a_group_without_resizable_has_no_handle(session, parse_html):
    """Fails if the resize button ignores ``resizable`` or loses its marker."""
    root = _root(parse_html, _html(session))
    (handle,) = [
        element
        for element in root.descendants()
        if "data-pjx-graph-group-resize" in element.attrs
    ]
    assert handle.tag == "button"
    assert handle.attrs["aria-label"] == "Resize Group"
    assert "data-pjx-graph-group-resize" not in _html(session, resizable=False)


def test_collapse_button_renders_only_when_collapsible(session, parse_html):
    """Fails if the collapse button ignores ``collapsible``, leaves the tab or
    stops being its last child, loses its type, class, marker, state or label,
    stops escaping the title in its label, or if the default (collapsible=False)
    render gains a collapse marker."""
    root = _root(parse_html, _html(session, collapsible=True, summary="3 nodes"))
    (tab,) = [
        element
        for element in root.descendants()
        if "data-pjx-graph-group-handle" in element.attrs
    ]
    buttons = [
        element
        for element in root.descendants()
        if "data-pjx-graph-group-collapse" in element.attrs
    ]
    assert len(buttons) == 1
    button = tab.children[-1]
    assert "data-pjx-graph-group-collapse" in button.attrs
    assert button.tag == "button"
    assert button.classes == ["pjx-graph__group-collapse"]
    assert button.attrs["type"] == "button"
    assert button.attrs["aria-expanded"] == "true"
    assert button.attrs["aria-label"] == "Members of Group"
    assert [element.classes for element in tab.children[-3:-1]] == [
        ["pjx-graph__group-title"],
        ["pjx-graph__group-summary"],
    ]

    escaped = _root(parse_html, _html(session, collapsible=True, title='<b>"x"</b>'))
    (label,) = [
        element.attrs["aria-label"]
        for element in escaped.descendants()
        if "data-pjx-graph-group-collapse" in element.attrs
    ]
    assert label == 'Members of <b>"x"</b>'

    assert "data-pjx-graph-group-collapse" not in _html(session)
    assert _html(session) == _html(session, collapsible=False)


def test_text_fields_are_escaped_and_slots_are_not(session, parse_html):
    """Fails if ``title``, ``drop_hint`` or a port label renders as markup, or if
    ``body`` is escaped."""
    html = _html(
        session,
        title="<b>T</b>",
        drop_hint="<b>H</b>",
        out_ports=("out",),
        port_labels={"out": "<b>L</b>"},
        body='<i data-member="1">B</i>',
    )
    assert (
        '<span id="grp-title" class="pjx-graph__group-title">&lt;b&gt;T&lt;/b&gt;</span>'
        in html
    )
    assert "&lt;b&gt;H&lt;/b&gt;</p>" in html
    assert "&lt;b&gt;L&lt;/b&gt;</span>" in html
    root = _root(parse_html, html)
    assert all(element.tag != "b" for element in root.descendants())
    (body,) = _with_class(root, "pjx-graph__group-body")
    assert body.children[0].tag == "i"
    assert body.children[0].attrs["data-member"] == "1"


@pytest.mark.parametrize(
    "value",
    [{"width": float("inf")}, {"x": float("nan")}, {"min_height": float("-inf")}],
)
def test_a_non_finite_size_is_refused(value):
    """Fails if a position or size field drops ``allow_inf_nan=False``."""
    with pytest.raises(ValidationError):
        _group(**value)


@pytest.mark.parametrize(
    ("ports", "message"),
    [
        ({"out_ports": ("",)}, "port keys must not be empty"),
        ({"inner_ports": ("a", "a")}, "port keys must be unique"),
    ],
)
def test_an_empty_or_repeated_port_key_is_refused(ports, message):
    """Fails if the port-key check misses an empty key or a repeat inside one tuple."""
    with pytest.raises(ValidationError, match=message):
        _group(**ports)


def test_optional_parts_render_only_when_set(session, parse_html):
    """Fails if an empty ``state`` or ``color`` still emits its attribute, if an
    empty icon, eyebrow or summary still renders, if ``aria-label`` stops falling
    back to the title, or if the hint paragraph is dropped or shown."""
    html = _html(session)
    root = _root(parse_html, html)
    assert "data-state" not in root.attrs
    assert "--pjx-graph-node-color" not in root.attrs["style"]
    for part in ("icon", "eyebrow", "summary"):
        assert f"pjx-graph__group-{part}" not in html
    assert root.attrs["aria-label"] == "Group"
    (hint,) = _with_class(root, "pjx-graph__group-hint")
    assert hint.tag == "p"
    assert "hidden" in hint.attrs

    root = _root(
        parse_html,
        _html(session, state="busy", color="#f00", aria_label="Box", eyebrow="E"),
    )
    assert root.attrs["data-state"] == "busy"
    assert root.attrs["style"].endswith("--pjx-graph-node-color:#f00;")
    assert root.attrs["aria-label"] == "Box"
    assert len(_with_class(root, "pjx-graph__group-eyebrow")) == 1


def test_rendering_registers_the_stylesheet(session):
    """Fails if ``pjx_graph_group.css`` is missing or renamed, so the descriptor's
    module-dir walk no longer finds it."""
    from pyjinhx.rendering.session import accumulate_assets

    css = Path(pjx_graph_group.__file__).with_name("pjx_graph_group.css")
    assert PJXGraphGroup.__pjx_descriptor__.css_paths == (css,)
    session.on_rendered.append(accumulate_assets)
    _html(session)
    assert css in session.css_assets


def test_the_group_renders_its_minimum_size(session, parse_html):
    """Fails if data-min-w or data-min-h is missing, or if a whole number
    prints with a trailing ``.0``."""
    root = _root(parse_html, _html(session))
    assert root.attrs["data-min-w"] == "160"
    assert root.attrs["data-min-h"] == "96"
    root = _root(parse_html, _html(session, min_width=200.5, width=300))
    assert root.attrs["data-min-w"] == "200.5"


def test_the_title_has_an_id_derived_from_the_group_id(session, parse_html):
    """Fails if the title span loses its id, or if the id stops following the
    component's own id."""
    root = _root(parse_html, _html(session))
    (title,) = _with_class(root, "pjx-graph__group-title")
    assert title.attrs["id"] == "grp-title"
    root = _root(parse_html, _html(session, id="other"))
    (title,) = _with_class(root, "pjx-graph__group-title")
    assert title.attrs["id"] == "other-title"


def _media_block(css: str, query: str) -> str:
    """The text between the braces of the first ``@media`` block with this query."""
    start = css.index(query)
    opening = css.index("{", start)
    depth = 0
    for position in range(opening, len(css)):
        if css[position] == "{":
            depth += 1
        elif css[position] == "}":
            depth -= 1
            if depth == 0:
                return css[opening + 1 : position]
    raise AssertionError(f"unclosed block after {query!r}")


def test_reduced_motion_turns_group_transitions_off():
    """Fails if the reduced-motion block is removed, if it stops covering the
    group or its descendants, or if either declaration is dropped."""
    css = (
        Path(pjx_graph_group.__file__)
        .with_name("pjx_graph_group.css")
        .read_text(encoding="utf-8")
    )
    block = _media_block(css, "@media (prefers-reduced-motion: reduce)")
    selectors = [part.strip() for part in block.split("{")[0].split(",")]
    assert selectors == [".pjx-graph__group", ".pjx-graph__group *"]
    assert "transition: none;" in block
    assert "animation: none;" in block
