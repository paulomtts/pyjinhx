# Builtin conventions

Every pyjinhx builtin follows the same contract, so knowing one means knowing all of them.

## The contract

1. **`id` is optional.** Omit it and pyjinhx generates `pjx-<n>`. Pass one when you need a stable
   hook (CSS, htmx targets) — and always for reactive components, whose OOB targeting requires
   stable identity across renders.
2. **`class_name`** appends your classes to the root element: `PJXBadge(label="New", class_name="pill")`.
3. **`extra_attrs`** passes extra attributes (validated — values may not contain `"`) onto the root element — the carrier for
   `hx-*`, `data-*`, `aria-*`, or Alpine directives:
   `PJXAlert(body="Prices may change.", extra_attrs={"hx-get": "/refresh", "hx-trigger": "every 30s"})`.
   Builtins are strict: an attribute they do not declare, written inline on the tag
   (`<PJXCard hx-get="/orders">`), raises a `ValidationError`. In a template, pass it as JSON:
   `<PJXCard extra_attrs='{"hx-get": "/orders"}'>` (see
   [Attribute pass-through](#attribute-pass-through) below).
   Every builtin has the field, `PJXIcon` and `PJXAccordion` included. `PJXDropdown` inherits it
   from `PJXPopover` but does not render it yet.
4. **All copy is props.** Every user-visible string, aria-labels included, has an English default
   you can replace: `PJXModalHeader(title="Excluir?", close_label="Fechar")`.
5. **JS is headless.** Builtin JavaScript never writes inline styles for state — visibility and variants are classes/attributes; computed positioning coordinates (tooltip/popover placement) are the one sanctioned inline-style use. Communication is through `pjx:*` DOM events and `data-pjx-*` attributes; programmatic APIs live under the single `window.pjx` namespace.
   An internal helper defaults to exposed, not closure-private, whenever a consuming app is
   likely to want to compose it — DOM construction for a builtin's own markup shape
   (`pjx.buildChip`), geometry/positioning math (`pjx.popoverPosition`), and the like. Keep the
   helper's own name as its `pjx.*` property name (`pjx.popoverPosition = popoverPosition;`); only
   reach for a per-builtin namespace object (`pjx.modal`, `pjx.drawer`) when there's more than one
   related entry point to group.
   Async-state JS follows the runtime's concurrency pattern: a ref-count per scope,
   release keyed to each request's `loadend` (terminal on load, error, abort, and
   timeout), and state re-applied after `htmx:afterSettle` for nodes a swap replaced
   mid-flight.
6. **The DOM contract is API.** Each builtin's documentation ends with a "DOM contract" block —
   stable classes, `data-pjx-*` attributes, events, state attributes. We version those like code.
7. **Output is escaped by default.** Scalar props, text, attributes, and loop values are
   HTML-escaped. A builtin's children/`content` field and any field typed `Slot` (e.g. `PJXCardBody.content`, a tab group's `tabs`) render raw HTML, as do nested `BaseComponent` values. See
   [Escaping & slots](components.md#escaping-and-slots) for the full rule and escape hatches.
8. **Type matches escaping.** A field's annotation must reflect whether it renders raw: text
   fields (titles, labels, descriptions) are plain `str` and stay escaped; raw-HTML/icon/component
   fields are `Slot` (or the children field). A field is never typed `str | BaseComponent` unless
   it is a slot — otherwise a component renders raw while a string escapes, an inconsistency that
   is also an XSS footgun. `tests/unit/rendering/template_context/test_slot_type.py` enforces this.

## Events and hooks

Interactive builtins fire a two-tier event vocabulary on their root element (all bubble):

- `pjx:<component>:before-<verb>` — **cancelable**. `event.preventDefault()` aborts the action.
  `detail = {reason, trigger}` with `reason ∈ {"escape","backdrop","api","trigger"}`.
- `pjx:<component>:<verb>` — fired after the DOM change. Not cancelable.

Shared vocabulary: `pjx:before-reveal` / `pjx:reveal` fire on any `[data-pjx-region]`
(PJXTabPanel bodies) when it is shown — `PJXLazyLoad(when="reveal")` builds on it; `pjx:toast` is the
input event PJXToastHost listens for (htmx fires it from `HX-Trigger` response headers); `pjx:close` is
the input event PJXModal and PJXDrawer listen for, with `detail = {ids: [...]}`, usually fired from an
`HX-Trigger-After-Settle` response header.

```js
document.getElementById("confirm-del").addEventListener("pjx:modal:before-close", (e) => {
    if (hasUnsavedChanges()) e.preventDefault();
});
```

## Declarative attributes

| attribute | effect |
|---|---|
| `data-pjx-open="<id>"` | click opens that PJXModal / PJXDrawer |
| `data-pjx-close` | click closes the nearest enclosing dismissible |
| `data-pjx-toggle="<id>"` | click toggles that PJXPopover / PJXDropdown menu |
| `data-pjx-loader` | requests from this subtree show the PJXPageLoader |
| `data-pjx-region` | marks a show/hide region (emits `pjx:reveal`) |
| `data-pjx-autoshow` | PJXNotification auto-shows when this attribute is present on mount |

## The `window.pjx` namespace

`pjx.modal` · `pjx.drawer` · `pjx.popover` · `pjx.graph` (mount/get/panel) · `pjx.rosterPicker` (values/open/close) · `pjx.select` (get/set/open/close) ·
`pjx.notification` · `pjx.loader.region` (region busy-state) ·
`pjx.pageLoader` (page navigation) · `pjx.toast` · `pjx.popoverPosition` (trigger/panel/viewport
geometry) · `pjx.buildChip` (a chip's label/hidden-input/remove-button markup). Open/close/show/hide
functions return `false` when a `before-*` hook canceled the action.

## Attribute pass-through

Inline tag attributes that are not declared fields of a component are automatically injected
onto that component's root element. This applies to template-only (classless) components, those
built by a `{#def#}` header or `component()`, with no template boilerplate required.

Builtins and other `BaseComponent` subclasses are strict (`extra="forbid"`): an undeclared
attribute raises a `ValidationError`, on a tag as in Python. Pass it through `extra_attrs`
instead, as JSON on a tag:

```html
<!-- hx-get and data-label land on the root of PJXCard -->
<PJXCard id="my-card" extra_attrs='{"hx-get": "/orders", "hx-trigger": "every 5s", "data-label": "orders-panel"}'/>
```

**Override semantics:** an inline attribute replaces any same-named attribute the template
already hardcodes on its root, including `class` and `style` (full replace, not merge).

**Props vs. pass-through:** declared fields (Python class attributes) are consumed as props —
they flow into the template context and are **not** injected onto the root. Only non-declared
("stray") attributes and explicit `extra_attrs` are injected. For template-only components
(no declared fields), all attributes inject onto the root and are also available as template
variables.

For builtins specifically, `class_name` is the right way to append CSS classes (it concatenates onto the
template's root class). Use inline `class="..."` or `extra_attrs={"class": "..."}` only when
you want to **replace** the root class entirely.

## Accessibility

pyjinhx builtins replace a third-party component library, so they own the WAI-ARIA baseline a
library would otherwise amortize across its users. The contract, by pattern (see the
[WAI-ARIA APG](https://www.w3.org/WAI/ARIA/apg/patterns/) for the authoritative spec per widget):

- **Native elements first.** `PJXAccordion` (`<details>/<summary>`) and `PJXModal`/`PJXDrawer`
  (`<dialog>` + `showModal()`) get keyboard interaction, focus trapping, and — for
  dialogs — an implicit `role="dialog"`/`aria-modal="true"` for free from the browser. Prefer a
  native element over hand-rolled ARIA state whenever one fits the pattern.
- **Disabled means non-operable, not just inert.** `aria-disabled` + `tabindex="-1"` alone doesn't
  stop a native element's default action (e.g. a `<summary>` still toggles on Enter/Space); cancel
  the default action explicitly, as `PJXAccordionTrigger`'s JS does.
- **Accessible names for icon-only/non-text content.** A builtin whose own markup needs a name
  has a prop for it, under rule 4: `PJXIcon(label=...)`, `PJXTooltipTrigger(label=...)`,
  `PJXCarousel(label=...)`, `PJXModalHeader(close_label=...)`, `PJXBreadcrumb(aria_label=...)` and
  so on. Where a builtin has no such prop (an icon-only `PJXButton`, say), pass
  `aria-label`/`aria-labelledby` through `extra_attrs`. On `PJXIcon` and `PJXTooltipTrigger` an `aria-label` in
  `extra_attrs` wins over `label`, in any letter case. Where a template composes two builtins that need to reference each other
  (e.g. `PJXModal` + `PJXModalHeader`'s title), the referenced part exposes a predictable `id`
  (`"{header id}-title"`) rather than the pair auto-wiring a hidden dependency.
- **`prefers-reduced-motion`** is honored on any transform/opacity transition tied to open/close
  state (modal, drawer, notification, toast, region-loader, accordion chevron) by clamping
  `animation-duration`/`transition` under the media query — not by removing the animation, since
  some of that lifecycle is driven by `animationend`. Continuous progress indicators (`PJXSpinner`,
  `PJXSkeleton`, `PJXPageLoader`) are exempt: they convey ongoing state, which WCAG 2.3.3 treats as
  essential motion.

## Single-root rule

Every component template must render exactly **one** top-level HTML element. Rendering a
template that produces zero or two or more sibling top-level elements raises a `ValueError`
naming the component. This is enforced at render time so conditional roots resolve
naturally:

```jinja
{# OK — renders to exactly one root regardless of branch taken #}
{% if href %}<a href="{{ href }}">{{ label }}</a>{% else %}<button>{{ label }}</button>{% endif %}
```

Comments and whitespace surrounding the root element are ignored. Fragments (React-style
`<>…</>`) are not supported.

## Theming

Builtins read `--pjx-*` component tokens that default to the shared `--pjx-*` theme tokens.
Re-skin globally in one block:

```css
:root {
  --pjx-modal-bg: var(--pjx-color-surface);
  --pjx-card-radius: var(--pjx-radius-lg);
}
```

or per-context: `.settings-pane { --pjx-card-bg: var(--pjx-color-surface-alt); }`.
