from typing import Literal

from pydantic import Field, model_validator

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs, Slot


class PJXGraph(BaseComponent):
    """The stage of a pan/zoom node graph: canvas, viewport, node and edge layers.

    The server emits static markup only; the graph engine finds the stage by
    its ``data-pjx-graph*`` markers. ``panel`` renders beside the canvas rather
    than inside it, so clicks in the panel never reach the engine's listeners.
    ``groups`` renders first in the viewport, under the edges and the nodes.
    An empty ``storage_key`` disables persistence. ``edge_labels="horizontal"``
    draws each edge label upright on the middle of its curve instead of along it.
    ``focusable_edges`` makes each drawn edge a tab stop that Enter and Space
    select, and exposes the edge plane to assistive technology.
    """

    nodes: Slot
    edges: Slot = ""
    groups: Slot = ""
    controls: Slot = ""
    panel: Slot = ""
    storage_key: str = ""
    scale_min: float = Field(default=0.2, gt=0, allow_inf_nan=False)
    scale_max: float = Field(default=2.0, gt=0, allow_inf_nan=False)
    aria_label: str = "Graph"
    edge_labels: Literal["path", "horizontal"] = "path"
    focusable_edges: bool = False
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_scale_range(self) -> "PJXGraph":
        """Reject a zoom range whose minimum exceeds its maximum."""
        if self.scale_min > self.scale_max:
            raise ValueError("scale_min must not exceed scale_max")
        return self
