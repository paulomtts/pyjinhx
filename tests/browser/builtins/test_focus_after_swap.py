"""Focus comes back to a builtin's inner control after an htmx swap re-renders it.

htmx restores focus only to an element with an ``id``; these builtins derive
one from their root id. The markup checks are in the unit tests of each builtin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pyjinhx.builtins.pjx_segmented_control import PJXSegmentedControl
from pyjinhx.builtins.pjx_select import PJXSelect, SelectOption
from pyjinhx.client import read_vendored_htmx
from pyjinhx.rendering.pipeline import render

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

    from pyjinhx.rendering.session import RenderSession

URL = "http://pjx.test/"

OPTIONS = [("a", "Alpha"), ("b", "Beta"), ("c", "Gamma")]

FRUIT = [
    SelectOption(value="a", label="Apple"),
    SelectOption(value="b", label="Banana"),
]

SELECT_JS = PJXSelect.__pjx_descriptor__.js_paths[0].read_text(encoding="utf-8")


def _segmented(session: RenderSession, options=OPTIONS) -> str:
    return render(PJXSegmentedControl(id="sc", name="plan", options=options), session)


def _serve(
    page: Page, body: str, fragments: dict[str, str], scripts: tuple[str, ...] = ()
) -> None:
    """Load ``body`` with htmx (and ``scripts``) at URL; ``/<path>`` serves
    ``fragments[path]``."""
    html = f"<script>{read_vendored_htmx()}</script>{body}" + "".join(
        f"<script>{script}</script>" for script in scripts
    )

    def fulfill(route: Route) -> None:
        path = route.request.url.removeprefix(URL)
        route.fulfill(body=fragments.get(path, html), content_type="text/html")

    page.route(URL + "**", fulfill)
    page.goto(URL)


def _focus(page: Page, selector: str, index: int = 0) -> None:
    """Focus the ``index``-th match of ``selector`` and keep it as ``window.before``."""
    page.evaluate(
        """([s, i]) => {
            window.before = document.querySelectorAll(s)[i];
            window.before.focus();
        }""",
        [selector, index],
    )


def _swap(page: Page, path: str, target: str, swap: str) -> None:
    """Swap the response for ``path`` into ``target`` and wait until it settled."""
    page.evaluate(
        """([p, t, s]) => new Promise(done => {
            document.addEventListener('htmx:afterSettle', () =>
                requestAnimationFrame(() => requestAnimationFrame(done)), {once: true});
            htmx.ajax('GET', '/' + p, {target: t, swap: s});
        })""",
        [path, target, swap],
    )


def _focused_id(page: Page) -> str:
    return page.evaluate("document.activeElement.id")


def _old_node_detached(page: Page) -> bool:
    return page.evaluate(
        "!window.before.isConnected && document.activeElement !== window.before"
    )


@pytest.mark.parametrize(
    ("swap", "target"), [("innerHTML", "#region"), ("outerHTML", "#sc")]
)
def test_focus_returns_to_the_same_segment_after_a_swap(
    page: Page, session: RenderSession, page_errors: list[str], swap: str, target: str
):
    """Fails when the radios carry no ``{id}-option-{n}`` id: htmx has nothing
    to match the detached radio against, so focus falls to <body>."""
    control = _segmented(session)
    _serve(page, f'<div id="region">{control}</div>', {"region": control})
    _focus(page, ".pjx-segmented-control__input", 1)

    _swap(page, "region", target, swap)

    assert _focused_id(page) == "sc-option-1"
    assert _old_node_detached(page)
    assert page_errors == []


def test_focus_returns_to_the_segment_inside_an_open_modal_dialog(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the radios carry no id: after the swap focus leaves the
    control, so it is no longer on the new radio inside the dialog."""
    control = _segmented(session)
    _serve(
        page,
        f'<dialog id="dlg"><div id="region">{control}</div></dialog>',
        {"region": control},
    )
    page.evaluate("document.getElementById('dlg').showModal()")
    _focus(page, ".pjx-segmented-control__input", 1)

    _swap(page, "region", "#region", "innerHTML")

    assert _focused_id(page) == "sc-option-1"
    assert page.evaluate(
        "document.getElementById('dlg').contains(document.activeElement)"
    )
    assert _old_node_detached(page)
    assert page_errors == []


def test_focus_follows_the_position_when_options_change_order(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Pins that the derived id is positional. Fails when the radios carry no
    id (focus falls to <body>), and changes if the id is ever built from the
    value instead (focus would then follow "a" to the last segment)."""
    _serve(
        page,
        f'<div id="region">{_segmented(session)}</div>',
        {"region": _segmented(session, options=list(reversed(OPTIONS)))},
    )
    _focus(page, ".pjx-segmented-control__input", 0)
    assert page.evaluate("document.activeElement.value") == "a"

    _swap(page, "region", "#region", "innerHTML")

    assert _focused_id(page) == "sc-option-0"
    assert page.evaluate("document.activeElement.value") == "c"
    assert page_errors == []


def test_focus_returns_to_the_select_trigger_after_a_swap(
    page: Page, session: RenderSession, page_errors: list[str]
):
    """Fails when the trigger has no ``{id}-trigger`` id: focus falls to
    <body>. The click afterwards proves the delegated controller still drives
    the swapped-in trigger."""
    select = render(PJXSelect(id="s", name="fruit", options=FRUIT), session)
    _serve(page, f'<div id="region">{select}</div>', {"region": select}, (SELECT_JS,))
    _focus(page, ".pjx-select__trigger")
    assert page.get_attribute(".pjx-select__trigger", "aria-expanded") == "false"

    _swap(page, "region", "#region", "innerHTML")

    assert _focused_id(page) == "s-trigger"
    assert _old_node_detached(page)

    page.click("#s-trigger")
    assert page.get_attribute("#s-trigger", "aria-expanded") == "true"
    assert (
        page.evaluate("document.querySelector('#s [data-pjx-select-panel]').hidden")
        is False
    )
    assert page_errors == []
