"""PJXTooltipTrigger renders the focusable element that reveals its tooltip tip (port of v0.x pyjinhx/builtins/ui/pjx_tooltip_trigger/pjx_tooltip_trigger.py)."""

import pytest

from pyjinhx.builtins.pjx_icon import PJXIcon
from pyjinhx.builtins.pjx_tooltip_trigger import PJXTooltipTrigger
from pyjinhx.rendering.pipeline import render
from pyjinhx.rendering.session import RenderSession


@pytest.fixture
def trigger_session():
    """Loader rooted at "/" so absolute descriptor template paths resolve."""
    return RenderSession()


def _html(session, **kw) -> str:
    return render(PJXTooltipTrigger(id="tr", **kw), session)


def test_default_render_is_a_single_focusable_span(trigger_session):
    assert _html(trigger_session) == (
        '<span id="tr" class="pjx-tooltip__trigger" tabindex="0"></span>'
    )


def test_root_is_a_single_span(trigger_session):
    html = _html(trigger_session, content="Hover me")
    assert html.count("<span") == 1
    assert html.count("</span>") == 1


def test_trigger_is_keyboard_reachable(trigger_session):
    """focusin/focusout delegation only fires for a focusable trigger, hence tabindex."""
    assert 'tabindex="0"' in _html(trigger_session)


def test_custom_id_is_rendered(trigger_session):
    assert 'id="my-trigger"' in render(
        PJXTooltipTrigger(id="my-trigger"), trigger_session
    )


def test_class_name_appended_to_trigger(trigger_session):
    assert 'class="pjx-tooltip__trigger extra"' in _html(
        trigger_session, class_name="extra"
    )


def test_string_content_is_interpolated(trigger_session):
    assert ">Hover me</span>" in _html(trigger_session, content="Hover me")


def test_extra_attrs_surface_on_the_trigger(trigger_session):
    html = _html(trigger_session, extra_attrs={"data-testid": "trigger"})
    assert 'data-testid="trigger"' in html[: html.index(">")]


def test_focus_visible_css_is_discovered_from_the_component_directory():
    """The :focus-visible outline rule lives here, not on the root."""
    descriptor = PJXTooltipTrigger.__pjx_descriptor__
    assert any(p.name == "pjx_tooltip_trigger.css" for p in descriptor.css_paths)


def test_a_trigger_without_a_label_keeps_its_markup(trigger_session):
    """No label: no role, no aria-label, no wrapper; text content still names it."""
    assert _html(trigger_session, content="Hover me") == (
        '<span id="tr" class="pjx-tooltip__trigger" tabindex="0">Hover me</span>'
    )


def test_a_label_names_the_trigger(trigger_session):
    """The trigger is the Tab stop, so it carries the name, once.

    Its content sits in an aria-hidden wrapper: a labelled icon inside would
    otherwise be announced a second time.
    """
    assert _html(trigger_session, label="Ajuda", content="?") == (
        '<span id="tr" class="pjx-tooltip__trigger" tabindex="0"'
        ' role="img" aria-label="Ajuda">'
        '<span class="pjx-tooltip__trigger-content" aria-hidden="true">?</span>'
        "</span>"
    )


def test_a_labelled_trigger_hides_a_labelled_icon_from_assistive_tech(
    trigger_session,
):
    html = _html(
        trigger_session,
        label="Ajuda",
        content=PJXIcon(id="ic", name="info", label="Ajuda"),
    )
    wrapper = html.index('aria-hidden="true">')
    assert html.index("<svg") > wrapper
    assert "<title>" not in html


def test_the_label_is_escaped(trigger_session):
    html = _html(trigger_session, label='Say "hi" & <go>')
    assert 'aria-label="Say &#34;hi&#34; &amp; &lt;go&gt;"' in html


@pytest.mark.parametrize("key", ["aria-label", "ARIA-LABEL", "Aria-Label"])
def test_an_extra_attrs_aria_label_wins_over_the_label(trigger_session, key):
    html = _html(trigger_session, label="Ajuda", extra_attrs={key: "Help"})
    assert html.lower().count("aria-label=") == 1
    assert f'{key}="Help"' in html


@pytest.mark.parametrize("key", ["aria-labelledby", "ARIA-LABELLEDBY"])
def test_an_extra_attrs_aria_labelledby_wins_over_the_label(trigger_session, key):
    html = _html(trigger_session, label="Ajuda", extra_attrs={key: "name-el"})
    assert "aria-label=" not in html.lower()
    assert f'{key}="name-el"' in html


@pytest.mark.parametrize("key", ["role", "ROLE"])
def test_an_extra_attrs_role_wins_over_the_label_role(trigger_session, key):
    html = _html(trigger_session, label="Ajuda", extra_attrs={key: "button"})
    assert html.lower().count("role=") == 1
    assert f'{key}="button"' in html
    assert 'aria-label="Ajuda"' in html


def test_an_empty_label_is_no_label(trigger_session):
    assert _html(trigger_session, label="", content="Hover me") == (
        '<span id="tr" class="pjx-tooltip__trigger" tabindex="0">Hover me</span>'
    )
