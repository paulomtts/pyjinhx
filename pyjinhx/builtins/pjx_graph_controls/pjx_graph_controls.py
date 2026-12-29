from pydantic import Field

from pyjinhx.components.base import AttrValue, BaseComponent, ExtraAttrs, Slot


class PJXGraphControls(BaseComponent):
    """Zoom in, zoom out and fit buttons that float over a :class:`PJXGraph` canvas.

    Pass it as the graph's ``controls`` slot. The buttons carry
    ``data-pjx-graph-zoom="in"``, ``data-pjx-graph-zoom="out"`` and
    ``data-pjx-graph-fit``, which the graph engine acts on; they work only
    inside a mounted ``PJXGraph``. Each label is escaped text and is also its
    button's ``aria-label``. ``zoom_in_icon``, ``zoom_out_icon`` and
    ``fit_icon`` are raw HTML shown in place of their button's label text;
    ``extra`` is raw HTML after the fit button, inside the group.
    """

    zoom_in_label: str = "Zoom in"
    zoom_out_label: str = "Zoom out"
    fit_label: str = "Fit"
    zoom_in_icon: Slot = ""
    zoom_out_icon: Slot = ""
    fit_icon: Slot = ""
    extra: Slot = ""
    aria_label: str = "Graph controls"
    class_name: AttrValue = ""
    extra_attrs: ExtraAttrs = Field(default_factory=dict)
