# Changelog

## 1.27.0 — Reveal at a scale, and hold the way back (2027-01-02)

### Added
- `graph.reveal()` takes `k`, the scale to show the nodes at, and `hold: true`, with which a
  pan or zoom meanwhile no longer ends the way back: `restoreView()` still gives the first
  view. See [At a scale of your own](docs/guide/graph.md#at-a-scale-of-your-own).

## 1.26.0 — Bring nodes into view and back (2027-01-01)

### Added
- `graph.reveal(ids, {free, pad})` shows given nodes in the part of the canvas nothing covers,
  sliding at the present scale when they fit and zooming out only when they cannot, and
  `graph.restoreView()` gives the earlier view back. Neither is stored, and a view the
  viewer moved meanwhile is left alone. See
  [Bringing nodes into view](docs/guide/graph.md#bringing-nodes-into-view).

## 1.25.0 — A graph line over its own end node (2027-01-01)

### Added
- A graph edge can be drawn over its own end node: `over` in `PJXGraphEdges` (`"from"`,
  `"to"` or `"both"`), written on the edge span as `data-over`. Only the stretch inside that
  node is drawn above it, still under every node stacked in front, and it takes no press. A
  wire dragged from an out-port carrying `data-over` does the same. A graph that does not
  ask draws as before. See
  [A line drawn over its own end node](docs/guide/graph.md#a-line-drawn-over-its-own-end-node).

## 1.24.0 — Graph keyboard edges and icons (2026-12-29)

### Added
- `PJXGraph(edge_labels="horizontal")` draws each edge label upright, centred on the middle
  of its curve, and the stage root carries `data-pjx-graph-edge-labels="horizontal"`. The
  default `"path"` writes each label along its curve. Any other value raises a
  `pydantic.ValidationError`.
- `PJXGraph(focusable_edges=True)`: the stage root carries `data-pjx-graph-focusable-edges`
  and the edge plane has no `aria-hidden`. Each drawn edge with a non-empty id is a tab stop
  with `role="button"`, an `aria-label` and an `aria-pressed` that follows the selection.
  The name is the edge's `aria_label`, else its `label`, else `Edge from <from> to <to>`.
  Enter or Space selects the focused edge as a click does, and fires
  `pjx:graph:before-select-edge` and `pjx:graph:select-edge`. Focus stays on the edge
  across a redraw. The arrow keys and Escape are left alone. The default is `False`.
- `PJXGraphEdges` edges take an `aria_label` key, written on the edge span as
  `data-aria-label` only when set.
- A keyboard-focused edge shows a focus stroke (`.pjx-graph__edge:focus-visible`), themed
  by `--pjx-graph-edge-focus` (default `var(--pjx-color-border-focus, #3f3f46)`) and
  `--pjx-graph-edge-focus-width` (default `3px`).
- `PJXGraphControls(zoom_in_icon=..., zoom_out_icon=..., fit_icon=..., extra=...)` and
  `PJXGraphSidePanel(back_icon=..., close_icon=...)`, all raw HTML (`Slot`). A non-empty
  icon replaces its button's label text; the label stays the button's `aria-label`.
  `extra` renders after the fit button, inside the controls group.
- `data-pjx-graph-no-select` on any element inside a node or group: a click on or inside it
  does not select the node.
- The `pjx:graph:redraw` event (detail `null`) fires every time the edges are drawn, drags,
  resizes and `setPositions` included. It does not fire when drawing throws.
- `window.pjx.graph` instances get `selectEdge(id)`, `setPositions(positions)` and
  `hasSavedView()`.

### Changed
- `pjx.rosterPicker.clear()` also empties the search box and the result rows and closes the
  list, on a picker with no chips too. A search still waiting is never sent, and the answer
  to one in flight is ignored. Focus on a result row moves to the search box.
  Before, the rows of an earlier search could show again after the candidates had changed.
  An app that counted on the typed text staying sees it go.
- `pjx:graph:deselect` carried `detail: null`. It now carries `{reason}`: `"background"`
  when a click on the stage background cleared the selection, `"api"` when the instance's
  `deselect()` did. `deselect()` ignores any argument. A listener that tests
  `event.detail === null`, or treats a falsy `detail` as "deselected", must read
  `event.detail.reason` instead.

An app that uses none of the new props, attributes, events or calls sees only the Changed
items. See [the Graph guide](docs/guide/graph.md): [PJXGraph](docs/guide/graph.md#pjxgraph),
[Interaction](docs/guide/graph.md#interaction),
[Event list](docs/guide/graph.md#event-list),
[`window.pjx.graph`](docs/guide/graph.md#windowpjxgraph),
[Positions and persistence](docs/guide/graph.md#positions-and-persistence) and
[Theming](docs/guide/graph.md#theming); and [PJXGraph](docs/components.md#pjxgraph).

## 1.23.0 — Typed confirms and control APIs (2026-12-29)

### Added
- `request_scope` is exported from `pyjinhx`: `from pyjinhx import request_scope`.
- Typed confirmation: `data-pjx-confirm-type="<text>"` on an `hx-confirm` element (the
  requesting element or the one it inherits `hx-confirm` from) or a
  `<form data-confirm="…">`, or `type` in `pjx.confirm()`, asks the user to type that text.
  OK stays disabled until the box holds exactly that text. `PJXConfirmDialog(type_label=...)`
  sets the box's label; every `{text}` in it is replaced by the text to type. The root
  carries `data-pjx-type-label` only when `type_label` is not the default. New classes
  `pjx-confirm-dialog__type`, `pjx-confirm-dialog__type-label` and
  `pjx-confirm-dialog__type-input`. A swapped-in replacement that asks for another text
  counts as stale and is not sent.
- `PJXTooltip(hoverable=True)`: the root and the tip carry `data-pjx-tooltip-hoverable`,
  and the pointer can cross the `--pjx-tooltip-gap` onto a shown tip without hiding it.
- `window.pjx.select`: `pjx.select.get` reads a select's value; `pjx.select.set` selects
  values and fires one `input` and one `change`; `pjx.select.open` and `pjx.select.close`
  open and close the panel and leave focus alone unless it was in the panel.
- `window.pjx.rosterPicker`: `pjx.rosterPicker.focus` focuses the search box without
  opening the list; `pjx.rosterPicker.clear` removes every chip and fires
  `pjx:roster-picker:change` once.
- The `pjx:close` event closes each `PJXModal` and `PJXDrawer` named in `detail.ids`, with
  reason `"api"`. Send it from the server as
  `HX-Trigger-After-Settle: {"pjx:close": {"ids": [...]}}`.
- Two dev-mode warnings with `reactive_dev=True`: a `<PascalCase/>` tag that renders as
  text although a template exists for it, and a `react=` region rendered with a minted
  `pjx-<n>` id.

### Fixed
- `PJXConfirmDialog` ignores the late `close` event of the previous confirm.
- `PJXFormField(for_id=...)` labels a `PJXChipInput` through its `{id}-field` text field.
- The render-cache key holds the fields of a held component's own class, not only those
  of the field's declared type. A component whose props cannot be serialised, or whose
  held components form a cycle, renders live and is not cached.

### Changed
- `state_hash()` also covers the fields and class of a held component. A change inside a
  held component with an explicit `id`, or a swap to another class, now changes the hash,
  where the region was not sent again before. A held component nobody gave an `id` still
  changes the hash on every build, so its region is still sent on every fan-out. The hash
  of a region that holds components, or a model subclass in a base-typed field, changes
  once on upgrade, so that region is sent again
  once. A field that cannot be serialised to JSON, or a cycle of held components, gives a
  random digest, so the region is sent again.
- Builtins give their inner controls ids derived from the root `id`: `{id}-trigger` and
  `{id}-filter` on `PJXSelect`, `{id}-option-{n}` on the `PJXSegmentedControl` radios,
  `{id}-input` on `PJXToggleSwitch`, `{id}-field` on `PJXChipInput`, and `{id}-input` on
  the `PJXRosterPicker` search box. After a toggle or select replaces itself, htmx's focus
  restore puts focus on the new control instead of leaving it on the page. An element of
  your own with one of these ids is then a duplicate: a `PJXFormField(id="size-options-field")`
  clashes with the `{id}-field` of a `PJXChipInput(id="size-options")`.
- `PJXRosterPicker`: htmx's focus restore after a swap leaves the list closed, the search
  box keeps focus across swaps, and focus moves to the search box after a chip is removed.
- The library now styles `.pjx-confirm-dialog__type`, `.pjx-confirm-dialog__type-label` and
  `.pjx-confirm-dialog__type-input`. An app that already styles an element of its own under
  those names should check it: component CSS is emitted after a page stylesheet linked in
  `<head>`, so at equal specificity the library's rule wins.
- `PJXSelect` puts `data-placeholder` on every root, not only on `multiple` ones, unless
  `extra_attrs` passes one (in any letter case): yours is then the only one, also on a
  `multiple` select.
- `PJXNotification` and `PJXToastHost` pause the auto-dismiss while the pointer moves over
  the item or it holds focus, then resume with the time that was left. An item that shows
  up under a pointer that does not move counts down as usual.

An app that uses none of the new props, attributes, events or calls sees only the Changed
items, and with `reactive_dev=True` the two new warnings. See
[PJXConfirmDialog](docs/components.md#pjxconfirmdialog),
[PJXTooltip](docs/components.md#pjxtooltip), [PJXSelect](docs/components.md#pjxselect),
[`window.pjx.rosterPicker`](docs/guide/roster-picker.md#windowpjxrosterpicker) and
[Development mode](docs/reactivity.md#development-mode).

## 1.22.0 — Graph groups (2026-12-28)

### Added
- `PJXGraphGroup`: a node of a `PJXGraph` that contains nodes — a sized box under a title
  tab. It takes outer `out_ports`, `inner_ports` drawn inside the box on the left, `in_port`,
  `port_labels`, `drop_hint`, `resizable`, `min_width`/`min_height`, `color` and `state`.
  Stylesheet `pjx_graph_group.css`.
- `PJXGraph(groups=...)`: a slot rendered first in the viewport, under the edges and the nodes.
- `PJXGraphNode(group=...)`: names the `group_id` of the group the node belongs to, rendered
  as `data-pjx-graph-group-member`. The engine sets the node's `aria-describedby` to the
  group's title.
- Interaction: drag a group by its tab to move it with its members; resize it by the handle
  or Shift plus the arrow keys; move a focused group with the arrow keys. A group grows to
  hold its members. A wire released on a group's tab lands on its in-port. `fit()` frames
  groups as well as nodes.
- `PJXGraphGroup(collapsible=True)`: a button on the tab hides the members and shrinks the
  group to a node's size; edges to its members end on the group. With a `storage_key` a
  collapsed group stays collapsed after a reload.
- Events: `pjx:graph:group:before-enter`, `pjx:graph:group:enter`,
  `pjx:graph:group:before-leave`, `pjx:graph:group:leave`, `pjx:graph:group:resize` and
  `pjx:graph:group:collapse`.
  `pjx:graph:move` gains `detail.moves`, every element the move carried.
- `window.pjx.graph.groups`: `setMember`, `members`, `bounds`, `fit` and `collapse`.
- `--pjx-graph-zoom` on each group root: the stage's current zoom factor, which the group's
  tab scales with. It is written on the groups only, never on the stage root or a node.

In a stage that holds a group, its own or a nested stage's, the node layer (`.pjx-graph__nodes`) has `z-index: 2`, so the
group's ports paint above the edges and still under the nodes.

A stage without groups renders and behaves as before, except that `pjx:graph:move` gains
`detail.moves`. See
[Groups](docs/guide/graph.md#groups) in the Graph guide.

## 1.21.1 — Portals, swaps and tooltips (2026-12-28)

### Fixed
- `PJXPopover(portal=True)` and `PJXDropdown(portal=True)` open the panel next to its
  trigger instead of at the page's bottom-left corner, often off screen.
  `PJXDropdown(align="end")` lines up with the trigger's end edge.
- `portal=True` on `PJXPopover`, `PJXDropdown`, `PJXSelect`, `PJXRosterPicker` and
  `PJXTooltip` works inside an open `PJXModal` or `PJXDrawer`: the floating part moves
  into the dialog and paints on top of it instead of behind it, also when the dialog has
  its own `transform`, `translate`, `filter` or `contain`. The popover, dropdown, select
  and roster panels can be used there by mouse and keyboard; a tooltip tip still ignores
  the pointer. Escape that closes a popover panel in a dialog no longer also closes that
  dialog.
- `PJXLazyLoad` swaps only itself: an ancestor's `hx-target` no longer makes it replace
  the whole container.
- `PJXSelect`'s search box has an accessible name.
- `PJXSelect(portal=True)`: focus inside the select stays there when it moves on open and
  close, so inside a modal the first Escape closes only its panel. Picking an option of a
  single select puts focus on its trigger, portalled or not, unless a `change` handler
  has moved it elsewhere. A portalled select
  whose place an htmx swap replaced while it was open is removed when it closes, instead
  of staying on the page.
- `PJXTabGroup` selects a tab again after an htmx swap replaces tabs inside it, instead of
  leaving every panel hidden.
- `PJXTooltip`: Escape hides the open tip (inside a modal, without closing the dialog).
- `PJXConfirmDialog`: a swap that replaced the button while the dialog was open no longer
  drops the confirmed request without a word. The element with the same id sends it when
  it would send the same request (verb, URL, values, question, the `hx-*` attributes and
  `hx-on*` handlers that change what is sent or where the answer goes) and is not
  disabled. A request made with `htmx.ajax()` options of its own is not sent again, and
  neither is one from an element without an id: `pjx:confirm:stale` fires instead.

### Added
- `PJXSelect(filter_placeholder="Search…")`: the search box's placeholder and accessible
  name.
- `pjx:confirm:stale`: fired when a confirmed request is not sent, because its element is
  gone and no enabled element with the same id would send the same request (an element
  without an id never has one), or the request carried `htmx.ajax()` options of its own.

### Changed
- Inside an open modal dialog, a portalled panel, select, list or tooltip is moved into
  that dialog, not `document.body`. A portalled popover panel gets inline
  `position: fixed`, `left` and `top`.
- `PJXModal` slides in and out without a transform, and no longer scales. An app that
  positions the dialog with its own `top` sees a longer slide.
- A `PJXLazyLoad` that relied on an inherited `hx-target` passes it in `extra_attrs`.
- An open `PJXSelect(portal=True)` leaves the layout, as in 1.21.0: the content around it
  closes up while it is open, and a centred modal holding it can shift slightly.

## 1.21.0 — Named tooltip triggers (2026-12-20)

### Added
- `PJXTooltipTrigger(label=...)`: names the trigger for assistive tech. The trigger is the
  element that takes keyboard focus, so an icon-only trigger had no accessible name even
  when the `PJXIcon` inside had a `label`. With a label the trigger renders `role="img"`
  and `aria-label`, and its content goes inside a
  `<span class="pjx-tooltip__trigger-content" aria-hidden="true">` wrapper, so a labelled
  icon inside is not announced a second time. An `aria-label`, `aria-labelledby` or `role`
  in `extra_attrs` wins, in any letter case. A trigger without a label renders the same markup as before.

### Fixed
- Docs: every builtin has `extra_attrs` (the conventions guide said `PJXIcon` and
  `PJXAccordion` did not), and builtins that need an accessible name have a prop for it
  (the guide said names need no dedicated prop).
- Docs: builtins do not take undeclared attributes inline on a tag. The conventions guide
  and the `PJXButton`, `PJXModal` and `PJXDrawer` docs said `<PJXButton aria-label="...">`
  passes through to the root; it raises a `ValidationError`, as it has since v2. The
  examples now use `extra_attrs`.

## 1.20.0 — Icon labels without a native tooltip (2026-12-20)

### Added
- `PJXIcon(native_tooltip=True)`: put the label in an SVG `<title>`, so the browser shows
  it as a native tooltip on hover. It has no effect without a `label`.

### Changed (breaking): PJXIcon label markup
- `PJXIcon(label=...)` renders `role="img"` and `aria-label` on the `<svg>` and no longer
  renders an SVG `<title>`, so a labelled icon inside a `PJXTooltipTrigger` no longer shows
  a second, native tooltip. A labelled icon outside a tooltip no longer shows a native
  hover hint; pass `native_tooltip=True` to get it back. CSS, JavaScript or tests that
  select the icon's `svg title` no longer find it.

## 1.19.0 — Bundle asset delivery (2026-12-10)

### Added
- Bundle mode: `PjxSettings(assets="bundle")`, or `PJX_ASSETS=bundle`. When pyjinhx is
  configured it builds the runtime and every registered component's CSS and JS, inline
  `{#css#}`/`{#js#}` blocks included, into one JS and one CSS file. JS runs htmx, `pjx.js`
  and the loading artifacts first, then builtin and app component JS; CSS puts the theme
  and `pjx-style` first, then builtin CSS before app CSS. `bundle_js_before`,
  `bundle_js_after`, `bundle_css_before` and `bundle_css_after` add your own files ahead of
  or behind that. The FastAPI adapter serves each file at
  `/_pjx/bundle.<digest>.<js|css>`, immutable for a year and gzipped when the client
  accepts it, and answers `404` for any other digest. A cold page links the two files in
  place of the inlined runtime and component assets: the CSS, and a preload of the JS, at
  the end of the page's `<head>` (ahead of the markup when it has none), so a first visit
  does not paint unstyled, and the script after the markup; fragments, OOB swaps and the reactive
  delta carry no asset. A bundled page runs under `script-src 'self'`. See
  [Bundle mode](docs/guide/assets.md#bundle-mode) and the
  [migration guide](docs/migration.md).
- Both bundles are minified before they are hashed and gzipped, by a conservative
  pure-Python minifier that removes comments and whitespace only (no Node toolchain, no
  new dependency). `bundle_minify=False`, or `PJX_BUNDLE_MINIFY=0`, leaves each part as
  written after a comment naming its file. See
  [Bundle mode](docs/guide/assets.md#bundle-mode).
- `AssetMode.BUNDLE`, the per-session mode that setting selects.

### Fixed
- An inline asset is sent once per response. A cold page carries no `X-PJX-Assets`
  header, so every asset its render inlined was sent again as an OOB fragment below it,
  and each component script ran twice; a component returned as an htmx fragment carried
  its assets twice the same way. Inline scripts now carry `data-pjx-asset` like inline
  styles, so the client reports them and a later delta does not send them again.
- A route declared with `@app.get(...)` before `setup()` answers again. Adapting it rebuilt
  the route's ASGI app with Starlette's `request_response`, which does not open the
  per-request exit stack FastAPI's dependency solving needs, so every request failed with
  `fastapi_inner_astack not found`. On FastAPI 0.137 to 0.139 a synchronous handler also
  had its adapted async wrapper run in the threadpool and returned a coroutine. Routers
  were unaffected.
- Migration guide `load()` examples narrow the optional `ctx` before using it, so they type-check.

## 1.18.0 — Role-based package layout (2026-11-26)

### Changed
- Internal modules moved into role-based packages: `pyjinhx.document` (`scanner`,
  `template_blocks`), `pyjinhx.components` (`base`, `classless`, `discovery`,
  `importer`, `props_header`) and `pyjinhx.rendering` (`pipeline`, `session`,
  `render_cache`, `assets`, `segments`, `root_attrs`, `registry`,
  `template_context`); `responses` joined `pyjinhx.integrations`. The public API
  (`pyjinhx.__all__`, `pyjinhx.builtins`) is unchanged, and so are
  `python -m pyjinhx.manifest` and `python -m pyjinhx.stubgen`. Breaking for deep
  imports of the old paths, which now raise `ImportError`; the
  [migration guide](docs/migration.md) has the old-to-new table. A persistent
  render-cache directory written by an earlier version holds entries pickled under
  the old module names: they read as misses with one warning until rewritten, so
  clear the directory when upgrading.
- Builtins are flat: `pyjinhx/builtins/ui/<name>/` is now `pyjinhx/builtins/<name>/`.
  Breaking: deep imports from `pyjinhx.builtins.ui.<name>` no longer exist; import
  from `pyjinhx.builtins`. See the [migration guide](docs/migration.md).
- Builtin asset URLs and paths drop the `ui/` segment (for example
  `.../builtins/pjx_button/pjx_button.<hash>.css`). Apps that use `resolver_with_hash`
  or `all_assets()` bundling, copy static files, mount routes or pin a CSP by path
  need to update them.

## 1.17.0 — Fewer files per component (2026-11-26)

### Added
- A component is a pjx document, optionally owned by a class. The document
  (markup plus `{#def#}`, `{#css#}`, `{#js#}` and `{#python#}` blocks) lives in a
  `.pjx` file or in a class's `template = r"""..."""`, and means the same in both.
  See [One model, four shapes](docs/guide/components.md#one-model-four-shapes) and
  [ADR 0009](docs/decisions/0009-a-component-is-a-pjx-document.md).
- Shape P: a `.pjx` may hold its class in a `{#python ... #}` block. `import pyjinhx`
  installs a finder at the end of `sys.meta_path`, so `from app.ui.card import Card`
  works where `Card` lives in `card.pjx`; the markup belongs to the class named for the
  file, and line numbers in tracebacks and errors are the file's. `setup()` imports every
  such document under `components_root`. An edit to a block is not applied without a
  restart, and a warning says so. See
  [Shape P](docs/guide/components.md#shape-p-the-class-in-the-pjx).
- `python -m pyjinhx.stubgen [--check] [paths]` writes a line-preserving `card.pyi`
  beside each block document so type-checkers see the class.
- `python -m pyjinhx.manifest` prints the components, props, blocks and diagnostics
  under the paths as JSON (or for one unsaved buffer with `--stdin`), and `--grammar`
  prints the versioned block grammar, with a conformance corpus in
  `tests/fixtures/block_grammar/`. Neither imports application code. See the
  [command reference](docs/reference/commands.md).
- Inline styles and scripts. A template may carry `{#css ... #}` and
  `{#js ... #}` blocks, so a component needs no sibling `.css`/`.js` file. The
  keyword ends its line and the body starts on the next, so a one-line comment
  such as `{#js hack #}` stays prose. The blocks are Jinja comments, so they never render, and their bodies ship through
  the same asset pipeline as sibling files, sibling first. Two blocks of one
  kind raise `TemplateSyntaxError`; `AssetMode.LINK` refuses a block. See
  [Inline styles and scripts](docs/guide/components.md#inline-styles-and-scripts).
- Inline class templates. A class may hold its template as one plain string
  literal in `template`; it beats an adjacent `.pjx`, is inherited, keeps `.py`
  line numbers in errors, and reloads without re-importing. `*.py`-watching dev
  servers restart on an edit to it.
- A wider `{#def#}` vocabulary: `Literal`, `list`/`dict` generics, real unions,
  `Slot`, `ExtraAttrs`, `AttrValue`; `id: str` (required) turns `auto_id` off;
  dotted names are import paths for types, constant defaults and `pkg.mod.make()`
  default factories, imported when the class is built. The header may sit
  anywhere in the document.
- Header-only templates answer their tags without `component()`. Two or more
  same-named headed templates raise `LookupError` naming the paths; headerless
  namesakes do not count. Orphans are taken when the registry is built.
- `scripts/fold_components.py` (`assets`, `template`, `declass`, `pyblock`): dry-run by
  default, `--write` to apply.

### Changed
- A line that is only `{#python` in column 0 now makes any `.pjx` a document:
  `setup()` imports it and runs its block, so an example written that way fails with
  "no component class is named for ...". Indent it or wrap it in `{% raw %}`; prose such
  as `{# python helpers #}` stays a comment. `setup()` does not import plain `.py`
  subclasses of a document's class; something must import them. A `.py` component whose
  `.pjx` has a block fails at class creation, since the class is expected to live in the
  `.pjx`. A `{#def#}` header beside a block is refused.
- `setup()` imports application code when a `.pjx` under `components_root` holds a block.
  Call it after the names those blocks import exist.
- A `.pjx` with a `{#def#}` header and no class now renders as a component for its
  `<Tag/>` instead of passing through as markup. Header annotations that used to
  fall back to `Any` (unions, generics, `Literal`) now validate as written.
  `template` is reserved as a class attribute. See the
  [migration notes](docs/migration.md).
- A `{#def#}`, `{#css#}` or `{#js#}` block alone on its line no longer leaves a
  blank line in the output, so a headed template no longer renders a leading
  newline. Line numbers in errors are unchanged.

### Fixed
- An OOB `<style>`/`<script>` aimed at `<head>` no longer leaves its CSS/JS
  behind as loose text nodes in `<head>`; `pjx.js` cancels that swap and adds
  the real asset itself.
- Head assets (CSS and JS) carried by a response are no longer dropped when
  another swap detached the requesting element and its whole ancestor chain
  before the response arrived. `pjx.js` now applies them from the request's
  own `load` event instead of `htmx:afterRequest`, which htmx fires on the
  requester or its nearest attached ancestor.
- Startup is no longer quadratic for many `template = r"""..."""` classes in one module.


## 1.16.0 — Graph ports and wire events (2026-11-21)

### Added
- Keyed in-ports and port sides. A `PJXGraphEdges` edge may name the in-port
  it enters (`to_port`), and `inAnchor(id, port)` takes an optional in-port
  key. Port handles may carry `data-side` (`top`, `right`, `bottom`, `left`):
  the curve leaves and enters perpendicular to each port's side. See
  [Port kinds and sides](docs/guide/graph.md#port-kinds-and-sides).
- Port kinds. A port handle may carry `data-kind`; a wire has the kind of the
  out-port it starts from and lands only on in-ports of that kind.
- Wire events: `pjx:graph:wire-start` (cancelable, once the press passes the
  slop), `pjx:graph:before-wire` (cancelable, on a landing) and
  `pjx:graph:wire-end` (always, with a `reason` and the release point in
  world pixels). The stage root carries `data-pjx-graph-wiring` while a wire
  is held. See [Steering a wire](docs/guide/graph.md#steering-a-wire).
- `--pjx-graph-edge-dash` (default `none`) dashes drawn edges, matching
  `--pjx-graph-wire-dash`. Set it on a `pjx-graph__edge--<state>` class to
  dash one family of edges.

### Changed
- The `pjx:graph:wire` detail also carries `kind` and `to_port` (both `""`
  on a canvas that sets neither). Edges and wires without keyed in-ports,
  sides or kinds draw and land exactly as before, and an edge layer without
  `to_port` renders the same markup.

## 1.15.0 — Default theme (2026-11-12)

### Added
- An opt-in default theme: one stylesheet of grouped `--pjx-*` tokens (colour, type, spacing,
  radius, shadow, motion, z-index) that every builtin reads, with a dark mode.

### Changed (breaking): theme token names
- Builtin CSS no longer reads the unprefixed theme variables (`--surface`, `--text`,
  `--radius-md`, `--transition`, …). They were dropped with no fallback: an app that only
  defines the old names gets the builtins' built-in light values, not its own.
- To migrate, either turn the shipped theme on, or rename your definitions using the table
  below.
- Turn the theme on with `setup(app, theme="default")` (or `PjxSettings(theme="default")`), or
  `PJX_THEME=default` with `PjxSettings.from_env()`. An app that writes its own `<head>` reads
  the sheet with `read_pjx_theme_css()` or serves the file at `PJX_THEME_PATH`.
- Dark mode follows `prefers-color-scheme`; `data-pjx-theme="light"` or `"dark"` forces one.
- Component tokens (`--pjx-<widget>-*`, such as `--pjx-button-bg`) keep their names.

| Old | New |
| --- | --- |
| `--surface` | `--pjx-color-surface` |
| `--surface-alt` | `--pjx-color-surface-alt` |
| `--surface-hover` | `--pjx-color-surface-hover` |
| `--text` | `--pjx-color-text` |
| `--text-muted` | `--pjx-color-text-muted` |
| `--border` | `--pjx-color-border` |
| `--border-focus` | `--pjx-color-border-focus` |
| `--brand` | `--pjx-color-brand` |
| `--brand-subtle` | `--pjx-color-brand-subtle` |
| `--brand-muted` | `--pjx-color-brand-muted` |
| `--error` | `--pjx-color-error` |
| `--error-bg` | `--pjx-color-error-subtle` (the suffix changes) |
| `--error-border` | `--pjx-color-error-border` |
| `--success` | `--pjx-color-success` |
| `--warning` | `--pjx-color-warning` |
| `--font-size-xs` | `--pjx-font-size-xs` |
| `--font-size-sm` | `--pjx-font-size-sm` |
| `--font-size-md` | `--pjx-font-size-md` |
| `--radius-sm` | `--pjx-radius-sm` |
| `--radius-md` | `--pjx-radius-md` |
| `--radius-lg` | `--pjx-radius-lg` |
| `--radius-full` | `--pjx-radius-full` |
| `--shadow-md` | `--pjx-shadow-md` |
| `--space-N` | `--pjx-space-N` |
| `--transition` | `var(--pjx-duration-normal) var(--pjx-easing-standard)` (a shorthand of two tokens, not one token) |

See the [Theming guide](docs/guide/theming.md), the
[token reference](docs/reference/theme-tokens.md) and
[ADR 0007](docs/decisions/0007-default-theme.md).

## 1.14.0 — Chart builtin (2026-11-11)

### Added
- Two builtins for data charts, exported from `pyjinhx.builtins`: `PJXChart`
  (a line or bar chart drawn on the server as SVG) and `PJXChartSeries` (one
  named row of values, a frozen model). The chart ships no JavaScript, so it
  is in the first paint and an htmx swap replaces it like any markup. It
  fills its container's width at a fixed pixel height, with text and lines
  at their pixel size at any width. A visually hidden table carries the same
  data for screen readers.
- `--pjx-chart-*` tokens theme the chart; `--pjx-chart-1` to `--pjx-chart-8`
  are the series colours, a palette checked for colour-blind separation and
  contrast, with its own steps for dark mode.

See the [Chart guide](docs/guide/chart.md) and
[ADR 0006](docs/decisions/0006-server-rendered-svg-charts.md) for why charts
are drawn in Python rather than by a JavaScript charting library.

## 1.13.0 — htmx 2.0.11 (2026-11-11)

### Changed
- The vendored htmx that `inject_runtime` ships is now 2.0.11 (was 2.0.3).
  `pjx.js` still relies on the same htmx surface (`detail.xhr`, the xhr
  `loadend` event, `htmx:afterOnLoad`), and its browser tests pass against it.
- The vendored d3 subset in `PJXGraph` moves to the latest d3 3.x patch
  releases (d3-selection 3.0.1, d3-zoom 3.0.1 and their dependencies).
- The `fastapi` extra now requires `fastapi>=0.137.0` and `starlette>=0.46.0`.
  On earlier fastapi, a router included after setup was not adapted, so its
  component-returning routes answered with JSON instead of HTML.

## 1.12.0 — Fan-out skips nested candidates (2026-10-31)

### Changed
- `X-PJX-Mounted` entries now carry an optional `parent`: `pjx.js` sets it to the
  `data-pjx-id` of the region's nearest mounted ancestor and omits it when there is
  none. The fan-out uses it to skip building a dirty region whose dirty parent's fresh
  swap already carries it. Output is unchanged: the same swaps ship, a client that
  sends no `parent` keeps the old behavior, and a wrong or stale hint costs only an
  extra build (#1027).

## 1.11.0 — Roster picker builtin (2026-10-13)

### Added
- Four builtins for a server-searched multi-picker, exported from
  `pyjinhx.builtins`: `PJXRosterPicker` (the search box, results list and
  chips), `PJXRosterItem` (one entry, a frozen model), `PJXRosterResults`
  (one page of search results, what the search route returns) and
  `PJXRosterChip` (one removable chip with its hidden input).
- `window.pjx.rosterPicker`: `values(root)`, `open(root)` and `close(root)`.
- Events on the picker root: `pjx:roster-picker:before-pick`,
  `pjx:roster-picker:pick`, `pjx:roster-picker:before-remove`,
  `pjx:roster-picker:remove` (detail `{value}`) and
  `pjx:roster-picker:change` (detail `{values}`). The `before-*` events are
  cancelable.
- `--pjx-roster-picker-*` tokens theme the picker, its chips and results list.

See the [Roster Picker guide](docs/guide/roster-picker.md) and
[ADR 0005](docs/decisions/0005-roster-picker.md) for why it is its own family
and not a `PJXSelect` mode.

## 1.10.0 — Graph builtin (2026-10-13)

### Added
- Six builtins for a pan/zoom node graph, exported from `pyjinhx.builtins`:
  `PJXGraph` (the stage: canvas, viewport, node and edge layers),
  `PJXGraphNodes` (the node layer), `PJXGraphNode` (one positioned node
  card), `PJXGraphEdges` (the edge layer, one hidden `span` per edge),
  `PJXGraphControls` (zoom in, zoom out and fit buttons) and
  `PJXGraphSidePanel` (a floating card with a header and one content region).
- `window.pjx.graph`: `mount(root)`, `get(root)`, and
  `panel.open(root, id)`, `panel.back(root)`, `panel.close(root)`. The stage
  instance has `select`, `deselect`, `fit`, `zoomBy`, `drawEdges`,
  `reconcile`, `box`, `inAnchor` and `outAnchor`.
- Events on the stage root: `pjx:graph:before-select`, `pjx:graph:select`,
  `pjx:graph:before-select-edge`, `pjx:graph:select-edge`,
  `pjx:graph:deselect`, `pjx:graph:move`, `pjx:graph:wire`,
  `pjx:graph:rendered`, `pjx:graph:panel:open`,
  `pjx:graph:panel:before-close` and `pjx:graph:panel:close`. The `before-*`
  events are cancelable.
- The graph reconciles itself after any htmx swap inside it (the whole node
  layer or edge layer, one node out-of-band, SSE): changed nodes are placed and
  every edge is redrawn, with no app-side call. A swap during a drag is
  applied on release.
- `storage_key` keeps the pan/zoom view and dropped node positions in
  localStorage. A drop holds while the server sends the position it was
  dragged from, and the server wins once that changes.
- d3-selection and d3-zoom (Mike Bostock and the d3 contributors, ISC) are
  bundled into the graph's own JS asset; the app loads no d3.
- `--pjx-graph-*` tokens theme the stage, nodes, edges, controls and panel.

See the [Graph guide](docs/guide/graph.md) and
[ADR 0004](docs/decisions/0004-graph-reconcile-model.md) for why the engine
reconciles on DOM mutation instead of a resync call.

## 1.9.9 — Select's required/empty-value handling, quieter nested fan-out registrations (2026-09-19)

### Fixed
- The reactive fan-out build pass no longer logs a confusing "already
  registered; overwriting" warning (or raises `InstanceKeyCollisionError`
  under dev-strict) when a surviving top-level manifest candidate is also a
  strict descendant of another surviving candidate's tree — a structural
  case, not a hard-coded-id authoring bug. `registry.quiet_collisions()`, a
  request-scoped context manager, marks the other surviving candidates'
  composite keys as an expected collision for the duration of one
  candidate's build, while its own key stays loud so a genuine same-id
  collision still warns/raises. `_drop_nested`'s existing containment-based
  output filtering is unchanged — this only silences the registry noise from
  the redundant build (#1022).
- `PJXSelect` (single-select) no longer lets the native `<select>` silently
  report the first option's value when nothing has actually been chosen: a
  `value` matching no option now also renders a synthetic `<option value=""
  selected disabled hidden>`, so anything reading `.value` (validation,
  `required`, a plain `formData.get(...)`) sees an honestly empty value
  instead of a phantom first-option pick (#1066).
- `PJXSelect` gains a `required` prop, forwarded to the native `<select>` and
  mirrored as `aria-required` on the trigger. Since the native element is
  always hidden and can't anchor the browser's own validation bubble, a
  failed constraint check on submit now sets `aria-invalid`/`pjx-select--invalid`
  on the trigger and focuses it, clearing both as soon as a real selection is
  made (#1065).

## 1.9.8 — Portals, asset tokens, and a builtin-before-app CSS guarantee (2026-08-29)

### Added
- `PJXBadge` gains an optional removable affordance: `removable=True` renders
  an inner `.pjx-badge__remove` button (`data-pjx-badge-remove`) after the
  label, with `remove_label` for its `aria-label` and `remove_attrs` to wire
  removal behavior (e.g. `hx-post`) onto the button itself, mirroring
  `PJXTab`'s `closeable` pattern. The default (non-removable) render is
  unchanged (#1055).
- `PJXChipInput`'s internal chip-building helper is now exposed as
  `pjx.buildChip(root, value)`, so an app composing its own chip-shaped UI
  (e.g. a ref picker fed by async search results) can reuse the same
  label/hidden-input/remove-button markup instead of re-deriving it (#1056).
  Documented alongside the rest of the `window.pjx` namespace in
  `docs/guide/builtin-conventions.md`, which also now states the general
  policy: an internal helper a consuming app is likely to want to compose
  (DOM construction, positioning math) defaults to exposed rather than
  closure-private.
- `PJXPopover(portal=True)` (and `PJXDropdown`, which inherits it) reparents
  the panel to `document.body` while open, so a trigger inside a scrollable
  or clipping ancestor gets a panel that isn't clamped or visually trapped
  inside it — the same mechanism `PJXTooltip(portal=True)` already uses.
  `rootOf()`/`triggerFor()`/`panelForToggle()` now resolve root, trigger and
  panel through a `WeakMap` alongside the existing DOM-containment lookup, so
  they keep working once the panel alone has moved. Scrolling closes an open
  portalled popover instead of leaving it visually detached from its trigger,
  and closing while the original host has been removed drops the panel
  instead of leaving it dangling on `document.body` (#1053).
- `PJXSelect` gained a `portal` prop mirroring `PJXTooltip`'s: with
  `portal=True`, opening reparents the whole root to `document.body` (fixed at
  its pre-move position, so the trigger doesn't visibly jump) and restores it
  on close, so an `overflow: hidden`/`auto` ancestor can no longer clip the
  panel (#1054).

### Fixed
- The open panel now always matches the trigger's rendered width instead of
  sizing to its own content, so a stretched (`width: 100%`) select gets a
  panel the same width as the control it opens from (#1054).
- `pjx_select.pjx` compared `value` against Jinja truthiness, so `value=""` —
  a common "all"/"no selection" sentinel — never matched its own option and
  fell back to the untranslated `placeholder` instead. Selection now compares
  against `None`, so `""` is a legitimate, matchable value (#1054).
- `syncNative()` set the hidden native `<select>`'s value via the `.selected`
  IDL property, which fires no `change`/`input` event, so `hx-trigger="change
  from:select"` and vanilla listeners went silent. It now dispatches real
  `change`/`input` events on the hidden `<select>` after resyncing it (#1054).
- Opening a searchable select (more options than `PJXSelect._FILTER_THRESHOLD`)
  never focused its filter input, for either a mouse or a keyboard-triggered
  open. `open()` now focuses the filter when present, and the trigger's own
  keyboard handler defers to it instead of jumping straight to an option
  (#1054).
- Builtin component CSS (`.pjx-popover`, `.pjx-button`, …) and application
  component CSS had no ordering guarantee in `<head>`: both are single-class
  selectors on the same element, so they tie at specificity `(0,1,0)` and
  document order decides the winner — and document order was not stable
  across a session, because assets delivered after first paint were
  `appendChild`-ed to the end of `<head>` regardless of origin. Whichever half
  of a tied pair happened to arrive late would flip the winner, producing
  intermittent visual corruption (padding/position/display rules silently
  losing) that looked nothing like a CSS problem.
- `emit_assets()` and `missing_asset_oob()` now partition accumulated CSS by
  origin — a path check, since builtins ship from inside the `pyjinhx`
  package — and always emit builtin CSS before app CSS. `pjx.js` marks
  builtin CSS delivered post-paint with `data-pjx-origin="builtin"` and
  inserts it before the first app-owned `<style>` already in `<head>`,
  instead of `appendChild`, so the guarantee holds however the assets arrive
  over a session (#1058).
- `emit_assets()` inlined `<style>` tags with no `data-pjx-asset` token. For a
  route returning a component directly as an htmx fragment (the ordinary shape
  for a poll-and-replace region, `hx-trigger="every ..."` + `hx-swap="outerHTML"`),
  that style is part of the swapped content and lands wherever the swap lands —
  and with no token, the client never reported it as loaded (so the server
  re-sent the full stylesheet on every poll) and `pjx.js`'s relocation/promotion
  passes couldn't see it to move it to `<head>`, so one orphaned `<style>` node
  was grafted into the DOM on every poll, forever. Inline CSS now carries the
  same token the OOB delta uses, and `pjx.js` runs its inline-style promotion
  pass after every htmx settle instead of only once at init, so a style that
  lands inside a swapped region is relocated to `<head>` (and deduped against
  whatever token is already there) before the next swap can delete it (#1057).

### Behavior change
- **A bare app selector now always wins a specificity tie against the
  builtin class it restyles**, regardless of accumulation or delivery order.
  Previously this depended on load order and could go either way session to
  session. If an app was relying on a builtin rule winning such a tie (rather
  than the documented workaround of qualifying the selector,
  `.pjx-popover__trigger.my-trigger { ... }`), that rule now consistently
  loses instead of winning intermittently — give it the extra specificity it
  always needed. Ties are the only case affected: a builtin rule that is
  already more specific than the app's still wins, exactly as before.

See [ADR 0003](docs/decisions/0003-builtin-css-ordering.md) for the full
design rationale, including why a cascade layer (`@layer`) was considered and
rejected.

## 1.9.7 — Tooltip shows inside an open dialog (2026-08-27)

### Fixed
- A `PJXTooltip` whose root sits inside an open `<dialog>` (in practice a
  `PJXDrawer`) never appeared. `place()` computes viewport coordinates for the
  `position: fixed` tip, but `PJXDrawer`'s slide-in animation runs with
  `animation-fill-mode: forwards` and so leaves a `transform` on
  `.pjx-drawer__box` permanently, making that box the tip's containing block —
  the coordinates were then re-based onto the box and put the tip a whole
  drawer-width off-screen. `place()` now subtracts the containing block's own
  offset, which is zero whenever no ancestor is transformed (#1051).
- `show()` adds `pjx-tooltip__tip--visible` (and the backdrop's visible class)
  before calling `place()` rather than after. A throw inside a
  `requestAnimationFrame` callback is swallowed by the browser and abandons the
  rest of the callback, so with the old ordering a bad measurement could leave
  the tip with its `hidden` attribute removed but no visible class — invisible
  with no way back. A bad measurement now costs position, never visibility.

## 1.9.6 — Select filter moved fully outside the scrolling option list (2026-08-27)

### Fixed
- 1.9.5 pinned `PJXSelect`'s search filter with `position: sticky`, but it
  still shared the same scrolling container as the options, so it kept a
  scrollbar gutter beside it. `overflow-y`/`max-height` now live on a new
  `.pjx-select__options` wrapper around just the option buttons — the filter
  is a true sibling outside the scroll area, not merely pinned inside it
  (#1050).

## 1.9.5 — Select filter stays pinned while scrolling (2026-08-27)

### Fixed
- `PJXSelect`'s search filter had no `position: sticky`, so once the option
  list overflowed the panel's `max-height` and started scrolling, the filter
  scrolled away with it instead of staying pinned above the list (#1049).

## 1.9.4 — Tooltip portal fade and trigger-occlusion fixes (2026-08-27)

### Fixed
- `PJXTooltip(portal=True)` reparented the tip out of `document.body` in the
  same tick its fade-out started, so the tip's layout box changed mid-fade
  (unconstrained body -> its real narrow/clipped container), producing a
  visible reflow instead of a clean fade. `hide()` now defers `unportalTip()`
  until the 120ms fade transition has finished (#1047).
- `place()`'s final clamp bounded the tip inside the viewport/clipping
  ancestor but had no awareness of the trigger's own rect, so when neither
  the requested placement nor its flip fully fit, the tip could be clamped
  on top of the trigger it describes. The clamp is now re-applied against
  the trigger's rect on the placement's axis, even if that pushes the tip
  further past the container's edge (#1046).

## 1.9.3 — Tooltip portal escape hatch (2026-08-27)

### Added
- `PJXTooltip(portal=True)` reparents the tip to `document.body` while shown,
  so a trigger inside a narrow or clipped scrollable container (e.g. a 52px
  icon rail) gets full-viewport collision avoidance instead of being clamped
  into a container too small to fit the tip, which previously made the tip
  overlap its own trigger (#1044). The tip is moved back to its original
  position in the DOM on hide.

## 1.9.2 — Tooltip clamps to the viewport (2026-08-27)

### Fixed
- `PJXTooltip` clamped its position against only the trigger's nearest clipping
  ancestor (e.g. a scrollable table wrapper), which can itself extend past the
  visible window — letting the tooltip render partly off-screen when hovering
  an item inside such a container. `boundsFor()` now intersects the clipping
  ancestor's rect with the viewport before flipping/clamping (#1043).

## 1.9.1 — False-positive root-stamp collision (2026-08-23)

### Fixed
- A `ReactiveComponent` whose entire template is a single non-reactive child tag raised a
  false-positive `RootStampCollisionError` when dirtied and rebuilt as an OOB swap candidate
  under the real FastAPI wiring, where the session's `on_rendered` subscriber and `oob_swaps`'s
  explicit stamp both write the same reactive identity onto the same tag in one render pass.
  `stamp_root_attrs`'s nested-branch collision check now only raises when the overlapping
  `data-pjx-id`/`-type`/`-hash` values actually differ, not merely when all three are already
  present and about to be rewritten (#1020).

## 1.9.0 — Nested reactive OOB ownership (2026-08-23)

### Added
- `ReactiveComponent.retain_across_parent_swaps: ClassVar[bool] = True`. A nested
  reactive region whose `react` keys are disjoint from a request's dirtied keys is
  now stamped `hx-preserve="true"` inside an ancestor's OOB swap fragment (never
  its own), so an unrelated parent update can no longer clobber or revert a
  region it didn't dirty — fixing both DOM-detachment and stale-revert races
  between independent, concurrent requests against nested regions (#1008). Set
  `retain_across_parent_swaps = False` on a subclass to keep the old
  fully-parent-owned behavior for that region.
- Documented that any field regenerated on every render (trace/request ids,
  non-persisted timestamps) must be added to `state_hash_exclude` — left in, it
  silently defeats the hash gate and widens the race window above.

## 1.8.0 — Full Lucide icon set (2026-08-23)

### Added
- `PJXIcon` now vendors the complete Lucide icon set (1636 icons, up from a
  128-icon curated subset) at the pinned `0.544.0` tag. `scripts/vendor_lucide_icons.py`
  fetches the full icon-name list straight from the Lucide repo instead of a
  hand-maintained list, so the vendored set can no longer drift out of sync
  with what actually exists at the pinned tag.

## 1.7.1 — Avatar shapes (2026-08-23)

### Added
- `PJXAvatar(shape=...)` accepts `"square"`, `"hexagon"`, `"diamond"`, and `"triangle"` in
  addition to the existing circle. `"circle"` stays the implicit default and emits no
  modifier class; the others emit `pjx-avatar--{shape}`. `hexagon`/`diamond`/`triangle` are
  cut with `clip-path`, so their border comes out straight-edged rather than rounded.

## 1.7.0 — Tooltip backdrop, drawer slide-in, and a literal-id-default warning (2026-08-19)

### Added
- `PJXTooltip(backdrop=True)` renders a full-viewport dimming overlay
  (`.pjx-tooltip__backdrop`) that opens and closes on the tip's own show/hide lifecycle —
  same hover/focus handlers, same 80ms hide debounce, same fade. It sits below the tip at
  `--pjx-tooltip-backdrop-z` (390) and lifts `.pjx-tooltip__trigger` above itself while open,
  so the anchored hover card stays lit while the rest of the page dims. The overlay is
  `pointer-events: none`, so it never swallows the hover that keeps the tip open. Tooltips
  are unchanged unless they opt in (#1002).

### Fixed
- `PJXDrawer`'s `side="right"`/`"bottom"` open animation didn't visibly slide: the dialog's
  `overflow: hidden` made it a scroll container, and `showModal()`'s focus-scroll-into-view
  pinned `scrollLeft`/`scrollTop` to their max every frame, exactly cancelling the slide
  transform. `side="left"` was unaffected, since `scrollLeft` can't go negative in LTR.
  Switched to `overflow: clip`, which clips identically without creating a scroll container
  (#1003).
- A subclass that redeclared `BaseComponent.id` with a literal default (rather than the base
  field's `default_factory`) now logs a warning at class-definition time, so the footgun that
  causes same-request id collisions (registry-collision handling already added in 1.6.6) is
  caught at the source instead of only downstream (#972).

## 1.6.6 — Tooltip clipping, classless Slot props, id collisions, reactive stamping, and lazy builtins (2026-08-16)

### Fixed
- `PJXTooltip` positioned its tip against the browser viewport, so a trigger near the edge of
  a scrolling or `overflow: hidden` ancestor (card, panel, table cell) rendered its tip
  outside that container whenever the viewport still had room beyond it. Placement now
  resolves against the trigger's nearest clipping ancestor: it flips `top`↔`bottom` and
  `start`↔`end` when the requested side overflows that container and the opposite side fits,
  and clamps within the container's padded bounds otherwise. Unclipped triggers keep the
  previous viewport-relative behavior (#980).
- Classless `{#def#}` components had no way to declare a `Slot`-typed prop — the header
  parser recognized only a closed set of primitive type names, so `Slot`/`Children` silently
  resolved to `Any` and a component instance passed into that prop rendered as its pydantic
  dict repr instead of markup. `Slot`/`Children` now resolve correctly, and an unrecognized
  header type name logs a warning instead of failing silently (#973).
- A subclass could redeclare `BaseComponent.id` with a literal default (defeating the base
  field's per-instance `default_factory`), so every instance shared one id and a same-request
  collision silently overwrote the registry entry. `register_instance` now raises
  `InstanceKeyCollisionError` on such a collision when reactive-dev strict mode is on;
  non-strict/production behavior (warn and overwrite) is unchanged (#972).
- A `ReactiveComponent` whose entire root was another `ReactiveComponent` had its inner
  component's `data-pjx-id`/`-type`/`-hash` silently overwritten by the outer component's own
  stamp, making the inner component unaddressable to the client runtime. Stamping across a
  component boundary now raises `RootStampCollisionError` instead of clobbering an existing
  reactive identity (#978).
- `setup()` only force-loaded the shipped builtins (`PJXButton`, `PJXModal`, etc.) if
  `pyjinhx.builtins` had already been imported elsewhere; otherwise builtin tags rendered as
  inert literal text with no error. `setup()` now always registers every shipped builtin,
  regardless of whether the app imported `pyjinhx.builtins` itself (#923).

## 1.6.4 — window.pjx collision fixes and reactive asset swap-in gaps (2026-08-09)

### Fixed
- The runtime bundle and component asset tags are now appended once, at the outermost
  `render()` call for a session, instead of once per nesting level. A parent that
  stringifies a child mid-build no longer ships duplicate `<script>`/`<style>` blocks
  in its output (#959).
- `PJXToastHost`'s wiring guard checked `pjx.toast`, the same key the host itself assigns as
  its public API, so the guard always tripped and the host's `window` listener never attached.
  It now guards on a private `pjx.__toastHostWired` flag instead (#963).
- `pjx.toast()` dispatched a non-bubbling event on `document`, which never reached the toast
  host's `window`-level listener. The event now bubbles, so both `pjx.toast()` calls and the
  HX-Trigger path deliver toasts to the host (#963).
- Re-executing the `pjx.js` runtime bundle no longer wipes builtin state installed on
  `window.pjx`. The final assignment now merges (`Object.assign(window.pjx || {}, pjx)`)
  instead of replacing the namespace wholesale, so self-guarding builtins (popover, toast
  host) that ran on a first execution survive a second (#958).
- `stamp_root_attrs` now locates the root opening tag when whitespace-only segments precede it, rebasing the absolute `root_span` offset instead of slicing `segments[0]` blindly.
- Reactive OOB swap-in now accumulates assets from descendant components rendered during
  fan-out, not just the fan-out candidates' own top-level assets, so a component appearing
  for the first time via an htmx swap ships with its CSS/JS (#954).
- OOB asset swap-in now emits `<link>`/`<script src>` fragments for `AssetMode.LINK`
  sessions instead of silently emitting nothing; `AssetMode.NONE` continues to emit
  nothing (#954).

## 1.6.3 — PJXPageLoader namespace collision with core's pjx.loader.page (2026-08-08)

### Fixed
- `PJXPageLoader`'s client API moved from `pjx.loader.page` to `pjx.pageLoader`, which had been
  colliding with core's ref-counted `pjx.loader.page(on)` toggle and leaving the cold-load
  overlay stuck active (#948).

## 1.6.2 — Response header merge and runtime injection on manual .render() (2026-08-08)

### Fixed
- `to_response()` dropped any headers/status code a route set on its FastAPI-injected
  `response: Response` param; they're now merged into the composed response (#939).
- Route handlers that call `Component(...).render()` themselves and return the string now
  receive the inline pjx runtime, matching the component-return path (#938).

## 1.6.1 — Fix root-attr crash on component-tag ReactiveComponent roots (2026-08-08)

### Fixed
- `stamp_root_attrs` crashed (`AssertionError`) for any `ReactiveComponent` whose entire
  template was a single builtin/component tag (e.g. root `<PJXPopover>`, `<PJXButton>`) rather
  than raw HTML. By the time the reactive root-attr stamp ran, `render_level` had already
  replaced that root segment with the child's own `RenderedLevel`, which the assertion didn't
  account for. It now recurses into a `RenderedLevel` root segment and stamps that nested
  level's own root tag, at any nesting depth. Reported in #934 — present since 0.26.0, only
  newly reachable once #925 stopped an earlier validation error from masking it.

## 1.6.0 — extra_attrs on every builtin (2026-08-08)

`BaseComponent` is strict (`extra="forbid"`, ADR 0006), so pass-through HTML attributes only
work on components that declare `extra_attrs: ExtraAttrs = Field(default_factory=dict)`. Roughly
half of pyjinhx's builtins never declared it — found in production (#924) as a hard crash trying
to pass `colspan` to `PJXTableCell`.

### Added
- `extra_attrs` on every remaining builtin: the table family (`PJXTable`, `PJXTableHead`,
  `PJXTableHeaderCell`, `PJXTableBody`, `PJXTableRow`, `PJXTableCell`), the popover family
  (`PJXPopover`, `PJXPopoverTrigger`, `PJXPopoverPanel`), and 37 more across the accordion,
  avatar, card, drawer, modal, resizable, tab, and tooltip families plus the standalone dialogs
  and single-element builtins (`PJXBadge`, `PJXBreadcrumb`, `PJXDivider`, `PJXEmptyState`,
  `PJXIcon`, `PJXProgress`, `PJXSelect`, `PJXSkeleton`, `PJXSpinner`, `PJXConfirmDialog`,
  `PJXPromptDialog`). Every builtin now has an escape hatch for `aria-*`, `hx-*`, `data-*`, and
  any other attribute pyjinhx didn't already name a field for.
- A regression test (`tests/test_builtin_extra_attrs.py`) that walks every `BaseComponent`
  subclass under `pyjinhx.builtins` and fails if one is missing `extra_attrs`, so this gap can't
  silently reopen for a future builtin.

## 1.5.2 — Per-instance coercion checks, README/CI fixes (2026-08-06)

### Changed
- `_is_json_coercible_annotation()`'s verdict is now cached per `(class, field)` instead of being recomputed on every instance render — a static property of a field's type annotation was being re-derived on every instantiation. `bench_field_count.py`'s `json` column shows a measured improvement at higher field counts.
- README's Performance section rewritten with plain-language "what this means for a real app" notes and refreshed numbers reflecting 1.5.1's fixes; added previously-missing cross-request-caching and fan-out-concurrency tables.

### Fixed
- The `Deploy Docs` GitHub Actions workflow's `pages` concurrency group could get stuck when several merges landed on `master` in quick succession — a queued deploy could time out waiting on a deployment already superseded by a newer one. Now cancels a stale, still-queued deploy in favor of the latest.

### Investigated, not shipped
- A prototype fast-path for the segment parser (to skip scanning content bytes that can't contain a tag) was built, benchmarked, and reverted — kept as a documented option, not adopted this release. See [issue #907](https://github.com/paulomtts/pyjinhx/issues/907).

## 1.5.1 — Fan-out walk performance (2026-08-06)

Found by profiling `walk_manifest()` at a large, mostly-dirty manifest (`scripts/bench_reactive_fanout.py`'s worst-case shape): ~93% of wall time was Jinja re-verifying template freshness on every single render, and the fan-out build pass always spun up a threadpool even when there was no I/O to overlap.

### Changed
- `walk_manifest()` no longer re-stats a template file on every render inside one request's fan-out — freshness is checked once per template per request instead of once per `get_template()` call. Hot-reload across requests is unaffected.
- `_build_pass()` runs a class's dirty candidates inline instead of on a threadpool once that class's `load()` has been measured cheaper than a thread costs (`PJX_FANOUT_THREAD_MIN_US`, floor 200µs, mirrors the render-cache threshold's pattern). Classes with genuinely I/O-bound `load()` keep their existing 2-7.6x threaded win from 1.5.0; the zero-cost case, previously a 0.3-0.4x loss, is now parity.

## 1.5.0 — PJXSelect, concurrent fan-out, and two bug fixes (2026-08-06)

### Added
- `PJXSelect`: a single- and multi-select builtin with search/filter, keyboard
  navigation (arrows, Home/End, type-ahead, Enter/Escape), and a chip/tag trigger
  summary for multi-select mode. Shares the same flip/clamp viewport-collision
  positioning primitive as `PJXPopover`.
- The fan-out build pass (`_build_pass()`) now runs candidates concurrently via a
  threadpool when their `load()` is I/O-bound, instead of always running
  sequentially. Benchmarked win scales with both candidate count and `load()` cost
  — 2.8x-7.7x faster at realistic (0.5ms-10ms) I/O costs; a wash, never a
  regression, when `load()` is instant or the bottleneck is GIL-bound Jinja
  rendering instead of I/O.

### Fixed
- Popover positioning left a stale inline `style` after a reopen/close cycle,
  causing the next open to render at the previous position for one frame.
- Routes registered through `app.include_router()` (rather than directly on the
  app) were not adapted when `include_router()` ran *after* `setup()` — only the
  before-setup ordering worked. Both orderings now adapt correctly, end to end
  through nested sub-routers.

## 1.4.0 — Cross-request caching (2026-08-05)

Work that spanned a request boundary previously did not survive one. Every request
rebuilt every component from scratch, because the load cache, the instance registry
and the dirtied set are all request-scoped `ContextVar`s that `request_scope()`
discards at the end of a request. This release adds a second cache tier behind that
one, plus the seam a backend plugs into.

Nothing changes until a backend is configured. With none, behaviour is exactly 1.3.0's.

### Added
- `CacheBackend`: the protocol a cross-request cache implements — `get`/`put`/`evict`/
  `clear`, with tag-based eviction so the reactive keys the request-scoped cache already
  indexes by become the backend's tags verbatim.
- `PjxSettings.cache_backend`: configuring one turns tier 2 on for every component at
  `ttl=300`. `cache=CachePolicy(ttl=...)` overrides the TTL for a class and `cache=False`
  opts it out. `shutdown_pyjinhx()` closes the backend.
- `DiskCacheBackend`, shipped as the `pyjinhx[diskcache]` extra: a SQLite-backed store on
  a shared directory, so every worker on a machine shares one cache and an eviction in one
  reaches the rest. An in-memory backend ships in-tree for tests and single-process use.
- Cross-request caching of *rendered output* for non-reactive components — a shell or
  layout re-rendered identically every request. What is cached is the level with its child
  holes still unresolved, so this request's children still splice in.

### Changed
- The Jinja `Environment` is now built once per settings object rather than once per
  request. It was being discarded with each `RenderSession`, taking Jinja's template cache
  with it, so every request re-read and re-compiled every template it touched. Hot reload
  still works: `AbsolutePathLoader` already mtime-checks through Jinja's own invalidation.
- The render cache declines components cheaper to render than to cache. A hit costs a key,
  a backend read, an unpickle and an asset replay — about 20µs — and every builtin renders
  in 31–105µs, so caching them was a measured net loss. The floor is 150µs, overridable
  with `PJX_RENDER_CACHE_MIN_US`; an explicit `cache=CachePolicy(...)` overrides it.
- A value the backend cannot pickle is logged once per class and skipped rather than
  raising. Tier 2 is on by default once configured, so an unpicklable instance is an
  ordinary condition, not an author error.

### Removed
- The `redis` extra, and the `docs/api/integrations-redis.md` description of a
  `RedisInvalidationBackend` that never existed — v0.x residue from when invalidation was
  split from storage. A future Redis backend implements `CacheBackend` instead.

### Notes for operators
- **The cache directory must be ephemeral per deployment.** A Kubernetes `emptyDir`, a
  Docker `--tmpfs`, a systemd `RuntimeDirectory=` — anything that starts empty and dies
  with the deployment. pyjinhx does not enforce this: "app startup" is N events, one per
  worker at unpredictable times, so an in-process wipe would either erase what sibling
  workers just warmed or namespace per worker and break the sharing that justifies a shared
  store. A persistent path serves output built by the previous version of your code,
  bounded only by the TTL.
- **Local disk only.** SQLite's locking is unreliable over NFS.
- **One machine, not one cluster.** Workers in a pod or container share a store; four pods
  have four. Cross-host sharing is what the protocol was shaped to admit a Redis backend for.
- **This buys cross-worker sharing, not warm start.** Every deploy begins cold, by design.
- `load()` still runs on every miss. A miss is the only way to discover the data was
  unchanged; there is no cheap staleness probe distinct from `load()` itself.

### Benchmarks
Two new scripts render or load the same thing across separate request scopes, which no
existing benchmark did — every one rendered its tree once, so none could observe a cache
hit at all.
- `scripts/bench_cross_request_load.py` — sweeps the simulated cost of `load()`. Tier 2
  loses only when `load()` is free (−34%) and is 92% ahead by 0.1ms, so any `load()` that
  touches I/O is past break-even.
- `scripts/bench_cross_request_cache.py` — the render side, cold versus warm request.

## 1.3.0 — Jinja globals, restored dialogs, and a slot-detection fix (2026-08-05)

### Added
- `PjxSettings.jinja_globals`/`jinja_filters`: a supported way to inject Jinja globals and
  filters (e.g. an i18n dict) under `setup(app)`, applied to every request's `RenderSession`
  — no more hand-rolling `request_scope(session=...)` to reach `session.jinja_env`.
- `PJXConfirmDialog` and `PJXPromptDialog` are back, ported to v2 conventions and registered
  in `pyjinhx.builtins.__all__`. Both were deliberately dropped when the v0.x engine was
  removed for 1.0 and never ported forward; every other `PJX*` builtin survived that cut.

### Fixed
- A field typed `Slot | None` (or the internal `Annotated[..., PjxSlot()] | None` spelling)
  was silently **not** detected as a slot — Pydantic only hoists `Annotated` metadata from
  the outermost annotation, so the marker stayed buried inside the union and the field
  rendered escaped instead of raw. Slot detection now unwraps a `T | None` union before
  checking for the marker.

### Documentation
- Added the missing "1.0.x → 1.1.0" section to the migration guide, covering two breaking
  changes that shipped with no migration note at the time: `ReactiveComponent.load()`
  becoming a required `@classmethod` factory (was an instance method), and
  `RenderSession`/`request_scope()` losing their `template_dir` parameter in favor of an
  absolute-path loader.
- Replaced the stale pre-1.0 "builtins no longer ships…" paragraph with a pointer at
  `pyjinhx.builtins.__all__` — it named an outdated removed-component list that no longer
  matched the 59+ `PJX*` builtins 1.2 actually ships.
- Added a note for apps upgrading straight from 0.36 or earlier: the 1.1→1.2
  `ReactiveResponse` rewrite table only matched the 1.1.x signature, leaving 0.36's
  positional-mutation-key form (`ReactiveResponse(Keys.TODOS, html=...)`) without a row to
  follow.
- Softened "fan-out is unconditional" — `compose()` actually gates on return type and passes
  anything it doesn't recognize straight through untouched; the docs now say fan-out "rides
  along any return pyjinhx composes."

## 1.2.0 — Unconditional fan-out & response composition (2026-08-04)

### Removed
- **Breaking:** `ReactiveResponse`. Response composition is no longer something a handler
  constructs — return the body itself and the composer does the rest. Migrating:
  - `return ReactiveResponse(primary=c.render(), mounted=request)` → `return c`
  - `return ReactiveResponse(mounted=request)` → `return None`
  - `return ReactiveResponse(redirect="/login")` → return your framework's own
    `RedirectResponse("/login", status_code=303)`

### Added
- Native redirect support: a handler return whose `status_code` is in 300–399 and that
  carries a `Location` header is translated to `204` + `HX-Redirect` for htmx requests, so
  the browser really navigates. Non-htmx requests get the real `3xx` untouched. The check
  is duck-typed on shape, so hand-built and third-party redirect responses work too.

### Changed
- Response composition moved to `pyjinhx.responses.compose()`, which every backend funnels
  handler returns through. It recognizes a `BaseComponent` (rendered as the primary),
  `None` (empty primary, `HX-Reswap: none`), and a `str`/`Markup`/`__html__`-bearing object
  (used verbatim); anything else passes through untouched.

### Fixed
- Returning a bare component from a handler shipped zero OOB fragments, despite the docs
  claiming fan-out rode along with any render. Fan-out is now attached on every
  body-producing return, since the dirtied keys belong to the request rather than to the
  spelling the handler chose.
- Fan-out did nothing at all against a real browser: only `data-pjx-id` and `data-pjx-hash`
  were stamped on a reactive root, so every manifest entry the client built carried an empty
  `type` and the walk dropped every candidate before resolving it. Reactive roots now also
  carry `data-pjx-type` and, for a keyed component, `data-pjx-load`.
- Fan-out deleted the regions it was meant to refresh. A miss in the instance registry was
  read as "this region is gone" and emitted a delete swap — but the registry is
  request-scoped and written only by the current request's own renders, so every region
  outside the primary response missed it as a matter of course. A failed `load()` is now
  what marks a region gone, which is the only signal that actually proves it.
- A load key declared `int` reached `load()` as the string the client's `data-pjx-load`
  attribute round-tripped it through, so a keyed `load()` that looked its id up in an
  int-keyed store missed and returned a field-default instance — fanned-out rows rendered
  blank. The manifest value is now validated back to the key field's declared type first.

### Changed (behaviour worth knowing about)
- A `LookupError` (including `KeyError`) out of `load()` is now load-bearing: it is how a
  component reports that an instance no longer exists, and it produces a delete swap. A
  `load()` that catches its store's `KeyError` and returns a field-default instance will
  have its region swapped with a blank render instead of removed.

## 1.0.0 — pyjinhx v2 (2026-08-03)

pyjinhx 1.0 is the v2 rebuild, shipped under the `pyjinhx` import path. The 0.36.x engine has
been removed from the tree; there is no dual-package release and no compatibility shim.

### Changed
- `pyjinhx` now resolves to the v2 engine (renamed from `pyjinhx2` in #539). Every 0.36
  behavior that did not carry over is listed in [the migration guide](docs/migration.md).

### Removed
- The 0.36.x engine (staged at `pyjinhx_v0/` for one release cycle) and its dedicated test
  suites, bench comparison script, and gallery plumbing.
- `examples/reactive_todo/` — its v0.36 `load()` classmethod-factory pattern has no 1:1 v2
  equivalent (v2's `ReactiveComponent.load()` is a zero-arg instance method invoked
  automatically on mount), so the example was deleted rather than force-ported.

## 0.36.4 — Render-scaling thread safety and perf sweep (2026-07-28)

### Fixed
- `Finder`'s per-directory index build and the renderer-level template/registry caches could
  race under concurrent first access (e.g. multiple threads rendering the same app for the
  first time), occasionally raising `FileNotFoundError` from a torn/partially-built index.
  Both are now built under a lock so concurrent first access is safe.
- Component-resolution class-to-template-path lookup is now memoized per class instead of
  being re-resolved on every render.
- `render_component_with_context` now stamps root attributes onto the already-opacified markup
  instead of re-running attribute stamping against the full rendered document, cutting
  redundant work on component-dense pages. This also relaxes an error case: a template whose
  top-level output mixes a real root element with an element-bearing slot value (e.g.
  `{{ content }}<div class="box"></div>`) used to raise `ValueError: <X> template must render
  exactly one root element (found 2)`; it now silently stamps the `<div>` as the root instead,
  leaving the slot's element content outside it. The template was already violating the
  single-root contract either way, but this is a user-visible change in error reporting worth
  calling out.
- Registry component defaults are now resolved lazily through the Jinja rendering context
  instead of being eagerly merged into every render's context up front, removing a per-render
  cost that scaled with registry size regardless of how many defaults a given render actually
  used. A follow-up fix restored correct peer-lookup precedence (include/import/macro/derived
  contexts, `enable_async=True` environments, and registry-peer vs. environment-global
  precedence) after the lazy-resolution change surfaced three regressions.

### Added
- Added `scripts/bench_render_scaling.py`, a manual (non-CI) benchmark that renders an N-row
  `PJXTable` (3 cells/row, all-builtins) across a sweep of row counts to track render-time
  scaling. Baseline before this work: 438 rows in 375.0 ms (0.86 ms/row). After: 438 rows in
  239.6 ms (0.55 ms/row), with ms/row flat across the 50→438 row sweep (no superlinear drift).

## 0.36.3 — Builtin component template caching (2026-07-27)

### Fixed
- Builtin components (all `PJX*` classes under `pyjinhx.builtins`, e.g. icon, badge, button,
  popover, table) were recompiled (Jinja lex/parse/codegen) from their template file on every
  single render, since their template files live outside the app's loader root and always
  missed the normal `environment.get_template()` cache. Now cached per builtin template file
  after the first render, ~50% render CPU reduction on component-dense pages (#237).

## 0.36.2 — Render pipeline performance sweep (2026-07-28)

### Fixed
- `expand_custom_tags` no longer re-tokenizes already-fully-rendered descendant HTML with
  `html.parser` on every render — the dominant cost in a CPU-pinning report from a consuming
  app (a table with many nested badge/icon/popover custom tags per row). Already-resolved
  slot/content values are opacified (placeholder-substituted) in the rendered output, after
  the template renders with its real, unmodified context — so a template that inspects a slot
  value (`{{ content|length }}`, `in`, `|striptags`, ...) still observes real data, not a
  placeholder token. Benchmarked ~1.5-1.6x faster on deeply nested component trees, with no
  regression on shallow/wide trees (#221).
- `build_render_context` no longer rescans the whole component instance registry on every
  single render — the scan is now incremental per render session instead of O(page component
  count) per node (#223).
- `_warn_if_stale_def_header` no longer re-reads a component's template file from disk on
  every render once it's confirmed clean — cached per component class (#224).
- Classless/no-header custom tags no longer re-run autodiscovery and re-read their template
  file from disk on every occurrence, every render — cached per tag name (#225).
- `read_vendored_htmx()` is now `@lru_cache`'d, matching its sibling `read_client_runtime()`
  (#226).
- `Finder.get_class_directory`/component-resolution-class lookups are now memoized per class
  instead of recomputed on every render (#227).
- `ReactiveComponent.state_hash()` is no longer recomputed redundantly during an OOB dirty-check
  swap that already computed it moments earlier (#228).

## 0.36.1 — Drawer close animation fix (2026-07-19)

### Fixed
- `PJXDrawer`: close animation now slides the box back toward the side it opened from
  (mirroring the open animation in reverse), instead of leaving it pinned at center while
  only the backdrop/root faded out.

## 0.36.0 — Image/content carousel (2026-07-19)

### Added
- `PJXCarousel` + `PJXCarouselSlide`: compound carousel for presenting a sequence of images or
  arbitrary content, with prev/next arrows, dot indicators, `ArrowLeft`/`ArrowRight` keyboard nav,
  pointer-based swipe, and opt-in `autoplay` (always pausable via a mandatory play/pause toggle,
  pauses on hover/focus/pointer interaction, disabled under `prefers-reduced-motion`). Fires a
  cancelable `pjx:carousel:before-change` then `pjx:carousel:change` on the root,
  `detail = {index, reason}`.

## 0.35.0 — Parametric reactive keys + depends_on() removal (2026-07-18)

### Added
- `reactive_key(key, arg)` builds a per-instance reactive key (`f"{key}:{arg}"`) from a
  declared `MutationKey` and a keyed component's own load-key. `dirty()`/`@mutates()`/
  `ReactiveResponse()` now accept it alongside `MutationKey` members. The OOB dispatch loop
  already understands this convention with no override needed, so dirtying one instance's derived
  key reloads only that mounted instance instead of every instance of that type — the
  family-wide `MutationKey` dirty still reloads everything, unchanged. `ReactiveResponse`
  also takes a `key=` keyword that derives the per-instance key for you:
  `ReactiveResponse(ChatKeys.MESSAGE, key=message_id)`. `@mutates` takes the same idea as
  a `key=` *callable*, since it runs at decoration time before any call arguments exist:
  `@mutates(ChatKeys.MESSAGE, key=lambda message_id: message_id)` derives the key fresh
  on every call, using the decorated function's own arguments (#201).

### Removed
- `ReactiveComponent.depends_on()` removed as an overridable extension point (breaking).
  It had no callers anywhere in this codebase; cache-indexing behavior for keyed
  components is unchanged — the same computation (static `react` keys plus the
  per-instance [derived key](reactivity.md#parametric-per-instance-keys)) now runs
  internally with no override point. If you were overriding it to narrow load-cache
  indexing for a *non-keyed* component with multiple `react` keys, that capability has
  no replacement — open an issue if you need it back.

## 0.34.0 — Drag-to-reorder tabs (2026-07-18)

### Added
- `PJXTabList(reorderable=True)`: non-pinned tabs can now be drag-reordered, or moved with
  `Ctrl+ArrowLeft`/`Ctrl+ArrowRight` on a focused tab. Reordering fires a cancelable
  `pjx:tab:before-reorder` then `pjx:tab:reorder` on the group root, `detail = {id, from, to}`,
  so the consuming app can persist the new order (#180).

## 0.33.0 — Auto-coerce JSON-string tag attrs for structural props (2026-07-18)

### Added
- A tag attribute typed `list`/`dict`/a nested `BaseModel` (or one of those unioned with `None`)
  now auto-parses a JSON-looking string value (`{...}`/`[...]`) before Pydantic validates it, so
  `<Child sources="{{ sources | tojson }}"/>` just works instead of every component hand-rolling
  the same `BeforeValidator`. Fields typed as a union with `str` (e.g. `str | list`, `Slot`) are
  left untouched — a JSON-looking string there is ambiguous (#187).

## 0.32.4 — Accessibility baseline pass (2026-07-18)

### Fixed
- `PJXAccordionTrigger`'s `disabled` state only set `aria-disabled` + `tabindex="-1"` — visually
  inert, but a native `<summary>` still toggles on Enter/Space (the browser translates both into
  the same click event `pointer-events: none` doesn't block). The trigger JS now cancels that
  default action too, so a disabled item is truly non-operable (#163).
- `prefers-reduced-motion` was honored nowhere in the builtins. Open/close transitions on
  `PJXModal`, `PJXDrawer`, `PJXNotification`, `PJXToastHost`, `PJXRegionLoader`, and
  `PJXAccordionTrigger`'s chevron/`PJXEmptyState`'s chip hover now clamp to near-zero duration
  under the media query (kept as a real, near-instant animation rather than removed, since some of
  these swaps rely on `animationend` to complete their lifecycle). Continuous progress indicators
  (`PJXSpinner`, `PJXSkeleton`, `PJXPageLoader`) are intentionally left alone — they convey ongoing
  state, which WCAG 2.3.3 treats as essential motion (#163).
- `PJXAvatarStack`'s structured-dict pills used `title` alone for their name, and the `+N`
  overflow chip had no accessible name at all — `title` isn't reliable for touch/AT. Pills now also
  set `aria-label`; the overflow chip gets `aria-label="N more"` (#163).

### Added
- `PJXModalHeader`/`PJXDrawerHeader`'s title `<span>` now has a predictable `id`
  (`"{header-id}-title"`), so `PJXModal`/`PJXDrawer` can be given
  `aria-labelledby="<header-id>-title"` for an accessible name — both dialogs already get an
  implicit `role="dialog"`/`aria-modal="true"` from native `showModal()` (#163).
- Documented that icon-only `PJXButton`s need an explicit `aria-label` (passed through like any
  other attribute — no dedicated prop), and added an "Accessibility" section to the builtin
  authoring guide covering the conventions above (#163).

## 0.32.3 — Ellipsis icons + themeable PJXRegionLoader (2026-07-18)

### Added
- Vendored Lucide's `ellipsis`/`ellipsis-vertical` icons into `PJXIcon`'s icon
  set, for `…`/kebab overflow-menu triggers (e.g. a `PJXDropdown` actions
  trigger) (#200).

### Fixed
- `PJXRegionLoader`'s overlay backdrop and spinner track were hardcoded dark
  (`rgb(0 0 0 / 0.55)` / `rgb(255 255 255 / 0.1)`), reading like an error scrim
  on light surfaces and requiring every light-theme consumer to override both
  tokens by hand. Both now derive from `--text` via `color-mix`, matching the
  pattern every other builtin already uses (`PJXSkeleton`, `PJXDropdown`,
  etc.), so the overlay auto-adapts to the app's theme with no override
  needed (#179).

## 0.32.2 — Add pin/pin-off icons to PJXIcon set (2026-07-18)

### Added
- Vendored Lucide's `pin`/`pin-off` icons into `PJXIcon`'s icon set, for
  pin/unpin toggle controls (`map-pin` is a location marker, wrong semantic
  for this idiom) (#204).

## 0.32.1 — Defer remove_on_close removal until htmx requests settle (2026-07-04)

### Fixed
- A submit button carrying `data-pjx-close` inside a `remove_on_close` modal or
  drawer raced its own htmx request against the dialog's removal. When the
  response arrived after removal, htmx dispatched its `HX-Trigger` events (e.g.
  `pjx:toast`) on the now-detached requesting element — where they can't bubble
  to `PJXToastHost`'s window listener — and the response's OOB swaps were
  dropped with them, with zero client-side errors. `close()` in `pjx-modal.js`
  and `pjx-drawer.js` now defers the actual `remove()` until no descendant
  carries the `htmx-request` class; the dialog is already closed at that point,
  so the deferral is invisible (#198).

## 0.32.0 — Tag-mounted reactive components run load() on cold render (2026-06-29)

### Added
- A reactive component placed as a bare PascalCase tag is now hydrated
  automatically — no route pre-load required. `<SidebarShell/>` runs `load()`;
  keyed components like `<UserCard user_id="42"/>` run `load("42")`, with
  remaining scalar attrs overriding the loaded values. The pre-load-into-the-
  registry pattern still works and takes precedence. Mounting the same
  singleton bare twice on one page now raises a per-render id-collision error
  by design (#196).

## 0.31.0 — Infer children slot from PjxSlot field (2026-06-27)

### Added
- Components now infer their nested-children target from their `PjxSlot()`
  fields, so routing a PascalCase tag's children into a non-`content` slot no
  longer needs the `_pjx_children_field` ClassVar override. A component with a
  single `PjxSlot()` field receives tag children there automatically; multi-slot
  components disambiguate locally with `PjxSlot(children=True)` (or the new
  `Children` alias). Nesting children into a component whose target is ambiguous
  (≥2 slots, none flagged, no `content`) now raises a clear `ValueError` naming
  the candidate slots, instead of silently dropping them. Existing
  `_pjx_children_field` overrides keep working, including across subclasses. New
  public export: `Children` (#194).

## 0.30.0 — PJXLazyLoad terminal failure path (2026-06-27)

### Added
- `PJXLazyLoad` now has a terminal **failure** path. htmx never swaps on a
  non-2xx/timeout/network error and the lazy trigger is usually consumed
  (`once`), so a failed lazy load used to strand its placeholder
  (`PJXSkeleton`/`PJXSpinner`) reading "loading…" forever. A co-located
  `pjx-lazy-load.js` driver now listens for the element's own terminal
  `htmx:afterRequest` (`!detail.successful`) and replaces the placeholder with
  an inline error affordance — either the author's `error` slot or a default
  `role="alert"` message. Two new props: `error` (a raw-HTML `Slot` for custom
  error markup) and `error_text` (the default message, localizable). No retry
  is issued (#191).

## 0.29.0 — Reactive HX-Reswap and opt-in htmx redirect adaptation (2026-06-26)

### Fixed
- Reactive triggers no longer need `hx-swap="none"`: pyjinhx emits `HX-Reswap: none`
  for OOB-only `ReactiveResponse`s automatically (#188).

### Added
- `setup(htmx_redirects=True)` (env `PJX_HTMX_REDIRECTS`) adapts `3xx` redirects to
  `204 + HX-Redirect` for htmx requests, preserving `Set-Cookie` (#189).
- `ClientBackend.apply_response_directives()` exposes the response-header seam to
  custom backends.

## 0.28.5 — Reactive lazy fragments deliver their own assets (2026-06-25)

### Fixed
- A reactive component rendered as a **lazy fragment** in a reactive context (a
  non-empty mounted manifest) with no pending mutations delivered its nested
  builtin CSS/JS **neither inline nor OOB**, so the content rendered unstyled.
  The reactive primary render passed `emit_assets=False` and relied on the OOB
  tail (`_finish_with_oob`) for asset delivery — but that tail only emits assets
  for dirtied *non-primary* regions (the primary is excluded), so the primary's
  own not-yet-loaded assets fell through. `emit_assets=False` predated the
  `0.28.3` OOB-`<head>` path in `inject_assets` and is now obsolete; the primary
  renders normally and routes its missing assets through `inject_assets`, which
  emits OOB-to-`<head>` when a manifest is present (never inline) and inline only
  on a truly cold render — matching the non-reactive lazy path. Surfaced by
  nori's reactive `TableWorkbench` lazy preview (the #184 reopen).

## 0.28.4 — Fix eager asset durability across region swaps (2026-06-24)

### Fixed
- A builtin's CSS that was eagerly rendered on the cold page *inside* a region
  that later re-renders (e.g. a `PJXBreadcrumb` inside a reactive panel) no longer
  disappears on the swap, leaving the content unstyled. Cold full-page renders
  emit component assets as inline `<style data-pjx-asset>` in the body; when that
  style lives inside a swappable region, the swap deletes it and the server —
  seeing its token in `X-PJX-Assets` — correctly dedups it away, so it was never
  re-delivered. `pjx.js` now promotes the initial document's inline
  `<style data-pjx-asset>` into `<head>` on load (styles only), the durable home
  swap-delivered assets already use — making the asset survive any later swap.
  This also corrects the misdiagnosis in #184: plain `component.render()` lazy
  routes were never the problem (the client backend resolves fine through
  `BaseHTTPMiddleware` on all supported Starlette versions) (#184).

## 0.28.3 — Fix lazy-load asset stripping on swap (2026-06-24)

### Fixed
- `PJXLazyLoad` (and any root render delivered on a swap) no longer renders
  unstyled when it introduces a builtin whose CSS/JS was never collected at page
  render. Such assets were emitted as inline `<style|script data-pjx-asset>` tags
  in the swapped body, where they were stripped on the htmx swap. On a swap —
  signalled by the `X-PJX-Mounted` header `pjx.js` attaches to every request — the
  render now ships missing assets through the same OOB `<head>` channel reactive
  swaps already use (`hx-swap-oob="beforeend:head"`, deduped against `X-PJX-Assets`),
  so `pjx.js` promotes them to `<head>` and dedups against the live document. Cold
  full-page renders are unchanged: assets stay inline (#182).

### Fixed
- Inline `<script>` and `<style>` bodies are no longer HTML-escaped during
  PascalCase tag expansion. Python's `HTMLParser` delivers raw-text (CDATA)
  element bodies through `handle_data`, where the #120 round-trip re-escaping
  was corrupting the JS/CSS (`"` → `&#34;`, `&&` → `&amp;&amp;`, `<` → `&lt;`)
  and breaking the script in the browser. Raw-text element bodies now pass
  through untouched; ordinary text is still escaped (#177).

## 0.28.1 — Engine dedup & internals cleanup (2026-06-23)

### Changed
- Internal refactor removing three confirmed code duplications in the core engine
  (no behavior change):
  - A single root-tag attribute splice now handles both `data-pjx-*` and the
    OOB `hx-swap-oob` stamp — the duplicate `utils.stamp_root_attributes`
    (and its helpers) was removed, leaving `root_attrs.apply_root_attrs` as the
    sole splicer.
  - The redis and sqlite invalidation backends now share a `_decode_keys`
    payload parser and a `DEFAULT_CHANNEL` constant on `InvalidationBackend`.
  - The redundant render-cycle guard in `BaseComponent._wrap_component_value`
    was removed; `_render`'s own guard already covers every nested render.
- The invalidation channel constant is now `InvalidationBackend.DEFAULT_CHANNEL`
  (the module-level `pyjinhx.integrations.redis`/`sqlite` `DEFAULT_CHANNEL`
  constants were removed).

### Docs
- Added a mermaid sequence diagram of the reactive request → primary + OOB-swap
  round-trip to the Reactivity guide.

## 0.28.0 — HTMX data & navigation builtins (2026-06-23)

### Changed
- **Breaking:** removed `PJXPanel`/`PJXPanelTrigger`. The panel pattern is now a
  `PJXTab` used outside a `PJXTabList` — a standalone trigger (button semantics,
  `aria-current` active state) that drives a `PJXTabGroup`'s panels from anywhere
  on the page. One engine now powers both tabs and panels.

  **Migration — before:**
  ```python
  PJXPanel(
      id="workspace",
      panels={"files": "<p>Uploaded assets.</p>", "chat": "<p>Team conversations.</p>"},
  )
  PJXPanelTrigger(panel_id="workspace", panel="files", content="Files")
  PJXPanelTrigger(panel_id="workspace", panel="chat", content="Chat")
  ```
  **After:**
  ```python
  PJXTab(id="trig-files", panel="workspace-files", selected=True, content="Files")
  PJXTab(id="trig-chat", panel="workspace-chat", content="Chat")

  PJXTabGroup(
      id="workspace",
      content=(
          PJXTabPanel(id="workspace-files", content="<p>Uploaded assets.</p>").render()
          + PJXTabPanel(
              id="workspace-chat", content="<p>Team conversations.</p>"
          ).render()
      ),
  )
  ```
  Standalone trigger content must be inert (plain text or `<span>`) — the `PJXTab` wrapper is itself the interactive control.
- **Breaking:** renamed `PJXLazyPanel` → `PJXLazyLoad` and added a `tag` field
  (`"div"` / `"li"` / `"tr"`). It's no longer just a panel — it's deferred content
  that loads on a trigger (viewport reveal / region reveal / load) and swaps itself
  in. With `tag="li"`/`"tr"` it works as an **infinite-scroll sentinel** at the end
  of a `<ul>`/`<tbody>`: on reveal it `outerHTML`-replaces itself with the next batch
  plus a fresh `PJXLazyLoad`. Migration: `PJXLazyPanel(...)` → `PJXLazyLoad(...)` (same
  fields). Ships no JS.

### Added
- **Table builtins:** `PJXTable` + `PJXTableHead` / `PJXTableBody` / `PJXTableRow` /
  `PJXTableHeaderCell` / `PJXTableCell` — thin semantic wrappers over a real
  `<table>` with style tokens (`striped`, `sticky_header`, `density`, `bordered`),
  a `caption`, an opt-in sortable header (focusable button + `aria-sort`, you wire
  `hx-get`), and selectable rows (leading checkbox cell for plain-form submission).
  htmx-aware by passthrough; ships no client JS. New "pure passthrough" wiring guide
  in the htmx integration docs.
- **`PJXPaginator`:** a generated, htmx-aware pagination control — windowed page
  links (`first/prev · 1 … 4 5 6 … 20 · next/last`) driven by `page`/`total_pages`/`url`
  (a `{page}` template). Each link is a real `<a href>` and gains `hx-get`/`hx-target`/`hx-swap`
  (+`hx-push-url`) only when a `target` is set, so it degrades to plain navigation. Ships no JS.
  Pairs with `PJXTable`.

### Fixed
- **`PJXButton` loading state:** the embedded region loader no longer renders an oversized
  spinner that overflows the button — the spinner is now sized to the button (the veil still
  masks the label).
- **`PJXDropdown` trigger:** the trigger button is now themed (surface/border, like the menu)
  instead of rendering as an unstyled browser button.
- **`PJXDrawer`:** the open dialog now clips its sliding box (`overflow: hidden`), so the page
  no longer shows a transient horizontal scrollbar during the open/close animation.

## 0.27.1 — tab group width + CSS fixes (2026-06-22)

### Fixed

- **`PJXTabGroup` no longer jumps around / leaves stale space.** The group now fills its container
  (`width: 100%`) instead of shrink-wrapping to content, so it stays put when a tab is closed or a
  different panel is shown. The tab CSS was also consolidated — the dead dict-era `.pjx-tab-group__tab`
  rules were removed and the duplicate `.pjx-tab-group__list`/`__panel` rules (one of which left the
  panel body without horizontal padding) now live in a single file each, giving the panel body
  deterministic styling. (#135)

## 0.27.0 — resizable px/content floors + compound tabs (2026-06-22)

### Added

- **`PJXResizablePanel.min`/`max` accept pixel and content floors.** In addition to a percentage, a
  bound can be `"120px"` (pixels) or — for `min` — `"content"`, which floors the panel at its intrinsic
  min-content so a fixed child (e.g. a header strip) stays visible at any viewport size. Enforced via
  CSS (robust on resize) and honored exactly by drag/keyboard. (#148)

### Changed

- **`PJXTabGroup` becomes compound (breaking).** The `tabs={label: panel}` dict is replaced by
  composable parts — `PJXTabGroup` / `PJXTabList` / `PJXTab` / `PJXTabPanel` — enabling per-tab icons
  (`icon`), a close affordance (`closeable` → cancelable `pjx:tab:close` / `pjx:tab:closed`), pinned
  tabs (`pinned`), dynamic add/remove, and decoupled (inline or lazy) panels. Tabs and panels pair by
  explicit `id`/`panel`/`tab` or, when omitted, by order. Roving-tabindex keyboard (Arrows / Home /
  End / Enter / Delete) and the `pjx:reveal` lazy-panel integration are kept. Migration:
  `PJXTabGroup(tabs={"Home": home})` → `<PJXTabGroup><PJXTabList><PJXTab selected>Home</PJXTab></PJXTabList><PJXTabPanel>…</PJXTabPanel></PJXTabGroup>`. (#135)

## 0.26.0 — composable builtin parts + resizable split pane (2026-06-21)

### Changed

- **`PJXButton` collapses `start`/`center`/`end` into a single `{{ content }}` slot (breaking).**
  The prescriptive icon-text-icon layout via `start`/`center`/`end` slots is replaced by a single
  freeform `content` field — put an icon, text, or any markup there however you like.
  `variant`, `block`, `loading`, `disabled`, `type` are unchanged; the loading spinner still
  auto-appends after the content. Migration: replace `PJXButton(center="Save")` with
  `PJXButton(content="Save")`, and `PJXButton(start="<icon>", center="Add")` with
  `PJXButton(content="<icon> Add")` (or nest in tag form:
  `<PJXButton variant="primary"><PJXIcon name="plus"/> Add</PJXButton>`).
- **`PJXAccordion` is now composed of parts (breaking).** The slot-based monolith
  (`label`, `header`, `actions`) is replaced by three `{{ content }}`-composed builtins:
  `PJXAccordion` (the `<details>` shell), `PJXAccordionTrigger` (the `<summary>`, with the
  auto chevron), and `PJXAccordionContent` (the body). Actions are now an opt-in
  `<div class="pjx-accordion__actions">` placed inside the trigger. `PJXAccordionGroup` is
  unchanged. Migration: replace `<PJXAccordion label="T">body</PJXAccordion>` with
  `<PJXAccordion><PJXAccordionTrigger>T</PJXAccordionTrigger><PJXAccordionContent>body</PJXAccordionContent></PJXAccordion>`.
- **`PJXCard` is now composed of parts (breaking).** The slot-based monolith
  (`title`, `header`, `body`, `footer`) is replaced by four `{{ content }}`-composed builtins:
  `PJXCard` (the `<article>` shell), `PJXCardHeader` (with a `title` convenience that renders
  `<h3 class="pjx-card__title">`, falling back to its content), `PJXCardBody`, and
  `PJXCardFooter`. Migration: replace `<PJXCard title="T">body</PJXCard>` with
  `<PJXCard><PJXCardHeader title="T"/><PJXCardBody>body</PJXCardBody></PJXCard>`.
- **`PJXModal` is now composed of parts (breaking).** The slot-based monolith
  (`title`, `header`, `body`, `footer`, `close_label`, `close_content`) is replaced by four
  `{{ content }}`-composed builtins: `PJXModal` (the `<dialog>` shell), `PJXModalHeader` (with
  a `title` convenience and the auto-included close button), `PJXModalBody`, and
  `PJXModalFooter`. The dialog JS and behavior stay on the shell. Migration: replace
  `<PJXModal title="T">body</PJXModal>` with
  `<PJXModal><PJXModalHeader title="T"/><PJXModalBody>body</PJXModalBody></PJXModal>`.
- **`PJXDrawer` is now composed of parts (breaking).** The slot-based monolith
  (`title`, `body`, `footer`, `close_label`, `close_content`) is replaced by four
  `{{ content }}`-composed builtins: `PJXDrawer` (the `<dialog>` shell, keeping `side`),
  `PJXDrawerHeader` (with a `title` convenience and the auto-included close button),
  `PJXDrawerBody`, and `PJXDrawerFooter`. The dialog JS and behavior stay on the shell.
  Migration: replace `<PJXDrawer title="T">body</PJXDrawer>` with
  `<PJXDrawer><PJXDrawerHeader title="T"/><PJXDrawerBody>body</PJXDrawerBody></PJXDrawer>`.
- **`PJXEmptyState` collapses presentational slots into `content` (breaking).** The
  prescriptive slots (`image`, `title`, `description`, `action`, `actions`) are removed; a
  single freeform `content` field replaces them — compose whatever markup you need inside.
  `suggestions` (interactive chips) and `class_name` are unchanged. CSS tokens for the
  removed per-element rules (`--pjx-empty-state-title-size`, etc.) are also removed.
  Migration: replace `PJXEmptyState(title="No results", description="…", action="<button>…</button>")` with
  `PJXEmptyState(content="<h3>No results</h3><p>…</p><button>…</button>")`.
- **`PJXTooltip` is now composed of parts (breaking).** The two-slot monolith
  (`trigger`, `tip`) is replaced by three `{{ content }}`-composed builtins:
  `PJXTooltip` (the `<span>` shell, keeping `placement`), `PJXTooltipTrigger` (the
  focusable trigger, `tabindex="0"`), and `PJXTooltipContent` (`role="tooltip"` body).
  The tooltip JS finds parts by class within `.pjx-tooltip` and sets `aria-describedby`
  at runtime. Migration: replace `PJXTooltip(trigger="T", tip="Hint")` with
  `PJXTooltip(content=PJXTooltipTrigger(content="T").render() + PJXTooltipContent(content="Hint").render())`.

### Added

- **`PJXResizableGroup` / `PJXResizablePanel` / `PJXResizableHandle` — drag-to-resize split pane.**
  Compose panels separated by draggable handles inside a `row`/`column` group; dragging a handle
  trades space between its two neighbors (percentage sizing, responsive). Keyboard-resizable
  (Arrow / Home / End on the focusable `role="separator"` handle), `min`/`max` per panel, a
  `pjx:resize` event for app-side persistence, and nesting a perpendicular group for a resizable
  grid. (#134)

## 0.25.1 — stale `{#def#}` header warning + type-checker cleanup (2026-06-21)

### Added

- **Stale `{#def#}` header warning.** When a hand-written `BaseComponent` subclass is rendered
  and its template contains a `{#def#}` header, pyjinhx now emits a one-time `logger.warning`
  explaining that the header is ignored (the class's declared fields take precedence). The warning
  fires at most once per component name (module-level dedup set) and is silenced for classless
  components (`_pjx_classless = True`), so header-driven and factory components are unaffected.
  The check uses a cheap leading-regex on the template source file — no full header parse.

  Warning message:
  ```
  <Card>: a {#def#} header is present but a Python class is registered —
  the header is ignored. Remove the header (or the class).
  ```

### Changed

- **Type-checker clean across the package.** pyright/basedpyright (standard mode) now report zero
  errors for `pyjinhx`. The changes are behavior-preserving, and two improve the editor experience
  for library code: the class-form `ReactiveComponent.render()` / instance-form `render()` are now
  typed via a descriptor, and a keyed component's `load(cls, key)` no longer trips an
  incompatible-override error against the zero-arg abstract `load`.

## 0.25.0 — slot-escaping consistency (2026-06-19)

### Fixed

- **Builtin text fields no longer carry a misleading `str | BaseComponent` type.** Several
  builtin fields (`PJXButton.center`, `PJXModal`/`PJXDrawer`/`PJXCard`/`PJXEmptyState.title`,
  `PJXEmptyState.description`) were typed `str | BaseComponent` but rendered their string value
  **escaped** — so a passed component rendered raw while a markup string escaped, an inconsistency
  and a latent XSS footgun. These are now plain `str` (text, escaped by default), matching their
  actual behavior and the autoescape-by-default security posture. Icons/markup go in the adjacent
  `Slot` fields (`start`/`end`, `header`, `image`/`action`). A new convention test
  (`test_swept_fields_holding_components_are_slots`) enforces the invariant: any builtin field
  whose type can hold a `BaseComponent` must be a slot (children field or `Slot`-typed).

### Breaking

- `PJXButton.center`, `PJXModal.title`, `PJXDrawer.title`, `PJXCard.title`, `PJXEmptyState.title`,
  and `PJXEmptyState.description` no longer accept a `BaseComponent` value (they are now `str`).
  Pass rich/markup content through the components' slot fields instead.

### Docs

- Brought the `/pyjinhx` Claude Code skill (`docs/integrations/claude-code.md`) up to date: added an
  **Escaping & slots** section (autoescape-by-default, `Slot` opt-in, the "type matches escaping"
  convention), `Slot` in the public-API import block, `.pjx` in template auto-discovery, and
  corrected the builtins roster (37 components; added the missing `PJXAccordion`,
  `PJXAccordionGroup`, `PJXButton`, `PJXIcon`).

## 0.24.1 — classless content escape fix (2026-06-19)

### Fixed

- **Classless / undeclared `content` children no longer render HTML-escaped.** When a
  component received inner content but did not *declare* a `content` field (a classless
  `{#def … #}` component, or a subclass without `content`), `{{ content }}` was autoescaped,
  forcing `{{ content | safe }}`. `_build_template_context` only slot-wrapped *declared*
  fields; the children field arriving as a pydantic extra was missed. The extras loop now
  slot-wraps it too (via the existing `_is_slot_field` check), so inner content renders raw
  regardless of whether the receiving component declares `content`. (#125)

## 0.24.0 — .pjx template extension (2026-06-19)

### Added

- **`.pjx` template extension.** Templates can now use the `.pjx` extension alongside
  `.html` and `.jinja`. `.pjx` is tried first during auto-discovery, so a `widget.pjx`
  takes precedence over a co-located `widget.html`/`widget.jinja`. The extension list is
  centralized in `pyjinhx.utils.TEMPLATE_EXTENSIONS`.

## 0.23.2 — classless component assets (2026-06-19)

### Fixed

- **Classless / `{#def#}` / `component()` components now collect co-located CSS/JS.** Assets
  co-located with template-only components (built via the `{#def … #}` prop-header or via
  `component("Name")`) were never inlined because the asset guard only checked for the exact
  `BaseComponent` class name, missing the dynamically-named subclasses those paths produce.
  Added a `_pjx_classless` ClassVar marker set on all dynamically-built subclasses and broadened
  the guard to include it; the factory render path now also resolves the template path so
  `apply_component_render_assets` can locate the asset directory. (#122)

## 0.23.1 — security & slot fixes (2026-06-19)

### Fixed

- **Autoescape was defeated for components containing nested PascalCase tags.**
  HTML entities produced by autoescape were decoded during tag expansion (the
  `HTMLParser`-based tag parser decoded entities back into raw text), re-emitting
  escaped scalars as raw HTML and reopening the XSS hole for any component that
  embeds a nested tag (e.g. `PJXAccordion`, `PJXButton` loading state) — including
  user components that embed builtin tags. The tag parser now re-escapes emitted
  text, so entities survive the round-trip while slot HTML structure and
  attributes (passed through verbatim) are untouched. (#120)
- **Several builtin icon/element slots were escaping their string values.** The
  0.23.0 `Slot` migration missed `PJXButton.start`/`end`, `PJXDropdown.trigger`,
  `PJXTooltip.trigger`, and `PJXModal`/`PJXDrawer.close_content`, so a string
  value (e.g. an inline icon) HTML-escaped instead of rendering. Also fixed
  `PJXAccordion.header`/`actions`: their `Slot | None` annotation silently dropped
  the slot marker (`Optional[Annotated[...]]` loses the metadata) — the marker now
  sits on the outer `Annotated[str | BaseComponent | None, PjxSlot()]`. (#118)

## 0.23.0 — autoescape by default (2026-06-18)

### Added

- **Autoescape by default.** Template output is now HTML-escaped (Jinja runs with
  `autoescape=True`): scalar props, text, attribute values, and loop-derived
  values are escaped, closing the default XSS hole. (#113)
- **`Slot` type** (`from pyjinhx import Slot`) — declares a raw-HTML field
  (`str | BaseComponent`) whose string value renders unescaped. Works on scalar
  fields and on `Slot`-annotated `list`/`dict` collections (string elements
  render raw). A component's children/`content` field is always a slot; nested
  `BaseComponent` values render raw via `__html__`. (#113)

### Breaking

- **Scalar values are now HTML-escaped.** Strings that previously rendered raw
  (`<b>x</b>`) now escape to entities. Raw HTML in a scalar field requires an
  opt-in: declare the field as `Slot`, use `{{ value|safe }}` in the template, or
  pass a `BaseComponent` instance. Builtin slot fields are pre-typed `Slot` and are
  unaffected. See the [migration guide](docs/migration.md). (#113)

## 0.22.0 — issue batch: AccordionGroup, accordion actions, avatar/empty-state data, icons; swap-asset fix (2026-06-18)

### Added

- **`PJXAccordionGroup`** — a first-class builtin that treats a set of
  `PJXAccordion`s as one group, with `mode="exclusive" | "multi"` and a `gap`.
  Exclusive-open is coordinated by a small guarded-IIFE script. (#106)
- **`PJXAccordion` `actions` slot** — non-toggling action buttons (restore /
  delete, …) pinned to the end of the trigger. Clicks inside it `preventDefault()`
  the native `<summary>` toggle *without* `stopPropagation()`, so the buttons'
  own htmx/Alpine handlers still fire. (#103)
- **`PJXAvatar`** accepts an arbitrary pixel/CSS size (`size: str | int`); the
  named tokens (`sm`/`md`/`lg`) still emit the `pjx-avatar--{size}` class. (#77)
- **`PJXAvatarStack`** accepts structured `dict` items
  (`initials`/`color`/`alt`/`name`) and renders its own pills, alongside the
  existing string / component shapes. (#77)
- **`PJXEmptyState` suggestion chips** (`suggestions`) — a first-class
  "click a chip → dispatch an event" pattern (the event name is read from a
  `data-*` attribute, never interpolated into JS). (#77)
- Three icons added to the vendored Lucide subset — `building`,
  `triangle-alert`, `brain` (and a stale `alert-triangle` name corrected). (#99)

### Fixed

- **Swap-delivered head assets now reach the page.** The 0.19.0 mechanism
  emitted `hx-swap-oob="beforeend:head"` fragments, but htmx core silently drops
  OOB swaps targeting `<head>` — so reactive swap-ins needing assets absent at
  cold load rendered unstyled. `pjx.js` now applies those `data-pjx-asset`
  `<style>`/`<script>` elements to `<head>` itself. (#105)

## 0.21.1 — single root-attribute stamp pass (2026-06-18)

### Changed

- Internal: the renderer stamps reactive `data-pjx-*` and pass-through
  `extra_attrs` onto the root element in a single pass (previously two
  back-to-back locate-and-rebuild passes). Behavior-preserving; reactive root
  attribute order may differ.

## 0.21.0 — htmx ships with the runtime (2026-06-18)

### Added

- htmx (the reactive transport `pjx.js` depends on) is now vendored and inlined
  ahead of `pjx.js` on reactive root renders, so reactivity works without
  manually adding an htmx `<script>`. The inlined copy self-guards
  (`if (!window.htmx)`) and never double-loads when the page already has htmx.
- `setup(inject_htmx=False)` / `PJX_INJECT_HTMX=false` opts out for apps that
  manage their own htmx. `pjx.js` now logs a `console.error` when htmx is
  missing instead of failing silently. Regenerate the vendored copy with
  `scripts/vendor_htmx.py`.

## 0.20.0 — `{#def#}` prop headers for classless components (2026-06-18)

### Added

- A template-only component may declare its props in a leading
  `{#def title: str, count: int = 0 #}` header; pyjinhx parses it safely (via
  `ast`, no code execution) into a validated pydantic model — so classless
  components get defaults, required-checks, and type coercion without a Python
  class. Applied on both the `<Tag/>` path and the `component()` factory.

## 0.19.1 — gallery polish + Dropdown/Popover defaults (2026-06-18)

### Added

- Component gallery: multi-variation boxes (badge/button/icon/…), a
  first-variation-only code snippet, a fixed Skeleton rendering, and a
  Notification replay button.

### Fixed

- `PJXDropdown` menu items get sensible default styling (they were unstyled
  native buttons); `PJXPopover` panels get default content padding.

## 0.19.0 — structural builtins, INLINE swap assets, REFERENCE removed (2026-06-18)

### Added

- New structural builtins: **`PJXIcon`** (vendored Lucide set), **`PJXButton`**,
  **`PJXAccordion`**.
- Reactive OOB swaps deliver missing **INLINE** component assets (CSS/JS),
  deduped by a client-reported token (`X-PJX-Assets`). (See the 0.22.0 fix above
  for the `<head>`-delivery follow-up — #96, #105.)

### Removed (breaking)

- The `REFERENCE` asset mode and its URL-emission / resolver APIs
  (`set_asset_url_resolver`, `set_default_runtime_url`, …). `AssetMode` is now
  `{INLINE, NONE}`. For external/CSP/CDN delivery, render in `NONE` and serve a
  bundle built from `Finder.all_assets()`.

## 0.18.0 — single-root invariant + universal attribute pass-through (2026-06-17)

### Added

- Inline attributes on any PascalCase tag are injected onto the component's
  root element automatically (new `root_attrs` module), and every component is
  enforced to render exactly one root element.

### Changed

- `collect_extra_attrs` now returns a dict (replacing `render_extra_attrs`); the
  `extra_attrs_html` template token is dropped from builtins. `class_name`
  guidance scoped to builtins in the docs.

## 0.17.0 — ReactiveResponse accepts mutation keys (2026-06-17)

### Added

- `ReactiveResponse(*keys)` dirties the given mutation keys and fans out the
  OOB swaps in one call.

## 0.16.0 — ReactiveResponse class (2026-06-17)

### Changed (breaking)

- `reactive_response()` is replaced by the `ReactiveResponse` class.

## 0.15.0 — `component()` factory + setup wiring (2026-06-17)

### Added

- `component(name)` factory for html-only (classless) components.
- `dirty()` for imperative reactive-key dirtying.
- `setup()` wires the `components_root` Jinja environment and mounts
  `static_root`.

### Changed

- Removed `pyjinhx_lifespan`; `setup()` and backend wiring tidied.

## 0.14.0 — PjxContext method injection (2026-06-15)

### Added

- `PjxContext` is injected into component instance methods, classmethods, and
  staticmethods that declare it (threaded through bound args, so positional-only
  params work).

## 0.13.0 — OOB swaps ride along any render (2026-06-13)

### Added

- Any component's `.render()` now appends out-of-band swaps for dirtied mounted
  reactive regions when a client backend is active and mutations occurred — not
  only `ReactiveComponent.render()`. A route that mutates state and returns a
  non-reactive command-result view now updates mounted read-models with no
  wrapper. Fan-out happens once per request scope and never double-swaps a
  region already present in the response body.
- `pyjinhx.reactive.reactive_response(html)` — escape hatch attaching the same
  fan-out to responses that render no component (raw strings, `204`).

### Breaking changes (0.12.x → 0.13.0)

- `setup()` keyword `load_context_factory` is renamed `context_factory`. The
  old name is silently ignored (absorbed by `**kwargs`), so update call sites.

## 0.12.0 — PJX prefix on all builtins (2026-06-12)

### Breaking changes (0.11.x → 0.12.0)

- All builtin components are renamed with a `PJX` prefix, in Python and in
  tag form: `Avatar` → `PJXAvatar`, `<Modal/>` → `<PJXModal/>`, etc. The old
  names are gone (no aliases); they are now free for application components.
- Builtin CSS classes and auto-generated component ids use the `pjx-` prefix
  (was `px-`): `px-modal__inner` → `pjx-modal__inner`, auto ids `px-1` →
  `pjx-1`.
- The builtin browser API namespace is `window.pjx` (was `window.px`):
  `px.modal.open(...)` → `pjx.modal.open(...)`; DOM events `px:*` → `pjx:*`
  (e.g. `px:toast` → `pjx:toast`, `px:reveal` → `pjx:reveal`).
- `pascal_case_to_snake_case` / `pascal_case_to_kebab_case` are acronym-aware:
  `HTMLBlock` now resolves to `html_block.html` (was `h_t_m_l_block.html`).
  Rename template files for components whose class names contain consecutive
  capitals.
- Single-capital tags (e.g. `<X/>`) are no longer parsed as components.

Migration: prefix builtin imports and tags with `PJX`, and update CSS
selectors, `window.px.*` calls, and `px:*` event listeners to `pjx`. See
docs/migration.md for the full cheat sheet.

## 0.11.0 — nori migration fixes (2026-06-12)

Fixes for every finding from the nori 0.5.2 → 0.10.1 migration (#67, #68),
landed as PRs #69–#75.

### Breaking changes (0.10.x → 0.11.0)

- Registering two different component classes under the same name from
  different source files now raises `TypeError` instead of silently
  overwriting based on import order (#74). Same-file re-registration
  (autodiscovery, reload) is still allowed. To intentionally shadow a
  builtin: `class Avatar(BaseComponent, pjx_replace=True)`.
- Stray PascalCase tag attributes on **builtin** components now render onto
  the component's root element instead of being silently dropped
  (`<PopoverTrigger title="hello" hx-post="/x"/>` works) (#75). User
  components keep extras-as-template-context semantics.

### Fixed

- Parser no longer logs a `WARNING` for every plain HTML closing tag on
  well-formed input; the warning now fires only for genuinely interleaved
  closes around an open component tag (#68, #69).
- Render explosion fixed: registry peers injected into render contexts are
  consumed lazily (rendered only when a template actually references them),
  instead of eagerly re-rendered in every component's context. A page with 5
  registered siblings went from 32,784 renders to 2 (#72).
- The pjx.js client runtime is injected once per `Registry.request_scope()`,
  not once per top-level `render()` call — multi-root page assembly no longer
  duplicates the runtime (#70).
- Modules using `from __future__ import annotations` (PEP 563) can declare
  `Annotated[..., PjxKey()]` fields — string annotations are now resolved
  during class definition (#71).
- `<Modal>children</Modal>` maps children into `body` instead of silently
  discarding them; same for `Drawer`, `Card`, and `Alert` (#75).
- A keyed `load()` that explicitly pins an id equal to the kebab-cased class
  default keeps it; only defaulted ids get the `-{key}` suffix (#73).

### Changed

- `extra_attrs` values may contain `"` — they're emitted single-quoted
  (htmx `hx-headers`/`hx-vals` JSON now expressible); values containing both
  quote types are rejected (#75).
- Modal and Drawer close-button glyph is configurable via `close_content`
  (defaults to `✕`) (#75).
- Builtin CSS token defaults moved from `:root` to zero-specificity
  `:where(:root)`, so app-level `:root` overrides win regardless of bundle
  order (#73).

### Docs

- Retroactive note: `render()` now really returns `markupsafe.Markup` at
  runtime, matching its long-standing annotation (older versions, 0.5.2
  included, unescaped to a plain `str` before returning despite the `-> Markup`
  annotation). This silently changed concatenation: `pane.render() + raw_html_str`
  HTML-escapes the right-hand string, per markupsafe semantics. If you
  concatenate rendered output with raw HTML strings, use
  `str(pane.render()) + raw` or `pane.render() + Markup(raw)`.

## 0.10.1 — Render-cycle guard + Tooltip tag children (2026-06-11)

### Fixed

- Registered components that cross-reference each other inside
  `Registry.request_scope()` no longer recurse infinitely (#64). A render-stack
  guard on the session (keyed by type + id) renders cyclic references empty and
  logs a `render cycle suppressed` warning; sequential reuse and same-id
  components of different types are unaffected.
- `<Tooltip>text</Tooltip>` maps children to `tip` again (the v2 tag parser
  hardcoded `content`, which Tooltip lacks — text was silently dropped). Tag
  children now target a per-class field (`BaseComponent._pjx_children_field`).
- Supplying both children and the children-target attribute on one tag raises a
  clear `ValueError`; the attribute-only form (`<Notification content="hi"/>`),
  which previously raised a spurious `TypeError`, now works.

## 0.10.0 — Component aliasing via subclassing (2026-06-11)

A component subclass now resolves to its nearest ancestor's template and assets
through the MRO, so builtins can be subclassed into reactive components with no
templates of their own: `class LiveBadge(ReactiveComponent, Badge, react={Keys.TASKS})`.

### Added

- MRO-aware template/asset resolution: template, CSS, and JS each resolve
  independently to the nearest ancestor that ships the file — ship only
  `live-badge.css` and you replace the CSS while keeping the base template and JS.
- Safety guard: a class may have at most one concrete component base;
  `class X(Badge, Card)` raises at class definition. Framework bases
  (`ReactiveComponent`) don't count toward the limit.
- `TemplateNotFound` now lists every candidate tried across the whole MRO.
- Docs: "Making builtins reactive" recipe in the reactivity guide.

## 0.9.0 — `react=` class keyword + gallery polish (2026-06-10)

### Breaking changes (0.8.0 → 0.9.0)

- `reacts_to: ClassVar[set[str]]` is removed. Declare state keys as a class
  keyword: `class Counter(ReactiveComponent, react={Keys.TODOS})`. The old
  declaration raises a `TypeError` pointing at the new syntax.
- Both `react=` and `@mutates` accept only `MutationKey` members; bare strings
  raise `TypeError` (decoration time for `@mutates`). See the
  [migration guide](https://paulomtts.github.io/pyjinhx/migration/) for the 0.8 → 0.9 section.

### Docs

- Component gallery demos are centered in their iframes, and every snippet shows
  `.render()` on the top-level component.

## 0.8.0 — Builtins v2 (2026-06-10)

Every builtin now follows one contract: optional auto-generated `id`, `class_name`,
`extra_attrs` (validated dict rendered on the root), all copy as props (aria-labels included),
headless IIFE JS under the single `window.px` namespace, cancelable `px:*:before-*` hook events,
and a documented DOM contract. New builtins: ConfirmDialog, PromptDialog, ToastHost,
AvatarStack, PageLoader (28 exported components).

### Added

- Five new form-control builtins (33 exported components total): `ChipInput`, `FormField`,
  `PasswordInput`, `SegmentedControl`, `ToggleSwitch`.

### Breaking changes (0.7.x → 0.8.0)

| 0.7.x | 0.8.0 |
|---|---|
| `openModal(id)` / `closeModal(id)` + `onclick` | `px.modal.open/close(id)`, or `data-px-open="<id>"` / `data-px-close` |
| `openPxDrawer` / `closePxDrawer` | `px.drawer.open/close(id)` + the same data attributes |
| `togglePxDropdown(id)` / `closePxDropdown(id)` | gone — Dropdown wires `data-px-toggle`; the shared popover JS owns the behavior |
| `Dropdown(menu="...")` | `Dropdown(items=[...], menu_label="...")` |
| `Popover(content=, card_content=, position=, backdrop=)` (hover card) | compound `Popover` + `PopoverTrigger` + `PopoverPanel` (click toggle) |
| `dismissPxAlert(id)` | `data-px-close` inside the alert; hooks `px:alert:before-dismiss`/`dismiss` |
| `showNotification(id)` / `hideNotification(id)` | auto-shows on mount (`autoshow=True`); `px.notification.show/hide(id)` |
| `showLoadingOverlay` / `hideLoadingOverlay` / `resetLoadingOverlay` | `px.loader.region.show/hide/reset(id)`; also works as an `hx-indicator` target |
| `LoadingOverlay` component | renamed `RegionLoader` (same behavior; also an `hx-indicator` target) |
| `LazyPanel(trigger=...)` incantations for panels | `LazyPanel(when="reveal")` (`px:reveal` on `[data-px-region]`, + cancelable `px:before-reveal`) |
| `BaseComponent.id` required; empty id raised | optional — omitted/falsy ids become `px-<n>` (reactive components need stable ids, defaulted to the kebab-cased class name; pass explicit ids for instance-keyed rows) |
| Hardcoded `aria-label="Close"`/`"Dismiss"`/`"Submenu"`/`"Tabs"`/`"Loading"` | label props with English defaults |
| Tag instance-reuse updates skipped validation | updates re-validate per-field through pydantic |

Unchanged on purpose: `Drawer.side` keeps `left|right|bottom`; Panel/PanelTrigger/Tooltip/Card
public APIs are unchanged.

### Framework

- Extra `js`/`css` assets (`BaseComponent.js/css`) now collect for nested components, not just
  the render root.
- Autodiscovery import failures and unregistered-sibling-class fallbacks warn instead of
  failing silently.
- `Finder.all_assets()` + a documented one-bundle deployment recipe.
- Golden-HTML snapshot harness for all builtins (`tests/golden/`).
