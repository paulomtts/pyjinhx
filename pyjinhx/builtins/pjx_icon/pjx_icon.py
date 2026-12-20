import logging

from pydantic import Field, model_validator

from pyjinhx.builtins.pjx_icon._icons import ICONS
from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs, Slot

logger = logging.getLogger(__name__)


class PJXIcon(BaseComponent):
    name: str
    size: int | str = 16
    stroke_width: float = 1.5
    # Names the icon for assistive tech (role="img" + aria-label). It draws no
    # native browser tooltip: an SVG <title> would, and inside a PJXTooltipTrigger
    # that tooltip sat on top of the PJXTooltip tip.
    label: str | None = None
    # Opt in to the native tooltip: the label goes in an SVG <title> (which also
    # names the icon) instead of aria-label. Has no effect without a label.
    native_tooltip: bool = False
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)

    # Derived, not user-supplied. Declared as real fields (not computed_field)
    # because a computed field never lands in model_fields, and the descriptor's
    # slot-field resolution (and thus template_context.build_context) only walks
    # model_fields.
    svg_inner: Slot = ""
    svg_size: str = ""

    @model_validator(mode="after")
    def _derive(self) -> "PJXIcon":
        inner = ICONS.get(self.name)
        if inner is None:
            logger.warning(
                "PJXIcon: unknown icon name %r; rendering nothing", self.name
            )
            inner = ""
        self.svg_inner = inner
        self.svg_size = (
            f"{self.size}px" if isinstance(self.size, int) else str(self.size)
        )
        return self
