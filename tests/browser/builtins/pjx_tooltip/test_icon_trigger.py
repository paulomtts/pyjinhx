"""A labelled PJXIcon used as a tooltip trigger: named for assistive tech, one tooltip.

The server-rendered markup is checked in tests/unit/builtins/test_pjx_icon.py and
test_pjx_tooltip.py. This file checks the result in chromium: the accessibility tree
still names the icon from its label, and the page has no SVG <title>, which the
browser would show as a native tooltip on top of the PJXTooltip tip.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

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
