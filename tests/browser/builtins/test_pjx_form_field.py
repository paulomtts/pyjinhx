"""PJXFormField: the stylesheet colours and their dark-mode flip, and its label naming a builtin's control, in chromium.

The field and markup checks are in tests/unit/builtins/test_pjx_form_field.py.
"""

from pyjinhx.builtins.pjx_chip_input import PJXChipInput
from pyjinhx.builtins.pjx_form_field import PJXFormField
from pyjinhx.client import read_pjx_theme_css
from pyjinhx.rendering.pipeline import render

CHIP_JS = PJXChipInput.__pjx_descriptor__.js_paths[0].read_text(encoding="utf-8")

FORM_FIELD_CSS = PJXFormField.__pjx_descriptor__.css_paths[0].read_text(
    encoding="utf-8"
)


FORM_FIELD_MARKUP = (
    '<div class="pjx-form-field">'
    '<label id="label" class="pjx-form-field__label">Name</label>'
    '<p id="help" class="pjx-form-field__help">Help</p>'
    '<p id="error" class="pjx-form-field__error">Required</p>'
    "</div>"
)


def _color(page, element_id: str) -> str:
    return page.evaluate(
        f"getComputedStyle(document.getElementById('{element_id}')).color"
    )


def test_form_field_colors_use_light_fallbacks_and_flip_in_dark(page):
    page.emulate_media(color_scheme="light")
    page.set_content(
        f"<html><head><style>{FORM_FIELD_CSS}</style></head>"
        f"<body>{FORM_FIELD_MARKUP}</body></html>"
    )
    # No theme loaded: light fallbacks.
    assert _color(page, "label") == "rgb(24, 24, 27)"
    assert _color(page, "help") == "rgb(82, 82, 91)"
    assert _color(page, "error") == "rgb(220, 38, 38)"

    page.set_content(
        # Dark on <html>: component tokens are declared on :root, so their
        # var() resolves there and a dark subtree alone would not flip them.
        f'<html data-pjx-theme="dark"><head><style>{read_pjx_theme_css()}</style>'
        f"<style>{FORM_FIELD_CSS}</style></head>"
        f"<body>{FORM_FIELD_MARKUP}</body></html>"
    )
    assert _color(page, "error") == "rgb(248, 113, 113)"


def test_form_field_label_names_the_chip_input_text_box(page, session, page_errors):
    """Fails when the chip text box has no ``{id}-field`` id: ``for="tags-field"``
    then points at nothing, so the box has no accessible name and clicking the
    label focuses nothing."""
    chips = PJXChipInput(id="tags", name="tags", placeholder="Add tag…")
    field = render(
        PJXFormField(id="f", label="Tags", for_id="tags-field", content=chips), session
    )
    page.set_content(f"<html><body>{field}</body></html>")
    page.add_script_tag(content=CHIP_JS)

    labelled = page.get_by_label("Tags", exact=True)
    assert labelled.count() == 1
    assert labelled.evaluate("el => el.id") == "tags-field"

    page.click(".pjx-form-field__label")
    assert page.evaluate("document.activeElement.id") == "tags-field"
    assert page_errors == []
