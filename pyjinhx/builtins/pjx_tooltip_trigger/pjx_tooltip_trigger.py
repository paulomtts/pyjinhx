from pydantic import Field

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs, Slot


class PJXTooltipTrigger(BaseComponent):
    """The focusable element whose hover/focus reveals its tooltip tip (port of v0.x pyjinhx/builtins/ui/pjx_tooltip_trigger/pjx_tooltip_trigger.py)."""

    class_name: AttrValue = ""
    content: Slot = ""
    # Names the trigger for assistive tech: role="img" + aria-label on the span,
    # which is the Tab stop. Use it when the content has no text, e.g. an icon.
    # The content then goes in an aria-hidden wrapper, so a labelled PJXIcon
    # inside is not announced a second time. An aria-label, aria-labelledby or
    # role in extra_attrs wins.
    label: str | None = None
    extra_attrs: ExtraAttrs = Field(default_factory=dict)
