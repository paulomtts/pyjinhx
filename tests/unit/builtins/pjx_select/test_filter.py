"""PJXSelect — the option-list filter input.

The filter is presentation-only: it hides option buttons in the browser and
never touches the native <select> or any selection state. Keyboard nav (#868)
and the exhaustive cross-cutting suite (#869) are separate subtasks.
"""

from pyjinhx.builtins.pjx_select import PJXSelect, SelectOption
from pyjinhx.rendering.pipeline import render

FRUITS = [
    "Apple",
    "Banana",
    "Cherry",
    "Date",
    "Elderberry",
    "Fig",
    "Grape",
    "Honeydew",
    "Iceberg",
    "Jackfruit",
]


def options(count: int) -> list[SelectOption]:
    """First ``count`` fruit options, value "o0", "o1", ... in order."""
    return [SelectOption(value=f"o{i}", label=FRUITS[i]) for i in range(count)]


class TestFields:
    def test_filter_threshold_default(self):
        assert PJXSelect._FILTER_THRESHOLD == 8

    def test_filter_threshold_matches_the_template(self):
        from pathlib import Path

        template = (
            Path(__file__).resolve().parents[4]
            / "pyjinhx"
            / "builtins"
            / "pjx_select"
            / "pjx_select.pjx"
        ).read_text()
        assert f"options | length > {PJXSelect._FILTER_THRESHOLD}" in template

    def test_only_the_option_list_scrolls_not_the_whole_panel(self):
        """The option list — not .pjx-select__panel itself — owns
        overflow-y/max-height, so the filter (a sibling, outside that
        scrolling wrapper) never scrolls out of view nor reserves a
        scrollbar gutter beside itself the way a merely-`sticky` filter
        inside the scrolling container would."""
        from pathlib import Path

        css = (
            Path(__file__).resolve().parents[4]
            / "pyjinhx"
            / "builtins"
            / "pjx_select"
            / "pjx_select.css"
        ).read_text()
        panel_rule = css.split(".pjx-select__panel {", 1)[1].split("}", 1)[0]
        options_rule = css.split(".pjx-select__options {", 1)[1].split("}", 1)[0]
        assert "overflow-y" not in panel_rule
        assert "max-height" not in panel_rule
        assert "overflow-y: auto" in options_rule
        assert "max-height" in options_rule


def _html(session, **kwargs) -> str:
    base = {"id": "s", "name": "fruit", "options": options(10)}
    base.update(kwargs)
    return render(PJXSelect(**base), session)  # type: ignore[arg-type]


class TestRender:
    def test_no_filter_at_the_threshold(self, session):
        html = _html(session, options=options(8))
        assert "data-pjx-select-filter" not in html

    def test_no_filter_below_the_threshold(self, session):
        html = _html(session, options=options(2))
        assert "data-pjx-select-filter" not in html

    def test_no_filter_for_an_empty_option_list(self, session):
        html = _html(session, options=[])
        assert "data-pjx-select-filter" not in html

    def test_filter_appears_one_past_the_threshold(self, session):
        html = _html(session, options=options(9))
        assert "data-pjx-select-filter" in html

    def test_filter_gets_an_id_from_the_root(self, session):
        """Fails when the filter box has no ``id="{{ id }}-filter"``: htmx then
        cannot give focus back to it after a swap."""
        html = _html(session, options=options(9))
        assert 'class="pjx-select__filter" id="s-filter"' in html

    def test_filter_precedes_the_first_option(self, session):
        html = _html(session)
        assert html.index("data-pjx-select-filter") < html.index(
            "data-pjx-select-option"
        )

    def test_filter_sits_inside_the_panel(self, session):
        html = _html(session)
        panel = html[html.index("data-pjx-select-panel") :]
        assert "data-pjx-select-filter" in panel[: panel.index("</div>")]

    def test_filter_sits_outside_the_scrolling_options_wrapper(self, session):
        """The filter must precede <div class="pjx-select__options">, not be
        nested inside it — that wrapper is what scrolls."""
        html = _html(session)
        assert html.index("data-pjx-select-filter") < html.index(
            'class="pjx-select__options"'
        )

    def test_options_render_inside_their_own_scrolling_wrapper(self, session):
        html = _html(session)
        options_wrapper = html[html.index('class="pjx-select__options"') :]
        assert "data-pjx-select-option" in options_wrapper

    def test_filter_is_a_search_input(self, session):
        html = _html(session)
        assert '<input type="search"' in html

    def test_filter_never_posts(self, session):
        # A name= would make the UI-only input part of the form payload
        # alongside the native <select>.
        html = _html(session)
        filter_tag = html[html.index("data-pjx-select-filter") :]
        assert "name=" not in filter_tag[: filter_tag.index(">")]

    def test_filter_is_disabled_with_the_select(self, session):
        html = _html(session, disabled=True)
        filter_tag = html[html.index("data-pjx-select-filter") :]
        assert " disabled" in filter_tag[: filter_tag.index(">")]

    def test_filter_is_labelled_by_its_placeholder(self, session):
        """Fails when the box has no accessible name: a placeholder alone is
        not a reliable label, so it must ride in ``aria-label`` too."""
        html = _html(session)
        filter_tag = html[html.index("data-pjx-select-filter") :]
        filter_tag = filter_tag[: filter_tag.index(">")]
        assert 'placeholder="Search…"' in filter_tag
        assert 'aria-label="Search…"' in filter_tag

    def test_filter_placeholder_sets_the_text_and_label(self, session):
        """Fails while the box's placeholder is hard-coded."""
        html = _html(session, filter_placeholder="Buscar fruta")
        filter_tag = html[html.index("data-pjx-select-filter") :]
        filter_tag = filter_tag[: filter_tag.index(">")]
        assert 'placeholder="Buscar fruta"' in filter_tag
        assert 'aria-label="Buscar fruta"' in filter_tag

    def test_filter_is_enabled_by_default(self, session):
        html = _html(session)
        filter_tag = html[html.index("data-pjx-select-filter") :]
        assert "disabled" not in filter_tag[: filter_tag.index(">")]

    def test_filter_coexists_with_multi_select_checkboxes(self, session):
        html = _html(session, multiple=True, value=["o0"])
        assert "data-pjx-select-filter" in html
        assert html.count('type="checkbox"') == 10
        assert html.index("data-pjx-select-filter") < html.index('type="checkbox"')

    def test_filter_renders_for_single_select(self, session):
        html = _html(session, value="o3")
        assert "data-pjx-select-filter" in html
        assert 'type="checkbox"' not in html

    def test_prior_multi_selection_is_independent_of_the_filter(self, session):
        html = _html(session, multiple=True, value=["o1", "o7"])
        assert 'data-value="o1" aria-selected="true"' in html
        assert 'data-value="o7" aria-selected="true"' in html
        assert html.count('aria-selected="true"') == 2
        # The filter is a sibling of the option buttons, not a wrapper: its
        # presence must not shift which options are marked selected.
        assert "data-pjx-select-filter" in html


from pathlib import Path

CONTROLLER = (
    Path(__file__).resolve().parents[4]
    / "pyjinhx"
    / "builtins"
    / "pjx_select"
    / "pjx_select.js"
)


class TestController:
    """Source-shape guards.

    There is no JS harness in this repo, so browser behavior for the filter is
    an acknowledged coverage gap owned by the PJXSelect test/docs subtask.
    These assertions pin the invariants that are cheapest to break.
    """

    def test_listens_for_input_on_the_filter_hook(self):
        source = CONTROLLER.read_text()
        assert "addEventListener('input'" in source
        assert "[data-pjx-select-filter]" in source

    def test_filtering_never_touches_selection_state(self):
        source = CONTROLLER.read_text()
        body = source[source.index("function applyFilter") :]
        body = body[: body.index("\n    }")]
        assert "aria-selected" not in body
        assert "syncNative" not in body
        assert "renderTrigger" not in body

    def test_match_is_case_insensitive(self):
        source = CONTROLLER.read_text()
        assert "toLowerCase()" in source

    def test_the_position_primitive_is_untouched(self):
        primitive = (
            Path(__file__).resolve().parents[4]
            / "pyjinhx"
            / "builtins"
            / "pjx_popover"
            / "pjx_popover_position.js"
        ).read_text()
        assert primitive in CONTROLLER.read_text()
