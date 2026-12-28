# ADR 0010: Graph groups are nodes that contain nodes; the app owns membership

**Status:** Proposed, 2026-12-28. Unreleased.

## Context

The graph engine drew nodes and the edges between them, and nothing that holds
nodes. A canvas often needs a box around some of its nodes: one that moves with
them, can be resized, and can be wired into and out of like a node, with edges
that leave from inside it to the nodes it holds.

Which nodes belong in such a box is data the app keeps. The engine must stay
domain-blind: it cannot know what a box means, and it must not decide
membership from where a node happens to be drawn.

## Decision: a group is its own builtin, and a node of the stage

`PJXGraphGroup` is a separate builtin, not a variant of `PJXGraphNode`. Its root
carries `data-node-id`, `data-x` and `data-y`, so the engine selects, wires,
frames and stores it as it does a node. `data-pjx-graph-group` marks it as a
group, and `data-w`/`data-h` give its server size. Groups go in the stage's
`groups` slot, which is rendered first in the viewport, so a box paints beneath
the edges and nodes it holds. Its ports paint above the edges and under the
node layer, so a port that already has a connection still starts and takes a
wire.

## Decision: membership is app data, never geometry

A node names its group with `group`, written as `data-pjx-graph-group-member`.
When a node is dropped with its centre inside a box it does not belong to, the
engine fires the cancelable `pjx:graph:group:before-enter`; when a member is
dropped with its centre outside its box, `pjx:graph:group:before-leave`. A
cancel puts the node back where the drag began and reports nothing. Otherwise
`move` fires, then `leave`, then `enter`. The engine sets or removes the
attribute so the change shows at once, and stores nothing; the app stores
membership and renders the node again. `pjx.graph.groups.setMember` fires the
same events, with no `move`, for a change made without a drag. Where boxes
overlap, the node's own group wins, then the group painted on top.

## Decision: dragging a group by its tab carries its members

The tab (`data-pjx-graph-group-handle`) is the only place a group is dragged
from, so the rest of the box stays free for its members. The group lands on
whole pixels, as a dragged node does, and every member moves by the same
distance, so a member keeps its place in the box. One `pjx:graph:move` reports them
all in `moves`, an array of `{id, x, y}`; its top-level `id`, `x` and `y` are the
first entry, so a listener written for a single node still works. A carried
member is never judged for enter or leave. An arrow key on a focused group moves
it the same way.

## Decision: growth to hold members only paints

On mount and on every reconcile, a group whose box would cut off a member grows,
on any side, to hold it. It never shrinks by itself. Growth fires no event and
stores nothing, so each load grows it again from the same inputs. When a group
first grows, its ports keep their distance from its top through
`--pjx-graph-group-port-y`, so connections stay where they were. Only the resize
handle, Shift plus an arrow key, and `pjx.graph.groups.fit` store a size, as
`{x, y, w, h, base}` in the stage's record; a server move discards the stored
position and size together.

## Decision: outer and inner ports

`out_ports` sit on the outer right edge, for edges that leave the group.
`inner_ports` are drawn inside the box on its left, marked `data-inner` with
`data-side="right"`, so their edges run right, to the members. Keys are unique
across both tuples, because the engine finds a port by its key alone. A wire
released on a group's tab lands on the group's in-port, so the small handle is
not the only target.

## Decision: a group is keyboard-operable; nodes still are not

A group root has `tabindex="0"`. The arrow keys move a focused group 10 world
pixels a press, 1 with Alt held; Shift plus the arrow keys resize it, within the
same bounds as the handle. Each member carries `aria-describedby` set to its
group's title, so a screen reader says which group it is in. Plain nodes stay
pointer-only, as before.

## Decision: collapse hides the members and anchors their edges on the box

`collapsible=True` puts a button on the tab. Pressing it, or calling
`pjx.graph.groups.collapse`, shows the box at about a node's size where it was,
hides its members, draws each edge that touched a hidden member to the box's
border, dashed, and drops the edges between two members. Collapse is CSS on the
group plus `hidden` on the members, so expanding has nothing painted to put
back. Each change fires `pjx:graph:group:collapse`; the button does not select
the group. With a `storage_key` the collapsed ids are stored under `collapsed`.
A group that shows with no button holds a collapse only while it is the element
a call collapsed, so a group the server renders without `collapsible` is never
left collapsed with no way to expand it.

## Alternatives considered

- **Membership derived from geometry on every drop.** Rejected: the app could
  not veto or persist it, and a layout where boxes overlap would change data.
- **Groups as a flag on `PJXGraphNode`.** Rejected: one component with two DOM
  shapes and two prop sets.
- **The engine moving member nodes into a group container element.** Rejected:
  it breaks the reconcile-by-attribute model of ADR 0004 and moves the elements
  that swaps target.
- **Storing grown sizes.** Rejected: a stored size would outlive the members
  that caused it.

## Consequences

- `pjx:graph:move` gains `moves`. A listener that reads only `id`, `x` and `y`
  is unaffected, but sees only the first element of a group move.
- A resized group's stored entry holds `w` and `h` beside `x`, `y` and `base`;
  an entry without them is a plain drop.
- The app must persist membership on `group:enter` and `group:leave`; the
  attribute the engine sets is display only, and a reload shows what the
  server renders.
- Members are not nested inside their group in the DOM, so CSS selects them by
  `[data-pjx-graph-group-member="<group_id>"]`, not by descent.
- A stage without groups renders and behaves as before.

## Related

- [ADR 0004](0004-graph-reconcile-model.md): the reconcile model groups plug
  into.
- [ADR 0008](0008-graph-port-kinds-and-wire-events.md): port sides, which inner
  ports use, and the cancelable-event pattern the group events follow.
- [Graph guide](../guide/graph.md#groups): groups, and the
  [`PJXGraphGroup` props](../guide/graph.md#pjxgraphgroup).
