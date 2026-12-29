"""The state hash and the render-cache key never match where the dump by declared
type, which names every held component by its minted id, would have differed."""

import dataclasses

import pytest
from pydantic import BaseModel, model_serializer

from pyjinhx.components.base import BaseComponent, Slot
from pyjinhx.reactive.component import ReactiveComponent
from pyjinhx.rendering.render_cache import render_cache_key


class Quiet(BaseComponent):
    """A serializer of its own that leaves everything, the id too, out of JSON."""

    note: str = ""

    @model_serializer(mode="wrap", when_used="json")
    def _dump(self, handler):
        return {}


class Held(ReactiveComponent):
    status: Slot = ""


class Wrapper(BaseModel):
    badge: BaseComponent


class Card(BaseComponent):
    holder: Wrapper


@pytest.mark.parametrize(
    "held",
    [
        pytest.param(lambda note: Quiet(note=note), id="slot"),
        pytest.param(lambda note: [Quiet(note=note)], id="list-in-slot"),
    ],
)
def test_a_held_serializer_that_drops_the_id_cannot_hide_a_change(held):
    """Fails if only the held component's own dump is hashed: one that leaves the
    id out then hashes equal whatever changed, and the region is never sent."""
    assert Held(status=held("a")).state_hash() != Held(status=held("b")).state_hash()


def test_the_render_cache_key_keeps_a_held_minted_id(tmp_path):
    """Fails if only the held component's own dump keys the cache: two renders
    that differ inside it then share one entry, and the second is served stale."""
    template = tmp_path / "card.pjx"
    template.write_text("<div></div>")
    Card.__pjx_descriptor__ = dataclasses.replace(
        Card.__pjx_descriptor__, template_path=template
    )
    assert render_cache_key(
        Card(holder=Wrapper(badge=Quiet(note="a")))
    ) != render_cache_key(Card(holder=Wrapper(badge=Quiet(note="b"))))
