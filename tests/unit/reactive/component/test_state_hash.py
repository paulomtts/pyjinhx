import hashlib
import json
import re
from datetime import date
from enum import Enum

import pytest
from pydantic import BaseModel, ConfigDict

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


class Badge(BaseComponent):
    label: str = ""


class Held(ReactiveComponent):
    status: Slot = ""


class Listed(ReactiveComponent):
    badges: list[BaseComponent] = []  # noqa: RUF012 — pydantic copies the default


@pytest.mark.parametrize(
    "region",
    [
        pytest.param(lambda label: Held(status=Badge(label=label)), id="slot"),
        pytest.param(
            lambda label: Held(status=[Badge(label=label)]), id="list-in-slot"
        ),
        pytest.param(
            lambda label: Listed(badges=[Badge(label=label)]), id="list-field"
        ),
    ],
)
def test_a_change_inside_a_held_component_changes_the_hash(region):
    """Fails when a held component's minted id is left out of the hash while the
    rest of it is not dumped: the changed region is then never sent again."""
    assert region("Aberto").state_hash() != region("Pago").state_hash()


class Maybe(ReactiveComponent):
    opt: BaseComponent | None = None


class ByName(ReactiveComponent):
    by_name: dict[str, BaseComponent] = {}  # noqa: RUF012 — pydantic copies the default


class ModelTyped(ReactiveComponent):
    m: BaseModel | None = None


class Box(BaseComponent):
    inner: Slot = ""


@pytest.mark.parametrize(
    "region",
    [
        pytest.param(lambda label: Held(status=Badge(id="s", label=label)), id="slot"),
        pytest.param(
            lambda label: Held(status=[Badge(id="s", label=label)]), id="list-in-slot"
        ),
        pytest.param(
            lambda label: Maybe(opt=Badge(id="o", label=label)), id="optional"
        ),
        pytest.param(
            lambda label: Listed(badges=[Badge(id="l", label=label)]), id="list-field"
        ),
        pytest.param(
            lambda label: ByName(by_name={"k": Badge(id="d", label=label)}),
            id="dict-field",
        ),
        pytest.param(
            lambda label: ModelTyped(m=Badge(id="m", label=label)),
            id="model-typed-field",
        ),
        pytest.param(
            lambda label: Held(status=Box(id="b", inner=Badge(id="s", label=label))),
            id="nested",
        ),
    ],
)
def test_a_change_inside_a_held_component_with_an_explicit_id_changes_the_hash(
    region,
):
    """Fails without serialize_as_any=True in state_hash(): a held component is
    then dumped by its declared type, which is only its id, and an explicit id
    cannot carry the change."""
    assert region("Aberto").state_hash() != region("Pago").state_hash()


def test_an_unchanged_held_component_with_an_explicit_id_keeps_the_hash():
    """Fails if the random fallback in state_hash() is applied to values that
    do serialise: the digest would then vary per instance."""
    first = Held(status=Badge(id="s", label="Aberto"))
    second = Held(status=Badge(id="s", label="Aberto"))
    assert first.state_hash() == second.state_hash()


def test_mutating_a_held_component_in_place_changes_the_hash():
    """Fails without serialize_as_any=True in state_hash(): the mutated label
    lives inside a Slot-typed value, which is dumped as only its id."""
    badge = Badge(id="s", label="Aberto")
    region = Held(status=badge)
    before = region.state_hash()
    badge.label = "Pago"
    assert region.state_hash() != before


class Tagged(Inner):
    tag: str = ""


def test_a_subclass_extra_field_on_a_model_typed_field_changes_the_hash():
    """Fails without serialize_as_any=True in state_hash(): an Inner-typed field
    holding a subclass drops the subclass's own fields."""
    assert (
        Collected(inner=Tagged(tag="x")).state_hash()
        != Collected(inner=Tagged(tag="y")).state_hash()
    )


class Opaque:
    """A plain class JSON has no encoding for."""


class Raw(BaseComponent):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    thing: Opaque


def test_a_held_component_json_cannot_serialise_does_not_raise():
    """Fails without the except PydanticSerializationError in state_hash():
    dumping the held component by its real class reaches the Opaque field."""
    region = Held(status=Raw(id="r", thing=Opaque()))
    assert re.fullmatch(r"[0-9a-f]{64}", region.state_hash())


def test_an_unserialisable_value_inside_a_list_in_a_slot_does_not_raise():
    """Fails without the except PydanticSerializationError in state_hash():
    the Opaque field is reached at any depth."""
    region = Held(status=[Badge(id="s"), Raw(id="r", thing=Opaque())])
    assert re.fullmatch(r"[0-9a-f]{64}", region.state_hash())


def test_a_held_component_json_cannot_serialise_never_compares_equal():
    """Fails if the fallback in state_hash() is deterministic: the region must
    count as changed on every call, so it is always sent again."""
    region = Held(status=Raw(id="r", thing=Opaque()))
    assert region.state_hash() != region.state_hash()


def test_an_instance_without_held_components_hashes_exactly_as_before():
    """Fails if state_hash() changes its canonical encoding or its top-level
    exclude for an instance that holds no component."""
    collected = Collected(
        id="c", tags=["a", "b"], meta={"x": 1}, inner=Inner(label="z"), note="n"
    )
    canonical = json.dumps(
        collected.model_dump(mode="json", exclude={"id"}),
        sort_keys=True,
        separators=(",", ":"),
    )
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert collected.state_hash() == expected


MINTED_SHAPES = [
    pytest.param(lambda label: Held(status=Badge(label=label)), id="slot"),
    pytest.param(lambda label: Held(status=[Badge(label=label)]), id="list-in-slot"),
    pytest.param(lambda label: Maybe(opt=Badge(label=label)), id="component-field"),
    pytest.param(lambda label: Listed(badges=[Badge(label=label)]), id="list-field"),
    pytest.param(
        lambda label: ByName(by_name={"k": Badge(label=label)}), id="dict-field"
    ),
    pytest.param(lambda label: Held(status=Box(inner=Badge(label=label))), id="nested"),
]


@pytest.mark.parametrize("region", MINTED_SHAPES)
def test_an_unchanged_held_component_with_a_minted_id_keeps_the_hash(region):
    """Fails if state_hash() keeps a held component's minted id: every build
    mints a new pjx-<n>, so an unchanged region is swapped on every fan-out."""
    assert region("Aberto").state_hash() == region("Aberto").state_hash()


@pytest.mark.parametrize("region", MINTED_SHAPES)
def test_a_changed_held_component_with_a_minted_id_changes_the_hash(region):
    """Fails if dropping a minted id takes more than the id key with it, such as
    the whole held dump: the changed region is then never sent again."""
    assert region("Aberto").state_hash() != region("Pago").state_hash()


def test_an_explicit_id_on_a_held_component_still_counts():
    """Fails if the minted-id drop ignores model_fields_set and removes every
    held id: a change of an explicit id is then missed."""
    assert (
        Held(status=Badge(id="a")).state_hash()
        != Held(status=Badge(id="b")).state_hash()
    )
    assert (
        Held(status=Box(id="b", inner=Badge(id="a"))).state_hash()
        != Held(status=Box(id="c", inner=Badge(id="a"))).state_hash()
    )


def test_a_region_holding_nothing_minted_hashes_its_full_dump():
    """Fails if the minted-id walk changes a payload that holds no minted id
    beyond writing each held component's class."""
    region = Held(status=Box(id="b", inner=Badge(id="s", label="x")))
    badge = {"id": "s", "label": "x", "__pjx_class__": [f"{__name__}.Badge", None]}
    box = {"id": "b", "inner": badge, "__pjx_class__": [f"{__name__}.Box", None]}
    canonical = json.dumps({"status": box}, sort_keys=True, separators=(",", ":"))
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert region.state_hash() == expected


def test_state_hash_leaves_held_ids_untouched():
    """Fails if the minted-id drop edits the held component instead of its dump."""
    badge = Badge()
    minted = badge.id
    Held(status=badge).state_hash()
    assert badge.id == minted
    assert "id" not in badge.model_fields_set


def test_an_id_minted_for_an_empty_id_still_counts():
    """Fails if the drop removes ids the validator minted for id="": the field is
    in model_fields_set, so the safe answer is to count it."""
    assert (
        Held(status=Badge(id="")).state_hash() != Held(status=Badge(id="")).state_hash()
    )


def test_an_id_assigned_after_construction_still_counts():
    """Fails if the drop checks how the component was built rather than
    model_fields_set: an id set later is the caller's, so it counts."""
    first, second = Badge(), Badge()
    first.id = "a"
    second.id = "b"
    assert Held(status=first).state_hash() != Held(status=second).state_hash()


def test_a_region_that_hashes_its_own_minted_id_still_does():
    """Fails if the walk drops the top-level id: state_hash_exclude alone
    governs it, and a class that excludes nothing hashes it."""

    class Bare(ReactiveComponent):
        state_hash_exclude = frozenset()

    assert Bare().state_hash() != Bare().state_hash()


class ByStatus(ReactiveComponent):
    by_status: dict[Status, BaseComponent] = {}  # noqa: RUF012 — pydantic copies the default


def test_a_dict_key_whose_json_form_is_not_its_str_still_counts():
    """Fails if a held component under such a key is paired with the wrong dump
    entry: str(Status.OPEN) is not "open", so nothing under it is dropped."""
    assert (
        ByStatus(by_status={Status.OPEN: Badge()}).state_hash()
        != ByStatus(by_status={Status.OPEN: Badge()}).state_hash()
    )


class Paired(ReactiveComponent):
    pair: tuple[BaseComponent, ...] = ()


def test_a_minted_id_in_a_tuple_field_leaves_the_hash_alone():
    """Fails if the walk skips tuples, which dump as JSON lists."""
    assert (
        Paired(pair=(Badge(label="x"),)).state_hash()
        == Paired(pair=(Badge(label="x"),)).state_hash()
    )
    assert (
        Paired(pair=(Badge(label="x"),)).state_hash()
        != Paired(pair=(Badge(label="y"),)).state_hash()
    )


def _markup(n: int) -> str:
    return (
        f"<span id=\"pjx-{n}\" aria-controls='pjx-{n}-menu'>x</span>"
        f'<div hx-target="#pjx-{n}-results"></div>'
    )


def test_minted_ids_in_slot_markup_leave_the_hash_alone():
    """Fails if slot strings are not blanked, or are blanked only at the top
    level and not inside a held component."""
    assert Held(status=_markup(1)).state_hash() == Held(status=_markup(2)).state_hash()
    assert (
        Held(status=Box(inner=_markup(1))).state_hash()
        == Held(status=Box(inner=_markup(2))).state_hash()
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
def test_minted_ids_anywhere_in_id_reference_lists_leave_the_hash_alone(markup):
    """Fails if only a leading token is blanked, or an id-naming attribute is
    missing from the list: one later in an id list or selector still counts."""
    assert (
        Held(status=markup.format(n=1)).state_hash()
        == Held(status=markup.format(n=2)).state_hash()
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
def test_minted_ids_in_any_well_formed_start_tag_leave_the_hash_alone(markup):
    """Fails if the start-tag pattern rejects valid HTML: the region is then
    swapped on every fan-out."""
    assert (
        Held(status=markup.format(n=1)).state_hash()
        == Held(status=markup.format(n=2)).state_hash()
    )


@pytest.mark.parametrize(
    "markup",
    [
        pytest.param('<input value="pjx-{n}">', id="value"),
        pytest.param('<a href="pjx-{n}">x</a>', id="href"),
        pytest.param("<i data-row='pjx-{n}'></i>", id="data-row"),
        pytest.param('<i title="pjx-{n}"></i>', id="title"),
    ],
)
def test_lookalikes_in_attributes_that_name_no_id_still_count(markup):
    """Fails if every attribute value is blanked: a real change such as
    value="pjx-12" to "pjx-13" is then missed."""
    assert (
        Held(status=markup.format(n=12)).state_hash()
        != Held(status=markup.format(n=13)).state_hash()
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
        pytest.param("pjx-{n}", id="bare-text"),
        pytest.param('<i id="pjx-{n}a">', id="word-after-digits"),
    ],
)
def test_lookalikes_outside_a_parsed_start_tag_still_count(markup):
    """Fails if slot text is searched for id attributes without first parsing a
    whole start tag: a change that only looks like a minted id is then missed."""
    assert (
        Held(status=markup.format(n=1)).state_hash()
        != Held(status=markup.format(n=2)).state_hash()
    )


def test_a_plain_string_field_is_never_blanked():
    """Fails if non-slot strings are blanked: a plain str field is text that is
    escaped on render, never markup."""
    assert (
        Card(title='<i id="pjx-1">').state_hash()
        != Card(title='<i id="pjx-2">').state_hash()
    )
