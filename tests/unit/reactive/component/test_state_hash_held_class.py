"""The state hash counts which class a held component is, and keeps the minted
id of one whose output depends on state its dump does not carry."""

from typing import Annotated

import pytest
from pydantic import (
    ConfigDict,
    Field,
    PlainSerializer,
    PrivateAttr,
    field_serializer,
    model_serializer,
)

from pyjinhx import builtins
from pyjinhx.components.base import BaseComponent, Slot
from pyjinhx.reactive.component import ReactiveComponent


class OkIcon(BaseComponent):
    pass


class FailIcon(BaseComponent):
    pass


class Badge(BaseComponent):
    label: str = ""


class Pill(BaseComponent):
    label: str = ""


class Box(BaseComponent):
    inner: Slot = ""


class Held(ReactiveComponent):
    status: Slot = ""


class Many(ReactiveComponent):
    items: list[BaseComponent] = []  # noqa: RUF012 — pydantic copies the default


class Claimed(BaseComponent):
    """A field whose dump key is the one the class is written under."""

    model_config = ConfigDict(serialize_by_alias=True, validate_by_name=True)
    taken: str = Field("", alias="__pjx_class__")


# Each shape builds a region holding the given classes, in that order.
SHAPES = [
    pytest.param(lambda a, b, **kw: Held(status=a(**kw)), id="slot"),
    pytest.param(lambda a, b, **kw: Held(status=[a(**kw), b(**kw)]), id="list-slot"),
    pytest.param(lambda a, b, **kw: Many(items=[a(**kw), b(**kw)]), id="list-field"),
    pytest.param(lambda a, b, **kw: Held(status=Box(inner=a(**kw))), id="nested-slot"),
]


@pytest.mark.parametrize("region", SHAPES)
@pytest.mark.parametrize("kw", [{}, {"id": "i"}], ids=["minted", "explicit-id"])
def test_a_held_component_that_changes_class_changes_the_hash(region, kw):
    """Fails if a held dump carries no class: OkIcon() and FailIcon() dump the
    same once the minted id is dropped, so the swapped region is never sent."""
    assert (
        region(OkIcon, OkIcon, **kw).state_hash()
        != region(FailIcon, OkIcon, **kw).state_hash()
    )


@pytest.mark.parametrize("region", SHAPES)
@pytest.mark.parametrize("kw", [{}, {"id": "i"}], ids=["minted", "explicit-id"])
def test_a_held_component_of_the_same_class_keeps_the_hash(region, kw):
    """Fails if the class is written in a form that differs per build, such as
    the class object's repr: an unchanged region is then sent on every fan-out."""
    assert (
        region(OkIcon, FailIcon, **kw).state_hash()
        == region(OkIcon, FailIcon, **kw).state_hash()
    )


def test_two_classes_with_the_same_fields_and_values_hash_apart():
    """Fails if the class is left out: Badge and Pill dump the same fields."""
    assert (
        Held(status=Badge(label="x")).state_hash()
        != Held(status=Pill(label="x")).state_hash()
    )
    assert (
        Held(status=Badge(label="x")).state_hash()
        == Held(status=Badge(label="x")).state_hash()
    )


@pytest.mark.parametrize("kw", [{}, {"id": "i"}], ids=["minted", "explicit-id"])
def test_reordering_held_components_of_mixed_classes_changes_the_hash(kw):
    """Fails if the class is left out: the two orders dump the same list."""
    assert (
        Many(items=[OkIcon(**kw), FailIcon(**kw)]).state_hash()
        != Many(items=[FailIcon(**kw), OkIcon(**kw)]).state_hash()
    )
    assert (
        Many(items=[OkIcon(**kw), FailIcon(**kw)]).state_hash()
        == Many(items=[OkIcon(**kw), FailIcon(**kw)]).state_hash()
    )


def test_a_field_dumped_under_the_class_key_still_counts():
    """Fails if writing the class overwrites a field an alias put under the same
    key: a change of that field is then missed."""
    assert (
        Held(status=Claimed(taken="a")).state_hash()
        != Held(status=Claimed(taken="b")).state_hash()
    )
    assert (
        Held(status=Claimed(taken="a")).state_hash()
        == Held(status=Claimed(taken="a")).state_hash()
    )


class Secretive(BaseComponent):
    """Renders from a private attribute the dump does not carry."""

    _note: str = PrivateAttr("")


class Hidden(BaseComponent):
    """Renders from a field the dump leaves out."""

    note: str = Field("", exclude=True)


class Masked(BaseComponent):
    """Dumps to JSON as something other than what the template reads."""

    note: str = ""

    @field_serializer("note", when_used="json")
    def _mask(self, value: str) -> str:
        return "***"


class Annotatedly(BaseComponent):
    """The same, declared on the field's type."""

    note: Annotated[str, PlainSerializer(lambda value: "***", when_used="json")] = ""


class Sometimes(BaseComponent):
    """Leaves a field out of the dump for some of its values."""

    note: str = Field("", exclude_if=lambda value: value in ("a", "b"))


class Wrapped(BaseComponent):
    """Rewrites its whole JSON dump."""

    note: str = ""

    @model_serializer(mode="wrap", when_used="json")
    def _wrap(self, handler):
        return {"id": self.id}


def _secretive(note: str, **kw) -> Secretive:
    held = Secretive(**kw)
    held._note = note
    return held


OUTSIDE_STATE = [
    pytest.param(_secretive, id="private-attr"),
    pytest.param(lambda note, **kw: Hidden(note=note, **kw), id="excluded-field"),
    pytest.param(lambda note, **kw: Masked(note=note, **kw), id="field-serializer"),
    pytest.param(
        lambda note, **kw: Annotatedly(note=note, **kw), id="annotated-serializer"
    ),
    pytest.param(lambda note, **kw: Sometimes(note=note, **kw), id="exclude-if"),
    pytest.param(lambda note, **kw: Wrapped(note=note, **kw), id="model-serializer"),
]


@pytest.mark.parametrize("make", OUTSIDE_STATE)
def test_a_held_component_with_state_outside_its_dump_keeps_its_minted_id(make):
    """Fails if the minted id of such a component is dropped: a change of the
    state the dump leaves out then hashes equal and is never sent."""
    assert Held(status=make("a")).state_hash() != Held(status=make("b")).state_hash()
    assert (
        Held(status=[make("a")]).state_hash() != Held(status=[make("b")]).state_hash()
    )


@pytest.mark.parametrize("make", OUTSIDE_STATE)
def test_a_held_component_with_state_outside_its_dump_and_an_explicit_id(make):
    """Fails if keeping the id turns into a random digest: an unchanged region
    with an explicit id is then sent on every fan-out."""
    assert (
        Held(status=make("a", id="i")).state_hash()
        == Held(status=make("a", id="i")).state_hash()
    )


def test_a_reactive_held_component_still_has_its_minted_id_dropped():
    """Fails if ReactiveComponent's own private attribute counts as state
    outside the dump: every reactive child would then be sent each time."""
    assert (
        Held(status=Held(status="x")).state_hash()
        == Held(status=Held(status="x")).state_hash()
    )
    assert (
        Held(status=Held(status="x")).state_hash()
        != Held(status=Held(status="y")).state_hash()
    )


# model_construct skips the validators some builtins reject a bare build with;
# these need their required fields all the same.
REQUIRED = {
    "PJXPaginator": {"page": 1, "total_pages": 2, "url": "/p"},
}
BUILTIN_COMPONENTS = [
    name
    for name in builtins.__all__
    if isinstance(cls := getattr(builtins, name), type)
    and issubclass(cls, BaseComponent)
]


@pytest.mark.parametrize("name", BUILTIN_COMPONENTS)
def test_a_held_builtin_still_has_its_minted_id_dropped(name):
    """Fails if a builtin is treated as holding state outside its dump: an
    unchanged region holding it would then be sent on every fan-out."""
    cls = getattr(builtins, name)
    kwargs = REQUIRED.get(name, {})
    assert (
        Held(status=cls.model_construct(**kwargs)).state_hash()
        == Held(status=cls.model_construct(**kwargs)).state_hash()
    )


def test_a_cycle_among_held_components_counts_as_changed():
    """Fails if state_hash() catches only PydanticSerializationError: a cycle
    raises a plain ValueError, which 1.22.0 never reached because it dumped held
    components by their declared type. A random digest sends the region again."""
    first = Box(id="a")
    first.inner = Box(id="b", inner=first)
    region = Held(status=first)
    assert region.state_hash() != region.state_hash()
