"""PJXGraphControls — the graph's zoom and fit buttons: fields, DOM contract, escaping, CSS."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from pyjinhx.builtins.pjx_graph import PJXGraph
from pyjinhx.builtins.pjx_graph_controls import PJXGraphControls
from pyjinhx.builtins.pjx_graph_nodes import PJXGraphNodes
from pyjinhx.components.base import _resolve_children_field
from pyjinhx.rendering.pipeline import render

CSS = (
    Path(__file__).resolve().parents[4]
    / "pyjinhx"
    / "builtins"
    / "pjx_graph_controls"
    / "pjx_graph_controls.css"
)

# The opening of each button, up to the end of its start tag.
BUTTON_START = {
    "zoom_in": 'data-pjx-graph-zoom="in" aria-label="Zoom in">',
    "zoom_out": 'data-pjx-graph-zoom="out" aria-label="Zoom out">',
    "fit": 'data-pjx-graph-fit aria-label="Fit">',
}
LABELS = {"zoom_in": "Zoom in", "zoom_out": "Zoom out", "fit": "Fit"}
ICON = '<svg id="i"></svg>'


def _html(session, **kwargs) -> str:
    return render(PJXGraphControls(id="c", **kwargs), session)


def _root(parse_html, html):
    (root,) = parse_html(html)
    return root


class TestFields:
    def test_defaults(self):
        controls = PJXGraphControls()
        assert controls.zoom_in_label == "Zoom in"
        assert controls.zoom_out_label == "Zoom out"
        assert controls.fit_label == "Fit"
        assert controls.aria_label == "Graph controls"
        assert controls.class_name == ""
        assert controls.extra_attrs == {}

    def test_class_name_rejects_double_quote(self):
        with pytest.raises(ValidationError):
            PJXGraphControls(class_name='a"b')

    def test_extra_attrs_reject_both_quote_kinds_and_invalid_name(self):
        with pytest.raises(ValidationError):
            PJXGraphControls(extra_attrs={"data-x": "a\"b'c"})
        with pytest.raises(ValidationError):
            PJXGraphControls(extra_attrs={"bad name": "x"})

    def test_icon_fields_default_to_empty(self):
        """Fails if a new field is missing or its default is not ``""``."""
        controls = PJXGraphControls()
        assert controls.zoom_in_icon == ""
        assert controls.zoom_out_icon == ""
        assert controls.fit_icon == ""
        assert controls.extra == ""


class TestMarkup:
    def test_dom_contract(self, session):
        assert _html(session) == (
            '<div id="c" role="group" aria-label="Graph controls"'
            ' class="pjx-graph__controls" data-pjx-graph-controls>'
            '<button type="button" class="pjx-graph__control"'
            ' data-pjx-graph-zoom="in" aria-label="Zoom in">Zoom in</button>'
            '<button type="button" class="pjx-graph__control"'
            ' data-pjx-graph-zoom="out" aria-label="Zoom out">Zoom out</button>'
            '<button type="button" class="pjx-graph__control"'
            ' data-pjx-graph-fit aria-label="Fit">Fit</button>'
            "</div>"
        )

    def test_single_root(self, session, parse_html):
        root = _root(parse_html, _html(session))
        assert root.tag == "div"
        assert root.attrs["id"] == "c"
        assert root.attrs["role"] == "group"
        assert root.attrs["aria-label"] == "Graph controls"
        assert "data-pjx-graph-controls" in root.attrs
        assert root.classes == ["pjx-graph__controls"]

    def test_three_buttons_in_order(self, session, parse_html):
        root = _root(parse_html, _html(session))
        zoom_in, zoom_out, fit = root.children
        for button in (zoom_in, zoom_out, fit):
            assert button.tag == "button"
            assert button.attrs["type"] == "button"
            assert button.classes == ["pjx-graph__control"]
            assert button.children == []
        assert zoom_in.attrs["data-pjx-graph-zoom"] == "in"
        assert zoom_out.attrs["data-pjx-graph-zoom"] == "out"
        assert "data-pjx-graph-fit" in fit.attrs
        assert "data-pjx-graph-zoom" not in fit.attrs
        assert [b.attrs["aria-label"] for b in root.children] == [
            "Zoom in",
            "Zoom out",
            "Fit",
        ]

    def test_label_props_replace_text_and_aria_label(self, session, parse_html):
        html = _html(
            session,
            zoom_in_label="Plus",
            zoom_out_label="Minus",
            fit_label="Frame",
            aria_label="Zoom",
        )
        assert ">Plus</button>" in html
        assert ">Minus</button>" in html
        assert ">Frame</button>" in html
        root = _root(parse_html, html)
        assert root.attrs["aria-label"] == "Zoom"
        assert [b.attrs["aria-label"] for b in root.children] == [
            "Plus",
            "Minus",
            "Frame",
        ]

    def test_labels_are_escaped(self, session, parse_html):
        label = '<b>&"x'
        escaped = "&lt;b&gt;&amp;&#34;x"
        html = _html(
            session,
            zoom_in_label=label,
            zoom_out_label=label,
            fit_label=label,
            aria_label=label,
        )
        assert "<b>" not in html
        assert html.count(f'aria-label="{escaped}"') == 4
        assert html.count(f">{escaped}</button>") == 3
        root = _root(parse_html, html)
        assert all(el.tag != "b" for el in root.descendants())
        assert root.attrs["aria-label"] == label
        assert [b.attrs["aria-label"] for b in root.children] == [label] * 3

    def test_class_name_appends(self, session, parse_html):
        root = _root(parse_html, _html(session, class_name="extra more"))
        assert root.classes == ["pjx-graph__controls", "extra", "more"]
        assert 'class="pjx-graph__controls k&lt;&amp;"' in _html(
            session, class_name="k<&"
        )

    def test_extra_attrs_on_root_escaped(self, session, parse_html):
        html = _html(session, extra_attrs={"hx-swap-oob": "true", "data-k": "<y>&"})
        assert (
            ' data-pjx-graph-controls hx-swap-oob="true" data-k="&lt;y&gt;&amp;">'
            in html
        )
        root = _root(parse_html, html)
        assert root.attrs["hx-swap-oob"] == "true"
        assert root.attrs["data-k"] == "<y>&"
        assert all("hx-swap-oob" not in b.attrs for b in root.children)

    def test_id_autogenerates(self, session, parse_html):
        root = _root(parse_html, render(PJXGraphControls(), session))
        assert root.attrs["id"]

    def test_renders_as_the_canvas_last_child(self, session, parse_html):
        graph = PJXGraph(
            id="g",
            nodes=PJXGraphNodes(id="layer"),
            controls=PJXGraphControls(id="c"),
        )
        root = _root(parse_html, render(graph, session))
        (canvas,) = root.children
        viewport, controls = canvas.children
        assert viewport.classes == ["pjx-graph__viewport"]
        assert controls.attrs["id"] == "c"
        assert controls.classes == ["pjx-graph__controls"]

    @pytest.mark.parametrize("name", ["zoom_in", "zoom_out", "fit"])
    def test_an_icon_replaces_the_label_text_and_keeps_the_aria_label(
        self, session, parse_html, name
    ):
        """Fails if the template ignores, escapes or wraps ``<name>_icon``,
        drops the ``aria-label``, or puts the icon on another button."""
        html = _html(session, **{f"{name}_icon": ICON})
        assert f"{BUTTON_START[name]}{ICON}</button>" in html
        for other in LABELS.keys() - {name}:
            assert f"{BUTTON_START[other]}{LABELS[other]}</button>" in html
        buttons = dict(zip(LABELS, _root(parse_html, html).children))
        (icon,) = buttons[name].children
        assert icon.tag == "svg"
        assert buttons[name].attrs["aria-label"] == LABELS[name]
        assert buttons[name].attrs["type"] == "button"
        assert buttons[name].classes == ["pjx-graph__control"]

    def test_an_icon_can_be_a_component(self, session, parse_html):
        """Fails if ``fit_icon`` is typed ``str`` rather than ``Slot``."""
        html = _html(session, fit_icon=PJXGraphControls(id="k"))
        _, _, fit = _root(parse_html, html).children
        (inner,) = fit.children
        assert inner.attrs["id"] == "k"
        assert inner.classes == ["pjx-graph__controls"]

    def test_a_blank_icon_still_replaces_the_label_text(self, session):
        """Fails if the template tests the icon with anything but plain truthiness."""
        html = _html(session, zoom_in_icon=" ")
        assert f"{BUTTON_START['zoom_in']} </button>" in html

    def test_an_icon_keeps_the_aria_label_escaped(self, session, parse_html):
        """Fails if the icon branch renders the label unescaped into ``aria-label``."""
        html = _html(session, fit_label='<b>&"x', fit_icon=ICON)
        assert 'aria-label="&lt;b&gt;&amp;&#34;x">' + ICON + "</button>" in html
        _, _, fit = _root(parse_html, html).children
        assert fit.attrs["aria-label"] == '<b>&"x'

    def test_extra_renders_after_fit_inside_the_group(self, session, parse_html):
        """Fails if ``extra`` is placed elsewhere, wrapped, escaped or dropped."""
        more = '<button type="button" id="x">More</button>'
        html = _html(session, extra=more)
        assert f"{BUTTON_START['fit']}Fit</button>{more}</div>" in html
        zoom_in, zoom_out, fit, extra = _root(parse_html, html).children
        assert zoom_in.attrs["data-pjx-graph-zoom"] == "in"
        assert zoom_out.attrs["data-pjx-graph-zoom"] == "out"
        assert "data-pjx-graph-fit" in fit.attrs
        assert extra.attrs["id"] == "x"

    def test_controls_still_have_no_children_field(self):
        """Guard, passes on the base: fails if a single bare ``Slot`` or a
        ``Children`` alias makes a new field the tag-body target."""
        assert _resolve_children_field(PJXGraphControls) is None


def _rule_block(css: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, f"no rule for {selector}"
    return match.group(1)


class TestStylesheet:
    def test_css_asset_skeleton(self):
        css = CSS.read_text(encoding="utf-8")
        tokens = _rule_block(css, ":where(:root)")
        for token in (
            "--pjx-graph-controls-bg: var(--pjx-color-surface, #ffffff);",
            "--pjx-graph-controls-border: var(--pjx-color-border, #e4e4e7);",
            "--pjx-graph-controls-radius: var(--pjx-radius-md, 8px);",
            "--pjx-graph-controls-color: var(--pjx-color-text-muted, #52525b);",
            "--pjx-graph-controls-inset:",
            "--pjx-graph-controls-gap:",
        ):
            assert token in tokens
        group = _rule_block(css, ".pjx-graph__controls")
        assert "position: absolute" in group
        assert "right: var(--pjx-graph-controls-inset)" in group
        assert "bottom: var(--pjx-graph-controls-inset)" in group
        assert "z-index:" in group
        assert "z-index: var(--pjx-z-raised, 10);" in group
        assert "flex-direction: column" in group
        _rule_block(css, ".pjx-graph__control")
        assert "!important" not in css
        assert "pjx-icon" not in css

    def test_rendering_registers_stylesheet(self, session):
        from pyjinhx.rendering.session import accumulate_assets

        assert PJXGraphControls.__pjx_descriptor__.css_paths == (CSS,)
        session.on_rendered.append(accumulate_assets)
        _html(session)
        assert CSS in session.css_assets


def test_exported_from_the_builtins_namespace():
    from pyjinhx import builtins

    names = builtins.__all__
    assert names.index("PJXGraphControls") == names.index("PJXGraph") + 1
    assert names.index("PJXGraphEdges") == names.index("PJXGraphControls") + 1
    assert builtins.PJXGraphControls is PJXGraphControls
