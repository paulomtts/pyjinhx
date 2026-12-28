import re
from datetime import date
from enum import Enum

import pytest
from pydantic import BaseModel

from pyjinhx.components.base import BaseComponent, Slot
from pyjinhx.reactive.component import ReactiveComponent


class Status(str, Enum):
    OPEN = "open"
    DONE = "done"


class Card(ReactiveComponent):
    title: str = "hello"
    count: int = 0


class Dated(ReactiveComponent):
    when: date = date(2020, 1, 2)
    status: Status = Status.OPEN


class Loose(ReactiveComponent):
    title: str = "hello"
    count: int = 0

    state_hash_exclude = frozenset({"id", "count"})


class Inner(BaseModel):
    label: str = "a"
    weight: int = 1


class Collected(ReactiveComponent):
    tags: list[str] = []  # noqa: RUF012 — pydantic's own default-factory handling
    meta: dict[str, int] = {}  # noqa: RUF012 — pydantic's own default-factory handling
    inner: Inner = Inner()
    note: str | None = None


class Parent(ReactiveComponent):
    a: str = "a"
    b: str = "b"
    c: str = "c"


class Child(Parent):
    state_hash_exclude = frozenset({"id", "b"})


class GrandChild(Child):
    state_hash_exclude = frozenset({"id", "c"})


class MultiExcluded(ReactiveComponent):
    kept: str = "k"
    skip1: str = "1"
    skip2: str = "2"

    state_hash_exclude = frozenset({"id", "skip1", "skip2"})


def test_default_exclude_is_just_id():
    assert ReactiveComponent.state_hash_exclude == frozenset({"id"})


def test_same_field_values_with_different_ids_hash_the_same():
    assert (
        Card(id="a", title="x", count=1).state_hash()
        == Card(id="b", title="x", count=1).state_hash()
    )


def test_changing_a_non_excluded_field_changes_the_hash():
    assert (
        Card(title="x", count=1).state_hash() != Card(title="x", count=2).state_hash()
    )


def test_subclass_override_makes_the_hash_ignore_that_field():
    assert (
        Loose(title="x", count=1).state_hash() == Loose(title="x", count=2).state_hash()
    )
    assert (
        Loose(title="x", count=1).state_hash() != Loose(title="y", count=1).state_hash()
    )


def test_hash_is_a_64_char_lowercase_hex_digest():
    assert re.fullmatch(r"[0-9a-f]{64}", Card().state_hash())


def test_hash_is_stable_across_repeated_calls():
    card = Card(title="x", count=1)
    assert card.state_hash() == card.state_hash()


def test_non_json_native_field_types_hash_stably():
    assert Dated(id="a").state_hash() == Dated(id="b").state_hash()
    assert (
        Dated(when=date(2020, 1, 2)).state_hash()
        != Dated(when=date(2021, 1, 2)).state_hash()
    )


def test_hash_stable_across_repeated_calls_same_instance():
    collected = Collected(id="c1", tags=["a", "b"], meta={"x": 1})
    first = collected.state_hash()
    assert first == collected.state_hash() == collected.state_hash()


def test_hash_stable_across_distinct_instances_same_relevant_state():
    left = Collected(id="left", tags=["a"], meta={"x": 1}, inner=Inner(label="z"))
    right = Collected(id="right", tags=["a"], meta={"x": 1}, inner=Inner(label="z"))
    assert left.state_hash() == right.state_hash()


def test_dict_key_insertion_order_does_not_change_the_hash():
    """sort_keys is what makes an unchanged mapping hash the same."""
    forward = Collected(meta={"a": 1, "b": 2})
    reversed_ = Collected(meta={"b": 2, "a": 1})
    assert forward.state_hash() == reversed_.state_hash()


def test_list_append_changes_the_hash():
    base = Collected(tags=["a"])
    assert base.state_hash() != Collected(tags=["a", "b"]).state_hash()


def test_list_removal_changes_the_hash():
    assert Collected(tags=["a", "b"]).state_hash() != Collected(tags=["a"]).state_hash()


def test_list_reorder_changes_the_hash():
    """A list is ordered state: reordering it is a different render."""
    assert (
        Collected(tags=["a", "b"]).state_hash()
        != Collected(tags=["b", "a"]).state_hash()
    )


def test_empty_and_populated_list_hash_differently():
    assert Collected(tags=[]).state_hash() != Collected(tags=["a"]).state_hash()


def test_dict_value_mutation_changes_the_hash():
    assert (
        Collected(meta={"x": 1}).state_hash() != Collected(meta={"x": 2}).state_hash()
    )


def test_dict_key_rename_changes_the_hash():
    assert (
        Collected(meta={"x": 1}).state_hash() != Collected(meta={"y": 1}).state_hash()
    )


def test_empty_and_populated_dict_hash_differently():
    assert Collected(meta={}).state_hash() != Collected(meta={"x": 1}).state_hash()


def test_nested_model_field_change_changes_the_hash():
    assert (
        Collected(inner=Inner(label="a")).state_hash()
        != Collected(inner=Inner(label="b")).state_hash()
    )


def test_nested_model_untouched_field_keeps_the_hash():
    assert (
        Collected(inner=Inner(label="a", weight=1)).state_hash()
        == Collected(inner=Inner(label="a", weight=1)).state_hash()
    )


def test_optional_field_none_to_value_changes_the_hash():
    assert Collected(note=None).state_hash() != Collected(note="x").state_hash()


def test_optional_field_value_to_none_changes_the_hash():
    populated = Collected(note="x")
    assert populated.state_hash() != Collected(note=None).state_hash()


def test_in_place_mutation_of_a_list_field_changes_the_hash():
    """state_hash reads live field values, so a mutation between calls shows up."""
    collected = Collected(tags=["a"])
    before = collected.state_hash()
    collected.tags.append("b")
    assert collected.state_hash() != before


def test_parent_hashes_every_field_but_id():
    assert Parent(a="x").state_hash() != Parent(a="y").state_hash()
    assert Parent(b="x").state_hash() != Parent(b="y").state_hash()
    assert Parent(c="x").state_hash() != Parent(c="y").state_hash()


def test_child_exclude_hides_only_its_own_named_field():
    assert Child(b="x").state_hash() == Child(b="y").state_hash()
    assert Child(c="x").state_hash() != Child(c="y").state_hash()


def test_grandchild_exclude_replaces_rather_than_extends_the_parents():
    """A subclass's value wins outright: 'b' is hashed again, 'c' is not."""
    assert GrandChild(c="x").state_hash() == GrandChild(c="y").state_hash()
    assert GrandChild(b="x").state_hash() != GrandChild(b="y").state_hash()


def test_id_stays_excluded_at_every_level_of_the_chain():
    assert Parent(id="p1").state_hash() == Parent(id="p2").state_hash()
    assert Child(id="c1").state_hash() == Child(id="c2").state_hash()
    assert GrandChild(id="g1").state_hash() == GrandChild(id="g2").state_hash()


def test_multiple_excluded_fields_are_all_ignored():
    assert (
        MultiExcluded(skip1="a", skip2="b").state_hash()
        == MultiExcluded(skip1="z", skip2="z").state_hash()
    )


def test_excluded_field_ignored_regardless_of_value_type_or_size():
    """An excluded field can hold anything; the digest never moves."""
    base = MultiExcluded(kept="k").state_hash()
    assert MultiExcluded(kept="k", skip1="x" * 5000).state_hash() == base
    assert MultiExcluded(kept="k", skip1="").state_hash() == base


def test_a_class_that_excludes_nothing_hashes_its_id_too():
    class Bare(ReactiveComponent):
        state_hash_exclude = frozenset()

    assert Bare(id="one").state_hash() != Bare(id="two").state_hash()


class Tag(BaseComponent):
    label: str = "t"
    content: Slot = ""


class Boxed(ReactiveComponent):
    label: str = ""
    content: Slot = ""


class Holder(ReactiveComponent):
    tag: Tag | None = None


def test_auto_ids_of_slotted_components_leave_the_hash_alone():
    """Fails when a slotted component's minted ``pjx-<n>`` id is hashed.

    Each instance mints a fresh id, so two renders of unchanged state would
    never hash the same and the region would be swapped every time.
    """
    assert Boxed(content=Tag()).state_hash() == Boxed(content=Tag()).state_hash()
    assert (
        Boxed(content=[Tag(), Tag()]).state_hash()
        == Boxed(content=[Tag(), Tag()]).state_hash()
    )
    assert (
        Holder(tag=Tag(content=Tag())).state_hash()
        == Holder(tag=Tag(content=Tag())).state_hash()
    )


def test_an_explicit_id_on_a_slotted_component_still_counts():
    assert (
        Boxed(content=Tag(id="a")).state_hash()
        != Boxed(content=Tag(id="b")).state_hash()
    )
    assert (
        Holder(tag=Tag(content=Tag(id="a"))).state_hash()
        != Holder(tag=Tag(content=Tag(id="b"))).state_hash()
    )


def test_auto_ids_in_rendered_slot_markup_leave_the_hash_alone():
    """Fails when ``pjx-<n>`` ids inside markup a slot already holds are hashed."""

    def markup(n: int) -> str:
        return (
            f"<span id=\"pjx-{n}\" aria-controls='pjx-{n}-menu'>x</span>"
            f'<div hx-target="#pjx-{n}-results"></div>'
        )

    assert (
        Boxed(content=markup(1)).state_hash() == Boxed(content=markup(2)).state_hash()
    )
    assert (
        Holder(tag=Tag(content=markup(1))).state_hash()
        == Holder(tag=Tag(content=markup(2))).state_hash()
    )


def test_auto_id_lookalikes_outside_slot_attributes_still_count():
    assert Boxed(content="pjx-1").state_hash() != Boxed(content="pjx-2").state_hash()
    assert (
        Boxed(content='<i title="see pjx-1">').state_hash()
        != Boxed(content='<i title="see pjx-2">').state_hash()
    )
    assert (
        Boxed(content='<i id="pjx-1a">').state_hash()
        != Boxed(content='<i id="pjx-2a">').state_hash()
    )
    # A plain string field is text, escaped on render, never markup.
    assert (
        Boxed(label='id="pjx-1"').state_hash() != Boxed(label='id="pjx-2"').state_hash()
    )


@pytest.mark.parametrize(
    "markup",
    [
        '<input value="pjx-{n}">',
        '<a href="pjx-{n}">x</a>',
        "<i data-row='pjx-{n}'></i>",
        '<i title="pjx-{n}"></i>',
    ],
)
def test_auto_id_lookalikes_in_attributes_that_name_no_id_still_count(markup: str):
    """Fails when any attribute value starting with ``pjx-<n>`` is blanked:
    a real change such as ``value="pjx-12"`` to ``"pjx-13"`` is then missed."""
    assert (
        Boxed(content=markup.format(n=12)).state_hash()
        != Boxed(content=markup.format(n=13)).state_hash()
    )


@pytest.mark.parametrize(
    "markup",
    [
        '<i aria-describedby="hint pjx-{n}"></i>',
        '<i aria-labelledby="pjx-{n}-label pjx-{n}-help"></i>',
        '<input list="pjx-{n}-options" form="pjx-{n}">',
        '<td headers="a pjx-{n}"></td>',
        '<button hx-target="#pjx-{n} .row" hx-include="#pjx-{n}-form"></button>',
        "<button data-hx-indicator='closest #pjx-{n}'></button>",
        '<button data-pjx-toggle="pjx-{n}-menu"></button>',
    ],
)
def test_auto_ids_anywhere_in_id_reference_lists_leave_the_hash_alone(markup: str):
    """Fails when only a minted id at the start of an attribute value is
    blanked: one later in a space-separated list or a selector still counts."""
    assert (
        Boxed(content=markup.format(n=1)).state_hash()
        == Boxed(content=markup.format(n=2)).state_hash()
    )


@pytest.mark.parametrize(
    "markup",
    [
        pytest.param('<code>&lt;div id="pjx-{n}"&gt;</code>', id="code-sample"),
        pytest.param('<p>Write id="pjx-{n}" here</p>', id="element-text"),
        pytest.param("""<i title='see id="pjx-{n}"'>x</i>""", id="in-another-value"),
        pytest.param('<div id="pjx-{n}" class="a', id="unterminated-value"),
        pytest.param('<div id="pjx-{n}"', id="unclosed-tag"),
        pytest.param('<b title="a"\xa0id="pjx-{n}">', id="non-ascii-space"),
    ],
)
def test_auto_id_lookalikes_outside_a_parsed_start_tag_still_count(markup: str):
    """Fails when slot text is searched for id attributes without first finding
    a whole start tag: a change that only looks like a minted id is then missed."""
    assert (
        Boxed(content=markup.format(n=1)).state_hash()
        != Boxed(content=markup.format(n=2)).state_hash()
    )


@pytest.mark.parametrize(
    "markup",
    [
        pytest.param(
            '<input\n    type="checkbox" checked\n    value=on\n    id="pjx-{n}"\n/>',
            id="multiline-bare-and-unquoted",
        ),
        pytest.param(
            """<i title="a > b" data-x='<b>' ID = "pjx-{n}">x</i>""",
            id="angle-brackets-in-values",
        ),
    ],
)
def test_auto_ids_in_any_well_formed_start_tag_leave_the_hash_alone(markup: str):
    """Fails when the start-tag pattern rejects valid HTML: the region is then
    swapped on every fan-out."""
    assert (
        Boxed(content=markup.format(n=1)).state_hash()
        == Boxed(content=markup.format(n=2)).state_hash()
    )
