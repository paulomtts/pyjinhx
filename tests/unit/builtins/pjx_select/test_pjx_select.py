"""PJXSelect — single-choice base: fields, markup, and no-JS form fallback.

Multi-select (#866), search (#867) and keyboard nav (#868) are separate
subtasks; nothing here anticipates their markup. The exhaustive suite is #869's.
"""

import pytest
from pydantic import ValidationError

from pyjinhx.builtins.pjx_select import PJXSelect, SelectOption
from pyjinhx.rendering.pipeline import render

OPTIONS = [
    SelectOption(value="a", label="Apple"),
    SelectOption(value="b", label="Banana"),
]


class TestFields:
    def test_defaults(self):
        sel = PJXSelect(id="s", name="fruit", options=OPTIONS)
        assert sel.value is None
        assert sel.placeholder == "Select…"
        assert sel.filter_placeholder == "Search…"
        assert sel.disabled is False
        assert sel.portal is False
        assert sel.required is False
        assert sel.class_name == ""

    def test_name_is_required(self):
        with pytest.raises(ValidationError):
            PJXSelect(id="s", options=OPTIONS)  # type: ignore[call-arg]

    def test_options_is_required(self):
        with pytest.raises(ValidationError):
            PJXSelect(id="s", name="fruit")  # type: ignore[call-arg]

    def test_undeclared_kwarg_raises(self):
        with pytest.raises(ValidationError):
            PJXSelect(id="s", name="fruit", options=OPTIONS, bogus="x")  # type: ignore[call-arg]

    def test_extra_attrs_defaults_empty(self):
        sel = PJXSelect(id="s", name="fruit", options=OPTIONS)
        assert sel.extra_attrs == {}

    def test_options_accept_plain_dicts(self):
        sel = PJXSelect(
            id="s",
            name="fruit",
            options=[{"value": "a", "label": "Apple"}],  # type: ignore[list-item]
        )
        assert sel.options[0].label == "Apple"

    def test_option_requires_both_value_and_label(self):
        with pytest.raises(ValidationError):
            SelectOption(value="a")  # type: ignore[call-arg]


def test_exported_from_the_builtins_namespace():
    from pyjinhx import builtins

    assert "PJXSelect" in builtins.__all__
    assert builtins.PJXSelect is PJXSelect


def _html(session, **kwargs) -> str:
    base = {"id": "s", "name": "fruit", "options": OPTIONS}
    base.update(kwargs)
    return render(PJXSelect(**base), session)  # type: ignore[arg-type]


class TestRender:
    def test_single_root_div(self, session):
        html = _html(session).strip()
        assert html.count("data-pjx-select ") == 1
        assert html.startswith('<div id="s"')
        assert html.endswith("</div>")

    def test_extra_attrs_surface_on_the_root(self, session):
        html = _html(session, extra_attrs={"data-testid": "sel"})
        assert 'data-testid="sel"' in html

    def test_root_carries_the_name(self, session):
        head = _html(session, name="pick")
        assert 'data-name="pick"' in head[: head.index(">")]

    def test_hidden_native_select_posts_under_the_name(self, session):
        html = _html(session, value="a")
        assert '<select name="fruit"' in html
        assert html.count("<option ") == 2

    def test_hidden_select_marks_the_current_value_selected(self, session):
        html = _html(session, value="b")
        assert '<option value="b" selected>' in html
        assert '<option value="a">' in html

    def test_trigger_shows_the_placeholder_when_unselected(self, session):
        html = _html(session, placeholder="Pick a fruit")
        assert "Pick a fruit" in html
        assert "Apple" in html  # still listed as an option
        # The root tag carries it as data-placeholder; inside the root it is
        # the trigger text once, never an option.
        content = html[html.index(">") + 1 :]
        assert content.count("Pick a fruit") == 1

    def test_single_select_root_carries_the_placeholder(self, session):
        """Fails if the template keeps data-placeholder inside the multiple branch of the root tag."""
        html = _html(session, placeholder="Pick one")
        head = html[: html.index(">")]
        assert "data-multiple" not in head
        assert 'data-placeholder="Pick one"' in head

    def test_trigger_shows_the_selected_label(self, session):
        html = _html(session, value="b")
        trigger = html[html.index("data-pjx-select-trigger") :]
        assert "Banana" in trigger[: trigger.index("</button>")]

    def test_unknown_value_renders_unselected_without_raising(self, session):
        html = _html(session, value="zzz")
        # Every option carries aria-selected="false"/"true" by design (spec
        # step 17), so a bare "selected" not in html check is unsatisfiable —
        # "selected" is a substring of "aria-selected". Assert the precise
        # thing: no native <option> is marked selected, and no aria-selected
        # is "true".
        assert " selected>" not in html
        assert 'aria-selected="true"' not in html
        assert "Select…" in html

    def test_options_render_in_order_with_value_hooks(self, session):
        html = _html(session)
        assert html.count("data-pjx-select-option") == 2
        positions = [html.index(f'data-value="{v}"') for v in ("a", "b")]
        assert positions == sorted(positions)

    def test_selected_option_is_marked_for_keyboard_state(self, session):
        html = _html(session, value="a")
        assert 'data-value="a" aria-selected="true"' in html
        assert 'data-value="b" aria-selected="false"' in html

    def test_panel_is_hidden_until_opened(self, session):
        html = _html(session)
        assert 'class="pjx-select__panel" data-pjx-select-panel hidden' in html

    def test_disabled_flags_the_root_and_the_hidden_select(self, session):
        html = _html(session, disabled=True)
        assert "data-disabled" in html[: html.index(">")]
        assert '<select name="fruit" hidden disabled>' in html
        assert '<button type="button" class="pjx-select__trigger"' in html
        assert "disabled>" in html

    def test_not_disabled_by_default(self, session):
        # value="a" avoids the #1066 synthetic placeholder option, which is
        # itself always `disabled` regardless of this component's own
        # disabled prop — see TestUnmatchedValueNativeState.
        html = _html(session, value="a")
        assert "data-disabled" not in html[: html.index(">")]
        assert "disabled" not in html

    def test_no_search_or_checkbox_markup(self, session):
        html = _html(session)
        assert 'type="search"' not in html
        assert 'type="checkbox"' not in html

    def test_class_name_is_appended_without_clobbering_base_classes(self, session):
        assert 'class="pjx-select my-select"' in _html(session, class_name="my-select")

    def test_empty_class_name_adds_nothing(self, session):
        assert 'class="pjx-select"' in _html(session)

    def test_portal_is_off_by_default(self, session):
        assert "data-pjx-select-portal" not in _html(session)

    def test_portal_true_adds_the_data_attribute(self, session):
        html = _html(session, portal=True)
        assert "data-pjx-select-portal" in html[: html.index(">")]

    def test_portal_rejects_a_non_boolean(self):
        with pytest.raises(ValidationError):
            PJXSelect(id="s", name="fruit", options=OPTIONS, portal="yes please")  # type: ignore[arg-type]

    def test_trigger_gets_an_id_from_the_root(self, session):
        """Fails when the trigger has no ``id="{{ id }}-trigger"``: htmx then
        cannot give focus back to it after a swap, and no label can name it."""
        html = _html(session)
        assert (
            '<button type="button" class="pjx-select__trigger" id="s-trigger"' in html
        )
        assert html.count('id="s-trigger"') == 1


@pytest.mark.parametrize("name", ["data-placeholder", "Data-Placeholder"])
@pytest.mark.parametrize("multiple", [False, True], ids=["single", "multiple"])
def test_a_callers_data_placeholder_is_the_only_one_on_the_root(
    session, name, multiple
):
    """Fails if the root also writes its own data-placeholder: HTML keeps the
    first of two, so the built-in text then beats the caller's."""
    html = _html(session, multiple=multiple, extra_attrs={name: "Escolha"})
    head = html[: html.index(">")]
    assert head.lower().count("data-placeholder=") == 1
    assert f'{name}="Escolha"' in head


class TestUnmatchedValueNativeState:
    """#1066: a native <select> with no <option selected> silently reports
    the first option's value even when the visible UI shows the
    placeholder. A synthetic empty option keeps ``.value`` honestly empty.
    """

    PLACEHOLDER_OPTION = '<option value="" selected disabled hidden></option>'

    def test_no_value_gets_a_synthetic_empty_selected_option(self, session):
        assert self.PLACEHOLDER_OPTION in _html(session)

    def test_unmatched_value_gets_the_same_synthetic_option(self, session):
        assert self.PLACEHOLDER_OPTION in _html(session, value="zzz")

    def test_matched_value_gets_no_synthetic_option(self, session):
        assert self.PLACEHOLDER_OPTION not in _html(session, value="a")

    def test_multiple_with_no_value_gets_no_synthetic_option(self, session):
        html = _html(session, multiple=True, value=None)
        assert self.PLACEHOLDER_OPTION not in html

    def test_multiple_with_empty_list_gets_no_synthetic_option(self, session):
        html = _html(session, multiple=True, value=[])
        assert self.PLACEHOLDER_OPTION not in html


class TestRequired:
    def test_required_rejects_a_non_boolean(self):
        with pytest.raises(ValidationError):
            PJXSelect(id="s", name="fruit", options=OPTIONS, required="yes please")  # type: ignore[arg-type]

    def test_not_required_by_default(self, session):
        assert " required" not in _html(session, value="a")

    def test_required_flags_the_native_select(self, session):
        html = _html(session, required=True, value="a")
        assert '<select name="fruit" hidden required>' in html

    def test_required_marks_the_trigger_aria_required(self, session):
        html = _html(session, required=True, value="a")
        trigger = html[html.index("data-pjx-select-trigger") :]
        assert 'aria-required="true"' in trigger[: trigger.index(">")]

    def test_trigger_has_no_aria_required_when_not_required(self, session):
        html = _html(session, value="a")
        trigger = html[html.index("data-pjx-select-trigger") :]
        assert "aria-required" not in trigger[: trigger.index(">")]


OPTIONS_WITH_BLANK = [
    SelectOption(value="", label="All fruit"),
    SelectOption(value="a", label="Apple"),
]


class TestEmptyStringValue:
    """An <option value=""> sentinel ("all"/"no selection") must match like any other value."""

    def test_empty_string_value_is_marked_selected_on_the_native_select(self, session):
        html = render(
            PJXSelect(id="s", name="fruit", options=OPTIONS_WITH_BLANK, value=""),
            session,
        )
        assert '<option value="" selected>' in html

    def test_empty_string_value_shows_its_own_label_not_the_placeholder(self, session):
        html = render(
            PJXSelect(
                id="s",
                name="fruit",
                options=OPTIONS_WITH_BLANK,
                value="",
                placeholder="Select…",
            ),
            session,
        )
        trigger = html[html.index("data-pjx-select-trigger") :]
        assert "All fruit" in trigger[: trigger.index("</button>")]
        assert "Select…" not in trigger[: trigger.index("</button>")]

    def test_empty_string_value_marks_its_option_row_selected(self, session):
        html = render(
            PJXSelect(id="s", name="fruit", options=OPTIONS_WITH_BLANK, value=""),
            session,
        )
        assert 'data-value="" aria-selected="true"' in html
        assert 'data-value="a" aria-selected="false"' in html
