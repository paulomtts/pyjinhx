"""The state hash counts which class a held component is, not only its fields."""

import pytest
from pydantic import ConfigDict, Field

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
