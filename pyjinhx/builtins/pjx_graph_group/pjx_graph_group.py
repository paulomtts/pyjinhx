from pydantic import Field, field_validator, model_validator

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs, Slot


class PJXGraphGroup(BaseComponent):
    """A node of a :class:`PJXGraph` that contains nodes: a sized box under a title tab.

    The root's ``data-node-id``, ``data-x``/``data-y``/``data-w``/``data-h`` and
    port handles are the DOM the graph engine reads. ``out_ports`` sit on the
    outer right edge; ``inner_ports`` are drawn inside the box on the left.
    ``summary``, ``icon`` and ``body`` are raw HTML; every other text is
    escaped. ``collapsible`` adds a button to the tab that collapses the box
    to the size of a node and hides its members.
    """

    group_id: AttrValue = Field(min_length=1)
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)
    width: float = Field(allow_inf_nan=False)
    height: float = Field(allow_inf_nan=False)
    min_width: float = Field(default=160, allow_inf_nan=False)
    min_height: float = Field(default=96, allow_inf_nan=False)
    title: str
    eyebrow: str = ""
    summary: Slot = ""
    color: AttrValue = ""
    icon: Slot = ""
    in_port: bool = False
    out_ports: tuple[AttrValue, ...] = ()
    inner_ports: tuple[AttrValue, ...] = ()
    port_labels: dict[str, str] = Field(default_factory=dict)
    body: Slot = ""
    drop_hint: str = ""
    resizable: bool = True
    collapsible: bool = False
    state: AttrValue = ""
    aria_label: str = ""
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_size(self) -> "PJXGraphGroup":
        """Reject a box smaller than its minimum size."""
        if self.width < self.min_width:
            raise ValueError("width must not be less than min_width")
        if self.height < self.min_height:
            raise ValueError("height must not be less than min_height")
        return self

    @field_validator("color")
    @classmethod
    def _check_color(cls, value: str) -> str:
        """Reject a colour that could end its declaration in the root's style attribute."""
        if ";" in value:
            raise ValueError("color must not contain ';'")
        return value

    @model_validator(mode="after")
    def _check_port_keys(self) -> "PJXGraphGroup":
        """Reject empty port keys and keys repeated across both port tuples.

        The engine finds a port by its key alone, so an outer and an inner
        port may not share one.
        """
        keys = self.out_ports + self.inner_ports
        if "" in keys:
            raise ValueError("port keys must not be empty")
        if len(set(keys)) != len(keys):
            raise ValueError(
                "port keys must be unique across out_ports and inner_ports"
            )
        return self
