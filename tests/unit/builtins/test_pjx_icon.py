"""PJXIcon renders a themeable inline SVG from the vendored set (port of the v0.x suite's test_icon.py)."""

import dataclasses
import logging

import pytest
from pydantic import ValidationError

from pyjinhx.builtins.pjx_icon import PJXIcon
from pyjinhx.builtins.pjx_icon._icons import ICON_NAMES, ICONS
from pyjinhx.components.base import BaseComponent
from pyjinhx.rendering.pipeline import render
from pyjinhx.rendering.session import RenderSession


@pytest.fixture
def icon_session():
    """Loader rooted at "/" so absolute descriptor template paths resolve.

    ClassDescriptor.template_path is an absolute Path computed at class
    definition time, but RenderSession builds FileSystemLoader(template_dir)
    and render() feeds it that absolute path straight through. Jinja only
    resolves an absolute path when the loader root is "/". Engine gap, not
    Icon's — see the blocking questions in the #500 plan.
    """
    return RenderSession()


def _html(session, **kw) -> str:
    return render(PJXIcon(id="i", **kw), session)


def test_renders_single_root_svg_with_currentcolor(icon_session):
    html = _html(icon_session, name="plus")
    assert html.count("<svg") == 1
    assert 'stroke="currentColor"' in html
    assert 'fill="none"' in html
    assert '<path d="M5 12h14"' in html  # plus inner markup, unescaped


def test_int_size_renders_pixels(icon_session):
    html = _html(icon_session, name="plus", size=20)
    assert 'width="20px"' in html
    assert 'height="20px"' in html


def test_str_size_renders_verbatim(icon_session):
    html = _html(icon_session, name="plus", size="1.5rem")
    assert 'width="1.5rem"' in html


def test_label_names_the_icon_with_aria_label(icon_session):
    html = _html(icon_session, name="search", label="Buscar")
    assert 'role="img"' in html
    assert 'aria-label="Buscar"' in html
    assert "aria-hidden" not in html


def test_label_draws_no_native_tooltip(icon_session):
    """An SVG <title> is shown by the browser as a native tooltip; inside a
    PJXTooltipTrigger it would sit on top of the PJXTooltip tip (#double-tooltip)."""
    html = _html(icon_session, name="search", label="Buscar")
    assert "<title" not in html


def test_native_tooltip_opts_into_the_svg_title(icon_session):
    html = _html(icon_session, name="search", label="Buscar", native_tooltip=True)
    assert 'role="img"' in html
    assert "<title>Buscar</title>" in html
    # The <title> names the icon; an aria-label too would be announced twice.
    assert "aria-label" not in html


def test_native_tooltip_without_a_label_stays_hidden(icon_session):
    html = _html(icon_session, name="search", native_tooltip=True)
    assert 'aria-hidden="true"' in html
    assert "<title>" not in html


def test_label_escapes_into_the_attribute(icon_session):
    html = _html(icon_session, name="search", label='Say "hi" & <go>')
    assert 'aria-label="Say &#34;hi&#34; &amp; &lt;go&gt;"' in html


def test_an_aria_label_in_extra_attrs_wins_over_label(icon_session):
    html = _html(
        icon_session, name="search", label="Buscar", extra_attrs={"aria-label": "Find"}
    )
    assert html.count("aria-label=") == 1
    assert 'aria-label="Find"' in html


def test_an_aria_label_in_extra_attrs_wins_whatever_its_case(icon_session):
    """HTML attribute names are case-insensitive: "Aria-Label" is the same
    attribute, so the label must not add a second one."""
    html = _html(
        icon_session, name="search", label="Buscar", extra_attrs={"Aria-Label": "Find"}
    )
    assert html.lower().count("aria-label=") == 1
    assert 'Aria-Label="Find"' in html
    assert "Buscar" not in html


def test_no_label_is_aria_hidden(icon_session):
    html = _html(icon_session, name="search")
    assert 'aria-hidden="true"' in html
    assert "<title>" not in html


def test_unknown_name_renders_hidden_span_and_warns(icon_session, caplog):
    with caplog.at_level(logging.WARNING):
        html = _html(icon_session, name="definitely-not-an-icon")
    assert "<svg" not in html
    assert "<span" in html
    assert " hidden" in html
    assert any("definitely-not-an-icon" in r.message for r in caplog.records)


def test_class_name_renders_on_root(icon_session):
    html = _html(icon_session, name="plus", class_name="mine")
    assert 'class="pjx-icon mine"' in html


def test_undeclared_attr_is_rejected():
    """v2 core is strict (extra="forbid"): v0.x's arbitrary data-* pass-through is gone.

    Deliberate narrowing of v0.x behavior — see the #500 plan's blocking questions.
    """
    with pytest.raises(ValidationError):
        PJXIcon(id="i", name="plus", **{"data-x": "y"})  # pyright: ignore[reportCallIssue, reportArgumentType]


def test_extra_attrs_surface_on_the_svg_root(icon_session):
    html = _html(icon_session, name="plus", extra_attrs={"data-x": "y"})
    assert 'data-x="y"' in html


def test_extra_attrs_surface_on_the_fallback_span_root(icon_session, caplog):
    html = _html(icon_session, name="not-a-real-icon", extra_attrs={"data-x": "y"})
    assert 'data-x="y"' in html
    assert "<span" in html


def test_multi_root_template_still_raises(icon_session, tmp_path):
    """Invariant 3 regression guard: two roots must raise, no try/except concession."""
    module_dir = tmp_path / "pkg"
    module_dir.mkdir()
    template_path = module_dir / "two_roots.pjx"
    template_path.write_text("<span></span><span></span>")

    class TwoRoots(BaseComponent):
        pass

    TwoRoots.__pjx_descriptor__ = dataclasses.replace(
        PJXIcon.__pjx_descriptor__,
        template_path=template_path,
        provenance={"template": TwoRoots},
    )

    with pytest.raises(ValueError):
        render(TwoRoots(id="t"), icon_session)


# The vendored Lucide icon map is well-formed.


def test_seed_icons_present():
    for name in ("chevron-right", "plus", "x", "search", "user"):
        assert name in ICONS, name


def test_values_are_inner_markup_only():
    for name, inner in ICONS.items():
        assert inner, name
        assert "<svg" not in inner, f"{name}: must be inner markup, not a full <svg>"
        assert "</svg>" not in inner, name


def test_icon_names_matches_keys():
    assert ICON_NAMES == tuple(ICONS)


def test_regression_icons_present():
    """Names that were missing from earlier vendor passes (issues #99, #200, #204)."""
    for name in (
        "building",
        "triangle-alert",
        "brain",
        "pin",
        "pin-off",
        "ellipsis",
        "ellipsis-vertical",
    ):
        assert name in ICONS, f"icon {name!r} missing from ICONS"
        assert ICONS[name], f"icon {name!r} has empty inner markup"
        assert "<svg" not in ICONS[name], f"icon {name!r}: inner markup only"
