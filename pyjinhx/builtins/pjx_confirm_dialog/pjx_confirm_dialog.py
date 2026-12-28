from pydantic import Field

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs


class PJXConfirmDialog(BaseComponent):
    """The confirm shell and its button labels; the message text and open/close are driven by pjx.confirm(), not by fields here."""

    confirm_label: str = "Confirm"
    cancel_label: str = "Cancel"
    type_label: str = "Type {text} to confirm"
    """Label of the box a confirm that asks for typing shows; every {text} becomes the text to type."""
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)
