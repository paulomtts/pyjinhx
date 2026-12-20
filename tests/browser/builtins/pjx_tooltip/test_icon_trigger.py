"""A labelled PJXIcon used as a tooltip trigger: named for assistive tech, one tooltip.

The server-rendered markup is checked in tests/unit/builtins/test_pjx_icon.py,
test_pjx_tooltip.py and test_pjx_tooltip_trigger.py. This file checks the result in
chromium: the accessibility tree names the icon from its label, a labelled trigger
is a named Tab stop announced once, and the page has no SVG <title>, which the
browser would show as a native tooltip on top of the PJXTooltip tip.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from playwright.sync_api import expect

from pyjinhx.builtins.pjx_icon import PJXIcon
from pyjinhx.builtins.pjx_tooltip import PJXTooltip
from pyjinhx.builtins.pjx_tooltip_content import PJXTooltipContent
from pyjinhx.builtins.pjx_tooltip_trigger import PJXTooltipTrigger
from pyjinhx.rendering.pipeline import render
from pyjinhx.rendering.session import RenderSession

if TYPE_CHECKING:
    from playwright.sync_api import Page


def _tooltip(icon: PJXIcon) -> str:
    return render(
        PJXTooltip(
            id="tt",
            content=[
                PJXTooltipTrigger(id="trig", content=icon),
                PJXTooltipContent(id="tip", content="Long explanation"),
            ],
        ),
        RenderSession(),
    )


def test_a_labelled_icon_keeps_its_name_without_a_native_tooltip(page: Page):
    page.set_content(_tooltip(PJXIcon(id="ic", name="info", label="Ajuda")))

    assert page.get_by_role("img", name="Ajuda").count() == 1
    assert page.locator("svg title").count() == 0


def test_native_tooltip_names_the_icon_through_its_title(page: Page):
    page.set_content(
        _tooltip(PJXIcon(id="ic", name="info", label="Ajuda", native_tooltip=True))
    )

    assert page.get_by_role("img", name="Ajuda").count() == 1
    assert page.locator("svg title").count() == 1


UI = Path(__file__).resolve().parents[4] / "pyjinhx" / "builtins"
CONTROLLER = UI / "pjx_tooltip" / "pjx_tooltip.js"
TIP_CSS = UI / "pjx_tooltip_content" / "pjx_tooltip_content.css"


def _focus_trigger_by_keyboard(page: Page, trigger: PJXTooltipTrigger) -> None:
    html = render(
        PJXTooltip(
            id="tt",
            content=[trigger, PJXTooltipContent(id="tip", content="Long explanation")],
        ),
        RenderSession(),
    )
    page.set_content(
        f"<html><head><style>{TIP_CSS.read_text()}</style></head>"
        f"<body>{html}</body></html>"
    )
    page.add_script_tag(content=CONTROLLER.read_text())
    page.keyboard.press("Tab")
    expect(page.locator("#tip")).to_have_class(re.compile("pjx-tooltip__tip--visible"))


@pytest.mark.parametrize("icon_label", [None, "Ajuda"])
def test_a_labelled_trigger_is_a_named_tab_stop_read_once(
    page: Page, icon_label: str | None
):
    """The Tab stop is the trigger span, so the name must be on it, and only there."""
    _focus_trigger_by_keyboard(
        page,
        PJXTooltipTrigger(
            id="trig",
            label="Ajuda",
            content=PJXIcon(id="ic", name="info", label=icon_label),
        ),
    )

    focused = page.locator(":focus")
    expect(focused).to_have_id("trig")
    expect(focused).to_have_accessible_name("Ajuda")
    # Read once: the icon inside does not add a second "Ajuda" to the tree.
    assert page.get_by_role("img", name="Ajuda").count() == 1
    assert page.locator("body").aria_snapshot().count("Ajuda") == 1
    # One tooltip: the tip, and no native title tooltip beside it.
    expect(page.get_by_role("tooltip")).to_have_count(1)
    expect(page.get_by_role("tooltip")).to_be_visible()
    expect(focused).to_have_attribute("aria-describedby", "tip")
    assert page.locator("svg title, [title]").count() == 0


def test_a_text_trigger_without_a_label_is_unchanged(page: Page):
    """No label: no role, no aria-label; the text is in the tree once."""
    _focus_trigger_by_keyboard(page, PJXTooltipTrigger(id="trig", content="Mais"))

    focused = page.locator(":focus")
    expect(focused).to_have_id("trig")
    expect(focused).not_to_have_attribute("role", re.compile(".*"))
    expect(focused).not_to_have_attribute("aria-label", re.compile(".*"))
    assert page.locator("body").aria_snapshot().count("Mais") == 1
    expect(page.get_by_role("tooltip")).to_have_count(1)
    expect(page.get_by_role("tooltip")).to_be_visible()
