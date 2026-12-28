"""Escape on an open popover keeps a dialog open only when it closed a panel in that dialog."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page

CONTROLLER = (
    Path(__file__).resolve().parents[4]
    / "pyjinhx"
    / "builtins"
    / "pjx_popover"
    / "pjx_popover.js"
)

MENU = (
    '<div id="root" data-pjx-popover><button id="t" data-pjx-toggle="m">Menu</button>'
    '<div id="m" data-pjx-popover-panel hidden><button id="item">Edit</button></div></div>'
)


def _load(page: Page, body: str) -> None:
    page.set_content(body)
    page.add_script_tag(content=CONTROLLER.read_text())


def test_a_menu_left_open_behind_a_dialog_does_not_eat_its_escape(page: Page):
    """Fails when any open panel spends the press: a menu item that opened a
    dialog leaves the menu open behind it, and the dialog's first Escape is
    lost."""
    _load(page, MENU + '<dialog id="dlg"><input id="name"></dialog>')
    page.click("#t")
    page.evaluate("document.getElementById('dlg').showModal()")
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('dlg').open") is False


def test_a_panel_that_refuses_to_close_does_not_eat_the_escape(page: Page):
    """Fails when the press is spent although pjx:popover:before-close kept
    the panel open."""
    _load(page, f'<dialog id="dlg">{MENU}</dialog>')
    page.evaluate(
        "() => { document.getElementById('dlg').showModal();"
        " document.addEventListener('pjx:popover:before-close',"
        " e => e.preventDefault()); }"
    )
    page.click("#t")
    page.focus("#item")
    page.keyboard.press("Escape")
    assert page.evaluate("document.getElementById('m').hidden") is False
    assert page.evaluate("document.getElementById('dlg').open") is False
