"""The dev-mode warning for a ``react=`` region rendered with a minted id.

``stamp_reactive_root_attrs`` is what makes a component a region, so the tests
render through a session that carries it, the way ``integrations/fastapi.py``
wires a request's session.
"""

import dataclasses
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from pyjinhx import dev
from pyjinhx.components import discovery
from pyjinhx.components.base import BaseComponent, ClassDescriptor
from pyjinhx.reactive import root_attrs
from pyjinhx.reactive.component import ReactiveComponent
from pyjinhx.reactive.fanout import walk_manifest
from pyjinhx.reactive.root_attrs import (
    reset_minted_id_warnings,
    stamp_reactive_root_attrs,
)
from pyjinhx.rendering.pipeline import render_level
from pyjinhx.rendering.segments import serialize
from pyjinhx.rendering.session import RenderSession, request_scope
from tests.unit.reactive.fanout._helpers import FanoutWidget, entry

_TEMPLATE_DIR = Path(__file__).parents[2] / "fixtures" / "templates"
_WIDGET_TEMPLATE = _TEMPLATE_DIR / "reactive/reactive_widget.html"


def _descriptor(cls: type[BaseComponent], template_path: Path) -> ClassDescriptor:
    return ClassDescriptor(
        template_path=template_path,
        slot_fields=frozenset(),
        children_field=None,
        css_paths=(),
        js_paths=(),
        strict=True,
        provenance={"template": cls},
    )


# One class per test: the once-per-class mark is reset between tests, but a
# shared class would still hide a leak if the reset ever stopped working.
class MintedCounter(ReactiveComponent, react=("count",)):
    pass


class MintedTwice(ReactiveComponent, react=("count",)):
    pass


class MintedParent(ReactiveComponent, react=("count",)):
    pass


class MintedChild(MintedParent, react=("count",)):
    pass


class ExplicitCounter(ReactiveComponent, react=("count",)):
    pass


class KeylessCounter(ReactiveComponent):
    pass


class QuietCounter(ReactiveComponent, react=("count",)):
    pass


class StrictCounter(ReactiveComponent, react=("count",)):
    pass


class UnstampedCounter(ReactiveComponent, react=("count",)):
    pass


class RacedCounter(ReactiveComponent, react=("count",)):
    pass


class LaterSessionCounter(ReactiveComponent, react=("count",)):
    pass


class PlainCard(BaseComponent):
    pass


class NestedMinted(ReactiveComponent, react=("count",)):
    pass


class NestingHost(BaseComponent):
    pass


for _cls in (
    MintedCounter,
    MintedTwice,
    MintedParent,
    MintedChild,
    ExplicitCounter,
    KeylessCounter,
    QuietCounter,
    StrictCounter,
    UnstampedCounter,
    RacedCounter,
    LaterSessionCounter,
):
    _cls.__pjx_descriptor__ = _descriptor(_cls, _WIDGET_TEMPLATE)
PlainCard.__pjx_descriptor__ = _descriptor(
    PlainCard, _TEMPLATE_DIR / "reactive/plain_widget.html"
)


@pytest.fixture(autouse=True)
def _dev_off_and_nothing_warned():
    """Each test starts and ends with dev mode off and no class warned yet."""
    dev.disable_reactive_dev()
    reset_minted_id_warnings()
    yield
    dev.disable_reactive_dev()
    reset_minted_id_warnings()


def stamped_session() -> RenderSession:
    """A session that renders components as regions."""
    session = RenderSession()
    session.on_rendered.append(stamp_reactive_root_attrs)
    return session


@pytest.fixture
def session() -> RenderSession:
    return stamped_session()


def pjx_warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """The WARNING records logged on the ``pyjinhx`` logger."""
    return [
        record
        for record in caplog.records
        if record.name == "pyjinhx" and record.levelno == logging.WARNING
    ]


def test_dev_mode_warns_once_for_a_react_region_with_a_minted_id(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the warning is missing, misnamed, logged twice, or the output changes."""
    component = MintedCounter()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        quiet_html = serialize(render_level(component, session))
        dev.enable_reactive_dev()
        warned_html = serialize(render_level(component, session))

    [record] = pjx_warnings(caplog)
    message = record.getMessage()
    assert component.id.startswith("pjx-")
    assert "MintedCounter" in message
    assert repr(component.id) in message
    assert "changes on every build" in message
    assert "across requests and processes" in message
    assert "never be updated" not in message
    assert "explicit id" in message
    assert warned_html == quiet_html
    assert f'data-pjx-id="{component.id}"' in warned_html


def test_second_render_of_the_same_class_does_not_warn_again(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the once-per-class mark is dropped or keyed per instance."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(MintedTwice(), session)
        render_level(MintedTwice(), session)

    assert len(pjx_warnings(caplog)) == 1


def test_subclass_of_a_warned_class_still_warns(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the warned mark is inherited, e.g. a ClassVar flag on the class."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(MintedParent(), session)
        render_level(MintedChild(), session)

    first, second = pjx_warnings(caplog)
    assert first.getMessage().startswith("MintedParent ")
    assert second.getMessage().startswith("MintedChild ")


def test_explicit_id_does_not_warn(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the check reads something other than model_fields_set, e.g. the pjx- prefix."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(ExplicitCounter(id="counter"), session)
        render_level(ExplicitCounter(id="pjx-7"), session)

    assert pjx_warnings(caplog) == []


def test_class_without_react_does_not_warn(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the react= guard is removed."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(KeylessCounter(), session)

    assert pjx_warnings(caplog) == []


def test_dev_mode_off_does_not_warn(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the dev-mode guard is removed."""
    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(QuietCounter(), session)

    assert pjx_warnings(caplog) == []


def test_strict_dev_mode_logs_and_does_not_raise(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the warning goes through dev._report or otherwise raises."""
    dev.enable_reactive_dev(strict=True)

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        html = serialize(render_level(StrictCounter(), session))

    assert "data-pjx-id=" in html
    [record] = pjx_warnings(caplog)
    assert record.getMessage().startswith("StrictCounter ")


@pytest.fixture
def fanout_widget_registered(tmp_path, monkeypatch):
    """Publish ``fanout_widget`` -> FanoutWidget for one test, then put things back."""
    monkeypatch.setattr(discovery._registry, "mapping", discovery._registry.mapping)
    monkeypatch.setattr(discovery._registry, "orphans", discovery._registry.orphans)
    monkeypatch.setattr(
        discovery._registry, "template_dir", discovery._registry.template_dir
    )
    template = tmp_path / "fanout_widget.pjx"
    template.write_text("<div>{{ pjx_key }}</div>")
    discovery.build_registry(tmp_path, [FanoutWidget])
    monkeypatch.setattr(
        FanoutWidget,
        "__pjx_descriptor__",
        dataclasses.replace(FanoutWidget.__pjx_descriptor__, template_path=template),
    )


def test_fanout_rebuild_with_manifest_id_does_not_warn(
    fanout_widget_registered, caplog: pytest.LogCaptureFixture
):
    """Fails if _build_dirty stops recording the restored id in model_fields_set
    (e.g. switches to object.__setattr__), or the check stops using has_auto_id.

    FanoutWidget.load() builds its instance without an id, and the walk renders
    the rebuild on the session passed in, which carries the stamp subscriber, so
    the restored manifest id is the only thing keeping this quiet.
    """
    dev.enable_reactive_dev()
    session = stamped_session()

    with (
        caplog.at_level(logging.WARNING, logger="pyjinhx"),
        request_scope(session=session),
    ):
        [candidate] = walk_manifest(
            [entry("fanout_widget", "widget-1", load="todo-1")],
            {"todos"},
            session=session,
        )

    assert candidate.status == "dirty"
    assert candidate.instance is not None
    assert candidate.instance.id == "widget-1"
    assert "id" in candidate.instance.model_fields_set
    assert pjx_warnings(caplog) == []


def test_tag_mounted_region_with_a_minted_id_warns(
    tmp_path, monkeypatch, caplog: pytest.LogCaptureFixture
):
    """Fails if the check only sees top-level renders and misses a nested tag mount."""
    monkeypatch.setattr(
        discovery._registry, "mapping", dict(discovery._registry.mapping)
    )
    host_template = tmp_path / "nesting_host.pjx"
    host_template.write_text("<section><NestedMinted/></section>")
    child_template = tmp_path / "nested_minted.pjx"
    child_template.write_text("<span>nested</span>")
    monkeypatch.setattr(
        NestingHost, "__pjx_descriptor__", _descriptor(NestingHost, host_template)
    )
    monkeypatch.setattr(
        NestedMinted, "__pjx_descriptor__", _descriptor(NestedMinted, child_template)
    )
    discovery.register_class("nested_minted", NestedMinted)
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        html = serialize(render_level(NestingHost(), stamped_session()))

    [record] = pjx_warnings(caplog)
    assert record.getMessage().startswith("NestedMinted ")
    assert 'data-pjx-type="nested_minted"' in html


def test_render_without_the_stamp_subscriber_does_not_warn(
    caplog: pytest.LogCaptureFixture,
):
    """Fails if the check moves out of stamp_reactive_root_attrs into every render."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(UnstampedCounter(), RenderSession())

    assert pjx_warnings(caplog) == []


def test_plain_component_does_not_warn(
    session: RenderSession, caplog: pytest.LogCaptureFixture
):
    """Fails if the check runs before the ReactiveComponent isinstance guard."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        html = serialize(render_level(PlainCard(), session))

    assert html == "<em>plain</em>"
    assert pjx_warnings(caplog) == []


class _SlowLookupSet(set):
    """A set whose membership check pauses, so racing threads overlap there."""

    def __contains__(self, item: object) -> bool:
        found = super().__contains__(item)
        time.sleep(0.05)
        return found


def test_concurrent_first_renders_of_one_class_warn_once(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """Fails if the check-and-add on the warned set is not done under one lock.

    The slow lookup holds every thread between the check and the add, so without
    the lock all eight see the class as new and each logs a record.
    """
    monkeypatch.setattr(root_attrs, "_minted_id_warned", _SlowLookupSet())
    dev.enable_reactive_dev()
    start = threading.Barrier(8)

    def render_one() -> None:
        session = stamped_session()
        start.wait(timeout=5)
        render_level(RacedCounter(), session)

    with (
        caplog.at_level(logging.WARNING, logger="pyjinhx"),
        ThreadPoolExecutor(max_workers=8) as pool,
    ):
        futures = [pool.submit(render_one) for _ in range(8)]
        for future in futures:
            future.result()

    assert len(pjx_warnings(caplog)) == 1


def test_a_later_session_does_not_warn_again(caplog: pytest.LogCaptureFixture):
    """Fails if the warned mark is kept on the session instead of the process."""
    dev.enable_reactive_dev()

    with caplog.at_level(logging.WARNING, logger="pyjinhx"):
        render_level(LaterSessionCounter(), stamped_session())
        render_level(LaterSessionCounter(), stamped_session())

    assert len(pjx_warnings(caplog)) == 1
