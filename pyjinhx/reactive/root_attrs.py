"""The reactive branch of ``on_rendered``: stamp id + state hash on the root tag.

Lives under reactive/ because the import rule runs one way — reactive/ may
import the spine (session, segments, root_attrs), never the reverse. The
subscriber is exported, not auto-registered: callers append it to
``RenderSession.on_rendered``, exactly like ``accumulate_assets`` and
``register_rendered_instance``.
"""

import logging
import threading

from pyjinhx.components.base import BaseComponent, _pascal_to_snake, has_auto_id
from pyjinhx.reactive.component import ReactiveComponent
from pyjinhx.reactive.keys import coerce_load_key_str
from pyjinhx.rendering.root_attrs import stamp_root_attrs
from pyjinhx.rendering.segments import RenderedLevel
from pyjinhx.rendering.session import RenderSession, get_dev_enabled

logger = logging.getLogger("pyjinhx")

# Keyed by class object, not a ClassVar flag: a subclass would inherit its
# parent's flag through attribute lookup and never be warned about itself.
_minted_id_warned: set[type] = set()
_minted_id_warned_lock = threading.Lock()


def reset_minted_id_warnings() -> None:
    """Forget which classes were already warned about a minted region id."""
    with _minted_id_warned_lock:
        _minted_id_warned.clear()


def _warn_minted_region_id(component: ReactiveComponent) -> None:
    """In dev mode, warn once per class when a ``react=`` region has a minted id.

    A minted ``pjx-<n>`` is new on every build, so it is not stable across
    requests and processes: a later full render, or another worker, can give the
    region another id, or give its id to another element. Logged, never raised:
    strict mode does not apply to this check.
    """
    if not get_dev_enabled() or not has_auto_id(component):
        return
    cls = type(component)
    # The abstract base holds pydantic's private-attr placeholder, not a tuple.
    react_keys = getattr(cls, "_pjx_react_keys", ())
    if not isinstance(react_keys, tuple) or not react_keys:
        return
    with _minted_id_warned_lock:
        if cls in _minted_id_warned:
            return
        _minted_id_warned.add(cls)
    logger.warning(
        "%s was rendered as a reactive region with the minted id %r, which changes "
        "on every build and is not stable across requests and processes: a later "
        "full render or another worker can give this region another id, or give "
        "its id to another element. Pass an explicit id where the instance is "
        'constructed, e.g. <%s id="..."/>.',
        cls.__name__,
        component.id,
        cls.__name__,
    )


def stamp_reactive_root_attrs(
    component: BaseComponent, level: RenderedLevel, session: RenderSession
) -> None:
    """Splice ``data-pjx-id``/``-type``/``-load``/``-hash`` onto a reactive component's root tag.

    Shaped for ``RenderSession.on_rendered``. A non-reactive component returns
    before anything is read or built, so a tree with no reactive nodes pays one
    isinstance check per component and nothing else.

    ``type``/``load`` are what ``pjx.js``'s manifest builder reads back into
    ``X-PJX-Mounted`` entries and what ``fanout.py``'s ``walk_manifest`` keys
    its clean/dirty resolution on (fanout.py:9, :81) — without them a real
    client-built manifest carries empty fields and the walk drops everything.

    Args:
        component: The component that just finished rendering.
        level: That component's RenderedLevel, stamped in place at its root_span.
        session: The RenderSession this render ran against (unused; on_rendered's
            callback shape always passes it).
    """
    if not isinstance(component, ReactiveComponent):
        return
    _warn_minted_region_id(component)
    attrs = {
        "data-pjx-id": component.id,
        "data-pjx-type": _pascal_to_snake(type(component).__name__),
        # state_hash() reads only the instance's own fields, so calling it here
        # cannot trigger a load() or perturb the render that just finished.
        "data-pjx-hash": component.state_hash(),
    }
    field = component._pjx_key_field
    if field is not None:
        load_key = coerce_load_key_str(getattr(component, field, None))
        if load_key is not None:
            attrs["data-pjx-load"] = load_key
    stamp_root_attrs(level, attrs)


def record_nested_react_keys(
    component: BaseComponent, level: RenderedLevel, session: RenderSession
) -> None:
    """Record a rendered reactive component's react keys under its instance id.

    Shaped for ``RenderSession.on_rendered`` and exported rather than
    auto-registered: a session that never appends it keeps an empty
    ``nested_react_keys`` map, so nothing in a normal render changes. A
    non-reactive component returns before anything is read, so a tree with no
    reactive nodes pays one isinstance check per component and nothing else.

    ``emit_rendered`` fires once per component, so every reactive node lands an
    entry at every nesting depth — the nested entries are what lets the fan-out
    tell a disjoint nested reactive region from part of a parent's own swap. A
    class declared without ``react=(...)`` records the empty tuple:
    presence of an id means "this is a reactive component", the value answers
    "on what keys". A repeat render of one id overwrites in silence — unlike
    ``registry.register_instance``, there is nothing to collide over, since the
    value is class-derived and every write for one id is identical.

    Args:
        component: The component that just finished rendering.
        level: That component's RenderedLevel (unused; this subscriber splices
            nothing and leaves the rendered output byte-identical).
        session: The RenderSession this render ran against; its
            ``nested_react_keys`` map is where the entry lands.
    """
    if not isinstance(component, ReactiveComponent):
        return
    session.nested_react_keys[component.id] = type(component)._pjx_react_keys
