# Graph

The graph builtins render a pan/zoom node graph: draggable node cards joined by edges, with zoom
controls and a side panel. Everything ships with the components, including the small
[d3](https://d3js.org) subset the engine uses (see [Credits](#credits)), so the app supplies no script or stylesheet. The engine is headless. It draws, pans,
zooms, drags and selects, then reports what the user did as `pjx:graph:*` events. What happens next
(creating an edge, opening the panel, saving a position) is up to the app.

## Quick start

```python
from fastapi import FastAPI

from pyjinhx import setup
from pyjinhx.builtins import (
    PJXGraph,
    PJXGraphControls,
    PJXGraphEdges,
    PJXGraphNode,
    PJXGraphNodes,
    PJXGraphSidePanel,
)

app = FastAPI()
setup(app)


def flow_graph() -> PJXGraph:
    nodes = [
        PJXGraphNode(
            id="node-a", node_id="a", x=40, y=60, title="Fetch", out_ports=("next",)
        ),
        PJXGraphNode(
            id="node-b", node_id="b", x=320, y=60, title="Store", in_port=True
        ),
    ]
    return PJXGraph(
        id="flow",
        storage_key="flow",
        nodes=PJXGraphNodes(
            id="flow-nodes",
            nodes_html=PJXGraphNodes.join(node.render() for node in nodes),
        ),
        edges=PJXGraphEdges(
            id="flow-edges",
            edges=[{"id": "a-b", "from": "a", "to": "b", "port": "next"}],
        ),
        controls=PJXGraphControls(),
        panel=PJXGraphSidePanel(id="flow-panel"),
    )


@app.get("/flow")
def flow():
    return flow_graph()
```

There is no script call. The engine mounts every `[data-pjx-graph]` stage when the page loads, when a
stage is inserted later (by an htmx swap or plain DOM code), and on `htmx:load`. A stage removed
from the document is unmounted. Once a stage is mounted, and has drawn its edges (after the first fit, or the restore of a stored view), its root gets
`data-pjx-graph-ready`.

The canvas spans the width of its container and is at least `--pjx-graph-min-height` (24rem) tall.
For a taller stage, raise that token or give `.pjx-graph__canvas` a height. A stage that is hidden
when it mounts (in a tab or a modal) has no size to frame its nodes against. It is framed and its
edges are drawn the first time it shows.

Give the stage, both layers and the panel stable ids. The update shapes below target them.

## Components

Every component also takes `id`, `class_name` and `extra_attrs`, as described in
[Builtin conventions](builtin-conventions.md#the-contract). The tables below list the other props.
Text props are escaped. `Slot` props and the panel's `content` render raw HTML.

### PJXGraph

The stage: canvas, viewport, edge plane, and the slots for the layers, the controls and the panel.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `nodes` | `Slot` | required | The node layer. It must contain a `PJXGraphNodes`: the engine needs its `.pjx-graph__nodes`. |
| `edges` | `Slot` | `""` | The edge layer, normally a `PJXGraphEdges`. |
| `groups` | `Slot` | `""` | Group boxes, normally `PJXGraphGroup`s. Rendered first in the viewport so they paint under edges and nodes. |
| `controls` | `Slot` | `""` | Normally a `PJXGraphControls`. Floats over the canvas. |
| `panel` | `Slot` | `""` | Normally a `PJXGraphSidePanel`. Renders as a sibling after the canvas, outside it, so clicks in the panel never pan, drag or select. |
| `storage_key` | `str` | `""` | Names the browser record for the view and dropped positions. `""` means nothing persists. See *Positions and persistence* below. |
| `scale_min` | `float` | `0.2` | Smallest zoom. Must be finite and greater than 0. |
| `scale_max` | `float` | `2.0` | Largest zoom. Must be finite and greater than 0. |
| `aria_label` | `str` | `"Graph"` | The root's `aria-label`. The root has `role="group"`. |
| `edge_labels` | `"path"` or `"horizontal"` | `"path"` | How edge labels are drawn. `"path"` writes each label along its curve. `"horizontal"` writes it upright, centred on the middle of the curve, so a right-to-left edge still reads left to right. Any other value raises a `pydantic.ValidationError`. |
| `focusable_edges` | `bool` | `False` | Makes each drawn edge with a non-empty id a tab stop: Enter or Space selects the focused edge as a click does. The edge plane is then exposed to assistive technology, and each edge is named by its `aria_label`, else its `label`, else `Edge from <from> to <to>`. Off, the markup and behaviour are unchanged. See [Interaction](#interaction). |

`PJXGraph(id="g", nodes=layer, scale_min=3, scale_max=1)` raises a `pydantic.ValidationError`
(a `ValueError`): `scale_min` must not exceed `scale_max`.

### PJXGraphNodes

The node layer: one container that holds the node markup.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `nodes_html` | `Slot` | `""` | Rendered node markup, raw. |

`PJXGraphNodes.join(parts) -> Markup` concatenates already-rendered node markup in order without
escaping it. Pass it the strings `PJXGraphNode(...).render()` returns. The layer root renders even
when it is empty, so it is always there as a swap target.

### PJXGraphNode

One node card, absolutely positioned at `(x, y)` in world pixels.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `node_id` | `str` | required | Non-empty. The id that edges, selection and events use (`data-node-id`). |
| `x` | `float` | required | Finite. Written to `data-x`. |
| `y` | `float` | required | Finite. Written to `data-y`. |
| `node_type` | `str` | `""` | Written to `data-node-type`, for the app's CSS and JS. |
| `title` | `str` | required | The card's title. |
| `eyebrow` | `str` | `""` | A small line above the title. Omitted when empty. |
| `summary` | `str` or `None` | `None` | `None` omits the summary `<p>`. `""` renders an empty one. |
| `color` | `str` | `""` | Sets `--pjx-graph-node-color` (the left border and the icon). Must not contain `;`. |
| `icon` | `Slot` | `""` | Raw HTML shown before the body. |
| `in_port` | `bool` | `False` | Renders the in-port handle on the left edge. |
| `out_ports` | `tuple[str, ...]` | `()` | One out-port handle per key, spread down the right edge. Keys must be non-empty and unique. |
| `group` | `str` | `""` | The `group_id` of the group the node belongs to. Written to `data-pjx-graph-group-member`; omitted when empty. |

`node_id` is required: the node needs it to be selected, joined by edges, or named in an event.
A non-finite `x`/`y` (`nan`, `inf`), an empty `node_id`, an empty or repeated `out_ports` key, a
`color` that contains `;`, or a `node_id`, `node_type`, `color`, `group` or `out_ports` key that
contains a double quote (`"`) raises a validation error.

### PJXGraphGroup

A node that contains nodes: a sized box under a title tab, positioned at `(x, y)` in world
pixels. It goes in the stage's `groups` slot, and its members name it with `group`. See
[Groups](#groups).

| Prop | Type | Default | Notes |
|---|---|---|---|
| `group_id` | `str` | required | Non-empty. The id that edges, selection, events and members use (`data-node-id`). |
| `x` | `float` | required | Finite. Written to `data-x`. |
| `y` | `float` | required | Finite. Written to `data-y`. |
| `width` | `float` | required | Finite, at least `min_width`. Written to `data-w`. |
| `height` | `float` | required | Finite, at least `min_height`. Written to `data-h`. |
| `min_width` | `float` | `160` | Finite. The narrowest the resize handle and Shift plus the arrow keys make the box. Written to `data-min-w`. |
| `min_height` | `float` | `96` | Finite. The shortest the resize handle and Shift plus the arrow keys make the box. Written to `data-min-h`. |
| `title` | `str` | required | The tab's title. Its element has the id `<id>-title`, which members' `aria-describedby` names. |
| `eyebrow` | `str` | `""` | A small line before the title. Omitted when empty. |
| `summary` | `Slot` | `""` | Raw HTML in the tab, after the title. Omitted when empty. |
| `color` | `str` | `""` | Sets `--pjx-graph-node-color`. Must not contain `;`. |
| `icon` | `Slot` | `""` | Raw HTML at the start of the tab. Omitted when empty. |
| `in_port` | `bool` | `False` | Renders the in-port handle on the left edge. A wire released on the tab lands on it. |
| `out_ports` | `tuple[str, ...]` | `()` | One out-port handle per key, on the outer right edge, for edges that leave the group. |
| `inner_ports` | `tuple[str, ...]` | `()` | One out-port handle per key, drawn inside the box on the left (`data-inner`, `data-side="right"`), for edges that run to the members. |
| `port_labels` | `dict[str, str]` | `{}` | Text shown in the handle of the port with that key, outer or inner. Escaped. |
| `body` | `Slot` | `""` | Raw HTML inside the box, before the drop hint. |
| `drop_hint` | `str` | `""` | Text shown in the box while a held node would enter the group on release. |
| `resizable` | `bool` | `True` | Renders the resize handle at the bottom-right corner. `False` also stops Shift plus the arrow keys from resizing. |
| `collapsible` | `bool` | `False` | Renders the collapse button on the tab. See [Collapsing a group](#collapsing-a-group). |
| `state` | `str` | `""` | Written to `data-state`, for the app's CSS. Omitted when empty. |
| `aria_label` | `str` | `""` | The root's `aria-label`. `""` uses `title`. The root has `role="group"` and `tabindex="0"`. |

An empty `group_id`; a non-finite `x`, `y`, `width`, `height`, `min_width` or `min_height`; a
`width` below `min_width` or a `height` below `min_height`; a `color` that contains `;`; an empty
port key; a key that appears twice across `out_ports` and `inner_ports` together; or a
`group_id`, `color`, `state` or port key that contains a double quote (`"`) raises a validation
error. Port keys are unique across both tuples because the engine finds a port by its key alone.

### PJXGraphEdges

The edge layer: one hidden `<span data-pjx-graph-edge>` per edge. The engine reads the spans and
draws the visible edges in the SVG edge plane. Nothing in this layer is visible itself.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `edges` | `list[dict[str, str]]` | `[]` | One dict per edge. Keys are below. |

| Key | Required | Notes |
|---|---|---|
| `id` | yes | Non-empty and unique in the layer. Written to `data-edge-id`. |
| `from` | yes | Non-empty. The source `node_id`. |
| `to` | yes | Non-empty. The target `node_id`. |
| `port` | no | The source's out-port key. With no matching port, the edge leaves from the middle of the source's right edge. |
| `to_port` | no | The target's in-port key. With none, or no matching port, the edge enters at the middle of the target's left edge. Written as `data-to-port` only when set. |
| `state` | no | A single class token. The drawn edge gets `pjx-graph__edge--<state>`. A state with whitespace in it gets no class. |
| `label` | no | Text drawn along the edge. Always shown as text, never markup. |
| `aria_label` | no | The edge's accessible name on a stage with `focusable_edges=True`. Free text like `label`: shown as text, never markup, and it may contain a double quote. Written as `data-aria-label` only when set. |
| `over` | no | `"from"`, `"to"` or `"both"`: the end nodes the edge is [drawn over](#a-line-drawn-over-its-own-end-node). Written as `data-over` only when set. Any other value raises a `pydantic.ValidationError`. |

To draw labels upright on the middle of each edge instead of along it, pass `edge_labels="horizontal"` to the `PJXGraph`.

An edge dict raises a validation error when `id`, `from` or `to` is missing or empty, when it has a
key outside the eight above, when its `id` repeats another edge's, or when `id`, `from`, `to`, `port`,
`to_port` or `state` contains a double quote (`"`). An edge whose `from` or `to` node is missing, or hidden with
`display: none`, is not an error. It is skipped silently and drawn at the next reconcile after both ends show. If you reveal a node
by changing its class or style rather than by a swap, call `drawEdges()`. Edges between
the same two nodes fan apart, in either direction.

### PJXGraphControls

Zoom in, zoom out and fit buttons that float over the canvas. They work only inside a mounted
`PJXGraph`.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `zoom_in_label` | `str` | `"Zoom in"` | The button's `aria-label`, and its text unless `zoom_in_icon` is set. |
| `zoom_out_label` | `str` | `"Zoom out"` | The button's `aria-label`, and its text unless `zoom_out_icon` is set. |
| `fit_label` | `str` | `"Fit"` | The button's `aria-label`, and its text unless `fit_icon` is set. |
| `zoom_in_icon` | `Slot` | `""` | Raw HTML shown in place of the label text; the label stays the button's `aria-label`. |
| `zoom_out_icon` | `Slot` | `""` | Raw HTML shown in place of the label text; the label stays the button's `aria-label`. |
| `fit_icon` | `Slot` | `""` | Raw HTML shown in place of the label text; the label stays the button's `aria-label`. |
| `extra` | `Slot` | `""` | Raw HTML after the fit button, inside the group. Give a button `type="button"` and `class="pjx-graph__control"` to match. A button here with `data-pjx-graph-zoom` or `data-pjx-graph-fit` acts as that control. |
| `aria_label` | `str` | `"Graph controls"` | The group's `aria-label`. |

Any non-empty icon value replaces the label text, and it is raw HTML, so escaping it is the app's job.
The icon needs no text alternative of its own, because `aria-label` names the button. Mark a
decorative SVG `aria-hidden="true"`.

### PJXGraphSidePanel

A floating card beside the canvas: a header and one content region.

| Prop | Type | Default | Notes |
|---|---|---|---|
| `title` | `str` | `""` | The header's `<h2>`. |
| `aria_label` | `str` | `"Graph panel"` | The `<aside>`'s `aria-label`. |
| `marker` | `bool` | `False` | Shows a dot in the accent color before the title. |
| `accent_color` | `str` | `""` | Sets `--pjx-graph-panel-accent`. Must not contain `;`. |
| `badge` | `Slot` | `""` | Raw HTML after the title. |
| `back_label` | `str` | `"Back"` | The back button's `aria-label`, and its text unless `back_icon` is set. The button always renders `hidden`. The engine shows it when there is history to go back to. |
| `close_label` | `str` | `"Close"` | The close button's `aria-label`, and its text unless `close_icon` is set. |
| `back_icon` | `Slot` | `""` | Raw HTML shown in place of the label text; the label stays the button's `aria-label`. |
| `close_icon` | `Slot` | `""` | Raw HTML shown in place of the label text; the label stays the button's `aria-label`. |
| `open` | `bool` | `False` | Sets `data-open`. A closed panel is hidden by the stylesheet. |
| `content` | children | `""` | The content region, raw HTML. It renders whether the panel is open or not. |

An `accent_color` that contains `;` or a double quote (`"`) raises a validation error.
As on `PJXGraphControls`, any non-empty icon replaces the label text, and the app escapes it.
Opening the panel is the app's job; see [Events and JavaScript API](#events-and-javascript-api).

## Interaction

- **Wheel** zooms anywhere over the canvas, about the pointer. The page does not scroll under the canvas.
- **Pressing empty canvas** and dragging pans. Double-click does not zoom.
- **Dragging a node** moves it. A press that starts on a port, a form control, a button, a link or
  editable content does not drag, and neither does a node without a valid `data-x`/`data-y`.
  A dropped node lands on whole pixels. If the browser takes the gesture over (`pointercancel`), the
  node goes back to where it was and no `move` fires.
- **Dropping a node into or out of a group**: a node released with its centre inside a group's box
  fires `pjx:graph:group:before-enter`; a member released with its centre outside its group fires
  `pjx:graph:group:before-leave` (both, leave first, when it goes from one group into another).
  Canceling either puts the node back where the drag began, and nothing is stored or reported.
  Otherwise `move` fires, then `leave` and `enter`, and the engine updates the node's
  `data-pjx-graph-group-member` for display; the app owns membership and re-renders. Where groups
  overlap, the node's own group wins, then the one painted on top. A group dragged by its tab, and
  the members it carries, are never judged. While a node is held with its centre where a release
  would enter a group, that group carries `data-pjx-graph-group-drop` and shows its `drop_hint`;
  both go when the drag ends, however it ends. The hint is display only and fires nothing. To move
  a node in or out of a group with no drag, call `pjx.graph.groups.setMember`.
- **Resizing a group**: dragging the handle at a group's bottom-right corner (present when
  `resizable`) resizes the group; its top-left stays put and its members do not move. The size
  never goes below `min_width`/`min_height`, nor below the box that holds the group's members
  (their right and bottom edges). The pointer's travel is divided by the zoom scale, so the corner
  follows the pointer. A press on the handle never drags, pans or selects. On release,
  `pjx:graph:group:resize` fires and, with a `storage_key`, the new box is stored (see
  [Positions and persistence](#positions-and-persistence)). A press that does not pass the drag
  slop changes nothing, and if the browser takes the gesture over (`pointercancel`) the group goes
  back to its size. To size a group from code, call `pjx.graph.groups.fit`.
- **A group grows to hold its members.** On mount, and on every reconcile, a group whose box would
  cut off one of its members (a node of the same stage whose `data-pjx-graph-group-member` names
  it and that has a server position) grows on any side to hold it, where the member shows: its
  stored drop, else its server position. It never shrinks by itself: only the handle,
  `groups.fit`, a stored box or a server re-render make it smaller. Growth only paints: no event
  fires and nothing is stored, so the next load grows it again from the same inputs. A member with
  no layout box (`display: none`) does not count. A reconcile held by a drag or a resize grows the
  group on release. A dragged member that pokes out of its group, with its centre still inside,
  leaves the box as it is until the next reconcile. When a group first grows, its ports keep
  their distance from its top, so connections stay where they were; later growths and handle
  resizes keep that place too. A group the server renders again starts with its ports at half
  its height.
- **Keyboard, on a focused group**: a group takes focus (it has `tabindex="0"`). The arrow keys
  move it 10 world pixels a press (1 with Alt held), at any zoom, together with the members a
  tab drag carries. Each press stores and fires `pjx:graph:move` exactly as a tab drop by the
  same distance would; it never changes membership, the selection or the focus. Shift plus the
  arrow keys resize it: Right and Down grow it, Left and Up shrink it, the top-left stays put,
  and the size stops at the same bound as the handle. A press that changes the size stores the
  box and fires `pjx:graph:group:resize`; a press at the bound fires nothing. A group rendered
  with `resizable=False` is not resized by the keys. Keys pressed with Ctrl or Meta, keys an
  app listener already prevented, keys pressed inside a member, on the handle or on a port, and
  keys pressed while a drag, wire or resize is held are left alone, and so is a group with no
  `data-x`/`data-y`. Plain nodes do not move by the keyboard.
- **Members are described by their group.** Each node whose `data-pjx-graph-group-member`
  names a group of the same stage carries `aria-describedby` set to that group's title id
  (`<group component id>-title`), so a screen reader says which group it is in. The engine
  keeps it current on mount, on every reconcile, after a drop and after `groups.setMember`, and
  removes it when the node leaves. A node's own `aria-describedby` is never overwritten or
  removed. Under `prefers-reduced-motion: reduce`, group transitions and animations are off.
- **Dragging from an out-port** draws a dashed wire. Releasing it over another node of the same
  stage fires `pjx:graph:wire`. Releasing it on a group's tab lands on the group's in-port, as a
  release on the in-port itself does. Releasing it on the source node or on empty canvas cancels.
  The app can veto a wire when it starts and when it lands; see [Steering a wire](#steering-a-wire).
- **Clicking a node** selects it. **Clicking an edge** selects the edge. **Clicking empty canvas**
  clears the selection. One node or one edge is selected at a time. The click that ends a drag
  does not select.
- **A control that should not select its node**: give it, or any element around it inside the
  node or group, `data-pjx-graph-no-select`. A click on or inside it, by pointer or by Enter or
  Space on a focused button, runs the control's own handlers and leaves the selection as it is:
  no `before-select`, `select` or `deselect` fires, and focus stays where it is. Only a marked
  element inside the node counts; a marker on the stage root or on a wrapper around the node
  changes nothing. The attribute's value is ignored. It does not change dragging, and
  `select(id)` still selects the node.
- **Controls**: zoom in and zoom out step by a factor of √2 about the canvas center. Fit frames
  every visible node and group.
- Nodes are not keyboard-focusable. For keyboard use, drive `select(id)` and
  `pjx.graph.panel.open` from your own controls. With `focusable_edges=True`, each drawn edge
  with a non-empty id is a tab stop, in the order of the edge spans. Enter or Space on it selects
  it as a click does, and the key is prevented so Space does not scroll; with Ctrl or Meta held
  the key is left alone. Focus stays on the edge, also across a redraw. The arrow keys and Escape
  are not taken, so a dialog around the stage still closes on Escape. A group is focusable, and
  moves and resizes by the keyboard (see above).
- Zoom always stays within `scale_min..scale_max`. A fresh stage frames its nodes once it is laid
  out, unless it restores a stored view.

### Collapsing a group

`PJXGraphGroup(collapsible=True)` (default `False`) puts a button on the group's tab. The button
carries `aria-expanded`: `"true"` while the group is expanded, `"false"` while it is collapsed.
Pressing it, by pointer or by Enter or Space, toggles the group and does not select it.

A collapsed group:

- shows at about the size of a node, with stacked edges behind it, where it was; other nodes do
  not move;
- carries `data-pjx-graph-group-collapsed`, so CSS can style the state;
- hides its members (`hidden`);
- draws each connection that touched a hidden member to the group's border instead, dashed;
- does not draw the connections between two of its members;
- ignores the resize keys (Shift plus an arrow); the plain arrows still move it.

Expanding puts everything back. A member the app hid itself stays hidden when the group expands.

Each real change fires `pjx:graph:group:collapse` on the stage root, with
`detail {group, collapsed}` (the group id and the new state). It is not cancelable. Asking for
the state the group is already in fires nothing.

From JavaScript:

```js
pjx.graph.groups.collapse(root, groupId, collapsed)
```

collapses (`collapsed === true`) or expands (`false`) group `groupId` of stage `root`, the same
way the button does: same look, same single event, same storage write. It returns `true` when
the group's state changed and `false` when it already was in that state (then nothing is fired
or stored). It also works on a group rendered without `collapsible`, which has no button; that
collapse holds while the group stays the same element. A group that shows with no button and
that no call collapsed is never shown collapsed: when the server renders it again without
`collapsible`, or a stored collapse names it, it shows expanded, its id is dropped from the
collapsed ids, and no event fires. It
throws an `Error` whose message starts with `pjx.graph.groups.collapse: ` when `root` is not a
mounted `[data-pjx-graph]` stage, when `groupId` names none of this stage's groups (a plain
node's id, a nested stage's group or a non-string included), or when `collapsed` is not a
boolean (`1`, `"true"` and `undefined` all throw). Every argument is checked first, so a call
that throws changes, fires and stores nothing.

With a `storage_key`, the ids of the collapsed groups are kept per viewer in the same
`pjx-graph:<storage_key>` localStorage record as the view, under `collapsed` (a list of group
ids; expanding removes the id). On load the stage shows those groups collapsed before it draws
its edges and sets `data-pjx-graph-ready`, and fires no event for them. An id that names no
group of the stage is kept, and a group with that id that appears later shows collapsed. A
missing or broken field means nothing is collapsed. With an empty `storage_key`, nothing is
stored, and the state lasts until the page goes away.

## Events and JavaScript API

### Event list

Every event is dispatched on the stage root and bubbles. A `before-*` event is cancelable:
`event.preventDefault()` stops the change. `detail` carries ids, never domain data, so graph
`before-*` events carry `{id}`, not the `{reason, trigger}` of other builtins. The node and edge
attributes (`data-node-id`, `data-x`, `data-from` and so on) keep their unprefixed names, as they
are data fields.

| Event | `detail` | Cancelable | Fired when |
|---|---|---|---|
| `pjx:graph:before-select` | `{id}` | yes | A node is about to be selected, by click or `select(id)`. |
| `pjx:graph:select` | `{id}` | no | A node was selected. |
| `pjx:graph:before-select-edge` | `{id}` | yes | An edge is about to be selected: by click, by Enter or Space on the focused edge (`focusable_edges=True`), or by `selectEdge(id)`. |
| `pjx:graph:select-edge` | `{id}` | no | An edge was selected, in any of those ways. |
| `pjx:graph:deselect` | `{reason}` | no | The selection was cleared. `reason` is `"background"` when a click on the stage background cleared it, and `"api"` when the instance's `deselect()` did. |
| `pjx:graph:move` | `{id, x, y, moves}` | no | A node was dropped after a drag, a group was dropped after a drag by its tab, or a focused group was moved by an arrow key. `moves` is an array of `{id, x, y}` for every element moved: the node, or the group and each member it carries. Its first entry is repeated as the top-level `id`, `x`, `y`. All are world pixels. |
| `pjx:graph:group:before-enter` | `{node, group}` | yes | Node `node` was released with its centre inside group `group`'s box and is not its member, or `groups.setMember` asked to put it in `group`. Canceling it puts the node back; no `move` fires. |
| `pjx:graph:group:enter` | `{node, group}` | no | The drop entered `group`, after its `move` and any `leave`. The engine then sets the node's `data-pjx-graph-group-member`. |
| `pjx:graph:group:before-leave` | `{node, group}` | yes | Member `node` was released with its centre outside its group `group`'s box, or `groups.setMember` asked to take it out of `group`. Canceling it puts the node back; no `move` fires. |
| `pjx:graph:group:leave` | `{node, group}` | no | The drop left `group`, after its `move`. The engine then removes the attribute, unless the node entered another group. |
| `pjx:graph:group:resize` | `{group, width, height}` | no | Group `group` was resized by its handle or by Shift plus an arrow key, or placed and sized by `groups.fit`. `width`/`height` are world pixels. No `move` fires. |
| `pjx:graph:wire-start` | `{from, port, kind}` | yes | A press on an out-port passed the drag slop. Canceling it draws no wire and fires nothing more for this press. |
| `pjx:graph:before-wire` | `{from, port, to, kind, to_port}` | yes | A started wire was released over node `to`. Canceling it means no `wire`. |
| `pjx:graph:wire` | `{from, port, to, kind, to_port}` | no | A wire from `from`'s out-port `port` was released over node `to` (its in-port `to_port`, or `""`). |
| `pjx:graph:wire-end` | `{from, port, kind, to, to_port, reason, x, y}` | no | A started wire ended, after any `wire`. `reason` and the rest are in [Steering a wire](#steering-a-wire). |
| `pjx:graph:rendered` | `null` | no | Edges were drawn: on mount, after each reconcile, and on `drawEdges()`. |
| `pjx:graph:redraw` | `null` | no | Edges were drawn: every time, drags, resizes and `setPositions` included. Before `rendered` when both fire. A listener must not call `drawEdges()` or `reconcile()` from inside it: each draws again and fires `redraw` again, forever. |
| `pjx:graph:panel:open` | `{id}` | no | `panel.open(root, id)` showed `id`, or `panel.back(root)` went back to `id`. |
| `pjx:graph:panel:before-close` | `{id}` | yes | The panel is about to close. `id` is the shown id, or `null` when the server rendered the panel open and nothing was opened since. |
| `pjx:graph:panel:close` | `{id}` | no | The panel closed. `id` as for `before-close`. |

Selecting the item that is already selected changes nothing and fires nothing.

`deselect` used to carry `null` as its `detail`. It now carries `{reason}`, so a listener that tests
`event.detail === null`, or treats `detail` as falsy, must read `event.detail.reason` instead.

### `window.pjx.graph`

| Call | Returns | Throws |
|---|---|---|
| `pjx.graph.mount(root)` | The stage instance. A stage that is already mounted returns its instance. | When `root` is not a `[data-pjx-graph]` element, when the stage is missing its canvas, viewport, edge plane or node layer, or when its scale range is invalid. |
| `pjx.graph.get(root)` | The instance, or `null` if `root` is not mounted. | Never. |
| `pjx.graph.panel.open(root, id)` | `true`. Opening the id that is already shown changes nothing. | When `id` is not a non-empty string. |
| `pjx.graph.panel.back(root)` | `true`, or `false` when there is no earlier id to go back to. | |
| `pjx.graph.panel.close(root)` | `true` (also when already closed), or `false` when `before-close` was canceled. | |
| `pjx.graph.groups.setMember(root, nodeId, groupId)` | `true` once node `nodeId` is in group `groupId` (`null`: in no group), or `false` when `before-leave` or `before-enter` was canceled. Fires the same `group:*` events as a drop, in the same order, with no `move`, then sets `data-pjx-graph-group-member` for display. Asking for the group the node is already in fires nothing. | When `root` is not a mounted stage, when `nodeId` names none of this stage's nodes or names a group, or when `groupId` is neither `null` nor one of this stage's groups. |
| `pjx.graph.groups.members(root, groupId)` | A new array of the ids of this stage's nodes whose `data-pjx-graph-group-member` is `groupId`, in document order; `[]` when there are none. A nested stage's nodes and groups are never listed. | When `root` is not a mounted stage, or `groupId` is not a string. |
| `pjx.graph.groups.bounds(root, groupId)` | A new `{x, y, width, height}`: where group `groupId` shows and its size, in world pixels, a stored drop or resize included. | When `root` is not a mounted stage, or when `groupId` names none of this stage's groups (a plain node's id, or a nested stage's group, included). |
| `pjx.graph.groups.fit(root, groupId, padding)` | The group's new bounds, as `bounds` returns them. Places and sizes group `groupId` to hold its members plus `padding`, which is a number for every side, or `{top, right, bottom, left}` with any side left out set to 24; leaving `padding` out pads every side by 24. The members do not move, and `min_width`/`min_height` do not apply. Stores the box as a resize does and fires one `group:resize`. A group with no members (or none with a server position) keeps its box: nothing is stored or fired. | As `bounds`, and when `padding` is not `undefined`, a finite number ≥ 0, or an object whose given sides are finite numbers ≥ 0. Nothing changes when it throws. |

All three `panel.*` calls also throw when `root` is not a mounted stage, or when it has no panel as a
direct child. `mount()` is rarely needed, since stages boot on their own. Each stage keeps its
panel history (the ids opened, newest last) until the panel closes. Back pops it, and the back
button shows only when there is somewhere to go back to.

The instance from `mount()`/`get()` has:

| Member | Does |
|---|---|
| `root` | The stage root element. |
| `select(id)` | Selects node `id`. Returns `false` if `before-select` was canceled, `true` otherwise. Throws when `id` is not a string or names no node. |
| `selectEdge(id)` | Selects edge `id` as a click on it does. Returns `false` if `before-select-edge` was canceled, `true` otherwise, also when it is already selected. An edge that is declared but not drawn now, because an end is hidden, can be selected; it shows as selected when it is drawn again. Throws when `id` is not a string, or when no edge span of this stage has that `data-edge-id` (`""` always throws). Works whatever `focusable_edges` is. |
| `deselect()` | Clears the selection and fires `deselect` with `{reason: "api"}`. Takes no argument: anything passed is ignored. Does nothing when nothing is selected. |
| `fit()` | Frames every visible node and every visible group, a group larger than its members included. |
| `zoomBy(dir)` | Zooms `dir` steps of √2 about the canvas center (`1` in, `-1` out). Throws when `dir` is not a finite number. |
| `drawEdges()` | Redraws every edge and fires `rendered`. |
| `reconcile()` | Places nodes whose `data-x`/`data-y` changed, grows each group to hold its members, and redraws every edge, as a swap does. Held while a drag, wire or resize is in progress. |
| `setPositions(positions)` | Places nodes from an object of `{x, y}` by node id, in world pixels, exactly as given, also while a gesture is held. A group carries its members by the same distance, as a tab drag does, except a member with its own entry. Ids that name none of this stage's nodes are skipped. With a `storage_key`, each moved node that has a server position is stored as a drop is, a resized group keeping its size. Membership is not judged and no group grows. Redraws the edges once (one `redraw`) when something moved; fires no `move`, `group:*`, `rendered` or selection event. Returns `undefined`. Throws, changing nothing, when `positions` is not an object or any entry, known or not, lacks a finite `x` and `y`. |
| `hasSavedView()` | `true` when the stage has a `storage_key` and its browser record holds a usable pan/zoom view now, from an earlier visit or from the end of a pan or zoom; `false` otherwise. Never throws. |
| `reveal(ids, {free, pad, k, hold})` | Shows those nodes in the uncovered part of the canvas, for a while. See [Bringing nodes into view](#bringing-nodes-into-view). |
| `restoreView()` | Gives back the view from before the first `reveal()`. |
| `box(id)` | `{x, y, width, height}` of node `id` in world pixels, or `null`. |
| `inAnchor(id)` | `{x, y}` where edges enter node `id`, or `null`. |
| `outAnchor(id, port)` | `{x, y}` where edges leave node `id` from `port`, or `null`. |
| `inAnchor(id, port)` | With a port key, `{x, y}` where edges enter node `id` at that in-port; the left middle when it has none. |

### Wiring the app

The engine never creates an edge on `wire`, and the panel never opens on `select`. Both are the
app's decisions. This is all the script an app needs for both:

```js
document.addEventListener("pjx:graph:select", (event) => {
  pjx.graph.panel.open(event.target, event.detail.id);
});

document.addEventListener("pjx:graph:panel:open", (event) => {
  htmx.ajax("GET", "/flow/panel/" + encodeURIComponent(event.detail.id), {
    target: "#flow-panel [data-pjx-graph-panel-content]",
    swap: "innerHTML",
  });
});

document.addEventListener("pjx:graph:wire", (event) => {
  htmx.ajax("POST", "/flow/edges", { values: event.detail, swap: "none" });
});
```

`event.target` is the stage root, because every event is dispatched there. The `/flow/edges` route
stores the edge, and the server swaps the edge layer back with any shape from
[Updating the graph](#updating-the-graph). The new edge is drawn without further script.

## Port kinds and sides

A canvas can draw more than one family of edges, for example flow edges between steps and dashed
links from a data source up to the step that reads it. The engine has no list of kinds: a kind is
any word the app writes on its port handles, and it decides where a wire may land. Edges carry no
kind; an app styles a family of edges through its `state` and the edge tokens.

- **Ports.** A port handle may carry `data-kind`. A wire has the kind of the out-port it starts from
  and lands only on in-ports of the same kind: the one under the pointer, else the target node's
  nearest one. A node with no in-port of that kind is still a target, with `to_port` `""`. Unkinded
  ports have the kind `""`, so a canvas that never sets a kind wires exactly as before.
- **Geometry.** A port handle may carry `data-side` (`top`, `right`, `bottom` or `left`): the side
  its edges leave or enter by. The curve leaves and enters perpendicular to those sides. An out-port
  without one leaves to the right and an in-port enters from the left, which is the classic
  horizontal curve.

`PJXGraphNode` renders right-hand out-ports and one left in-port. A node with ports on other sides,
or with keyed in-ports, writes its own handles; the engine reads any element in the node with
`data-pjx-graph-port`. A handle may sit at any depth in the node's own markup, such as inside a
row, and a handle inside a nested stage's node belongs to that inner node:

```html
<div class="pjx-graph__node" data-node-id="step" data-x="320" data-y="60">
  <span class="pjx-graph__port pjx-graph__port--in" data-pjx-graph-port="in"></span>
  <span class="pjx-graph__node-title">Answer</span>
  <span class="pjx-graph__port" data-pjx-graph-port="in" data-port="data"
        data-kind="link" data-side="bottom"></span>
  <span class="pjx-graph__port pjx-graph__port--out" data-pjx-graph-port="out" data-port="out"></span>
</div>
<div class="pjx-graph__node" data-node-id="source" data-x="320" data-y="260">
  <span class="pjx-graph__node-title">Policies</span>
  <span class="pjx-graph__port" data-pjx-graph-port="out" data-port="socket"
        data-kind="link" data-side="top"></span>
</div>
```

Place the extra handles with your own CSS. The edge between them names both ends, and its `state`
names the family:

```python
PJXGraphEdges(
    id="flow-edges",
    edges=[
        {"id": "a-step", "from": "trigger", "port": "out", "to": "step"},
        {
            "id": "source-step",
            "from": "source",
            "port": "socket",
            "to": "step",
            "to_port": "data",
            "state": "link",
        },
    ],
)
```

The state becomes the class `pjx-graph__edge--link`, the app's hook. Set the edge tokens on it
rather than restyling the path:

```css
.pjx-graph__edge--link {
  --pjx-graph-edge-dash: 2 3;
  --pjx-graph-edge-stroke: var(--pjx-color-text-muted);
}
```

A state is one word, so an edge that is both a link and, say, failing needs a state that says so
(`link-failed`). The wire being held has no state; style it through the stage root while
`data-pjx-graph-wiring` names its kind, for example
`[data-pjx-graph-wiring="link"] .pjx-graph__wire { --pjx-graph-wire-stroke: … }`.

Fan-out, selection and labels work the same for every family. What a kind means, for example
whether a link counts as a step in a run, is the app's business.

## Steering a wire

Three events let the app shape a wire while it is held, beside the `wire` that reports a landed one.

1. `pjx:graph:wire-start` fires once the press on an out-port passes the drag slop, with
   `{from, port, kind}`. Cancel it to forbid the wire, for example on a read-only canvas. While a
   wire is held the stage root carries `data-pjx-graph-wiring="<kind>"`, so CSS can light the
   in-ports that accept it.
2. `pjx:graph:before-wire` fires when the wire is released over another node, with the same detail
   `wire` would carry. Cancel it to refuse the connection: no `wire` fires.
3. `pjx:graph:wire-end` always closes a started wire, after any `wire`. `to` and `to_port` name the
   target for `wired` and `refused`, and are `null` otherwise. `x`, `y` are the release point in
   world pixels, the coordinates `data-x`/`data-y` use, and `null` for `cancel`.

| `reason` | The wire |
|---|---|
| `wired` | landed, and `wire` fired |
| `refused` | landed, and a `before-wire` listener canceled it |
| `background` | was released over the stage's empty canvas |
| `source` | was released on its own source node |
| `outside` | was released anywhere else: outside the canvas, on an edge, a control, or a nested stage's node |
| `cancel` | was taken over by the browser (`pointercancel`), or its source node left the page |

A press that never passes the slop is a click, and fires none of these. To light legal targets and
dim the rest, mark the nodes on `wire-start`, refuse the same cases on `before-wire`, and clear the
marks on `wire-end`:

```js
const stage = document.getElementById("flow");

stage.addEventListener("pjx:graph:wire-start", (event) => {
  stage.querySelectorAll("[data-node-id]").forEach((node) => {
    node.dataset.wireLegal = String(isLegal(event.detail, node.dataset.nodeId));
  });
});

stage.addEventListener("pjx:graph:before-wire", (event) => {
  if (!isLegal(event.detail, event.detail.to)) event.preventDefault();
});

stage.addEventListener("pjx:graph:wire-end", (event) => {
  stage.querySelectorAll("[data-wire-legal]").forEach((node) => delete node.dataset.wireLegal);
  if (event.detail.reason === "background") openChooserAt(event.detail.x, event.detail.y);
});
```

`isLegal` and `openChooserAt` are the app's. The server must still refuse an illegal edge: the
events steer the pointer, they do not guard the data.

## Groups

A group is a node that contains nodes: a sized box under a title tab. Its root carries
`data-node-id`, so it is selected, wired, framed and stored like a node. Groups go in the stage's
`groups` slot, which renders first in the viewport, so a box paints under the edges and nodes it
holds. Its ports paint above the edges and under the nodes, so a port that already has a
connection still starts or takes a wire. A node joins a group by naming its `group_id` in `group`:

```python
from pyjinhx.builtins import (
    PJXGraph,
    PJXGraphEdges,
    PJXGraphGroup,
    PJXGraphNode,
    PJXGraphNodes,
)


def grouped_graph() -> PJXGraph:
    group = PJXGraphGroup(
        id="group-batch",
        group_id="batch",
        x=20,
        y=40,
        width=320,
        height=200,
        title="Batch",
        in_port=True,
        out_ports=("done",),
        inner_ports=("start",),
        port_labels={"done": "Done", "start": "Start"},
        drop_hint="Drop a node here",
    )
    nodes = [
        PJXGraphNode(
            id="node-a",
            node_id="a",
            x=120,
            y=120,
            title="Fetch",
            in_port=True,
            group="batch",
        ),
        PJXGraphNode(
            id="node-b", node_id="b", x=480, y=100, title="Store", in_port=True
        ),
    ]
    return PJXGraph(
        id="flow",
        storage_key="flow",
        groups=group,
        nodes=PJXGraphNodes(
            id="flow-nodes",
            nodes_html=PJXGraphNodes.join(node.render() for node in nodes),
        ),
        edges=PJXGraphEdges(
            id="flow-edges",
            edges=[
                {"id": "batch-a", "from": "batch", "port": "start", "to": "a"},
                {"id": "batch-b", "from": "batch", "port": "done", "to": "b"},
            ],
        ),
    )
```

For several groups, pass their markup joined: `groups=PJXGraphNodes.join(g.render() for g in groups)`.

- **Membership is the app's.** It is stored data, never worked out from where a node is drawn.
  When the user drops a node into or out of a box, the engine fires
  `pjx:graph:group:before-enter` or `before-leave`, which the app may cancel, then `move`,
  `leave` and `enter`. It sets or removes the node's `data-pjx-graph-group-member` so the change
  shows at once, but stores nothing: the app persists the change and renders the node again with
  its new `group`. `pjx.graph.groups.setMember` makes the same change from code, with no drag.
- **Moving a group.** Drag it by its tab: its members move with it, and one `pjx:graph:move`
  lists the group and every member in `detail.moves`. The group lands on whole pixels, as a
  dropped node does, and each member moves by the same distance, so a member at a fractional
  position keeps its fraction. A focused group also moves with the arrow keys.
- **Outer and inner ports.** `out_ports` sit on the outer right edge, for edges that leave the
  group. `inner_ports` are drawn inside the box on its left and point right, for edges that run
  to the members. An edge names either kind by its key in `port`. `in_port` puts the in-port on
  the left edge, and a wire released anywhere on the tab lands on it.
- **Size.** A group grows by itself to hold its members; that growth fires nothing and stores
  nothing. The resize handle, Shift plus the arrow keys, and `pjx.graph.groups.fit` set a size,
  which is stored with a `storage_key`. See [Positions and persistence](#positions-and-persistence).

To keep membership, post it from the `enter` and `leave` events:

```js
const stage = document.getElementById("flow");

stage.addEventListener("pjx:graph:group:enter", (event) => {
  htmx.ajax("POST", "/flow/members", { values: event.detail, swap: "none" });
});

stage.addEventListener("pjx:graph:group:leave", (event) => {
  htmx.ajax("DELETE", "/flow/members", { values: event.detail, swap: "none" });
});
```

`detail` is `{node, group}`. The gestures, keys and growth rules are in
[Interaction](#interaction); every event and `pjx.graph.groups` call is in
[Events and JavaScript API](#events-and-javascript-api); the classes and attributes are in
[DOM contract](#dom-contract).

## A line drawn over its own end node

Edges lie under the nodes, so an edge that starts at a handle inside a node is hidden until it
leaves that node. An edge can ask to be drawn over one or both of its own end nodes:

```python
PJXGraphEdges(
    edges=[{"id": "e1", "from": "flow", "port": "step", "to": "table", "over": "from"}]
)
```

For a wire being dragged, the handle asks instead:

```html
<span class="pjx-graph__port" data-pjx-graph-port="out" data-port="step" data-over></span>
```

- Only the stretch inside that node's box is drawn above it. Every node stacked in front of the
  node, by `z-index` or by DOM order, still covers it.
- The stretch shows the edge's state, selection, focus and label. It takes no press.
- A group needs nothing: edges already paint over its box. An end folded into a collapsed group
  is drawn on the group as usual.

The engine puts an `<svg class="pjx-graph__edge-over" aria-hidden="true">` as the last child of
the node and draws copies of those edges into it. What follows from that:

- An asking edge is two elements: `.pjx-graph__edge[data-edge-id]` matches the one in the edge
  plane and its copy. Only the plane's is focusable and named.
- CSS of yours scoped under `.pjx-graph__edge-plane`, or on `.pjx-graph__edge:focus-visible`,
  does not reach the copy. Style the class itself, and `[data-pjx-graph-focus]` for focus.
- Content in the node with a positive `z-index` paints over the line. To put the line above it,
  give the node `isolation: isolate` and the copy layer a larger `z-index`.
- The layer becomes the node's `:last-child`.
- The copy carries the edge's label too. An app that takes the labels out of the edge plane
  and sets its own words hides the copied one with
  `.pjx-graph__edge-over .pjx-graph__edge-label { display: none }`.
- A node that clips or scrolls its own content (`overflow` other than `visible`) shows the line
  inside its padding box only, so a border leaves a gap that wide where the line leaves it.
- A custom property such as `--pjx-graph-edge-stroke` set on the node reaches the copy too.
- A transform of the node's that changes without a redraw, as on `:hover`, shifts the stretch
  until the next one.

## Bringing nodes into view

When something covers part of the canvas, such as a drawer, an app can move the view for as
long as it is there:

```js
const graph = pjx.graph.get(document.getElementById("pipeline"));
graph.reveal(["fetch", "store"], { free: { right: 420 }, pad: 28 });
graph.restoreView();
```

`free` is how many screen pixels are covered on each side (`top`, `right`, `bottom`, `left`;
each 0 when left out). `pad` is the room kept around the nodes inside what is left, 48 when
left out, as for `fit()`.

- Nodes already inside the uncovered part: nothing moves.
- Nodes that fit it at the present scale: the view slides by the least each axis needs.
- Nodes that do not: the view zooms out just enough and centres them. Without `k` it never
  zooms in. It never goes below `scale_min`; there they are centred.
- An id that is not a shown node of the stage is left out. With none left, or with no uncovered
  room, nothing moves and nothing is borrowed.

### At a scale of your own

`k` shows the nodes at that scale, in one move. `hold: true` keeps the way back while the
viewer pans and zooms:

```js
graph.reveal(["write"], { free: { right: 420 }, pad: 28, k: 1, hold: true });
```

- `k` is a number above 0, kept within `scale_min` and `scale_max`. Any other `k`, and a
  `hold` that is not `true` or `false`, throws.
- The middle of the nodes stays where it is on the screen while the scale changes, then the view
  slides by the least each axis needs.
- Nodes that do not fit at `k` are shown smaller and centred. Half a pixel over still counts
  as fitting, so nodes sized to the room get exactly `k`.
- A later `reveal()` without `k` works at the scale shown then.
- With `hold: true`, a pan or zoom meanwhile, through `fit()` and `zoomBy()` too, no longer
  ends the loan: `restoreView()` still returns the first view, and that stays the stored one.
  Once one `reveal()` asked for it, it lasts until `restoreView()` is called.

`restoreView()` returns the exact x, y and scale from before the first `reveal()`; on a canvas
that has changed size, the same point stays at the centre. A second `reveal()` changes what is
shown, not where it returns to. Without `hold`, if the viewer pans or zooms meanwhile, by hand,
by the zoom controls or through `fit()` or `zoomBy()`, the view is theirs and `restoreView()`
does nothing.
A press that moves the view by 4 px or less is a click, not a pan. A `reveal()` asked before
the stage is first framed, as on a page that loads with the drawer open, happens after that.
On a hidden stage that already has a stored view, `reveal()` does nothing: call it once shown.

Neither call writes the stored view, so a page closed meanwhile opens with the earlier one.
Redraws and resizes move nothing by themselves; call `reveal()` again if what covers the
canvas changes. The move takes about 200 ms, none with `prefers-reduced-motion`.

## Positions and persistence

A node shows at its server `data-x`/`data-y` unless the user dropped it somewhere else. With a
`storage_key`, the engine keeps one browser record under the localStorage key
`pjx-graph:<storage_key>`. It holds the last pan/zoom view, and each dropped node's position together
with the server position it was dragged from (its base): `{x, y, base: {x, y}}`. A resized group's
entry also holds its size: `{x, y, w, h, base: {x, y}}`. The base is still only the server
position, so a server change to `width`/`height` alone keeps the stored size, while a server move
discards position and size together. Moving a resized group by its tab keeps its stored size. An
entry without `w`/`h` is a plain drop. A group grown to hold its members is never stored: the
engine grows it again on each load.

- On mount, a stored view is restored (clamped to the current zoom range) instead of fitting.
- A stored drop holds as long as the server keeps sending that node's base position.
- Once the server sends a different position, the server wins and the stored drop is deleted. A
  later return to the old position does not bring it back.
- With an empty `storage_key`, nothing is stored. A drop lives only on the node element: it holds
  while that element stays in the page and the server does not move it. A swap that replaces the
  node (or its layer) puts it back at the server position, and a reload forgets it.

An app can arrange the nodes itself with `setPositions`. Each placed node is stored as a drop, so it
holds across reloads while the server keeps sending the same base, and a server move discards it.
It fires no `move`, since the app already knows what it asked for. To keep a viewer's own pan and
zoom, frame the app's layout only when the viewer has none:

```js
const graph = pjx.graph.get(document.getElementById('flow'));
graph.setPositions(layout);
if (!graph.hasSavedView()) graph.fit();
```

The engine never sends positions to the server. To persist them, listen for `pjx:graph:move` and post
each entry of `detail.moves` yourself: a group move lists the group and every member it carried.
A broken or full localStorage never breaks the stage; it just stops persisting.

## Updating the graph

Every update shape is a plain htmx swap of server-rendered markup. The engine watches its viewport
and reconciles after any swap in a layer, or a change to a node's `data-x`/`data-y` or an edge's
`data-from`, `data-to`, `data-port`, `data-to-port`, `data-state` or `data-label`: it places the nodes whose server
position changed and redraws every edge. No JavaScript call is needed. A swap that lands while the
user is dragging a node or a wire is applied when the drag ends, so nothing moves under the
pointer. The selection survives a swap as long as the selected id is still there. If that id disappears,
no `deselect` fires; the selection is kept and shows again if the id comes back.

### Reload the whole layer

Make a layer reactive by subclassing it into a `ReactiveComponent`, as in
[Making builtins reactive](../reactivity.md#making-builtins-reactive). Every mutation that dirties its
key re-renders the whole layer out-of-band.

```python
from typing import Annotated

from fastapi import Form

from pyjinhx import MutationKey, ReactiveComponent, mutates
from pyjinhx.builtins import PJXGraph, PJXGraphEdges, PJXGraphNode, PJXGraphNodes


class Keys(MutationKey):
    FLOW = "flow"


class FlowNodes(ReactiveComponent, PJXGraphNodes, react={Keys.FLOW}):
    @classmethod
    def load(cls) -> "FlowNodes":
        return cls(
            id="flow-nodes",
            nodes_html=cls.join(
                PJXGraphNode(
                    id=f"node-{n.id}", node_id=n.id, x=n.x, y=n.y, title=n.title
                ).render()
                for n in db.flow_nodes()
            ),
        )


class FlowEdges(ReactiveComponent, PJXGraphEdges, react={Keys.FLOW}):
    @classmethod
    def load(cls) -> "FlowEdges":
        return cls(id="flow-edges", edges=db.flow_edges())


@mutates(Keys.FLOW)
def connect(source: str, port: str, target: str) -> None:
    db.insert_edge(source, port, target)


@app.get("/flow")
def flow():
    return PJXGraph(id="flow", nodes=FlowNodes.load(), edges=FlowEdges.load())


@app.post("/flow/edges")
def add_edge(
    source: Annotated[str, Form(alias="from")],
    target: Annotated[str, Form(alias="to")],
    port: Annotated[str, Form()] = "",
):
    connect(source, port, target)
    return None
```

Both layers mount with stable ids (`flow-nodes`, `flow-edges`), so the reactive fan-out can find
them. `PJXGraphEdges` subclasses the same way `PJXGraphNodes` does. The trigger is the `wire`
listener from [Wiring the app](#wiring-the-app), or any htmx element:

```html
<button hx-post="/flow/edges" hx-vals='{"from": "a", "port": "next", "to": "b"}' hx-swap="none">
  Connect
</button>
```

The route returns `None`, so the response carries only the out-of-band legs: both layers, re-rendered
from `load()`. FastAPI's `Form` needs the `python-multipart` package.

### Swap one node out-of-band

To change one node without re-rendering the layer, return that node with `hx-swap-oob` next to the
route's primary response:

```python
from pyjinhx import render
from pyjinhx.builtins import PJXBadge, PJXGraphEdges, PJXGraphNode


@app.post("/flow/nodes/{node_id}/run")
def run_node(node_id: str):
    n = db.run(node_id)
    node = PJXGraphNode(
        id=f"node-{n.id}",
        node_id=n.id,
        x=n.x,
        y=n.y,
        title=n.title,
        summary=n.status,
        out_ports=("next",),
        extra_attrs={"hx-swap-oob": "true"},
    )
    return render(PJXBadge(id="run-status", label=f"Ran {n.title}")) + render(node)
```

```html
<button hx-post="/flow/nodes/a/run" hx-target="#run-status" hx-swap="outerHTML">Run</button>
<span id="run-status"></span>
```

The node needs a stable `id` (here `node-<node_id>`), the same on the page and in the response. The
swap is outerHTML-only: the whole node element is replaced. See
[ADR 0001](../decisions/0001-outerhtml-only-oob-swaps.md). To add or remove a node, swap the whole
`PJXGraphNodes` layer instead.

Adding or removing an edge works the same way: swap the whole `PJXGraphEdges` layer.

```python
@app.delete("/flow/edges/{edge_id}")
def delete_edge(edge_id: str):
    db.delete_edge(edge_id)
    return PJXGraphEdges(
        id="flow-edges", edges=db.flow_edges(), extra_attrs={"hx-swap-oob": "true"}
    )
```

```html
<button hx-delete="/flow/edges/a-b" hx-swap="none">Remove edge</button>
```

### Stream updates over SSE

To push changes the user did not ask for, stream out-of-band fragments over server-sent events. Load
the htmx 2 SSE extension yourself, since pyjinhx does not ship it:

```html
<script src="https://unpkg.com/htmx-ext-sse@2/sse.js"></script>
```

Wrap the graph in an element that connects to the stream, and give it a hidden sink that receives
each `graph` event. The sink's content is thrown away; the out-of-band fragments in it land on their
targets.

```html
<div hx-ext="sse" sse-connect="/graph/stream">
  <!-- the PJXGraph stage renders here -->
  <div hidden sse-swap="graph"></div>
</div>
```

```python
from fastapi.responses import StreamingResponse

from pyjinhx import render
from pyjinhx.builtins import PJXGraphEdges, PJXGraphNode


@app.get("/graph/stream")
async def graph_stream():
    async def events():
        async for change in db.flow_changes():
            fragments = [
                render(
                    PJXGraphNode(
                        id=f"node-{n.id}",
                        node_id=n.id,
                        x=n.x,
                        y=n.y,
                        title=n.title,
                        extra_attrs={"hx-swap-oob": "true"},
                    )
                )
                for n in change.nodes
            ]
            if change.edges_changed:
                fragments.append(
                    render(
                        PJXGraphEdges(
                            id="flow-edges",
                            edges=db.flow_edges(),
                            extra_attrs={"hx-swap-oob": "true"},
                        )
                    )
                )
            lines = "".join(fragments).splitlines()
            yield "event: graph\n" + "".join(f"data: {line}\n" for line in lines) + "\n"

    return StreamingResponse(events(), media_type="text/event-stream")
```

One event can update any number of nodes and the edge layer, since every fragment carries its own
`hx-swap-oob`. Each message is framed as SSE `data:` lines. See
[HTMX: Server-Sent Events and WebSockets](../integrations/htmx.md#server-sent-events-and-websockets)
and htmx's [SSE extension](https://htmx.org/extensions/sse/).

## Theming

The graph reads these `--pjx-graph-*` tokens, set on `:root` by default. Override them globally or
on one stage, as described in [Builtin conventions](builtin-conventions.md#theming).

| Area | Tokens |
|---|---|
| Stage | `--pjx-graph-bg`, `--pjx-graph-border`, `--pjx-graph-radius`, `--pjx-graph-grid-color`, `--pjx-graph-grid-size`, `--pjx-graph-min-height` |
| Edges | `--pjx-graph-edge-stroke`, `--pjx-graph-edge-width`, `--pjx-graph-edge-dash`, `--pjx-graph-edge-anchored-dash`, `--pjx-graph-edge-hit-width`, `--pjx-graph-edge-label-color`, `--pjx-graph-edge-label-size`, `--pjx-graph-wire-stroke`, `--pjx-graph-wire-dash` |
| Selection | `--pjx-graph-selected` |
| Focus | `--pjx-graph-edge-focus` (the stroke of a keyboard-focused edge), `--pjx-graph-edge-focus-width` |
| Nodes | `--pjx-graph-node-bg`, `--pjx-graph-node-border`, `--pjx-graph-node-radius`, `--pjx-graph-node-width`, `--pjx-graph-node-muted`, `--pjx-graph-port-size`, `--pjx-graph-port-bg` |
| Groups | `--pjx-graph-group-bg`, `--pjx-graph-group-border`, `--pjx-graph-group-radius`, `--pjx-graph-group-muted`, `--pjx-graph-group-tab-bg`, `--pjx-graph-group-resize-size`, `--pjx-graph-group-collapsed-w` (a node's width by default), `--pjx-graph-group-collapsed-h` |
| Controls | `--pjx-graph-controls-bg`, `--pjx-graph-controls-border`, `--pjx-graph-controls-radius`, `--pjx-graph-controls-color`, `--pjx-graph-controls-inset`, `--pjx-graph-controls-gap` |
| Panel | `--pjx-graph-panel-bg`, `--pjx-graph-panel-border`, `--pjx-graph-panel-radius`, `--pjx-graph-panel-color`, `--pjx-graph-panel-muted`, `--pjx-graph-panel-accent`, `--pjx-graph-panel-inset`, `--pjx-graph-panel-width`, `--pjx-graph-panel-gap`, `--pjx-graph-panel-padding`, `--pjx-graph-panel-marker-size`, `--pjx-graph-panel-title-size`, `--pjx-graph-panel-control-size`, `--pjx-graph-panel-duration` |

Each node also sets `--pjx-graph-node-color` from its `color` prop. `--pjx-graph-node-x` and
`--pjx-graph-node-y` hold its position; the engine writes them, so do not set them yourself.

The engine also writes, so do not set them yourself:

| Variable | Where | Holds |
|---|---|---|
| `--pjx-graph-zoom` | Group root, inline | The stage's current zoom factor as a plain number (for example `0.5`), written on each of the stage's groups on every pan or zoom, and on a group that arrives later at the next reconcile. A nested stage writes its own zoom on its own groups. It is never written on the stage root or on a node, and a group's body resets it, so nodes and the body's content do not inherit it. A stage without groups gets none. |
| `--pjx-graph-group-port-y` | Group root, inline | The distance of the group's ports below its top, written when the group first grows. Without it the ports sit at half the group's height. |
| `--pjx-graph-group-w`, `--pjx-graph-group-h` | Group root, inline | The box's width and height. The template writes the server size; the engine rewrites them for a stored size, a resize and a growth. |

A group's tab reads `--pjx-graph-zoom` from its group root: below 84% zoom it grows from its
bottom-left corner, by
`0.84 / zoom`, up to 1.75 times (1.4 at 60%, 1.75 at 48% and below), so its title stays readable.
Outside a mounted stage the tab is never scaled.

Edge states have no built-in colors: style `.pjx-graph__edge--<state>` in the app. The panel's open
animation honors `prefers-reduced-motion`.

## DOM contract

These classes, attributes, events and states are versioned API.

### Classes

| Class | Element |
|---|---|
| `.pjx-graph` | Stage root |
| `.pjx-graph__canvas` | The clipped, gridded surface that takes the gestures |
| `.pjx-graph__viewport` | The pan/zoom transform target |
| `.pjx-graph__edge-plane` | The SVG the engine draws edges into |
| `.pjx-graph__edge-over` | The layer inside an end node that an edge or a held wire is [drawn over](#a-line-drawn-over-its-own-end-node) |
| `.pjx-graph__nodes` | Node layer root |
| `.pjx-graph__node` | Node card root |
| `.pjx-graph__node-icon`, `.pjx-graph__node-body`, `.pjx-graph__node-eyebrow`, `.pjx-graph__node-title`, `.pjx-graph__node-summary`, `.pjx-graph__node-ports` | Node parts |
| `.pjx-graph__port`, `.pjx-graph__port--in`, `.pjx-graph__port--out` | Port handles |
| `.pjx-graph__group` | Group root (`<section>`) |
| `.pjx-graph__group-tab` | The group's title tab (`<header>`), its only drag handle |
| `.pjx-graph__group-icon`, `.pjx-graph__group-eyebrow`, `.pjx-graph__group-title`, `.pjx-graph__group-summary` | Tab parts |
| `.pjx-graph__group-collapse` | The collapse button (`<button>`) on the tab, present when `collapsible` |
| `.pjx-graph__group-body` | The box under the tab: `body` and the drop hint |
| `.pjx-graph__group-hint` | The drop hint `<p>` |
| `.pjx-graph__group-port-label` | A group port's label, inside its handle |
| `.pjx-graph__group-resize` | The resize handle (`<button>`), present when `resizable` |
| `.pjx-graph__edges` | Edge layer root (hidden) |
| `.pjx-graph__edge` | A drawn edge path |
| `.pjx-graph__edge-hit` | The wide, transparent click target under each edge |
| `.pjx-graph__edge-label` | An edge label (`<text>`) |
| `.pjx-graph__wire` | The dashed wire shown while dragging from an out-port |
| `.pjx-graph__controls`, `.pjx-graph__control` | Controls group and its buttons |
| `.pjx-graph__panel` | Side panel root (`<aside>`) |
| `.pjx-graph__panel-head`, `.pjx-graph__panel-control`, `.pjx-graph__panel-marker`, `.pjx-graph__panel-title`, `.pjx-graph__panel-badge`, `.pjx-graph__panel-content` | Panel parts |

### Attributes

| Attribute | On | Meaning |
|---|---|---|
| `data-pjx-graph` | Stage root | Marks a stage. The engine mounts every one. |
| `data-pjx-graph-storage-key` | Stage root | Present only with a `storage_key`. |
| `data-pjx-graph-scale-min`, `data-pjx-graph-scale-max` | Stage root | The zoom range. |
| `data-pjx-graph-edge-labels` | Stage root | Present only with `edge_labels="horizontal"`, set to `horizontal`. The engine reads it at each draw. |
| `data-pjx-graph-focusable-edges` | Stage root | Present only with `focusable_edges=True`. The engine reads it at each draw. The edge plane then has no `aria-hidden`. |
| `data-pjx-graph-ready` | Stage root | Set by the engine once mounted and its edges are drawn. |
| `data-node-id` | Node or group root | The node's or group's id. |
| `data-node-type` | Node root | The node's type. |
| `data-x`, `data-y` | Node or group root | The server position, in world pixels. |
| `data-pjx-graph-group` | Group root | Marks a group. |
| `data-pjx-graph-group-handle` | Group tab | The only place a group is dragged from. A wire released on it lands on the group's in-port. |
| `data-pjx-graph-no-select` | Any element inside a node or group | A click on or inside it, by pointer or keyboard, does not select the node. |
| `data-state` | Group root | The group's `state`. Present only when set. |
| `data-w`, `data-h` | Group root | The server size, in world pixels. |
| `data-min-w`, `data-min-h` | Group root | The smallest size the resize handle allows. |
| `data-pjx-graph-group-resize` | Resize handle | Marks a group's resize handle, a `<button>` present when `resizable`. |
| `data-pjx-graph-group-member` | Node root | The `group_id` of the node's group. Present only when set. |
| `aria-describedby` | Node root | Set by the engine on a member to its group title's id, unless the node already has its own. |
| `data-pjx-graph-group-drop` | Group root | Set by the engine while a held node's centre is where a release would enter this group. Display only. |
| `data-pjx-graph-port="in"` / `"out"` | Port handle | Port direction. |
| `data-port` | Port handle | The port key. An in-port's key is what `to_port` names. |
| `data-side` | Port handle | `top`, `right`, `bottom` or `left`: the side its edges leave or enter by. Defaults to `right` for out-ports and `left` for in-ports. |
| `data-kind` | Port handle | The kind of wire the port starts or accepts. Defaults to `""`. |
| `data-inner` | Port handle | Marks a group's inner out-port, drawn inside the box on the left. |
| `data-pjx-graph-edge` | Edge span | Marks one edge. |
| `data-edge-id`, `data-from`, `data-to`, `data-port`, `data-to-port`, `data-state`, `data-label` | Edge span | The edge's fields. Drawn paths repeat `data-edge-id`, and the visible path also `data-from`, `data-to`, `data-state`. |
| `data-aria-label` | Edge span | The edge's `aria_label`. Present only when set. |
| `data-over` | Edge span | The edge's `over`. Present only when set. |
| `data-over` | Out-port handle | Set by the app: a wire dragged from this handle is drawn over its node. |
| `data-pjx-graph-focus` | Copied edge path | Set by the engine on the copy of the keyboard-focused edge. |
| `tabindex="0"`, `role="button"`, `aria-label`, `aria-pressed` | Visible edge path | Written by the engine when the stage root has `data-pjx-graph-focusable-edges` and the edge id is not empty. `aria-label` is the span's `data-aria-label`, else its `data-label`, else `Edge from <from> to <to>`. `aria-pressed` is `"true"` while the edge is selected and `"false"` otherwise. |
| `aria-hidden="true"` | Hit path, edge label, wire | Written by the engine when the stage root has `data-pjx-graph-focusable-edges`, so only the visible path is announced. |
| `data-pjx-graph-wiring` | Stage root | Present while a wire is held, set to its kind. |
| `data-pjx-graph-controls` | Controls root | Marks the controls group. |
| `data-pjx-graph-zoom="in"` / `"out"`, `data-pjx-graph-fit` | Control button | What the button does. Any element in the canvas with these attributes works as a control. |
| `data-pjx-graph-panel` | Panel root | Marks the panel. Must be a direct child of the stage root. |
| `data-open="true"` / `"false"` | Panel root | Whether the panel shows. |
| `data-pjx-graph-panel-head`, `data-pjx-graph-panel-back`, `data-pjx-graph-panel-close`, `data-pjx-graph-panel-marker`, `data-pjx-graph-panel-title`, `data-pjx-graph-panel-badge`, `data-pjx-graph-panel-content` | Panel parts | Mark the panel's header, buttons and content region. |

### Events

All `pjx:graph:*` events and their `detail` are listed in [Event list](#event-list).

### State

| State | Meaning |
|---|---|
| `.pjx-graph__node--selected` | The selected node or group. |
| `.pjx-graph__edge--selected` | The selected edge's visible path. |
| `.pjx-graph__edge--<state>` | An edge whose `state` is `<state>`. |
| `[data-open]` on the panel | `"true"` while the panel shows. |
| `[hidden]` on the panel's back button | Present while there is no history to go back to. |
| `[data-pjx-graph-ready]` on the root | The stage is mounted and drawn. |
| `[data-pjx-graph-group-drop]` on a group | Present while a held node's centre is where a release would enter the group. |
| `[data-pjx-graph-group-collapsed]` on a group | Present while the group is collapsed. |
| `[data-pjx-graph-anchored]` on an edge's path | Present while the edge is drawn to a collapsed group in place of a hidden member. |
| `[data-state]` on a group | The group's `state`, for the app's CSS. |
| `[hidden]` on `.pjx-graph__group-hint` | Present except while the group carries `data-pjx-graph-group-drop`. |

## Credits

Panning and zooming are done by [d3](https://d3js.org), created by Mike Bostock and the d3
contributors. The graph builtins bundle a pinned subset of it, so the app loads no d3 of its own:

| Module | Version |
|---|---|
| [d3-selection](https://github.com/d3/d3-selection) | 3.0.0 |
| [d3-zoom](https://github.com/d3/d3-zoom) | 3.0.0 |
| [d3-dispatch](https://github.com/d3/d3-dispatch), [d3-drag](https://github.com/d3/d3-drag), [d3-interpolate](https://github.com/d3/d3-interpolate), [d3-color](https://github.com/d3/d3-color), [d3-transition](https://github.com/d3/d3-transition), [d3-timer](https://github.com/d3/d3-timer), [d3-ease](https://github.com/d3/d3-ease) | their dependencies, at the versions d3-zoom 3.0.0 pins |

d3 is released under the ISC licence, Copyright 2010-2022 Mike Bostock. The licence text is kept in
the header of the bundled `pjx_graph.js`. See
[ADR 0004](../decisions/0004-graph-reconcile-model.md#decision-bundle-a-pinned-d3-subset) for why d3
is bundled and how it is updated.
