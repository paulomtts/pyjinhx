from typing import ClassVar, Self

from pydantic import BaseModel, Field, model_validator

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs


class SelectOption(BaseModel):
    """One entry in a PJXSelect option list: the posted value and its visible label."""

    value: str
    label: str


class PJXSelect(BaseComponent):
    """A select styled to replace a bare ``<select>``, single-choice or multi.

    The JS finds trigger and panel through ``data-pjx-select``, mirroring
    pjx_popover's trigger/panel split. A hidden native ``<select>`` carries the
    same options so a plain form submit still posts a value without JS. A
    ``value`` that matches no option renders unselected rather than raising —
    in single-select mode this adds a synthetic ``<option value="" selected
    disabled hidden>`` so the native element's ``.value`` is honestly empty,
    since an HTML ``<select>`` with no ``option[selected]`` otherwise defaults
    its live value to the first option (#1066).

    ``required`` forwards to the native ``<select>`` and mirrors ``aria-required``
    onto the visible trigger, since the native element is hidden. When the
    native element fails constraint validation on submit, the JS sets
    ``aria-invalid="true"`` and a ``pjx-select--invalid`` class on the trigger
    and focuses it — the browser can't anchor its own validation bubble to a
    hidden control — clearing both as soon as a real selection is made (#1065).

    With ``multiple``, ``value`` is a list, every option row gets a checkbox,
    and the trigger summarises two or more selections as chips.

    Panels holding strictly more than ``_FILTER_THRESHOLD`` options open with a
    search input above the list; shorter lists render without one. The input is
    UI-only — it hides option buttons in the browser and never posts.
    ``filter_placeholder`` is its placeholder and its accessible name.

    ``portal=True`` reparents the whole root to ``document.body``, or to the
    open modal dialog that holds it, while open, the same escape hatch
    ``PJXTooltip`` offers, so the panel isn't clipped by an
    ``overflow: hidden``/``auto`` ancestor.

    ``window.pjx.select`` reads, sets, opens and closes a select from app code.
    """

    # Below this many options a filter adds more chrome than it saves, so the
    # input is omitted from the markup entirely rather than rendered hidden.
    _FILTER_THRESHOLD: ClassVar[int] = 8

    name: str
    options: list[SelectOption]
    value: str | list[str] | None = None
    multiple: bool = False
    placeholder: str = "Select…"
    filter_placeholder: str = "Search…"
    disabled: bool = False
    required: bool = False
    portal: bool = False
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_value_shape(self) -> Self:
        # An unknown value is tolerated (renders unselected), but the wrong
        # *shape* is a caller bug that would silently drop the selection.
        if self.value is None:
            return self
        if self.multiple and not isinstance(self.value, list):
            raise ValueError("value must be a list when multiple=True")
        if not self.multiple and not isinstance(self.value, str):
            raise ValueError("value must be a str when multiple=False")
        return self
