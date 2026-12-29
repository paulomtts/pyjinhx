"""Tests for ChildRef registry lookup and unknown-tag passthrough (issue #362)."""

import logging
from pathlib import Path

import pytest

from pyjinhx import dev
from pyjinhx.components import discovery
from pyjinhx.components.base import BaseComponent, ClassDescriptor
from pyjinhx.rendering.pipeline import _fill_children, _passthrough_markup
from pyjinhx.rendering.segments import ChildRef, RenderedLevel

_TEMPLATE_DIR = Path(__file__).parents[3] / "fixtures" / "templates"


class PJXButton(BaseComponent):
    pass


@pytest.fixture(autouse=True)
def reset_registry():
    """Each test starts from an empty published mapping, no orphans and dev mode off."""
    discovery._registry.mapping = {}
    discovery._registry.orphans = {}
    dev.disable_reactive_dev()
    yield
    discovery._registry.mapping = {}
    discovery._registry.orphans = {}
    dev.disable_reactive_dev()


def level(*segments):
    """A RenderedLevel wrapping the given segments, with the rest stubbed out."""
    return RenderedLevel(segments=list(segments), root_span=(0, 0), descriptor=None)


def test_passthrough_self_closing_with_attrs():
    ref = ChildRef(tag="WebThing", attrs={"id": "a", "data-x": "1"}, inner=None)
    assert _passthrough_markup(ref) == '<WebThing id="a" data-x="1"/>'


def test_passthrough_self_closing_without_attrs_has_no_stray_space():
    ref = ChildRef(tag="WebThing", attrs={}, inner=None)
    assert _passthrough_markup(ref) == "<WebThing/>"


def test_passthrough_paired_tag_keeps_inner_between_open_and_close():
    ref = ChildRef(tag="WebThing", attrs={"id": "a"}, inner="<b>hi</b>")
    assert _passthrough_markup(ref) == '<WebThing id="a"><b>hi</b></WebThing>'


def test_passthrough_paired_tag_without_attrs():
    ref = ChildRef(tag="WebThing", attrs={}, inner="hi")
    assert _passthrough_markup(ref) == "<WebThing>hi</WebThing>"


def test_passthrough_escapes_quotes_in_attr_values():
    ref = ChildRef(tag="WebThing", attrs={"title": 'say "hi"'}, inner=None)
    assert _passthrough_markup(ref) == '<WebThing title="say &quot;hi&quot;"/>'


def test_passthrough_keeps_boolean_attr_as_empty_value():
    ref = ChildRef(tag="WebThing", attrs={"disabled": ""}, inner=None)
    assert _passthrough_markup(ref) == '<WebThing disabled=""/>'


def test_unresolved_tag_becomes_passthrough_string():
    lvl = level("<div>", ChildRef(tag="WebThing", attrs={}, inner=None), "</div>")
    _fill_children(lvl)
    assert lvl.segments == ["<div>", "<WebThing/>", "</div>"]


def test_resolved_tag_is_left_as_a_childref():
    discovery._registry.mapping = {"pjx_button": PJXButton}
    ref = ChildRef(tag="PJXButton", attrs={}, inner=None)
    lvl = level(ref)
    _fill_children(lvl)
    assert lvl.segments == [ref]
    assert isinstance(lvl.segments[0], ChildRef)


def test_pascal_tag_is_converted_to_snake_before_lookup():
    """The registry is keyed snake_case; skipping the conversion would always miss."""
    discovery._registry.mapping = {"pjx_button": PJXButton}
    lvl = level(ChildRef(tag="PJXButton", attrs={}, inner=None))
    _fill_children(lvl)
    assert isinstance(lvl.segments[0], ChildRef)


def test_tag_whose_snake_form_is_unregistered_still_passes_through():
    discovery._registry.mapping = {"pjx_button": PJXButton}
    lvl = level(ChildRef(tag="PJXButtons", attrs={}, inner=None))
    _fill_children(lvl)
    assert lvl.segments == ["<PJXButtons/>"]


def test_mixed_segments_replace_only_the_miss_and_keep_order():
    discovery._registry.mapping = {"pjx_button": PJXButton}
    hit = ChildRef(tag="PJXButton", attrs={}, inner=None)
    lvl = level("<div>", hit, ChildRef(tag="WebThing", attrs={}, inner="x"), "</div>")
    _fill_children(lvl)
    assert lvl.segments == ["<div>", hit, "<WebThing>x</WebThing>", "</div>"]


def test_level_without_childrefs_is_untouched():
    lvl = level("<div>", "hello", "</div>")
    _fill_children(lvl)
    assert lvl.segments == ["<div>", "hello", "</div>"]


def test_unknown_tag_raises_nothing():
    lvl = level(ChildRef(tag="TotallyUnknown", attrs={"a": "b"}, inner=None))
    _fill_children(lvl)
    assert lvl.segments == ['<TotallyUnknown a="b"/>']


def test_render_level_passes_unknown_tags_through():
    from pyjinhx.rendering.pipeline import render, render_level
    from pyjinhx.rendering.session import RenderSession

    class UnknownHost(BaseComponent):
        pass

    UnknownHost.__pjx_descriptor__ = ClassDescriptor(
        template_path=_TEMPLATE_DIR / "basic/unknown_host.html",
        slot_fields=frozenset(),
        children_field=None,
        css_paths=(),
        js_paths=(),
        strict=True,
        provenance={"template": UnknownHost},
    )

    session = RenderSession()
    lvl = render_level(UnknownHost(), session)
    assert all(isinstance(seg, str) for seg in lvl.segments)
    assert render(UnknownHost(), session) == '<div><WebThing id="a"/></div>'


def card_ref(**attrs):
    """A self-closing ``<Card/>`` ChildRef with the given attrs."""
    return ChildRef(tag="Card", attrs=attrs, inner=None)


def orphan(path, source="<div>card</div>"):
    """Write ``source`` at ``path`` and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return path


def pjx_warnings(caplog):
    """The WARNING records the pyjinhx logger emitted."""
    return [
        r
        for r in caplog.records
        if r.name == "pyjinhx" and r.levelno == logging.WARNING
    ]


def test_dev_mode_warns_once_naming_an_unimported_template(tmp_path, caplog):
    """Fails if the warning is missing, the orphans are read after the classless
    factory forgot them, or the passthrough output changes."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    lvl = level("<div>", card_ref(), "</div>")

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    records = pjx_warnings(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "<Card>" in message
    assert str(path) in message
    assert "before setup()" in message
    assert lvl.segments == ["<div>", "<Card/>", "</div>"]


def test_no_warning_after_dev_mode_is_disabled(tmp_path, caplog):
    """Fails if the check ignores the dev bit, or disable_reactive_dev does not
    clear it."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    dev.disable_reactive_dev()
    lvl = level("<div>", card_ref(), "</div>")

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    assert pjx_warnings(caplog) == []
    assert lvl.segments == ["<div>", "<Card/>", "</div>"]


def test_no_warning_for_a_custom_element_without_a_template(caplog):
    """Fails if every tag miss warns instead of only a miss that has an orphan."""
    dev.enable_reactive_dev()
    lvl = level(ChildRef(tag="WebThing", attrs={}, inner=None))

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    assert pjx_warnings(caplog) == []
    assert lvl.segments == ["<WebThing/>"]


def test_same_tag_twice_warns_once(tmp_path, caplog):
    """Fails if a later miss of the same tag warns again, for example because the
    orphans are re-read in a way that bypasses the factory's forget."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    first = level(card_ref(), card_ref())
    second = level(card_ref())

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(first)
        _fill_children(second)

    assert len(pjx_warnings(caplog)) == 1
    assert first.segments == ["<Card/>", "<Card/>"]
    assert second.segments == ["<Card/>"]


def test_headed_orphan_resolves_without_warning(tmp_path, caplog):
    """Fails if the warning is logged before knowing the tag is unclaimed."""
    path = orphan(tmp_path / "card.pjx", "{#def #}<div>card</div>")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    ref = card_ref()
    lvl = level("<div>", ref, "</div>")

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        pending = _fill_children(lvl)

    assert pjx_warnings(caplog) == []
    assert lvl.segments == ["<div>", ref, "</div>"]
    assert [index for index, _ in pending] == [1]
    assert type(pending[0][1]).__name__ == "Card"


def test_strict_dev_mode_still_only_warns(tmp_path, caplog):
    """Fails if strict mode makes this check raise, as dev._report does."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev(strict=True)
    lvl = level("<div>", card_ref(), "</div>")

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    assert len(pjx_warnings(caplog)) == 1
    assert lvl.segments == ["<div>", "<Card/>", "</div>"]


def test_warning_names_every_orphan_template_for_the_tag(tmp_path, caplog):
    """Fails if only the first orphan path is named."""
    first = orphan(tmp_path / "a" / "card.pjx")
    second = orphan(tmp_path / "b" / "card.pjx")
    discovery._registry.orphans = {"card": (first, second)}
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(level(card_ref()))

    records = pjx_warnings(caplog)
    assert len(records) == 1
    assert f"{first}, {second}" in records[0].getMessage()


def test_paired_tag_warns_and_keeps_its_markup(tmp_path, caplog):
    """Fails if the warning changes how a paired tag with attrs passes through."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    lvl = level(ChildRef(tag="Card", attrs={"title": "x"}, inner="hi"))

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    records = pjx_warnings(caplog)
    assert len(records) == 1
    assert "<Card>" in records[0].getMessage()
    assert lvl.segments == ['<Card title="x">hi</Card>']


def test_registered_class_with_a_leftover_orphan_does_not_warn(tmp_path, caplog):
    """Fails if the warning looks at orphans without checking the tag resolved."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.mapping = {"card": PJXButton}
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    ref = card_ref()
    lvl = level(ref)

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    assert pjx_warnings(caplog) == []
    assert lvl.segments == [ref]


def test_ambiguous_orphans_raise_without_warning(tmp_path, caplog):
    """Fails if the warning is logged before the factory's ambiguity error."""
    first = orphan(tmp_path / "a" / "card.pjx", "{#def #}<div>a</div>")
    second = orphan(tmp_path / "b" / "card.pjx", "{#def #}<div>b</div>")
    discovery._registry.orphans = {"card": (first, second)}
    dev.enable_reactive_dev()

    with (
        caplog.at_level(logging.WARNING, logger="pyjinhx"),
        pytest.raises(LookupError, match="could be any of 2 templates"),
    ):
        _fill_children(level(card_ref()))

    assert pjx_warnings(caplog) == []


def test_deleted_template_is_still_named(tmp_path, caplog):
    """Fails if a template removed since discovery silences the warning."""
    path = tmp_path / "card.pjx"
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()
    lvl = level(card_ref())

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(lvl)

    records = pjx_warnings(caplog)
    assert len(records) == 1
    assert str(path) in records[0].getMessage()
    assert lvl.segments == ["<Card/>"]


def test_rebuilt_registry_warns_again(tmp_path, caplog):
    """Fails if a warned tag stays silent after a new registry build records its
    orphan again (for example, an extra "already warned" set)."""
    path = orphan(tmp_path / "card.pjx")
    discovery._registry.orphans = {"card": (path,)}
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        _fill_children(level(card_ref()))
        discovery._registry.orphans = {"card": (path,)}
        _fill_children(level(card_ref()))

    assert len(pjx_warnings(caplog)) == 2
