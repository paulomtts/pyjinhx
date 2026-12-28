# Architecture Decision Records

Short records of decisions that shaped pyjinhx's design — what was decided, why,
and what alternatives were rejected. Written so the reasoning survives past the
conversation or PR that produced it.

Some of these are reconstructed after the fact from code + design discussion,
not written at the moment the decision was made. Reconstructed ADRs say so
explicitly in their **Status** line.

| ADR | Title |
|-----|-------|
| [0001](0001-outerhtml-only-oob-swaps.md) | outerHTML-only OOB swaps, no append/prepend modes |
| [0002](0002-cache-backend-architecture.md) | Two-tier cache with a pluggable cross-request backend |
| [0003](0003-builtin-css-ordering.md) | Builtin CSS always emits before application CSS |
| [0004](0004-graph-reconcile-model.md) | Graph engine reconciles on DOM mutation, not on a resync call |
| [0005](0005-roster-picker.md) | Roster picker is its own builtin family, fed by items |
| [0006](0006-server-rendered-svg-charts.md) | Charts are SVG drawn on the server, with no JavaScript |
| [0007](0007-default-theme.md) | Opt-in default theme with grouped `--pjx-*` tokens |
| [0008](0008-graph-port-kinds-and-wire-events.md) | Graph wire kinds live on ports; wires are steered by cancelable events |
| [0009](0009-a-component-is-a-pjx-document.md) | A component is a pjx document, optionally owned by a class |
| [0010](0010-graph-groups.md) | Graph groups are nodes that contain nodes; the app owns membership |
