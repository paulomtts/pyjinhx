"""Unit tests for the tier-2 (non-reactive) render-cache key.

The classes here carry hand-built descriptors pointing at a tmp-path template
so a test can change the template's mtime without touching a real fixture
file. Each test attaches the descriptor it needs, so the class-level
attribute never carries state between tests.
"""

import os
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict

from pyjinhx.components.base import (
    BaseComponent,
    Children,
    ClassDescriptor,
    Slot,
    has_auto_id,
)
from pyjinhx.rendering.render_cache import auto_id_in_output, render_cache_key


class _KeyPlain(BaseComponent):
    label: str = "hi"


class _KeyOther(BaseComponent):
    label: str = "hi"


class _KeySlotted(BaseComponent):
    label: str = "hi"
    body: Slot = ""


class _KeyChildren(BaseComponent):
    label: str = "hi"
    content: Children = ""


def _attach(
    cls: type[BaseComponent],
    template_path: Path,
    *,
    slot_fields: frozenset[str] = frozenset(),
    children_field: str | None = None,
) -> None:
    cls.__pjx_descriptor__ = ClassDescriptor(
        template_path=template_path,
        slot_fields=slot_fields,
        children_field=children_field,
        css_paths=(),
        js_paths=(),
        strict=True,
        provenance={"template": cls},
    )


@pytest.fixture
def template(tmp_path: Path) -> Path:
    path = tmp_path / "key_template.html"
    path.write_text("<div>{{ label }}</div>", encoding="utf-8")
    return path


def test_same_class_same_props_same_template_gives_the_same_key(template: Path):
    _attach(_KeyPlain, template)
    first = render_cache_key(_KeyPlain(id="a", label="hi"))
    second = render_cache_key(_KeyPlain(id="a", label="hi"))
    assert first == second


def test_a_differing_prop_value_gives_a_different_key(template: Path):
    _attach(_KeyPlain, template)
    assert render_cache_key(_KeyPlain(id="a", label="hi")) != render_cache_key(
        _KeyPlain(id="a", label="bye")
    )


def test_a_different_class_with_identical_props_gives_a_different_key(template: Path):
    _attach(_KeyPlain, template)
    _attach(_KeyOther, template)
    assert render_cache_key(_KeyPlain(id="a", label="hi")) != render_cache_key(
        _KeyOther(id="a", label="hi")
    )


def test_a_changed_template_mtime_gives_a_different_key(template: Path):
    _attach(_KeyPlain, template)
    before = render_cache_key(_KeyPlain(id="a", label="hi"))
    os.utime(template, (1_000_000_000, 1_000_000_000))
    assert render_cache_key(_KeyPlain(id="a", label="hi")) != before


def test_an_unreadable_template_propagates_the_stat_error(tmp_path: Path):
    _attach(_KeyPlain, tmp_path / "gone.html")
    with pytest.raises(FileNotFoundError):
        render_cache_key(_KeyPlain(id="a", label="hi"))


def test_slot_field_values_are_excluded_from_the_key(template: Path):
    _attach(_KeyPlain, template)
    _attach(_KeySlotted, template, slot_fields=frozenset({"body"}))
    with_one_child = render_cache_key(
        _KeySlotted(id="a", label="hi", body=_KeyPlain(id="c1", label="one"))
    )
    with_another_child = render_cache_key(
        _KeySlotted(id="a", label="hi", body=_KeyPlain(id="c2", label="two"))
    )
    assert with_one_child == with_another_child


def test_children_field_values_are_excluded_from_the_key(template: Path):
    _attach(_KeyPlain, template)
    _attach(
        _KeyChildren,
        template,
        slot_fields=frozenset({"content"}),
        children_field="content",
    )
    with_one_child = render_cache_key(
        _KeyChildren(id="a", label="hi", content=[_KeyPlain(id="c1", label="one")])
    )
    with_another_child = render_cache_key(
        _KeyChildren(id="a", label="hi", content=[_KeyPlain(id="c2", label="two")])
    )
    assert with_one_child == with_another_child


def test_a_component_with_no_slot_or_children_fields_still_keys(template: Path):
    _attach(_KeyPlain, template)
    assert isinstance(render_cache_key(_KeyPlain(id="a", label="hi")), str)


def test_excluding_slot_fields_does_not_hide_a_differing_own_prop(template: Path):
    _attach(_KeyPlain, template)
    _attach(_KeySlotted, template, slot_fields=frozenset({"body"}))
    child = _KeyPlain(id="c1", label="one")
    assert render_cache_key(
        _KeySlotted(id="a", label="hi", body=child)
    ) != render_cache_key(_KeySlotted(id="a", label="bye", body=child))


def test_a_slot_field_holding_a_plain_string_stays_in_the_key(template: Path):
    _attach(_KeySlotted, template, slot_fields=frozenset({"body"}))
    assert render_cache_key(
        _KeySlotted(id="a", label="hi", body="hello world")
    ) != render_cache_key(_KeySlotted(id="a", label="hi", body="goodbye moon"))


def test_two_instances_with_auto_ids_share_a_key(template: Path):
    _attach(_KeyPlain, template)
    first, second = _KeyPlain(label="hi"), _KeyPlain(label="hi")
    assert first.id != second.id
    assert render_cache_key(first) == render_cache_key(second)


def test_two_explicit_ids_still_give_different_keys(template: Path):
    _attach(_KeyPlain, template)
    assert render_cache_key(_KeyPlain(id="a", label="hi")) != render_cache_key(
        _KeyPlain(id="b", label="hi")
    )


def test_an_auto_id_and_an_explicit_id_do_not_collide(template: Path):
    _attach(_KeyPlain, template)
    assert render_cache_key(_KeyPlain(label="hi")) != render_cache_key(
        _KeyPlain(id="a", label="hi")
    )


def test_has_auto_id_reports_how_the_id_was_set():
    assert has_auto_id(_KeyPlain(label="hi"))
    assert not has_auto_id(_KeyPlain(id="a", label="hi"))


def test_auto_id_in_output_catches_an_interpolated_auto_id():
    component = _KeyPlain(label="hi")
    assert auto_id_in_output(component, f'<div id="{component.id}">hi</div>')
    assert not auto_id_in_output(component, "<div>hi</div>")


def test_an_explicit_id_in_the_output_is_not_declined():
    # An explicit id is part of the key, so an entry can only ever be served
    # back to the same value — printing it is safe.
    component = _KeyPlain(id="a", label="hi")
    assert not auto_id_in_output(component, '<div id="a">hi</div>')


class _KeyModelTyped(BaseComponent):
    m: BaseModel | None = None


class _KeyAnyTyped(BaseComponent):
    a: Any = None


@pytest.mark.parametrize(
    ("cls", "field"),
    [
        pytest.param(_KeyModelTyped, "m", id="model-typed"),
        pytest.param(_KeyAnyTyped, "a", id="any-typed"),
    ],
)
def test_a_changed_component_held_in_a_non_slot_field_changes_the_key(
    template: Path, cls: type[BaseComponent], field: str
):
    """Fails without serialize_as_any=True in render_cache_key(): a component
    held under a plain BaseModel type dumps as {}, so both instances share one
    key and the second is served the first one's entry."""
    _attach(cls, template)
    one = cls(id="a", **{field: _KeyPlain(id="c", label="one")})
    two = cls(id="a", **{field: _KeyPlain(id="c", label="two")})
    assert render_cache_key(one) != render_cache_key(two)


class _Opaque:
    """A plain class JSON has no encoding for."""


class _KeyRaw(BaseComponent):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    thing: _Opaque


def test_an_unserialisable_held_value_gives_no_key(template: Path):
    """Fails without the except PydanticSerializationError in
    render_cache_key(): the dump of the held component raises."""
    _attach(_KeyAnyTyped, template)
    component = _KeyAnyTyped(id="a", a=_KeyRaw(id="r", thing=_Opaque()))
    assert render_cache_key(component) is None


class _KeyBox(BaseComponent):
    inner: Slot = ""


def test_a_held_component_cycle_gives_no_key(template: Path):
    """Fails if render_cache_key() catches only PydanticSerializationError: a
    cycle among held components raises a plain ValueError, which 1.22.0 never
    reached because it dumped held components by their declared type."""
    _attach(_KeyAnyTyped, template)
    first = _KeyBox(id="a")
    first.inner = _KeyBox(id="b", inner=first)
    assert render_cache_key(_KeyAnyTyped(id="r", a=first)) is None
    assert render_cache_key(_KeyAnyTyped(id="r", a=_KeyBox(id="a"))) is not None
