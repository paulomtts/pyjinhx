# Public API Index

Every symbol exported from `pyjinhx` (`__all__`) is listed below with a one-line description and a link to detailed documentation.

These 18 symbols are the entire top-level public API. Everything else — `pyjinhx.rendering.session` (apart from the `request_scope` it defines, which `pyjinhx` re-exports), `pyjinhx.rendering.assets`, `pyjinhx.client`, `pyjinhx.dev`, `pyjinhx.components.base`, `pyjinhx.reactive.*` — is **internal**: importable, documented where it is genuinely useful, but outside `__all__` and free to change. If a page shows you one of those imports, it is telling you there is no public spelling yet.

The one other supported import path is the builtin UI kit, which has its own short public path:

```python
from pyjinhx.builtins import PJXCard  # never pyjinhx.builtins.pjx_card.pjx_card
```

The deeper machinery behind these symbols — the parser, finder, asset resolver, integration backend, cache/invalidation, and the Redis/SQLite backends — is documented under **API Reference → Internals**.

## Components & rendering

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `BaseComponent` | Pydantic base class for UI components with Jinja templates | [BaseComponent](../api/base-component.md) |
| `Slot` | Annotated type for a string/component/collection field rendered as raw markup | [BaseComponent](../api/base-component.md) |
| `Children` | Annotated type for the field that receives a tag's nested markup | [BaseComponent](../api/base-component.md) |
| `component()` | Reference an html-only template (no hand-written class) from Python | [BaseComponent](../api/base-component.md#component) |
| `ReactiveComponent` | Base class for dependency-aware reactive components (`react={...}` class keyword + `load()`) | [Reactive API](../api/reactive-api.md) |
| `render()` | Render a component to a finished HTML string | [Renderer](../api/renderer.md) |
| `RenderSession` | Per-render state: Jinja environment, asset accumulation, `on_rendered` hooks | [Renderer](../api/renderer.md) |

## App wiring

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `setup()` | Single-call process + optional FastAPI wiring | [Configuration](../api/config.md#setup) |
| `PjxContext` | Read-only, request-scoped view of session, dirtied keys, and cache state | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md) |
| `request_scope()` | Context manager that opens a per-request render scope and yields its `RenderSession` | [Component Registry](../api/registry.md#request_scope) |

## Reactive authoring

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `mutates()` | Decorator: invalidate cache and accumulate dirtied keys after mutation | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md#mutates) |
| `dirty()` | Imperatively dirty reactive keys without decorating a function | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md#dirty) |
| `MutationKey` | Base `StrEnum` for app-level reactive key constants | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md#mutationkey) |
| `reactive_key()` | Build a reactive key from a type and an instance-key value | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md) |
| `PjxKey` | Marker for `Annotated[..., PjxKey()]` fields stamped as `data-pjx-load` | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md#pjxkey) |
| `AppContext` | Subclassable base for an app's per-request context, injected into `load()` | [Mutations, Keys & PjxContext](../api/mutations-keys-context.md) |

## Configuration

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `PjxSettings` | Invalidation backend and reactive dev flags | [Configuration](../api/config.md#pjxsettings) |
| `AssetMode` | Enum: `INLINE`, `LINK`, `NONE` or `BUNDLE` | [Renderer](../api/renderer.md#assetmode) |

## Command line

Two modules run with `python -m` and are supported as commands, not imports. They read
`.pjx` files without importing your application.

| Command | Description | Documentation |
|---------|-------------|---------------|
| `python -m pyjinhx.stubgen` | Write or check the `.pyi` stub beside each `.pjx` document that holds a `{#python` block | [Command line tools](commands.md#python-m-pyjinhxstubgen) |
| `python -m pyjinhx.manifest` | Print the components, props, blocks and diagnostics under the paths as JSON, or the block grammar | [Command line tools](commands.md#python-m-pyjinhxmanifest) |

## Builtin graph components

Imported from `pyjinhx.builtins`. They are listed here because they carry a JavaScript API,
`window.pjx.graph`, see the
[Graph guide](../guide/graph.md#events-and-javascript-api).

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `PJXGraph` | The stage of a pan/zoom node graph: canvas, viewport, node and edge layers | [Graph](../guide/graph.md#pjxgraph) |
| `PJXGraphNodes` | The node layer of a `PJXGraph`: a stable container of node markup | [Graph](../guide/graph.md#pjxgraphnodes) |
| `PJXGraphNode` | One node card of a `PJXGraph`, absolutely positioned at `(x, y)` | [Graph](../guide/graph.md#pjxgraphnode) |
| `PJXGraphEdges` | The edge layer of a `PJXGraph`: one hidden `span` per edge | [Graph](../guide/graph.md#pjxgraphedges) |
| `PJXGraphGroup` | A node of a `PJXGraph` that contains nodes: a sized box under a title tab, with outer and inner out-ports | [Graph](../guide/graph.md#pjxgraphgroup) |
| `PJXGraphControls` | Zoom in, zoom out and fit buttons that float over a `PJXGraph` canvas | [Graph](../guide/graph.md#pjxgraphcontrols) |
| `PJXGraphSidePanel` | A floating card beside a `PJXGraph` canvas: header plus one content region | [Graph](../guide/graph.md#pjxgraphsidepanel) |

## Builtin roster picker components

Imported from `pyjinhx.builtins`. They are listed here because they carry a JavaScript API,
`window.pjx.rosterPicker`, see the
[Roster Picker guide](../guide/roster-picker.md#events-and-javascript-api).

| Symbol | Description | Documentation |
|--------|-------------|---------------|
| `PJXRosterItem` | One entry, shown as a chip or a result row; a frozen pydantic model, not a component | [Roster Picker](../guide/roster-picker.md#pjxrosteritem) |
| `PJXRosterPicker` | The picker: search box, results list, chips and their hidden inputs | [Roster Picker](../guide/roster-picker.md#pjxrosterpicker) |
| `PJXRosterResults` | One page of search results: what the app's search route returns | [Roster Picker](../guide/roster-picker.md#pjxrosterresults) |
| `PJXRosterChip` | One removable chip with its hidden input | [Roster Picker](../guide/roster-picker.md#pjxrosterchip) |

## Conceptual guides

For usage patterns and tutorials, see:

- [Usage tiers](../guide/usage-tiers.md) — bare components through full reactive wiring
- [Reactivity](../reactivity.md) — reactive components, OOB swaps, cache scopes
- [Integration Backend](../api/client-backend.md) — the adapter Protocol a framework backend implements, plus request-scoped load context
- [Asset Collection](../guide/assets.md) — delivery modes, dedup, static serving
- [Build an App](../getting-started/build-an-app.md) — end-to-end tutorial
- [FastAPI integration](../integrations/fastapi.md) — request scope, lifespan, headers
