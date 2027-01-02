# Components

The built-in `pyjinhx.builtins` components, rendered here at docs build time. Each shows a live render and its PascalCase HTML; expand the accordions for props, style tokens, the DOM contract, and the Python form. Import them from `pyjinhx.builtins` (see the [API index](reference/public-api.md)). `PJXLazyLoad` needs a backend, so it has no live render.

**Conventions:** Markup classes use the **`pjx-`** prefix; overrides use **`--pjx-`** custom properties. Builtin CSS also reads the shared **`--pjx-*` theme tokens** (`--pjx-color-surface`, `--pjx-color-border`, `--pjx-color-text`, `--pjx-radius-md`, `--pjx-shadow-md`, `--pjx-color-brand`, …), each with a literal light fallback, so builtins render without any app CSS; see [Theming](guide/theming.md) to turn the default theme on or map your design system onto them. See [builtin-conventions.md](guide/builtin-conventions.md) for the full per-component contract (auto-id, `class_name`, `extra_attrs`, `js`/`css`, headless IIFE JS under `window.pjx`, cancelable `pjx:*:before-*` events). Every component inherits `id` and `render()` from [BaseComponent](api/base-component.md); most builtins additionally declare their own `js`/`css`, `class_name`, and `extra_attrs` fields. `id` is omitted from the props tables below.

**Children-vs-`content` tag gotcha (children-mapping components):** Several components map children to a single attribute (e.g. PJXNotification `content`, PJXTooltip `content`). If you write these as [PascalCase tags](guide/tags.md) in a template, do **not** supply both child text and the corresponding attribute on the same tag—use body text as the child *or* the attribute, not both.

**Backdrop click (PJXModal and PJXDrawer):** Both render a native `<dialog>`; a document `click` listener treats a click whose target is the `<dialog>` root itself (the backdrop) as a close. Any native `<dialog>` clicked directly is affected—use unique ids and avoid stacking multiple dialogs unless you adjust this.

## Static

### PJXAlert

Inline status banner. **Assets:** `pjx_alert.css`, `pjx_alert.js`.

<!-- demo: PJXAlert -->

```html
<PJXAlert variant="info" title="Heads up" body="A new version is available."/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `variant` | literal | `"info"` | `info`, `success`, `warning`, `error` → `pjx-alert--{variant}`. |
    | `title` | `str` | `""` | Optional heading. |
    | `body` | `str \| BaseComponent` | `""` | Main copy. |
    | `dismissible` | `bool` | `False` | When `True`, renders a dismiss button with `data-pjx-close`. |
    | `dismiss_label` | `str` | `"Dismiss"` | `aria-label` for the dismiss button. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-alert-radius` | `var(--pjx-radius-md)` |
    | `--pjx-alert-padding` | `0.875rem 1rem` |
    | `--pjx-alert-border` | `var(--pjx-color-border)` |
    | `--pjx-alert-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-alert-title-size` | `var(--pjx-font-size-sm)` |
    | `--pjx-alert-body-size` | `var(--pjx-font-size-sm)` |
    | `--pjx-alert-dismiss-color` | `var(--pjx-color-text-muted)` |

??? note "DOM & classes"

    Root `.pjx-alert` (state: `.pjx-alert--dismissed` — set by JS, hides via `display: none`).
    `data-pjx-close` inside triggers dismissal.
    Events: `pjx:alert:before-dismiss`* (cancelable), `pjx:alert:dismiss` — `detail = {reason: 'trigger', trigger}`.

    **Classes:** `pjx-alert`; variant modifiers `pjx-alert--info`, `--success`, `--warning`, `--error`; dismissed state `pjx-alert--dismissed`; `pjx-alert__inner`, `__text`, `__title`, `__body`, `__dismiss`. Each variant takes its background, border and text colour from the matching status tokens: `--pjx-color-info-subtle`, `--pjx-color-info-border` and `--pjx-color-info-text` for `--info`, and the same `-subtle` / `-border` / `-text` triple of `--pjx-color-success`, `--pjx-color-warning` and `--pjx-color-error` for the others.

??? note "Python"

    ```python
    PJXAlert(variant="info", title="Heads up", body="A new version is available.")
    ```

### PJXAvatar

Image or initials in a circle. **Assets:** `pjx_avatar.css` only.

<!-- demo: PJXAvatar -->

```html
<PJXAvatar initials="JD" size="sm" alt="Jane Doe"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `src` | `str` | `""` | Image URL; when empty, initials fallback is shown. |
    | `alt` | `str` | `""` | `img` alt text; also used as `title` on initials. |
    | `initials` | `str` | `""` | Up to two characters (trimmed/capped in validation). |
    | `size` | `str \| int` | `"md"` | Named token (`sm`, `md`, `lg`) **or** an arbitrary pixel size (`int`) or CSS length string (`"36px"`, `"2.5rem"`). Named tokens emit the BEM modifier class; an int/CSS length renders `width`/`height` inline. |
    | `shape` | `Literal["circle", "square", "hexagon", "diamond", "triangle"]` | `"circle"` | `"circle"` is the implicit default and emits no modifier class; the others emit `pjx-avatar--{shape}`. |
    | `color` | `str` | `""` | Inline `background` color (e.g. `"#4f46e5"`, `"hsl(240 60% 50%)"` ). |

    **Arbitrary pixel sizing:** pass an `int` for a pixel size or any CSS length string for a custom size. This bypasses the named-token classes so the avatar can be sized by data rather than the three design-system tokens.

    **Non-circle shapes:** `hexagon`, `diamond`, and `triangle` are cut with `clip-path`, which clips the border along with the shape — expect a straight-edged border on those, not a rounded one.

<!-- demo: PJXAvatarShapes -->

```html
<PJXAvatar initials="JD" size="lg" shape="hexagon" alt="Hexagon"/>
```

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-avatar-sm` | `2rem` |
    | `--pjx-avatar-md` | `2.5rem` |
    | `--pjx-avatar-lg` | `3.25rem` |
    | `--pjx-avatar-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-avatar-fg` | `var(--pjx-color-text-muted)` |
    | `--pjx-avatar-border` | `var(--pjx-color-border)` |

??? note "DOM & classes"

    Root `.pjx-avatar`; no JS API.

    **Classes:** `pjx-avatar`, `pjx-avatar--sm|md|lg` (named tokens only), `pjx-avatar--square|hexagon|diamond|triangle` (non-circle shapes only), `pjx-avatar__img`, `pjx-avatar__initials`.

??? note "Python"

    ```python
    PJXAvatar(initials="JD", size="sm", alt="Jane Doe")
    PJXAvatar(initials="JD", size="lg", shape="hexagon", alt="Jane Doe")
    ```

### PJXAvatarStack

Overlapping row of avatars with optional overflow count. **Assets:** `pjx_avatar_stack.css` only.

<!-- demo: PJXAvatarStack -->

```html
<PJXAvatarStack extra_count="4">
  <PJXAvatar initials="AB" size="sm" alt="Alice Brown"/>
  <PJXAvatar initials="CD" size="sm" alt="Carol Davis"/>
  <PJXAvatar initials="EF" size="sm" alt="Eve Foster"/>
</PJXAvatarStack>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `avatars` | `list[dict \| str \| BaseComponent]` | `[]` | Per-avatar items — see below for the two accepted shapes. |
    | `extra_count` | `int` | `0` | When `> 0`, renders a `+N` overflow chip. |
    | `empty_label` | `str` | `""` | When no avatars and `empty_label` is set, renders a fallback label. |

    **Two item shapes are accepted in `avatars`:**

    1. **Structured data dict** — the stack renders its own pill; no child `PJXAvatar` needed.

       | Key | Type | Required | Description |
       | --- | --- | --- | --- |
       | `initials` | `str` | yes | Up to two characters shown in the pill. |
       | `color` | `str` | no | Inline `background` color. |
       | `alt` | `str` | no | `title`/`aria-label` (takes precedence over `name`). |
       | `name` | `str` | no | Fallback `title`/`aria-label` when `alt` is not set. |

    2. **Pre-built item** — an HTML string or any `BaseComponent` instance (original interface, still fully supported).

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-avatar-stack-overlap` | `-0.5rem` |
    | `--pjx-avatar-stack-ring` | `var(--pjx-color-surface)` |

??? note "DOM & classes"

    Root `.pjx-avatar-stack`; no JS API. A structured-dict pill's `alt`/`name` sets `aria-label`, not just `title`, so screen readers get a name too; the `+N` overflow chip carries `aria-label="N more"`.

    **Classes:** `pjx-avatar-stack`, `pjx-avatar-stack__pill` (dict-rendered pills), `pjx-avatar-stack__more`, `pjx-avatar-stack__empty`.

??? note "Python"

    ```python
    PJXAvatarStack(
        avatars=[
            PJXAvatar(initials="AB", size="sm", alt="Alice Brown"),
            PJXAvatar(initials="CD", size="sm", alt="Carol Davis"),
            PJXAvatar(initials="EF", size="sm", alt="Eve Foster"),
        ],
        extra_count=4,
    )
    ```

### PJXBadge

Small status label. **Assets:** `pjx_badge.css` only.

<!-- demo: PJXBadge -->

```html
<PJXBadge label="Active" color="brand"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `""` | Inner text. |
    | `color` | literal | `"neutral"` | `brand`, `error`, `neutral`, `muted`, `info`, `success`, `warning` → `pjx-badge--{color}`. |
    | `shape` | literal | `"md"` | `square`, `sm`, `md`, `full` → `pjx-badge--{shape}`. |
    | `removable` | `bool` | `False` | Renders a remove button (`data-pjx-badge-remove`). |
    | `remove_label` | `str` | `"Remove"` | `aria-label` for the remove button. |
    | `remove_attrs` | `dict` | `{}` | Extra attributes on the remove button (e.g. `hx-post` to wire removal). |

??? note "Style tokens"

    | Token | Default (maps to) |
    | --- | --- |
    | `--pjx-badge-font-size` | `var(--pjx-font-size-xs)` |
    | `--pjx-badge-radius-sm` | `var(--pjx-radius-sm)` |
    | `--pjx-badge-radius-md` | `var(--pjx-radius-md)` |
    | `--pjx-badge-radius-full` | `var(--pjx-radius-full)` |
    | `--pjx-badge-brand-bg` | `var(--pjx-color-brand-subtle)` |
    | `--pjx-badge-brand-fg` | `var(--pjx-color-brand-muted)` |
    | `--pjx-badge-brand-accent` | `var(--pjx-color-brand)` |
    | `--pjx-badge-error-bg` | `var(--pjx-color-error-subtle)` |
    | `--pjx-badge-error-fg` | `var(--pjx-color-error)` |
    | `--pjx-badge-error-border` | `var(--pjx-color-error-border)` |
    | `--pjx-badge-neutral-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-badge-neutral-fg` | `var(--pjx-color-text)` |
    | `--pjx-badge-neutral-border` | `var(--pjx-color-border)` |
    | `--pjx-badge-muted-bg` | `color-mix(in srgb, var(--pjx-color-text-muted) 12%, transparent)` |
    | `--pjx-badge-muted-fg` | `var(--pjx-color-text-muted)` |
    | `--pjx-badge-muted-border` | `color-mix(in srgb, var(--pjx-color-text-muted) 30%, transparent)` |

??? note "DOM & classes"

    Root `.pjx-badge`; no JS API.

    **Classes:** `pjx-badge`; color modifiers `pjx-badge--brand`, `--error`, `--neutral`, `--muted`, `--info`, `--success`, `--warning`; shape `pjx-badge--square`, `--sm`, `--md`, `--full`; `removable` adds `pjx-badge--removable` and a `.pjx-badge__remove` button. Wire removal yourself (e.g. `remove_attrs={"hx-post": "..."}`); the button has no built-in behavior.

??? note "Python"

    ```python
    PJXBadge(label="Active", color="brand")
    ```

### PJXBreadcrumb

Ordered trail of links. **Assets:** `pjx_breadcrumb.css` only.

<!-- demo: PJXBreadcrumb -->

```html
<PJXBreadcrumb items='[["Home","/"],["Projects","/projects"],["Dashboard",null]]'/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `items` | `list[tuple[str, str \| None]]` | `[]` | `(label, href)` left to right; `href` `None` marks the current page. |
    | `aria_label` | `str` | `"PJXBreadcrumb"` | `aria-label` on the `<nav>` wrapper. |

    `items` may also be passed as a **JSON array** string (e.g. from PascalCase tags): `[["Home","/"],["Here",null]]`.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-breadcrumb-sep` | `"/"` |
    | `--pjx-breadcrumb-link-color` | `var(--pjx-color-brand)` |
    | `--pjx-breadcrumb-current-color` | `var(--pjx-color-text)` |

??? note "DOM & classes"

    Root `.pjx-breadcrumb`; no JS API.

    **Classes:** `pjx-breadcrumb`, `pjx-breadcrumb__list`, `pjx-breadcrumb__item`, `pjx-breadcrumb__link`, `pjx-breadcrumb__current`. Separators via `::after` on items except the last.

??? note "Python"

    ```python
    PJXBreadcrumb(items=[("Home", "/"), ("Projects", "/projects"), ("Dashboard", None)])
    ```

### PJXCard

`<article>` shell for composed card layouts. Compose with `PJXCardHeader`, `PJXCardBody`, and `PJXCardFooter` parts. **Assets:** `pjx_card.css` only.

<!-- demo: PJXCard -->

```html
<PJXCard>
  <PJXCardHeader title="Quarterly report"/>
  <PJXCardBody>Revenue grew 12% over Q1.</PJXCardBody>
  <PJXCardFooter>Updated today</PJXCardFooter>
</PJXCard>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered children (header + body + footer parts). |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-card-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-card-border` | `var(--pjx-color-border)` |
    | `--pjx-card-radius` | `var(--pjx-radius-md)` |
    | `--pjx-card-title-color` | `var(--pjx-color-text)` |
    | `--pjx-card-padding` | `var(--pjx-space-4)` |

??? note "DOM & classes"

    Root `article.pjx-card`; no JS API.

    **Classes:** `pjx-card`.

??? note "Python"

    ```python
    PJXCard(
        content=PJXCardHeader(title="Quarterly report").render()
        + PJXCardBody(content="Revenue grew 12% over Q1.").render()
        + PJXCardFooter(content="Updated today").render()
    )
    ```

### PJXCardBody

Card body region. **Assets:** `pjx_card_body.css` only.

```html
<PJXCard>
  <PJXCardHeader title="Quarterly report"/>
  <PJXCardBody>Revenue grew 12% over Q1.</PJXCardBody>
  <PJXCardFooter>…</PJXCardFooter>
</PJXCard>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Main card content. |

??? note "DOM & classes"

    Root `div.pjx-card__body`; no JS API.

    **Classes:** `pjx-card__body`.

??? note "Python"

    ```python
    PJXCardBody(content="Revenue grew 12% over Q1.")
    ```

### PJXCardFooter

Card footer region. **Assets:** `pjx_card_footer.css` only.

```html
<PJXCard>
  <PJXCardHeader title="Quarterly report"/>
  <PJXCardBody>…</PJXCardBody>
  <PJXCardFooter>Updated today</PJXCardFooter>
</PJXCard>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Footer content (actions, metadata, etc.). |

??? note "DOM & classes"

    Root `footer.pjx-card__footer`; no JS API.

    **Classes:** `pjx-card__footer`.

??? note "Python"

    ```python
    PJXCardFooter(content="Updated today")
    ```

### PJXCardHeader

Card header region. When `title` is set it renders `<h3 class="pjx-card__title">` inside the header; when `title` is empty the `content` slot is rendered directly instead. **Assets:** `pjx_card_header.css` only.

```html
<PJXCard>
  <PJXCardHeader title="Quarterly report"/>
  <PJXCardBody>…</PJXCardBody>
  <PJXCardFooter>…</PJXCardFooter>
</PJXCard>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `title` | `str` | `""` | Convenience shorthand — renders `<h3 class="pjx-card__title">` when set; takes precedence over `content`. |
    | `class_name` | `str` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Rich header slot; used when `title` is empty. |

??? note "DOM & classes"

    Root `header.pjx-card__header`; no JS API.

    **Classes:** `pjx-card__header`, `pjx-card__title`.

??? note "Python"

    ```python
    PJXCardHeader(title="Quarterly report")
    ```

### PJXChart

Line or bar chart drawn on the server as SVG. **Assets:** `pjx_chart.css` only, no JavaScript.
The full walkthrough is the [Chart guide](guide/chart.md).

<!-- demo: PJXChart -->

```python
from pyjinhx.builtins import PJXChart, PJXChartSeries

PJXChart(
    title="Traffic",
    labels=["Jan", "Feb", "Mar"],
    series=[PJXChartSeries(name="Visits", values=[120, 180, 150])],
)
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `labels` | `list[str]` | required | One x-axis label per data point. |
    | `series` | `list[PJXChartSeries]` | required | One to eight, each with a `name` and one `values` entry per label; `None` marks a missing value. |
    | `kind` | literal | `"line"` | `line` or `bar` (grouped when there are several series). |
    | `title` | `str` | `""` | Visible caption; also names the chart. |
    | `aria_label` | `str` | `"Chart"` | Names the chart when `title` is empty. |
    | `legend` | `bool` | `True` | Shows a legend when there are two or more series. |
    | `y_min` / `y_max` | `float \| None` | `None` | Fix an end of the y axis; marks past it are clamped. |
    | `height` | `int` | `240` | Plot height in pixels; the width follows the container. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-chart-1` … `--pjx-chart-8` | a validated palette, with darker steps in dark mode |
    | `--pjx-chart-surface` | `var(--pjx-color-surface)` |
    | `--pjx-chart-text` | `var(--pjx-color-text-muted)` |
    | `--pjx-chart-title` | `var(--pjx-color-text)` |
    | `--pjx-chart-grid` | `color-mix(in srgb, var(--pjx-color-border) 70%, transparent)` |
    | `--pjx-chart-axis` | `var(--pjx-color-border)` |
    | `--pjx-chart-font-size` | `12px` |
    | `--pjx-chart-line-width` | `2px` |
    | `--pjx-chart-area` | `10%` |
    | `--pjx-chart-dim` | `0.3` |

??? note "DOM & classes"

    Root `<figure class="pjx-chart pjx-chart--{kind}">`, then an optional `figcaption`, the plot's
    `aria-hidden` `<svg>`, an optional legend and a visually hidden data table. No JS: hover
    emphasis and label thinning are CSS.

    **Classes:** `pjx-chart`, `pjx-chart--line`, `pjx-chart--bar`, `pjx-chart--dense`,
    `pjx-chart__title`, `pjx-chart__plot`, `pjx-chart__svg`, `pjx-chart__stretch`,
    `pjx-chart__grid`, `pjx-chart__zero`, `pjx-chart__x-label`, `pjx-chart__x-label--minor`,
    `pjx-chart__y-label`, `pjx-chart__series`, `pjx-chart__series--{1-8}`, `pjx-chart__line`,
    `pjx-chart__area`, `pjx-chart__point`, `pjx-chart__bar`, `pjx-chart__legend`,
    `pjx-chart__legend-item`, `pjx-chart__data`, `pjx-chart__table`.

### PJXDivider

Separator line. **Assets:** `pjx_divider.css` only.

<!-- demo: PJXDivider -->

```html
<PJXDivider orientation="horizontal" label="or continue with"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `orientation` | literal | `"horizontal"` | `horizontal` (default `hr`) or `vertical` (bar). |
    | `label` | `str` | `""` | If set with horizontal orientation, flex row with label between lines. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-divider-color` | `var(--pjx-color-border)` |
    | `--pjx-divider-thickness` | `1px` |
    | `--pjx-divider-gap` | `0.75rem` |
    | `--pjx-divider-label-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-divider-label-size` | `var(--pjx-font-size-sm)` |

??? note "DOM & classes"

    Root `.pjx-divider`; no JS API.

    **Classes:** `pjx-divider--horizontal`, `pjx-divider--vertical`, `pjx-divider--labeled`, `pjx-divider__line`, `pjx-divider__label`.

??? note "Python"

    ```python
    PJXDivider(orientation="horizontal", label="or continue with")
    ```

### PJXEmptyState

Centered, vertically-stacked empty-view container. Compose whatever you like inside via `content`. **Assets:** `pjx_empty_state.css` only (template file **`pjx_empty_state.pjx`** next to `pjx_empty_state.py`).

<!-- demo: PJXEmptyState -->

```html
<PJXEmptyState>
  <h3>No results</h3>
  <p>Try a different search term.</p>
</PJXEmptyState>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Freeform inner content (rendered as-is). |
    | `suggestions` | `list[dict]` | `[]` | Interactive suggestion chips; each dict dispatches a custom event on click. See below. |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |

    **Suggestion chips** (`suggestions`) provide a first-class "click a chip → dispatch an event" pattern — the common use case of filling an input or triggering a quick action without navigation.

    Each item in `suggestions` is a dict with:

    | Key | Type | Required | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | yes | Visible chip text. |
    | `value` | `str` | no | Value dispatched in the event payload; defaults to `label`. |
    | `event` | `str` | no | Custom event name; defaults to `"pjx:suggestion"`. |

    The rendered chip uses Alpine's `$dispatch`, so any parent can listen with `@pjx:suggestion.window="..."` (or the custom event name). The dispatched detail is `{ value: "<chip value>" }`.

    ```html
    <!-- Listener in a parent template -->
    <textarea @pjx:suggestion.window="$el.value = $event.detail.value"></textarea>
    ```

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-empty-state-padding` | `2rem 1.5rem` |
    | `--pjx-empty-state-max-width` | `28rem` |
    | `--pjx-empty-state-gap` | `0.5rem` |
    | `--pjx-empty-state-actions-gap` | `0.5rem` (chip row gap) |
    | `--pjx-empty-state-chip-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-empty-state-chip-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-empty-state-chip-border` | `var(--pjx-color-border)` |

??? note "DOM & classes"

    Root `.pjx-empty-state`; no JS API (suggestion chips require Alpine for `$dispatch`).

    **Classes:** `pjx-empty-state`, `pjx-empty-state__suggestions`, `pjx-empty-state__chip`.

??? note "Python"

    ```python
    PJXEmptyState(
        content="<h3>No results</h3><p>Try a different search term.</p>",
        suggestions=[{"label": "Draft a message"}, {"label": "Summarise a thread"}],
    )
    ```

### PJXIcon

Inline SVG icon from a vendored [Lucide](https://lucide.dev) set (ISC). **Assets:** none — the SVG carries its own sizing attributes.

<!-- demo: PJXIcon -->

```html
<PJXIcon name="plus" size="24" label="Add"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | *(required)* | Icon key into the vendored set (e.g. `chevron-right`, `plus`, `search`). An unknown name renders a hidden placeholder (nothing visible) and logs a warning. |
    | `size` | `int \| str` | `16` | `int` → `width`/`height` in px; `str` → used verbatim as a CSS length. |
    | `stroke_width` | `float` | `1.5` | SVG `stroke-width`. |
    | `label` | `str \| None` | `None` | `None` → `aria-hidden="true"`; a string → `role="img"` + `aria-label`. It draws no browser tooltip, so a labelled icon is safe inside a `PJXTooltipTrigger`. Inside a trigger, the trigger is the Tab stop: give the trigger the `label` too (see [`PJXTooltipTrigger`](#pjxtooltiptrigger)). An `aria-label` in `extra_attrs` wins. |
    | `native_tooltip` | `bool` | `False` | With a `label`, render it as an SVG `<title>` instead of `aria-label`, so the browser shows it as a native tooltip on hover. Do not use it inside a `PJXTooltipTrigger`: the tip and the native tooltip would both show. No effect without a `label`. |

??? note "DOM & classes"

    Root `<svg>` with `stroke="currentColor"` and `fill="none"`; no JS API. It inherits text color, so it themes for free — set `color` on the icon or any ancestor. Compose into `content`, e.g. `<PJXButton variant="primary"><PJXIcon name="plus"/> Add</PJXButton>`.

    **Classes:** `pjx-icon`. No `--pjx-icon-*` tokens — size comes from the `size`/`stroke_width` props and color from `currentColor`.

??? note "Python"

    ```python
    PJXIcon(name="plus", size=24, label="Add")
    ```

### PJXStack

A flex row or column of its content, spaced by a step on the theme spacing scale. **Assets:** `pjx_stack.css` only.

<!-- demo: PJXStack -->

```html
<PJXStack direction="horizontal" gap="4" align="center">
  <PJXButton variant="primary">Save</PJXButton>
  <PJXButton>Cancel</PJXButton>
  <PJXBadge label="Draft" color="muted"/>
</PJXStack>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `direction` | literal | `"vertical"` | `vertical` (column) or `horizontal` (row) → `pjx-stack--{direction}`. |
    | `gap` | literal | `"3"` | A step on the theme spacing scale, as a string: `"1"`, `"2"`, `"3"`, `"4"`, `"5"`, `"6"`, `"8"`, `"10"`, `"12"`. Each maps to `--pjx-space-N` (with a light fallback, see Style tokens). |
    | `align` | literal | `""` | Cross-axis `align-items`: `start`, `center`, `end`, `stretch`, `baseline` (`start`/`end` → `flex-start`/`flex-end`). `""` adds no class, so the browser default applies. |
    | `justify` | literal | `""` | Main-axis `justify-content`: `start`, `center`, `end`, `between`, `around`, `evenly` (`between`/`around`/`evenly` → `space-between`/`space-around`/`space-evenly`). `""` adds no class, so the browser default applies. |
    | `wrap` | `bool` | `False` | When `True`, adds `flex-wrap: wrap`. |
    | `content` | `str \| BaseComponent` | `""` | The stacked children (rendered as-is). |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |

??? note "Style tokens"

    No `--pjx-stack-*` tokens. The gap reads the theme's spacing tokens and falls back to the light values when no theme is loaded:

    | Gap | Token | Fallback |
    | --- | --- | --- |
    | `"1"` | `--pjx-space-1` | `0.25rem` |
    | `"2"` | `--pjx-space-2` | `0.5rem` |
    | `"3"` | `--pjx-space-3` | `0.75rem` |
    | `"4"` | `--pjx-space-4` | `1rem` |
    | `"5"` | `--pjx-space-5` | `1.25rem` |
    | `"6"` | `--pjx-space-6` | `1.5rem` |
    | `"8"` | `--pjx-space-8` | `2rem` |
    | `"10"` | `--pjx-space-10` | `2.5rem` |
    | `"12"` | `--pjx-space-12` | `3rem` |

??? note "DOM & classes"

    Root `.pjx-stack`; no JS API.

    **Classes:** `pjx-stack--vertical`, `pjx-stack--horizontal`, `pjx-stack--gap-{1,2,3,4,5,6,8,10,12}`, `pjx-stack--align-{start,center,end,stretch,baseline}`, `pjx-stack--justify-{start,center,end,between,around,evenly}`, `pjx-stack--wrap`. The align, justify and wrap classes appear only when those props are set.

??? note "Python"

    ```python
    PJXStack(
        direction="horizontal",
        gap="4",
        align="center",
        content=PJXButton(content="Save", variant="primary").render()
        + PJXButton(content="Cancel").render(),
    )
    ```

### PJXTable

Accessible data table shell. Compose with `PJXTableHead`, `PJXTableBody`, `PJXTableRow`, `PJXTableHeaderCell`, and `PJXTableCell` parts. **Assets:** `pjx_table.css`.

<!-- demo: PJXTable -->

```html
<PJXTable caption="Team members" striped="true" bordered="horizontal">
  <PJXTableHead>
    <PJXTableRow>
      <PJXTableHeaderCell sortable="true" sort="asc">Name</PJXTableHeaderCell>
      <PJXTableHeaderCell>Role</PJXTableHeaderCell>
    </PJXTableRow>
  </PJXTableHead>
  <PJXTableBody>
    <PJXTableRow selectable="true" value="1"><PJXTableCell>Ada Lovelace</PJXTableCell><PJXTableCell>Engineer</PJXTableCell></PJXTableRow>
    <PJXTableRow selectable="true" value="2"><PJXTableCell>Alan Turing</PJXTableCell><PJXTableCell>Researcher</PJXTableCell></PJXTableRow>
  </PJXTableBody>
</PJXTable>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `caption` | `str` | `""` | `<caption>` text; suppressed when empty. |
    | `striped` | `bool` | `False` | Alternating row shading via `pjx-table--striped`. |
    | `sticky_header` | `bool` | `False` | Keeps the `<thead>` visible on scroll via `pjx-table--sticky`. |
    | `density` | `"comfortable" \| "compact"` | `"comfortable"` | Cell padding scale → `pjx-table--density-compact` when `"compact"`; no class for `"comfortable"` or `"none"`. |
    | `bordered` | `"none" \| "horizontal" \| "all"` | `"none"` | Border style → `pjx-table--bordered-{bordered}` (omitted when `"none"`). |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered children (`PJXTableHead` + `PJXTableBody`). |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-table-border` | `var(--pjx-color-border)` |
    | `--pjx-table-header-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-table-header-fg` | `var(--pjx-color-text)` |
    | `--pjx-table-stripe-bg` | `color-mix(in srgb, var(--pjx-color-surface) 60%, var(--pjx-color-surface-alt))` |
    | `--pjx-table-row-hover-bg` | `color-mix(in srgb, var(--pjx-color-surface) 40%, var(--pjx-color-surface-alt))` |
    | `--pjx-table-cell-pad-y` | `0.5rem` |
    | `--pjx-table-cell-pad-x` | `0.75rem` |

??? note "DOM & classes"

    Root `<table class="pjx-table">` with an optional `<caption class="pjx-table__caption">` as its first child. No JS public API — sort state is reflected via `aria-sort` on `<th>` cells and driven by your own htmx/Alpine handlers on `PJXTableHeaderCell`.

    **Classes:** `pjx-table`, `pjx-table--striped`, `pjx-table--sticky`, `pjx-table--density-compact`, `pjx-table--bordered-horizontal`, `pjx-table--bordered-all`.

??? note "Python"

    ```python
    PJXTable(
        caption="Team members",
        striped=True,
        bordered="horizontal",
        content=(
            PJXTableHead(
                content=PJXTableRow(
                    content=(
                        PJXTableHeaderCell(
                            sortable=True, sort="asc", content="Name"
                        ).render()
                        + PJXTableHeaderCell(content="Role").render()
                    )
                ).render()
            ).render()
            + PJXTableBody(
                content=(
                    PJXTableRow(
                        selectable=True,
                        value="1",
                        content=(
                            PJXTableCell(content="Ada Lovelace").render()
                            + PJXTableCell(content="Engineer").render()
                        ),
                    ).render()
                    + PJXTableRow(
                        selectable=True,
                        value="2",
                        content=(
                            PJXTableCell(content="Alan Turing").render()
                            + PJXTableCell(content="Researcher").render()
                        ),
                    ).render()
                )
            ).render()
        ),
    )
    ```

### PJXTableBody

`<tbody>` wrapper for a composed table. **Assets:** none (styled via `pjx_table.css`).

```html
<PJXTable>
  <PJXTableBody>
    <PJXTableRow><PJXTableCell>Ada Lovelace</PJXTableCell></PJXTableRow>
  </PJXTableBody>
</PJXTable>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered `PJXTableRow` children. |

??? note "DOM & classes"

    Root `<tbody class="pjx-table__body">` rendering `{{ content }}` verbatim.

    **Classes:** `pjx-table__body`.

??? note "Python"

    ```python
    PJXTableBody(
        content=PJXTableRow(content=PJXTableCell(content="Ada Lovelace").render()).render()
    )
    ```

### PJXTableCell

A `<td>` for use inside `PJXTableRow` in the body section. **Assets:** none (styled via `pjx_table.css`).

```html
<PJXTableCell>Ada Lovelace</PJXTableCell>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Cell content. |

??? note "DOM & classes"

    Root `<td class="pjx-table__cell">` rendering `{{ content }}` verbatim.

    **Classes:** `pjx-table__cell`.

??? note "Python"

    ```python
    PJXTableCell(content="Ada Lovelace")
    ```

### PJXTableHead

`<thead>` wrapper for a composed table. **Assets:** none (styled via `pjx_table.css`).

```html
<PJXTable>
  <PJXTableHead>
    <PJXTableRow>
      <PJXTableHeaderCell>Name</PJXTableHeaderCell>
    </PJXTableRow>
  </PJXTableHead>
</PJXTable>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered `PJXTableRow` children. |

??? note "DOM & classes"

    Root `<thead class="pjx-table__head">` rendering `{{ content }}` verbatim.

    **Classes:** `pjx-table__head`.

??? note "Python"

    ```python
    PJXTableHead(
        content=PJXTableRow(content=PJXTableHeaderCell(content="Name").render()).render()
    )
    ```

### PJXTableHeaderCell

A `<th>` for use inside `PJXTableRow` in the head section. Reflects sort direction via `aria-sort`. **Assets:** none (styled via `pjx_table.css`).

```html
<PJXTableHeaderCell sortable="true" sort="asc">Name</PJXTableHeaderCell>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `sortable` | `bool` | `False` | Adds `pjx-table__th--sortable` and a sort-direction indicator. |
    | `sort` | `"none" \| "asc" \| "desc"` | `"none"` | Current sort direction → `aria-sort` attribute; `"none"` omits `aria-sort`. |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Column header label. |

??? note "DOM & classes"

    Root `<th class="pjx-table__th" scope="col">`. When `sortable=True`: `pjx-table__th--sortable` is added and `aria-sort` is set when `sort` is `"asc"` or `"desc"`.

    **Classes:** `pjx-table__th`, `pjx-table__th--sortable`.

??? note "Python"

    ```python
    PJXTableHeaderCell(sortable=True, sort="asc", content="Name")
    ```

### PJXTableRow

A `<tr>` for either the head or body section. When `selectable=True`, a checkbox cell is auto-prepended on the body row. **Assets:** none (styled via `pjx_table.css`).

```html
<PJXTableRow selectable="true" value="1">
  <PJXTableCell>Ada Lovelace</PJXTableCell>
  <PJXTableCell>Engineer</PJXTableCell>
</PJXTableRow>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `selectable` | `bool` | `False` | Auto-prepends a checkbox `<td>` with `name="selected"` and `value="{{ value }}"`. |
    | `value` | `str` | `""` | Checkbox value emitted when the row is selected. |
    | `select_label` | `str` | `"Select row"` | `aria-label` on the auto-prepended checkbox. |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered cell children. |

    **Select-all alignment.** When using `selectable` rows, add a leading `PJXTableHeaderCell` to the head row (empty, or a select-all checkbox you wire with htmx/Alpine) so the columns align — `selectable` only auto-prepends a checkbox on body rows.

??? note "DOM & classes"

    Root `<tr class="pjx-table__row">`; `pjx-table__row--selectable` added when `selectable=True`.

    **Classes:** `pjx-table__row`, `pjx-table__row--selectable`.

??? note "Python"

    ```python
    PJXTableRow(
        selectable=True,
        value="1",
        content=PJXTableCell(content="Ada Lovelace").render()
        + PJXTableCell(content="Engineer").render(),
    )
    ```

## Overlays & dialogs

### PJXConfirmDialog

Styled stand-in for `window.confirm()`. Mount one per page; every `hx-confirm="…"` then asks through it, and `pjx.confirm(message, {danger, okLabel, cancelLabel, type})` returns a promise of `true`/`false`. **Assets:** `pjx_confirm_dialog.css`, `pjx_confirm_dialog.js`.

```html
<PJXConfirmDialog id="confirm"/>
<button hx-delete="/items/7" hx-confirm="Delete this item?" data-pjx-confirm-danger>Delete</button>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `confirm_label` | `str` | `"Confirm"` | OK button text. `data-pjx-confirm-ok` on the requesting element overrides it for that request. |
    | `cancel_label` | `str` | `"Cancel"` | Cancel button text. `data-pjx-confirm-cancel` overrides it. |
    | `type_label` | `str` | `"Type {text} to confirm"` | Label of the box shown when a confirm asks for typing. Every `{text}` is replaced by the text to type. |
    | `class_name` | `AttrValue` | `""` | Appended to the root's classes. |

    `data-pjx-confirm-danger` on the requesting element styles OK as a destructive action. A `<form data-confirm="…">` without htmx asks the same way before it submits.

    `data-pjx-confirm-type="<text>"` on the requesting element (an `hx-confirm` element or a `<form data-confirm="…">`), or on the element it inherits `hx-confirm` from, or `type` in `pjx.confirm()`, asks the user to type that text before OK works. The dialog shows a labelled text box and moves focus to it. OK stays disabled until the box holds exactly the text: no trimming, no case folding. Enter in the box confirms once it matches and does nothing before. The box is emptied each time the dialog opens. An empty value asks for nothing. Without a mounted dialog, `pjx.confirm` falls back to `window.confirm(message)`, which cannot ask for typing.

    If an htmx swap replaces the requesting element while the dialog is open, OK sends nothing when that element had no id (`pjx:confirm:stale` fires, see below). Otherwise it sends the request from the element that now has the same id, but only when that element would send the same request: same tag, verb, URL, form values (`hx-include` too), question, text to type (`data-pjx-confirm-type`), and the same `hx-vals`, `hx-vars`, `hx-headers`, `hx-ext`, `hx-params`, `hx-encoding`, `hx-request`, `hx-prompt`, `hx-target`, `hx-swap`, `hx-select`, `hx-boost`, `hx-push-url` and `hx-replace-url`, and every `hx-on*` handler on it and its ancestors (also as `data-hx-*`), and only when it is not disabled or under `hx-disable`. A request made with `htmx.ajax()` and options of its own (`values`, `target`, `swap`, `headers`, `select`, `handler`, …) is never sent again, since those options are not on the element. A form submitted with a named button is never sent again, since its replacement cannot add that button's name and value. Otherwise nothing is sent and `pjx:confirm:stale` fires, on that element if there is one, else on `document`, with `detail = {elt, replacement, verb, path}` (`elt` is the removed element, `replacement` the element with its id or `null`).

??? note "DOM & classes"

    Root `dialog.pjx-confirm-dialog[data-pjx-dialog="confirm"]`, opened with `showModal()`. Escape or Cancel resolves `false`. The root carries `data-pjx-type-label`, holding `type_label`, only when `type_label` is not the default.

    **Classes:** `pjx-confirm-dialog`, `pjx-confirm-dialog__card`, `pjx-confirm-dialog__message`, `pjx-confirm-dialog__type`, `pjx-confirm-dialog__type-label`, `pjx-confirm-dialog__type-input`, `pjx-confirm-dialog__actions`, `pjx-confirm-dialog__ok` (`pjx-confirm-dialog__ok--danger`), `pjx-confirm-dialog__cancel`.

### PJXDrawer

`<dialog>` shell sheet from an edge. **Assets:** `pjx_drawer.css`, `pjx_drawer.js` (JS stays on the shell; each part ships its own CSS — see [PJXDrawerHeader](#pjxdrawerheader), [PJXDrawerBody](#pjxdrawerbody), [PJXDrawerFooter](#pjxdrawerfooter)).

<!-- demo: PJXDrawer -->

```html
<PJXDrawer id="demo-drawer" side="right">
  <PJXDrawerHeader id="demo-drawer-h" title="Filter results"/>
  <PJXDrawerBody id="demo-drawer-b"><p>Adjust filters to narrow down your results.</p></PJXDrawerBody>
  <PJXDrawerFooter id="demo-drawer-f"><button class="pjx-demo-btn" data-pjx-close>Done</button></PJXDrawerFooter>
</PJXDrawer>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `side` | literal | `"right"` | `left`, `right`, or `bottom` → `pjx-drawer--{side}`. |
    | `open_on_mount` | `bool` | `False` | Adds `data-pjx-open-on-mount`; JS opens on arrival. |
    | `remove_on_close` | `bool` | `False` | Adds `data-pjx-remove-on-close`; JS removes element on close. |
    | `class_name` | `str` | `""` | Extra CSS classes on the root `<dialog>`. |
    | `content` | `str \| BaseComponent` | `""` | Inner slot; place composable part components here. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-drawer-width` | `min(24rem, 100vw)` |
    | `--pjx-drawer-height-bottom` | `min(50dvh, 28rem)` |
    | `--pjx-drawer-bg` | `var(--pjx-color-surface)` |
    | `--pjx-drawer-border` | `var(--pjx-color-border)` |
    | `--pjx-drawer-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-drawer-backdrop` | `rgb(0 0 0 / 0.45)` |
    | `--pjx-drawer-header-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-drawer-header-sep` | `var(--pjx-color-border)` |
    | `--pjx-drawer-footer-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-drawer-footer-sep` | `var(--pjx-color-border)` |
    | `--pjx-drawer-padding` | `1rem` |
    | `--pjx-drawer-z` | `250` |

??? note "DOM & classes"

    Root `dialog.pjx-drawer.pjx-drawer--{side}` (state: `[open]`, `.pjx-drawer--closing`).
    `data-pjx-open="<id>"` on any element opens it; `data-pjx-close` inside closes it;
    `data-pjx-open-on-mount`, `data-pjx-remove-on-close` reflect lifecycle props.
    Events: `pjx:drawer:before-open`*, `pjx:drawer:open`, `pjx:drawer:before-close`*, `pjx:drawer:close` — `*` = cancelable, `detail = {reason, trigger}`, `reason ∈ escape|backdrop|api|trigger`.
    API: `pjx.drawer.open(id)`, `pjx.drawer.close(id)`.
    The `pjx:close` event closes drawers the same way it closes modals; see "Closing from the server" under [PJXModal](#pjxmodal). One header can list modal and drawer ids together: `{"pjx:close": {"ids": ["my-modal", "my-drawer"]}}`.

    **Classes:** `pjx-drawer`; side modifiers `pjx-drawer--left`, `--right`, `--bottom`; closing state `pjx-drawer--closing`. The inner layout classes (`__header`, `__title`, `__close`, `__body`, `__footer`) belong to the part components — see below.

    `showModal()` gives the dialog an implicit `role="dialog"` and `aria-modal="true"`. Pass `aria-label`, or `aria-labelledby="<header-id>-title"` pointing at your `PJXDrawerHeader`'s title — through `extra_attrs`: `<PJXDrawer extra_attrs='{"aria-labelledby": "demo-drawer-h-title"}'>`.

??? note "Python"

    ```python
    PJXDrawer(
        id="demo-drawer",
        side="right",
        content=(
            PJXDrawerHeader(id="demo-drawer-h", title="Filter results").render()
            + PJXDrawerBody(
                id="demo-drawer-b",
                content="<p>Adjust filters to narrow down your results.</p>",
            ).render()
            + PJXDrawerFooter(
                id="demo-drawer-f",
                content='<button class="pjx-demo-btn" data-pjx-close>Done</button>',
            ).render()
        ),
    )
    ```

### PJXDrawerBody

Scrollable body region for a `PJXDrawer`. **Assets:** `pjx_drawer_body.css`.

```html
<PJXDrawerBody>…links…</PJXDrawerBody>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS classes on the root `<div>`. |
    | `content` | `str \| BaseComponent` | `""` | Body slot. |

??? note "DOM & classes"

    Root `<div class="pjx-drawer__body">`.

    **Classes:** `pjx-drawer__body`.

??? note "Python"

    ```python
    PJXDrawerBody(content="…links…")
    ```

### PJXDrawerFooter

Footer strip for a `PJXDrawer`. **Assets:** `pjx_drawer_footer.css`.

```html
<PJXDrawerFooter>v1.0</PJXDrawerFooter>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS classes on the root `<footer>`. |
    | `content` | `str \| BaseComponent` | `""` | Footer slot. |

??? note "DOM & classes"

    Root `<footer class="pjx-drawer__footer">`.

    **Classes:** `pjx-drawer__footer`.

??? note "Python"

    ```python
    PJXDrawerFooter(content="v1.0")
    ```

### PJXDrawerHeader

Header bar for a `PJXDrawer`. Automatically includes a close button. **Assets:** `pjx_drawer_header.css`.

```html
<PJXDrawerHeader title="Menu"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `title` | `str` | `""` | Renders `<span id="{id}-title" class="pjx-drawer__title">` when set; omit to use `content` for a fully custom header. The `id` gives `PJXDrawer`'s `aria-labelledby` something to point at. |
    | `close_label` | `str` | `"Close"` | `aria-label` for the auto-included close button. |
    | `close_content` | `str` | `"✕"` | Inner HTML/text of the close button. |
    | `class_name` | `str` | `""` | Extra CSS classes on the root `<header>`. |
    | `content` | `str \| BaseComponent` | `""` | Custom header slot used when `title` is not set. |

??? note "DOM & classes"

    Root `<header class="pjx-drawer__header">`. When `title` is set renders `<span class="pjx-drawer__title">`. Always renders a `<button class="pjx-drawer__close" data-pjx-close aria-label="...">`.

    **Classes:** `pjx-drawer__header`, `pjx-drawer__title`, `pjx-drawer__close`.

??? note "Python"

    ```python
    PJXDrawerHeader(title="Menu")
    ```

### PJXDropdown

Button + anchored panel backed by the shared popover engine. **Assets:** `pjx_dropdown.css` plus `pjx_popover.js`, inherited from the `PJXPopover` it extends — a rendered dropdown ships the runtime that reads its `data-pjx-popover` markup.

<!-- demo: PJXDropdown -->

```html
<!-- Menu entries are supplied via the `items` prop (a list); see the Python example below. -->
<PJXDropdown trigger="Actions" menu_label="Actions menu" />
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `trigger` | `str \| BaseComponent` | `""` | Button label. |
    | `items` | `list[str \| BaseComponent]` | `[]` | Menu items. A `str` entry is plain text and is HTML-escaped; pass a component for markup. |
    | `align` | literal | `"start"` | `start` or `end` → `pjx-dropdown--align-end`. |
    | `menu_label` | `str` | `"Submenu"` | `aria-label` on the menu panel. |
    | `portal` | `bool` | `False` | Inherited from `PJXPopover`: reparent the menu to `document.body`, or to the open modal dialog that holds it, while open, escaping a clipping ancestor. |

    Trigger id is `{{ id }}-trigger`, menu is `{{ id }}-menu`.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-dropdown-menu-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-dropdown-menu-border` | `var(--pjx-color-border)` |
    | `--pjx-dropdown-menu-radius` | `var(--pjx-radius-md)` |
    | `--pjx-dropdown-menu-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-dropdown-menu-padding` | `0.35rem 0` |
    | `--pjx-dropdown-menu-min-w` | `10rem` |
    | `--pjx-dropdown-menu-max-h` | `min(70dvh, 24rem)` |
    | `--pjx-dropdown-z` | `350` |
    | `--pjx-dropdown-trigger-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-dropdown-trigger-border` | `var(--pjx-color-border)` |
    | `--pjx-dropdown-trigger-radius` | `var(--pjx-radius-md)` |
    | `--pjx-dropdown-trigger-padding` | `0.5rem 0.85rem` |
    | `--pjx-dropdown-trigger-bg-hover` | `color-mix(in srgb, var(--pjx-color-text) 6%, var(--pjx-color-surface-alt))` |

??? note "DOM & classes"

    Root `.pjx-dropdown` with `data-pjx-popover`. Trigger: `button.pjx-dropdown__trigger` with `data-pjx-toggle="{{ id }}-menu"`, `aria-expanded` synced by `pjx_popover.js`. Panel: `div.pjx-dropdown__menu[data-pjx-popover-panel][role="menu"]`, `hidden` when closed. All popover events and API apply: `pjx.popover.open/close/toggle(panelId)`. Document click outside closes the menu; `Escape` closes all open popovers, without reaching an enclosing dialog, and hands focus inside a closing menu back to its trigger. `portal=True` behaves exactly as it does on `PJXPopover`, menu in place of panel.

    **Classes:** `pjx-dropdown`, `pjx-dropdown--align-end`, `pjx-dropdown__trigger`, `pjx-dropdown__menu`.

??? note "Python"

    ```python
    PJXDropdown(
        trigger="Actions",
        items=[
            PJXButton(variant="ghost", content=label)
            for label in ("Edit", "Duplicate", "Delete")
        ],
        menu_label="Actions menu",
    )
    ```

### PJXModal

Native `<dialog>` shell. Compose with `PJXModalHeader`, `PJXModalBody`, and `PJXModalFooter` for structured layouts. **Assets:** `pjx_modal.css`, `pjx_modal.js`.

<!-- demo: PJXModal -->

```html
<PJXModal id="demo-modal">
  <PJXModalHeader id="demo-modal-h" title="Confirm changes"/>
  <PJXModalBody id="demo-modal-b">Your draft will be published immediately. This action cannot be undone.</PJXModalBody>
  <PJXModalFooter id="demo-modal-f"><button class="pjx-demo-btn" data-pjx-close>Cancel</button></PJXModalFooter>
</PJXModal>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Inner content (part components or arbitrary markup). |
    | `open_on_mount` | `bool` | `False` | When `True`, adds `data-pjx-open-on-mount`; JS opens the dialog as soon as it mounts (e.g. via `hx-swap="beforeend"`). |
    | `remove_on_close` | `bool` | `False` | When `True`, adds `data-pjx-remove-on-close`; JS removes the element from the DOM on close. |
    | `class_name` | `str` | `""` | Extra CSS classes on the root `<dialog>`. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-modal-width` | `52rem` |
    | `--pjx-modal-min-height` | `28rem` |
    | `--pjx-modal-bg` | `var(--pjx-color-surface)` |
    | `--pjx-modal-border` | `var(--pjx-color-border)` |
    | `--pjx-modal-radius` | `var(--pjx-radius-lg)` |
    | `--pjx-modal-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-modal-header-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-modal-header-sep` | `var(--pjx-color-border)` |
    | `--pjx-modal-footer-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-modal-footer-sep` | `var(--pjx-color-border)` |
    | `--pjx-modal-title-color` | `var(--pjx-color-text)` |
    | `--pjx-modal-close-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-modal-backdrop` | `rgb(0 0 0 / 0.6)` |
    | `--pjx-modal-padding` | `1.5rem` |

    The close control (styled by `PJXModalHeader`) uses `var(--pjx-radius-sm)`, turns `var(--pjx-color-surface)` / `var(--pjx-color-text)` on hover, and transitions over `var(--pjx-duration-normal) var(--pjx-easing-standard)`.

??? note "DOM & classes"

    Root `dialog.pjx-modal` (state: `[open]`, `.pjx-modal--closing`).
    Attributes: `data-pjx-open="<id>"` on any element opens it on click; `data-pjx-close` inside closes it;
    `data-pjx-open-on-mount`, `data-pjx-remove-on-close` reflect the lifecycle props.
    Events (bubble from the root): `pjx:modal:before-open`*, `pjx:modal:open`,
    `pjx:modal:before-close`*, `pjx:modal:close` — `*` = cancelable, `detail = {reason, trigger}`,
    `reason ∈ escape|backdrop|api|trigger`. API: `pjx.modal.open(id)`, `pjx.modal.close(id)`.

    **Closing from the server.** A response can close the modal once its request succeeds:

    ```python
    import json

    response.headers["HX-Trigger-After-Settle"] = json.dumps(
        {"pjx:close": {"ids": ["my-modal"]}}
    )
    ```

    htmx fires the `pjx:close` event, and each listed modal closes through `pjx.modal.close(id)`: `pjx:modal:before-close` can refuse, `reason` is `"api"`, and focus returns to the element that opened it. Unknown or closed ids are ignored. Use `HX-Trigger-After-Settle`, not `HX-Trigger`: `HX-Trigger` fires before the swap, so focus would return to the page behind before the response has updated it. From JS: `window.dispatchEvent(new CustomEvent("pjx:close", {detail: {ids: ["my-modal"]}}))`.

    **Classes:** `pjx-modal`; closing state `pjx-modal--closing`; `pjx-modal__box`. Part-component classes (`__header`, `__title`, `__close`, `__body`, `__footer`) belong to the respective part components below.

    The open and close animations fade and slide the dialog by `0.5rem`. The slide moves the dialog's `top` and `bottom`, never a transform, because a transform makes it the containing block of every `position: fixed` box inside it, and a portalled panel (`PJXPopover`, `PJXDropdown`, `PJXSelect`, `PJXRosterPicker`, `PJXTooltip` with `portal=True`) would then be offset and clipped by the dialog. A panel opened during the slide is placed again next to its trigger when the slide ends. The slide starts from the default centring (`inset: 0`), so an app that places the dialog with its own `top` sees a longer slide. Those components still line up with their trigger when an app puts its own `transform`, `translate`, `filter`, `contain`, `will-change` or anything else that makes the dialog hold fixed boxes on it, but the dialog's `overflow` then clips them like any other content.

    `showModal()` gives the dialog an implicit `role="dialog"` and `aria-modal="true"` — no extra markup needed. Content is arbitrary, so there's no automatic accessible name; pass `aria-label`, or `aria-labelledby="<header-id>-title"` pointing at your `PJXModalHeader`'s title — through `extra_attrs`: `<PJXModal extra_attrs='{"aria-labelledby": "demo-modal-h-title"}'>`.

??? note "Python"

    ```python
    PJXModal(
        id="demo-modal",
        content=(
            PJXModalHeader(id="demo-modal-h", title="Confirm changes").render()
            + PJXModalBody(
                id="demo-modal-b",
                content="Your draft will be published immediately. This action cannot be undone.",
            ).render()
            + PJXModalFooter(
                id="demo-modal-f",
                content='<button class="pjx-demo-btn" data-pjx-close>Cancel</button>',
            ).render()
        ),
    )
    ```

### PJXModalBody

Body part for `PJXModal`. Renders a `<div class="pjx-modal__body">`. **Assets:** `pjx_modal_body.css`.

```html
<PJXModalBody>This cannot be undone.</PJXModalBody>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS classes on the body `<div>`. |
    | `content` | `str \| BaseComponent` | `""` | Main content. |

??? note "DOM & classes"

    **Classes:** `pjx-modal__body`.

??? note "Python"

    ```python
    PJXModalBody(content="This cannot be undone.")
    ```

### PJXModalFooter

Footer part for `PJXModal`. Renders a `<footer class="pjx-modal__footer">`. **Assets:** `pjx_modal_footer.css`.

```html
<PJXModalFooter><PJXButton content="Delete"/></PJXModalFooter>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS classes on the `<footer>`. |
    | `content` | `str \| BaseComponent` | `""` | Footer content (e.g. action buttons). |

??? note "DOM & classes"

    **Classes:** `pjx-modal__footer`.

??? note "Python"

    ```python
    PJXModalFooter(content=PJXButton(content="Delete").render())
    ```

### PJXModalHeader

Header part for `PJXModal`. Renders a `<header>` inside the modal box; always includes a close button. **Assets:** `pjx_modal_header.css`.

```html
<PJXModalHeader title="Delete file?"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `title` | `str` | `""` | When set, renders `<span id="{id}-title" class="pjx-modal__title">` with this text (escaped); when empty, `{{ content }}` is used instead. The `id` gives `PJXModal`'s `aria-labelledby` something to point at. |
    | `close_label` | `str` | `"Close"` | `aria-label` for the auto-included close button. |
    | `close_content` | `str` | `"✕"` | Inner markup/text of the close button. |
    | `class_name` | `str` | `""` | Extra CSS classes on the `<header>`. |
    | `content` | `str \| BaseComponent` | `""` | Custom header body; used when `title` is empty. |

??? note "DOM & classes"

    **Classes:** `pjx-modal__header`, `pjx-modal__title`, `pjx-modal__close`.

??? note "Python"

    ```python
    PJXModalHeader(title="Delete file?")
    ```

### PJXNotification

Fixed-position toast. **Assets:** `pjx_notification.css`, `pjx_notification.js`.

<!-- demo: PJXNotification -->

```html
<PJXNotification
  id="demo-notification"
  content="Your changes have been saved."
  corner="top-right"
  timeout="4000"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Message body. |
    | `corner` | literal | `"top-right"` | `top-right`, `top-left`, `bottom-right`, `bottom-left`. |
    | `timeout` | `int` | `5000` | Auto-dismiss ms; `0` disables. Rendered as `data-timeout`. The timer pauses once the pointer moves over the notification, or while focus is inside it, and continues with the time that was left once both have left. A notification that shows up under a pointer that does not move counts down as usual. |
    | `autoshow` | `bool` | `True` | When `True`, adds `data-pjx-autoshow`; JS shows the notification as soon as it mounts. |
    | `dismiss_label` | `str` | `"Dismiss"` | `aria-label` for the dismiss button. |

    Maps children to `content`; see the [children-vs-`content` note](#components).

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-notification-width` | `22rem` |
    | `--pjx-notification-gap` | `1.25rem` (viewport inset; used in slide animations) |
    | `--pjx-notification-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-notification-border` | `var(--pjx-color-border)` |
    | `--pjx-notification-radius` | `var(--pjx-radius-md)` |
    | `--pjx-notification-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-notification-padding` | `1rem 1rem 1rem 1.25rem` |
    | `--pjx-notification-close-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-notification-z` | `500` |

    Content uses `var(--pjx-font-size-sm)`, `var(--pjx-color-text)`; the close control uses `var(--pjx-radius-sm)`, turns `var(--pjx-color-surface)` / `var(--pjx-color-text)` on hover, and transitions over `var(--pjx-duration-normal) var(--pjx-easing-standard)`.

??? note "DOM & classes"

    Root `.pjx-notification` (state: `.pjx-notification--visible`, `.pjx-notification--hiding`).
    `data-pjx-autoshow` triggers auto-show on mount. `data-pjx-close` inside hides it.
    Events: `pjx:notification:before-show`*, `pjx:notification:show`, `pjx:notification:before-hide`*, `pjx:notification:hide` — `*` = cancelable, `detail = {reason, trigger}`.
    API: `pjx.notification.show(id)`, `pjx.notification.hide(id)`.

    **Classes:** `pjx-notification`; placement `pjx-notification--top-right`, `--top-left`, `--bottom-right`, `--bottom-left`; JS state `pjx-notification--visible`, `pjx-notification--hiding`; `pjx-notification__content`, `pjx-notification__close`.

??? note "Python"

    ```python
    PJXNotification(
        id="demo-notification",
        content="Your changes have been saved.",
        corner="top-right",
        timeout=4000,
    )
    ```

### PJXPopover

Click-toggle compound. Three separate components; compose them by placing `PJXPopoverTrigger` and `PJXPopoverPanel` **as children inside `PJXPopover`**. **Assets:** `pjx_popover.css`, `pjx_popover.js` (IIFE under `pjx.popover`).

<!-- demo: PJXPopover -->

```html
<PJXPopover id="demo-popover">
  <PJXPopoverTrigger id="demo-popover-t" role="dialog">Show info</PJXPopoverTrigger>
  <PJXPopoverPanel id="demo-popover-p" role="dialog"><strong>Keyboard shortcuts</strong><p style="margin:.35rem 0 0">Press <kbd>?</kbd> anytime to reopen this panel.</p></PJXPopoverPanel>
</PJXPopover>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Children (trigger + panel). |
    | `align` | literal | `"start"` | `start` or `end` (panel alignment) → `pjx-popover--align-end`. |
    | `behavior` | `bool` | `True` | When `True`, adds `data-pjx-popover` (JS picks it up). |
    | `portal` | `bool` | `False` | Reparent the panel to `document.body`, or to the open modal dialog that holds it, while open, so an `overflow: hidden`/`auto` ancestor can't clip it. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-popover-max-width` | `28ch` |
    | `--pjx-popover-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-popover-border` | `var(--pjx-color-border)` |
    | `--pjx-popover-radius` | `var(--pjx-radius-md)` |
    | `--pjx-popover-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-popover-padding` | `var(--pjx-space-3)` |
    | `--pjx-popover-z` | `300` |

??? note "DOM & classes"

    Root `[data-pjx-popover]` (the PJXPopover wrapper). Trigger: `[data-pjx-toggle]` on the trigger element; `aria-expanded` synced by JS. Panel: `[data-pjx-popover-panel]` element, `hidden` when closed. `data-pjx-close` inside the panel closes it. `data-pjx-toggle="<panel-id>"` on any element opens/closes a named panel.
    Events (bubble from `[data-pjx-popover]`): `pjx:popover:before-open`*, `pjx:popover:open`, `pjx:popover:before-close`*, `pjx:popover:close` — `detail = {reason, trigger}`.
    API: `pjx.popover.open(idOrEl)`, `pjx.popover.close(idOrEl)`, `pjx.popover.toggle(idOrEl)`.
    `Escape` closes every open panel. When it closes a panel inside the dialog the press came from, that dialog stays open; a panel left open outside that dialog, or one that `pjx:popover:before-close` keeps open, does not stop the dialog from closing. Focus inside a closing panel goes back to its trigger.

    With `portal=True` the root also carries `data-pjx-popover-portal`, and opening moves the panel alone to `document.body`, fixed next to its trigger's on-screen position (flipped and clamped into the viewport like an in-place panel, `align` included), restoring it to its original position on close — the same escape hatch `PJXTooltip`'s `portal` prop offers when an ancestor's `overflow` clips the panel. Inside an open modal `<dialog>` (`PJXModal`, `PJXDrawer`, or any `showModal()` dialog) the panel moves into that dialog instead, because anything on `document.body` sits behind the dialog's top layer. The root, trigger, and panel keep resolving to each other while the panel lives elsewhere, so events and the JS API are unchanged. Two consequences are specific to a portalled popover: scrolling anywhere outside the panel closes it (a panel parked on `document.body` would otherwise detach visually from a trigger scrolling out from under it), emitting the usual close events with `reason: "scroll"`; and if the panel's original parent is removed from the document while the panel is open, the panel is dropped rather than left orphaned on `document.body`.

    **Classes:** `pjx-popover`, `pjx-popover--align-end`, `pjx-popover__trigger`, `pjx-popover__panel`.

??? note "Python"

    ```python
    PJXPopover(
        id="demo-popover",
        content=(
            PJXPopoverTrigger(
                id="demo-popover-t", content="Show info", role="dialog"
            ).render()
            + PJXPopoverPanel(
                id="demo-popover-p",
                role="dialog",
                content=(
                    "<strong>Keyboard shortcuts</strong>"
                    '<p style="margin:.35rem 0 0">Press <kbd>?</kbd> anytime to reopen this panel.</p>'
                ),
            ).render()
        ),
    )
    ```

### PJXPopoverPanel

Floating panel for a `PJXPopover`. **Assets:** bundled in `pjx_popover.css`.

```html
<PJXPopoverPanel id="p" role="menu">…</PJXPopoverPanel>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Panel body. |
    | `as_form` | `bool` | `False` | Render panel as `<form>` instead of `<div>`. |
    | `role` | literal | `""` | ARIA `role` attribute (`menu`, `listbox`, `dialog`, or `""`). |
    | `behavior` | `bool` | `True` | When `True`, adds `data-pjx-popover-panel` (hidden by default). |

??? note "DOM & classes"

    `[data-pjx-popover-panel]` element, `hidden` when closed.

    **Classes:** `pjx-popover__panel`.

??? note "Python"

    ```python
    PJXPopoverPanel(id="p", role="menu", content="…")
    ```

### PJXPopoverTrigger

Trigger button for a `PJXPopover`. **Assets:** bundled in `pjx_popover.css`.

```html
<PJXPopoverTrigger id="t">Open</PJXPopoverTrigger>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Button/div label. |
    | `tag` | literal | `"button"` | `button` or `div` (role="button"). |
    | `role` | literal | `""` | `aria-haspopup` value: `menu`, `listbox`, `dialog`, or `""`. |
    | `behavior` | `bool` | `True` | When `True`, adds `data-pjx-toggle`. |

??? note "DOM & classes"

    `[data-pjx-toggle]` element; `aria-expanded` synced by JS.

    **Classes:** `pjx-popover__trigger`.

??? note "Python"

    ```python
    PJXPopoverTrigger(id="t", content="Open")
    ```

### PJXToastHost

HX-Trigger-driven toast container singleton. Mount once in the layout. **Assets:** `pjx_toast_host.css`, `pjx_toast_host.js`.

<!-- demo: PJXToastHost -->

```html
<PJXToastHost position="bottom-right"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `position` | literal | `"bottom-right"` | `top-right`, `top-left`, `bottom-right`, `bottom-left`. |
    | `timeout` | `int` | `4000` | Default auto-dismiss ms; `0` disables. The timer of each toast pauses once the pointer moves over it, or while focus is inside it, and continues with the time that was left once both have left. A toast that shows up under a pointer that does not move counts down as usual. |
    | `dismiss_label` | `str` | `"Dismiss"` | `aria-label` for dismiss buttons on individual toasts. |
    | `event_name` | `str` | `"pjx:toast"` | Custom event name to listen for (wired on mount). |

    Fire from a FastAPI route via `HX-Trigger`:

    ```python
    import json

    response.headers["HX-Trigger"] = json.dumps(
        {"pjx:toast": {"message": "Saved.", "level": "success"}}
    )
    ```

    Or from JS:

    ```javascript
    pjx.toast("Upload complete.", { level: "success", timeout: 3000 });
    ```

    Toast `level` maps to `.pjx-toast--<level>`; supported values: `info`, `success`, `warning`, `error`.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-toast-bg` | `var(--pjx-color-surface)` |
    | `--pjx-toast-border` | `var(--pjx-color-border)` |
    | `--pjx-toast-radius` | `var(--pjx-radius-md)` |
    | `--pjx-toast-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-toast-gap` | `0.5rem` |
    | `--pjx-toast-z` | `1000` |
    | `--pjx-toast-info` | `var(--pjx-color-info)` |
    | `--pjx-toast-success` | `#3e7d4f` |
    | `--pjx-toast-warning` | `#b07415` |
    | `--pjx-toast-error` | `#b3261e` |

??? note "DOM & classes"

    Root `div.pjx-toast-host[data-pjx-toast-host]`. `data-event-name` sets the custom event; `data-timeout` sets the default dismiss timeout; `data-dismiss-label` sets dismiss button label.
    Events (bubble from the host): `pjx:toasthost:show` (detail: `{level}`), `pjx:toasthost:hide`.
    API: `pjx.toast(message, {level?, timeout?})`.
    Individual toasts: `div.pjx-toast.pjx-toast--<level>` > `.pjx-toast__message` + `button.pjx-toast__dismiss`.

    **Classes:** `pjx-toast-host`, `pjx-toast-host--top-right`, `--top-left`, `--bottom-right`, `--bottom-left`; `pjx-toast`, `pjx-toast--info`, `--success`, `--warning`, `--error`; `pjx-toast--hiding`; `pjx-toast__message`, `pjx-toast__dismiss`.

??? note "Python"

    ```python
    PJXToastHost(position="bottom-right")
    ```

### PJXTooltip

Composable tooltip shell. Compose with `PJXTooltipTrigger` and `PJXTooltipContent`. **Assets:** `pjx_tooltip.css`, `pjx_tooltip.js` (IIFE — no API, behavior only).

<!-- demo: PJXTooltip -->

```html
<PJXTooltip id="demo-tooltip" placement="top">
  <PJXTooltipTrigger id="demo-tooltip-tr">Hover over me</PJXTooltipTrigger>
  <PJXTooltipContent id="demo-tooltip-tc">This is additional context shown on hover or focus.</PJXTooltipContent>
</PJXTooltip>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `placement` | literal | `"top"` | `top`, `bottom`, `start`, `end` → `data-pjx-tooltip-placement`. |
    | `backdrop` | `bool` | `False` | Dim the rest of the page while the tip is open (attention-grabbing hover cards). |
    | `portal` | `bool` | `False` | Reparent the tip to `document.body`, or to the open modal dialog that holds it, while shown, so a clipping ancestor can't cut it off. |
    | `hoverable` | `bool` | `False` | Let the pointer move from the trigger onto the shown tip, which stays open while the pointer is on either. |
    | `content` | `str \| BaseComponent` | `""` | Children: compose `PJXTooltipTrigger` + `PJXTooltipContent` here. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-tooltip-gap` | `6px` |
    | `--pjx-tooltip-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-tooltip-border` | `var(--pjx-color-border)` |
    | `--pjx-tooltip-radius` | `var(--pjx-radius-sm)` |
    | `--pjx-tooltip-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-tooltip-padding` | `0.35rem 0.5rem` |
    | `--pjx-tooltip-max-width` | `20ch` |
    | `--pjx-tooltip-fg` | `var(--pjx-color-text)` |
    | `--pjx-tooltip-font-size` | `var(--pjx-font-size-xs)` |
    | `--pjx-tooltip-z` | `400` |
    | `--pjx-tooltip-backdrop` | `rgb(0 0 0 / 0.45)` |
    | `--pjx-tooltip-backdrop-z` | `390` |

??? note "DOM & classes"

    Root `.pjx-tooltip` `<span>`. `data-pjx-tooltip-placement` drives JS positioning. Tip shows on `mouseover` anywhere inside `.pjx-tooltip` root, or on `focusin` of `.pjx-tooltip__trigger`; hides on `mouseout`/`focusout`; repositions on `scroll` and when an animation around the trigger ends (a drawer that slides in after `showModal()` focused a trigger inside it). The JS sets `aria-describedby` at runtime when the tip is shown. No JS API (`pjx._tooltipWired` guard only).

    By default the tip never takes the pointer, so it does not block what lies under it; without `hoverable` the tooltip does not fully meet WCAG 1.4.13 (Content on Hover or Focus: hoverable). With `hoverable=True` the root carries `data-pjx-tooltip-hoverable`, the pointer can cross the gap from the trigger onto the shown tip, portalled or not, and the tip stays open while the pointer is on the tip or the trigger; it hides when the pointer leaves both. A hoverable tip covers what lies under it while shown, so do not use it on stacked controls or over a graph. `Escape` hides the open tip without moving the pointer or focus; inside a modal dialog that press does not also close the dialog. A dismissed tip stays hidden only while the pointer stays on the tooltip or focus stays on the trigger: leaving either, or focusing the trigger again, ends the dismissal.

    With `backdrop=True` the root also renders a `.pjx-tooltip__backdrop` `<span>` (`data-pjx-tooltip-backdrop`, `hidden`) that the same show/hide lifecycle fades in and out via `.pjx-tooltip__backdrop--visible`. It is `position: fixed` and `pointer-events: none`, sits below the tip at `--pjx-tooltip-backdrop-z`, and lifts `.pjx-tooltip__trigger` above itself while open.

    **Classes:** `pjx-tooltip`, `pjx-tooltip__backdrop`, `pjx-tooltip__backdrop--visible`.

??? note "Python"

    ```python
    PJXTooltip(
        id="demo-tooltip",
        placement="top",
        content=(
            PJXTooltipTrigger(id="demo-tooltip-tr", content="Hover over me").render()
            + PJXTooltipContent(
                id="demo-tooltip-tc",
                content="This is additional context shown on hover or focus.",
            ).render()
        ),
    )
    ```

### PJXTooltipContent

The floating tip body. **Assets:** `pjx_tooltip_content.css`.

```html
<PJXTooltipContent>This is additional context shown on hover or focus.</PJXTooltipContent>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Tooltip text or rich content. |

??? note "DOM & classes"

    `<span class="pjx-tooltip__tip" role="tooltip" hidden>`. The JS removes `hidden` and adds `.pjx-tooltip__tip--visible` on show. Place inside a `PJXTooltip` shell. The tip ignores the pointer unless its `PJXTooltip` is `hoverable`: then the JS also sets `data-pjx-tooltip-hoverable` on the tip, a shown tip takes pointer events (a hidden one does not), and its `::before` spans the `--pjx-tooltip-gap` around it, so the pointer can cross from the trigger onto the tip.

    **Classes:** `pjx-tooltip__tip`.

??? note "Python"

    ```python
    PJXTooltipContent(content="This is additional context shown on hover or focus.")
    ```

### PJXTooltipTrigger

The focusable trigger part of a tooltip. **Assets:** `pjx_tooltip_trigger.css`.

```html
<PJXTooltipTrigger>Hover over me</PJXTooltipTrigger>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Trigger label or element. |
    | `label` | `str \| None` | `None` | Names the trigger for assistive tech. Use it when `content` has no text, e.g. an icon: the trigger is the Tab stop, so the name must be on it. A string → `role="img"` + `aria-label` on the trigger, and `content` goes inside an `aria-hidden` wrapper, so a labelled `PJXIcon` inside is not announced twice. `None` or `""` → the markup below, unchanged. An `aria-label`, `aria-labelledby` or `role` in `extra_attrs` wins, in any letter case. |

??? note "DOM & classes"

    `<span class="pjx-tooltip__trigger" tabindex="0">`. The JS sets `aria-describedby` to the tip's id at show time. Place inside a `PJXTooltip` shell.

    With a `label`: `<span class="pjx-tooltip__trigger" tabindex="0" role="img" aria-label="…"><span class="pjx-tooltip__trigger-content" aria-hidden="true">…</span></span>`. Assistive tech reads the label once, on focus, as an image ("Help, image"), followed by the tip as its description. Do not put a focusable element in a labelled trigger: the wrapper hides it from assistive tech.

    **Classes:** `pjx-tooltip__trigger`, `pjx-tooltip__trigger-content`.

??? note "Python"

    ```python
    PJXTooltipTrigger(content="Hover over me")

    # An icon-only trigger: name the trigger, not only the icon.
    PJXTooltipTrigger(label="Help", content=PJXIcon(name="info"))
    ```

## Interaction & loading

### PJXAccordion

Collapsible section built on native `<details>`. Composed with `PJXAccordionTrigger` (the `<summary>`, with the auto chevron) and `PJXAccordionContent` (the body). **Assets:** `pjx_accordion.css` (shell radius only — trigger and chevron CSS ship with `PJXAccordionTrigger`). No JS.

<!-- demo: PJXAccordion -->

```html
<PJXAccordion>
  <PJXAccordionTrigger>What is pyjinhx?</PJXAccordionTrigger>
  <PJXAccordionContent><p>A Python/Jinja HTML component framework.</p></PJXAccordionContent>
</PJXAccordion>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `open` | `bool` | `True` | Initial expanded state (renders the `open` attribute on `<details>`). |
    | `group` | `str \| None` | `None` | Native `<details name="...">` for exclusive-open groups; default is independent multi-open. |
    | `content` | `str \| BaseComponent` | `""` | Inner HTML; nest a `PJXAccordionTrigger` + `PJXAccordionContent` here. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-accordion-radius` | `0` |
    | `--pjx-accordion-trigger-bg` | `transparent` |
    | `--pjx-accordion-trigger-color` | `inherit` |
    | `--pjx-accordion-trigger-padding` | `0.5rem 0.75rem` |
    | `--pjx-accordion-trigger-font-size` | `inherit` |
    | `--pjx-accordion-trigger-font-weight` | `500` |
    | `--pjx-accordion-trigger-bg-hover` | `var(--pjx-accordion-trigger-bg)` |
    | `--pjx-accordion-chevron-size` | `1em` |

??? note "DOM & classes"

    Root `<details class="pjx-accordion">` rendering `{{ content }}` verbatim. Place a `PJXAccordionTrigger` and a `PJXAccordionContent` inside `content` to form a complete accordion.

    **Classes:** `pjx-accordion`.

??? note "Python"

    ```python
    PJXAccordion(
        content=PJXAccordionTrigger(content="What is pyjinhx?").render()
        + PJXAccordionContent(
            content="<p>A Python/Jinja HTML component framework.</p>"
        ).render()
    )
    ```

### PJXAccordionContent

The body part of a composed accordion. **Assets:** none (unstyled wrapper; use your own or theme the parent shell).

```html
<PJXAccordion>
  <PJXAccordionTrigger>What is pyjinhx?</PJXAccordionTrigger>
  <PJXAccordionContent><p>A Python/Jinja HTML component framework.</p></PJXAccordionContent>
</PJXAccordion>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) for the root element. |
    | `content` | `str \| BaseComponent` | `""` | Body content. |

??? note "DOM & classes"

    Root `<div class="pjx-accordion__content">` rendering `{{ content }}` verbatim.

    **Classes:** `pjx-accordion__content`. No theming tokens — style via the parent `pjx-accordion` or your own rules.

??? note "Python"

    ```python
    PJXAccordionContent(content="<p>A Python/Jinja HTML component framework.</p>")
    ```

### PJXAccordionGroup

Groups a set of `PJXAccordion`s into a shared layout/behavior container. Handles exclusive-open coordination in JS so you don't need to stamp a `group=` on every child. **Assets:** `pjx_accordion_group.css`, `pjx_accordion_group.js`.

<!-- demo: PJXAccordionGroup -->

```html
<PJXAccordionGroup mode="exclusive" gap="0.25rem">
  <PJXAccordion>
    <PJXAccordionTrigger>Section A</PJXAccordionTrigger>
    <PJXAccordionContent><p>Content A.</p></PJXAccordionContent>
  </PJXAccordion>
  <PJXAccordion open="False">
    <PJXAccordionTrigger>Section B</PJXAccordionTrigger>
    <PJXAccordionContent><p>Content B.</p></PJXAccordionContent>
  </PJXAccordion>
</PJXAccordionGroup>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `mode` | `"exclusive" \| "multi"` | `"multi"` | `exclusive` — at most one child `<details>` open at a time (JS-coordinated via `toggle` capture); `multi` — independent. |
    | `gap` | `str` | `"0"` | Space between accordion items; written to `--pjx-accordion-group-gap` inline on the root. |
    | `default_open` | `"none" \| "first" \| "all"` | `"none"` | Which items start open on mount. `none` — no change (each child respects its own `open` prop); `first` — JS opens the first direct `<details>` child; `all` — JS opens all direct `<details>` children. Applied by `pjx_accordion_group.js` after DOM settle. |
    | `content` | `str \| BaseComponent` | `""` | Children (nested `PJXAccordion`s or raw HTML). |

    **`default_open` is JS-driven.** The group receives its `content` as a pre-rendered string, so it cannot set the `open` attribute on individual child elements at the server level. Instead, `data-default-open` is emitted on the root div and `pjx_accordion_group.js` opens the appropriate children on mount (and after every htmx swap). Per-child `open=True/False` props are still respected when `default_open="none"`.

    **JS is always loaded with the group asset.** The script is a compact guarded IIFE; it exits early per-element when neither `mode="exclusive"` nor `data-default-open` requires action. In pure `multi` mode with `default_open="none"` (the defaults) the only runtime cost is the per-element `data-pjx-group-init` guard check.

    **Design decision — JS vs native `<details name>`.** Native `<details name="...">` provides exclusive-open without JS, but requires stamping the same `name` on every child element. `PJXAccordion.group=` exposes this as an explicit per-child opt-in (still supported, not deprecated). `PJXAccordionGroup(mode="exclusive")` is the composition-friendly alternative: the group's capture-phase `toggle` listener handles exclusive-open so callers don't set `group=` on every child. The two approaches are independent and can coexist.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-accordion-group-gap` | `0` |

??? note "DOM & classes"

    Root `<div class="pjx-accordion-group" data-pjx-accordion-group data-mode="..." [data-default-open="..."]>`. `pjx_accordion_group.js` runs once per element (guarded by `data-pjx-group-init`), applies `default_open`, then wires the exclusive-open `toggle` listener when `mode="exclusive"`. Re-initialized on `htmx:afterSettle`.

    **Classes:** `pjx-accordion-group`.

??? note "Python"

    ```python
    PJXAccordionGroup(
        mode="exclusive",
        gap="0.25rem",
        content=PJXAccordion(
            content=PJXAccordionTrigger(content="Section A").render()
            + PJXAccordionContent(content="<p>Content A.</p>").render()
        ).render()
        + PJXAccordion(
            open=False,
            content=PJXAccordionTrigger(content="Section B").render()
            + PJXAccordionContent(content="<p>Content B.</p>").render(),
        ).render(),
    )
    ```

### PJXAccordionTrigger

The `<summary>` part of a composed accordion. Composes [`PJXIcon`](#pjxicon) for the disclosure chevron. **Assets:** `pjx_accordion_trigger.css` (trigger + chevron styles), `pjx_accordion_trigger.js` (toggle-suppression for opt-in `pjx-accordion__actions`).

```html
<PJXAccordion>
  <PJXAccordionTrigger>What is pyjinhx?</PJXAccordionTrigger>
  <PJXAccordionContent>…</PJXAccordionContent>
</PJXAccordion>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `disabled` | `bool` | `False` | Marks the summary `aria-disabled="true"` + `tabindex="-1"` (and `pointer-events: none` via CSS). |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) for the root element. |
    | `content` | `str \| BaseComponent` | `""` | Trigger label (text or rich markup). |

    **Actions (opt-in).** To add non-toggling action buttons, wrap them in `<div class="pjx-accordion__actions">` inside `content`. `pjx_accordion_trigger.js` registers a single capture-phase `click` listener that calls `preventDefault()` (only — deliberately **not** `stopPropagation()`) for any click inside `.pjx-accordion__actions`. This cancels the native `<summary>` toggle while leaving htmx and other handlers intact.

??? note "DOM & classes"

    Root `<summary class="pjx-accordion__trigger">` containing the auto-chevron and `content`. The chevron rotates on `[open]` via CSS. The default marker is stripped.

    **Classes:** `pjx-accordion__trigger`, `pjx-accordion__chevron`, `pjx-accordion__actions`.

??? note "Python"

    ```python
    PJXAccordionTrigger(content="What is pyjinhx?")
    ```

### PJXCarousel

Compound image/content carousel with arrows, dots, keyboard nav, swipe, and opt-in autoplay. Compose with [`PJXCarouselSlide`](#pjxcarouselslide). **Assets:** `pjx_carousel.css`, `pjx_carousel.js`.

<!-- demo: PJXCarousel -->

```html
<PJXCarousel label="Product photos">
  <PJXCarouselSlide><img src="/photo-1.jpg" alt="Front view"></PJXCarouselSlide>
  <PJXCarouselSlide><img src="/photo-2.jpg" alt="Side view"></PJXCarouselSlide>
  <PJXCarouselSlide><img src="/photo-3.jpg" alt="Back view"></PJXCarouselSlide>
</PJXCarousel>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `"Carousel"` | `aria-label` on the root region. |
    | `loop` | `bool` | `True` | Wrap at the ends. When `False`, the prev/next arrows disable (`aria-disabled`) at the first/last slide. |
    | `autoplay` | `bool` | `False` | Auto-advance on a timer. Always ships a play/pause toggle button when enabled, and pauses on hover/focus/pointer interaction — never a silent, unpausable auto-advance. |
    | `interval_ms` | `int` | `5000` | Autoplay interval in milliseconds. Ignored when `autoplay=False`. |
    | `prev_label` | `str` | `"Previous slide"` | aria-label on the previous-slide arrow button. |
    | `next_label` | `str` | `"Next slide"` | aria-label on the next-slide arrow button. |
    | `autoplay_toggle_label` | `str` | `"Pause autoplay"` | aria-label on the autoplay pause/play toggle button (only rendered when autoplay=True). |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | Composed interior — one or more `PJXCarouselSlide`s. |

    Respects `prefers-reduced-motion: reduce`: disables the slide transition and disables autoplay outright.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-carousel-border` | `var(--pjx-color-border)` |
    | `--pjx-carousel-bg` | `var(--pjx-color-surface)` |
    | `--pjx-carousel-radius` | `var(--pjx-radius-md)` |
    | `--pjx-carousel-arrow-bg` | `color-mix(in srgb, var(--pjx-color-surface) 70%, transparent)` |
    | `--pjx-carousel-arrow-fg` | `var(--pjx-color-text)` |
    | `--pjx-carousel-dot-bg` | `var(--pjx-color-border)` |
    | `--pjx-carousel-dot-active-bg` | `var(--pjx-color-brand)` |

??? note "DOM & classes"

    Root `div.pjx-carousel[role="region"][data-pjx-carousel]`. `pjx_carousel.js` discovers `[data-pjx-carousel-slide]` descendants at init, builds dots, and delegates click/keyboard/pointer events on `[data-pjx-carousel]`. Fires a cancelable `pjx:carousel:before-change` then `pjx:carousel:change` on the root, `detail = {index, reason}`.

    **Classes:** `pjx-carousel`, `pjx-carousel__track`, `pjx-carousel__arrow`, `pjx-carousel__dots`, `pjx-carousel__dot`, `pjx-carousel__autoplay-toggle`.

??? note "Python"

    ```python
    PJXCarousel(
        label="Product photos",
        content=(
            PJXCarouselSlide(content='<img src="/photo-1.jpg" alt="Front view">').render()
            + PJXCarouselSlide(content='<img src="/photo-2.jpg" alt="Side view">').render()
            + PJXCarouselSlide(content='<img src="/photo-3.jpg" alt="Back view">').render()
        ),
    )
    ```

### PJXCarouselSlide

Single carousel slide (any content, not just images). **Assets:** `pjx_carousel_slide.css`.

```html
<PJXCarouselSlide label="Front view">
  <img src="/photo-1.jpg" alt="Front view">
</PJXCarouselSlide>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `""` | Optional per-slide `aria-label` prefix (e.g. "Front view"). The engine appends "— N of M" at init regardless of whether `label` is set. |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | Slide content — typically an `<img>`, but any markup is valid. |

??? note "DOM & classes"

    Root `div.pjx-carousel__slide[role="group"][data-pjx-carousel-slide]`.

    **Classes:** `pjx-carousel__slide`.

??? note "Python"

    ```python
    PJXCarouselSlide(
        label="Front view", content='<img src="/photo-1.jpg" alt="Front view">'
    )
    ```

### PJXGraph

Pan/zoom node graph: draggable node cards joined by edges, zoom controls and a side panel, composed from `PJXGraphNodes`, `PJXGraphNode`, `PJXGraphGroup`, `PJXGraphEdges`, `PJXGraphControls` and `PJXGraphSidePanel`. **Assets:** `pjx_graph.css`, `pjx_graph.js`, `pjx_graph_node.css`, `pjx_graph_group.css`, `pjx_graph_controls.css`, `pjx_graph_side_panel.css`.

<!-- demo: PJXGraph -->

Drag a node, drag a wire from a node's right-hand port onto another node, or click a node to open the panel. The stage also holds a group: drag its tab to move it with its members, or drag a node out of it or into it. A docs page has no server, so a small inline script stands in for the two routes from [Wiring the app](guide/graph.md#wiring-the-app). The new edge still arrives as a real htmx out-of-band swap of the edge layer.

```python
nodes = [
    PJXGraphNode(
        id="node-a", node_id="a", x=40, y=60, title="Fetch", out_ports=("next",)
    ),
    PJXGraphNode(id="node-b", node_id="b", x=320, y=60, title="Store", in_port=True),
]
PJXGraph(
    id="flow",
    nodes=PJXGraphNodes(
        id="flow-nodes", nodes_html=PJXGraphNodes.join(node.render() for node in nodes)
    ),
    edges=PJXGraphEdges(
        id="flow-edges", edges=[{"id": "a-b", "from": "a", "to": "b", "port": "next"}]
    ),
    controls=PJXGraphControls(),
    panel=PJXGraphSidePanel(id="flow-panel"),
)
```

The stage also offers:

- `edge_labels="horizontal"` draws each label upright on the middle of its edge; the stage root then carries `data-pjx-graph-edge-labels` ([PJXGraph](guide/graph.md#pjxgraph)).
- An edge with `over` (`"from"`, `"to"`, `"both"`) is drawn over those end nodes; see the Graph guide.
- `focusable_edges=True` makes each edge a keyboard button named by its edge `aria_label` (written on the edge span as `data-aria-label`); the stage root carries `data-pjx-graph-focusable-edges`, and the focus stroke uses `--pjx-graph-edge-focus` and `--pjx-graph-edge-focus-width` ([Interaction](guide/graph.md#interaction), [Theming](guide/graph.md#theming)).
- `PJXGraphControls` takes `zoom_in_icon`, `zoom_out_icon`, `fit_icon` and `extra`; `PJXGraphSidePanel` takes `back_icon` and `close_icon` ([PJXGraphControls](guide/graph.md#pjxgraphcontrols), [PJXGraphSidePanel](guide/graph.md#pjxgraphsidepanel)).
- `data-pjx-graph-no-select` on a control inside a node keeps a click on it from selecting the node ([Interaction](guide/graph.md#interaction)).
- `pjx:graph:redraw` fires after each drawing of the edges, and `pjx:graph:deselect` carries `{reason}` ([Event list](guide/graph.md#event-list)).
- Instances have `reveal(ids, {free, pad, k, hold})` and `restoreView()`, which show given nodes beside a covering element, at a scale of the app's choice if asked, and go back ([guide](guide/graph.md#bringing-nodes-into-view)).
- Instances have `selectEdge(id)`, `setPositions(positions)` and `hasSavedView()` ([`window.pjx.graph`](guide/graph.md#windowpjxgraph)).

Every prop, event, persistence rule and update shape is in the [Graph guide](guide/graph.md).

### PJXGraphGroup

A node of a `PJXGraph` that contains nodes: a sized box under a title tab. It goes in the stage's `groups` slot, and a node joins it by naming its `group_id` in `PJXGraphNode(group=...)`; membership is the app's stored data. **Assets:** `pjx_graph_group.css` (its behavior comes from `pjx_graph.js`).

```python
group = PJXGraphGroup(
    id="group-batch",
    group_id="batch",
    x=20,
    y=40,
    width=320,
    height=200,
    title="Batch",
    in_port=True,
    drop_hint="Drop a node here",
)
member = PJXGraphNode(
    id="node-a", node_id="a", x=60, y=100, title="Fetch", group="batch"
)
PJXGraph(
    id="flow",
    groups=group,
    nodes=PJXGraphNodes(id="flow-nodes", nodes_html=member.render()),
)
```

Props, events, keys and the DOM contract are in the [Graph guide](guide/graph.md#groups).

### PJXLazyLoad

HTMX deferred-content loader: an element that fetches `url` on a computed trigger and swaps itself with the response. Use it three ways — a **lazy panel** (load a section's content on first reveal), **load-on-mount**, or an **infinite-scroll sentinel** at the end of a list/table. **Assets:** `pjx_lazy_load.css`, `pjx_lazy_load.js`. `PJXLazyLoad` needs a backend, so it has no live render.

```html
<PJXLazyLoad id="comments" url="/posts/42/comments">
  <PJXSkeleton id="comments-skel"/>
</PJXLazyLoad>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `url` | `str` | required | Endpoint for the deferred content (`hx-get`). |
    | `when` | literal | `"viewport"` | `viewport` (scroll-revealed), `reveal` (`pjx:reveal` from nearest `[data-pjx-region]`), `load` (immediately). Overridden by `trigger`. |
    | `trigger` | `str` | `""` | Explicit `hx-trigger` value; overrides `when` entirely when set. |
    | `swap` | `str` | `"outerHTML"` | `hx-swap` strategy. The default self-replaces the element. The root also writes `hx-target="this"`, so a `hx-target` on an ancestor never redirects the swap; pass `hx-target` in `extra_attrs` to swap somewhere else. |
    | `tag` | literal | `"div"` | Rendered root element: `div`, `li` (inside a `<ul>`/`<ol>`), or `tr` (inside a `<tbody>`). Lets the loader sit directly in a list or table. |
    | `content` | `str \| BaseComponent` | `""` | Placeholder / loading indicator shown until the fetch lands (e.g. a [`PJXSkeleton`](#pjxskeleton) or "Loading…"). |

    `when` preset mapping:

    | `when` | `hx-trigger` value |
    | --- | --- |
    | `viewport` (default) | `revealed` |
    | `reveal` | `pjx:reveal from:closest [data-pjx-region] once` |
    | `load` | `load` |

    **Load more on scroll (infinite-scroll sentinel).** Drop a `PJXLazyLoad` at the end of a list or `<tbody>` with `when="viewport"` and the matching `tag`. When it scrolls into view it `hx-get`s `url` and `outerHTML`-replaces itself with the server's next batch **plus a fresh `PJXLazyLoad`** carrying the next cursor; the loop ends when the server stops emitting a sentinel. The scroll container is just a `max-height; overflow:auto` wrapper (or the page) — no extra component needed. Ships no JS (htmx's `revealed` does the visibility detection).

    ```html
    <tbody id="rows">
      <!-- … rendered rows … -->
      <PJXLazyLoad url="/rows?cursor=20" tag="tr" content="Loading…"/>
    </tbody>
    ```

??? note "DOM & classes"

    Root `.pjx-lazy-load` (element chosen by `tag`); no JS (pure HTMX). `data-pjx-region` on a `PJXTabPanel` host fires `pjx:reveal`/`pjx:before-reveal` events that `when="reveal"` listens for.

    **Classes:** `pjx-lazy-load` (unstyled hook). No theming tokens.

??? note "Python"

    ```python
    PJXLazyLoad(
        id="comments", url="/posts/42/comments", content=PJXSkeleton(id="comments-skel")
    )
    ```

### PJXPageLoader

Full-page navigation loader. Mount once at the top of the layout body. **Assets:** `pjx_page_loader.css`, `pjx_page_loader.js`.

<!-- demo: PJXPageLoader -->

```html
<PJXPageLoader id="demo-page-loader"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `nav_targets` | `str` | `"app-content"` | Comma-separated element ids whose htmx GET requests activate the loader. |
    | `active_on_load` | `bool` | `True` | When `True`, renders with `.pjx-page-loader--active` (cold-load shimmer, removed on `DOMContentLoaded`). |
    | `loading_label` | `str` | `"Loading"` | `aria-label` for the `role="status"` element. |

    Add `data-pjx-loader` to any element to make its htmx requests activate the loader regardless of `nav_targets`:

    ```html
    <a hx-get="/slow-page" hx-target="#main-content" data-pjx-loader>Go</a>
    ```

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-page-loader-backdrop` | `rgb(0 0 0 / 0.15)` |
    | `--pjx-page-loader-z` | `9999` |
    | `--pjx-page-loader-size` | `2rem` |

??? note "DOM & classes"

    Root `div.pjx-page-loader[data-pjx-page-loader]` (state: `.pjx-page-loader--active`).
    `data-nav-targets` — comma-separated ids; htmx GET requests targeting any of these activate the loader.
    `data-pjx-loader` on any element marks its htmx requests as loader-tracked regardless of target.
    Tracking is detected via `htmx:beforeRequest`; the loader releases via the request's `loadend` (terminal on load, error, abort, and timeout); history navigations reset via `htmx:historyRestore`.
    Events (non-cancelable, bubble from the root): `pjx:page-loader:show`, `pjx:page-loader:hide`.
    API: `pjx.pageLoader.show()`, `pjx.pageLoader.hide()`, `pjx.pageLoader.reset()`, `pjx.pageLoader.wrap(promise)`.

    **Classes:** `pjx-page-loader`, `pjx-page-loader--active`, `pjx-page-loader__spinner`.

??? note "Python"

    ```python
    PJXPageLoader(id="demo-page-loader")
    ```

### PJXPaginator

Accessible page-navigation bar. **Assets:** `pjx_paginator.css` only.

<!-- demo: PJXPaginator -->

```html
<PJXPaginator page="4" total_pages="12" url="/items?page={page}"/>
```

??? note "Props & API"

    Pairs naturally with [`PJXTable`](#pjxtable): point `target` at the table body or its wrapper and return the re-paged fragment from your view to update both the rows and the paginator in one swap.

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `page` | `int` | *(required)* | Current page number (clamped to `[1, total_pages]` internally). |
    | `total_pages` | `int` | *(required)* | Total number of pages (must be ≥ 1). |
    | `url` | `str` | *(required)* | URL template; **must contain `{page}`** (e.g. `/items?page={page}`). |
    | `target` | `str` | `""` | CSS selector for the htmx swap target. When set, every link gets `hx-get`/`hx-target`/`hx-swap` (and `hx-push-url` when `push_url=True`); when empty, links render as plain `<a href>`. |
    | `swap` | `str` | `"innerHTML"` | htmx `hx-swap` strategy; only used when `target` is set. |
    | `push_url` | `bool` | `False` | When `True` and `target` is set, adds `hx-push-url="true"` to each link. |
    | `siblings` | `int` | `1` | Pages shown on each side of the current page (≥ 0). |
    | `boundaries` | `int` | `1` | Pages shown at each end of the range (≥ 0). |
    | `prev_next` | `bool` | `True` | Render Prev / Next controls. |
    | `first_last` | `bool` | `False` | Render First / Last controls. |
    | `prev_label` | `str` | `"Prev"` | Label for the Prev control. |
    | `next_label` | `str` | `"Next"` | Label for the Next control. |
    | `first_label` | `str` | `"First"` | Label for the First control. |
    | `last_label` | `str` | `"Last"` | Label for the Last control. |
    | `aria_label` | `str` | `"Pagination"` | `aria-label` on the root `<nav>`. |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-paginator-gap` | `0.25rem` |
    | `--pjx-paginator-link-fg` | `var(--pjx-color-text)` |
    | `--pjx-paginator-link-bg` | `transparent` |
    | `--pjx-paginator-link-hover-bg` | `color-mix(in srgb, var(--pjx-color-surface) 40%, var(--pjx-color-surface-alt))` |
    | `--pjx-paginator-current-fg` | `var(--pjx-color-on-brand)` |
    | `--pjx-paginator-current-bg` | `var(--pjx-color-brand)` |
    | `--pjx-paginator-border` | `var(--pjx-color-border)` |
    | `--pjx-paginator-radius` | `var(--pjx-radius-sm)` |
    | `--pjx-paginator-disabled-opacity` | `0.4` |

??? note "DOM & classes"

    Root `<nav class="pjx-paginator" aria-label="...">` containing `<ul class="pjx-paginator__list">` → `<li class="pjx-paginator__item">` per entry. The current page renders as `<span class="pjx-paginator__link pjx-paginator__link--current" aria-current="page">`. Ellipsis gaps render as `<span class="pjx-paginator__ellipsis" aria-hidden="true">`. Disabled controls (Prev on page 1, Next on the last page, etc.) render as `<span class="pjx-paginator__control pjx-paginator__control--{variant} pjx-paginator__control--disabled" aria-disabled="true">`. Each active page link and enabled control renders as `<a href="...">` when `target` is empty, or as `<a hx-get="..." hx-target="..." hx-swap="...">` when `target` is set. No JS.

    **Classes:** `pjx-paginator`, `pjx-paginator__list`, `pjx-paginator__item`, `pjx-paginator__link`, `pjx-paginator__link--current`, `pjx-paginator__ellipsis`, `pjx-paginator__control`, `pjx-paginator__control--first`, `pjx-paginator__control--prev`, `pjx-paginator__control--next`, `pjx-paginator__control--last`, `pjx-paginator__control--disabled`.

??? note "Python"

    ```python
    PJXPaginator(page=4, total_pages=12, url="/items?page={page}", target="#list")
    ```
```

### PJXProgress

Determinate or indeterminate meter. **Assets:** `pjx_progress.css` only.

<!-- demo: PJXProgress -->

```html
<PJXProgress value="65" max="100" label="Upload progress"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `value` | `float \| None` | `None` | Omit or `None` for indeterminate `<progress>`. |
    | `max` | `float` | `100` | Passed to `<progress max="…">`. |
    | `label` | `str` | `""` | Optional `pjx-progress__label`; wires `aria-labelledby` when set. |
    | `loading_label` | `str` | `"Loading"` | `aria-label` fallback on `<progress>` when `label` is empty. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-progress-height` | `0.5rem` |
    | `--pjx-progress-radius` | `var(--pjx-radius-full)` |
    | `--pjx-progress-track` | `var(--pjx-color-surface-alt)` |
    | `--pjx-progress-fill` | `var(--pjx-color-brand)` |
    | `--pjx-progress-indeterminate-speed` | `1.2s` |

??? note "DOM & classes"

    Root `.pjx-progress`; no JS API.

    **Classes:** `pjx-progress`, `pjx-progress__label`, `pjx-progress__bar`.

??? note "Python"

    ```python
    PJXProgress(value=65, max=100, label="Upload progress")
    ```

### PJXRegionLoader

In-place loading veil over a positioned ancestor. **Assets:** `pjx_region_loader.css`, `pjx_region_loader.js`.

<!-- demo: PJXRegionLoader -->

```html
<PJXRegionLoader id="demo-region"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `aria_label` | `str` | `"Loading"` | Accessible label (`role="status"`). |

    **Layout:** Overlay is `position: absolute; inset: 0`. Parent must be **`position: relative`** (or any non-`static` value) so coverage is correct.

    Supports both declarative (`hx-indicator`) and programmatic use (`pjx.loader.region.*`).

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-region-loader-bg` | `color-mix(in srgb, var(--pjx-color-text) 55%, transparent)` |
    | `--pjx-region-loader-backdrop` | `blur(2px)` |
    | `--pjx-region-loader-z` | `100` |
    | `--pjx-region-loader-spinner-size` | `2.5rem` |
    | `--pjx-region-loader-spinner-width` | `3px` |
    | `--pjx-region-loader-spinner-color` | `var(--pjx-color-brand)` |
    | `--pjx-region-loader-spinner-track` | `color-mix(in srgb, var(--pjx-color-text) 12%, transparent)` |

??? note "DOM & classes"

    Root `.pjx-region-loader` (state: `.pjx-region-loader--visible`, `.pjx-region-loader--hiding`; also responds to `.htmx-request` as an htmx indicator — CSS activates the veil, no JS call required).
    Events (non-cancelable): `pjx:region-loader:show`, `pjx:region-loader:hide`.
    API: `pjx.loader.region.show/hide/reset(id)` and `pjx.loader.region.wrap(id, promise)`. Ref-counted for concurrent sources: visible from the first `show(id)` to the last `hide(id)`; `show`/`hide` events fire only on real visibility transitions (a show during an in-flight hide cancels it silently); hides finalize via a fallback timer even when animations are disabled. `wrap(id, promise)` pairs show/hide around any async task. Nodes replaced by a swap while sources remain active are re-lit on htmx:afterSettle.

    **Classes:** `pjx-region-loader`; state `pjx-region-loader--visible`, `pjx-region-loader--hiding`; `pjx-region-loader__spinner`.

??? note "Python"

    ```python
    PJXRegionLoader(id="demo-region")
    ```

### PJXResizableGroup

Drag-to-resize split-pane container. Compose `PJXResizablePanel` and `PJXResizableHandle` parts inside. **Assets:** `pjx_resizable_group.css`, `pjx_resizable_group.js`.

<!-- demo: PJXResizableGroup -->

```html
<PJXResizableGroup direction="row">
  <PJXResizablePanel size="25" min="15">sidebar</PJXResizablePanel>
  <PJXResizableHandle/>
  <PJXResizablePanel size="75">main</PJXResizablePanel>
</PJXResizableGroup>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `direction` | `"row" \| "column"` | `"row"` | Flex direction for the group (`row` = side-by-side, `column` = stacked). Emits `pjx-resizable-group--row` / `--column` and `data-direction`. |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Pre-rendered children: alternating `PJXResizablePanel` and `PJXResizableHandle` components. |

    **`pjx:resize` event.** Fires on the group root after every drag-end or keyboard step. `detail.sizes` is an ordered array of panel size percentages (one entry per `[data-pjx-resizable-panel]` direct child). Listen to persist the layout:

    ```javascript
    document.addEventListener("pjx:resize", e => {
        localStorage.setItem("panel-sizes", JSON.stringify(e.detail.sizes));
    });
    ```

    **Nesting.** A `PJXResizablePanel` may contain a `PJXResizableGroup` of the perpendicular direction, giving a resizable grid. Each group initializes independently via `:scope` + direct-children traversal.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-resizable-handle-size` | `0.5rem` |
    | `--pjx-resizable-handle-color` | `transparent` |
    | `--pjx-resizable-grip-color` | `var(--pjx-color-border)` |
    | `--pjx-resizable-handle-color-active` | `var(--pjx-color-brand-muted)` |

??? note "DOM & classes"

    Root `<div role="group" class="pjx-resizable-group pjx-resizable-group--{direction}" data-pjx-resizable-group data-direction="{direction}">` rendering `{{ content }}` verbatim. `pjx_resizable_group.js` initializes on `DOMContentLoaded` and `htmx:afterSettle` (bind-guarded per element), sets `flex-grow` on each panel from the panel's `data-size` attribute, and wires pointer/touch drag and keyboard events to the handles.

    **Classes:** `pjx-resizable-group`; direction modifiers `pjx-resizable-group--row`, `--column`; drag state `pjx-resizable-group--dragging`.

??? note "Python"

    ```python
    PJXResizableGroup(
        id="split",
        direction="row",
        content=(
            PJXResizablePanel(id="split-l", size=25, min=15, content="sidebar").render()
            + PJXResizableHandle(id="split-h").render()
            + PJXResizablePanel(id="split-r", size=75, content="main").render()
        ),
    )
    ```

### PJXResizableHandle

The draggable divider between two `PJXResizablePanel` siblings. Keyboard-accessible (`role="separator"`, `tabindex="0"`). **Assets:** `pjx_resizable_handle.css`.

```html
<PJXResizableGroup direction="row">
  <PJXResizablePanel size="50">Left</PJXResizablePanel>
  <PJXResizableHandle label="Resize panels"/>
  <PJXResizablePanel size="50">Right</PJXResizablePanel>
</PJXResizableGroup>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `"Resize"` | `aria-label` for the `role="separator"` element. |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |

    **Keyboard controls.** When the handle is focused: `ArrowRight`/`ArrowDown` grows the preceding panel by 5 %; `ArrowLeft`/`ArrowUp` shrinks it by 5 %; `Home` collapses the preceding panel to its `min`; `End` expands it to the remaining group space (clamped to `max`). `min`/`max` constraints from both neighbors are respected.

??? note "DOM & classes"

    Root `<div role="separator" class="pjx-resizable-group__handle" data-pjx-resizable-handle tabindex="0" aria-label="{label}" aria-valuemin="0" aria-valuemax="100">`. Place between two `PJXResizablePanel`s inside a `PJXResizableGroup`. `pjx_resizable_group.js` sets `aria-valuenow` on the preceding panel's size at every update.

    **Classes:** `pjx-resizable-group__handle`. Handle appearance is controlled by the `PJXResizableGroup` style tokens.

??? note "Python"

    ```python
    PJXResizableHandle(label="Resize panels")
    ```

### PJXResizablePanel

A resizable pane inside a `PJXResizableGroup`. Percentage-sized; `flex-grow` is set from `data-size` by JS. **Assets:** `pjx_resizable_panel.css`.

```html
<PJXResizableGroup direction="row">
  <PJXResizablePanel size="40" min="20">Left panel</PJXResizablePanel>
  <PJXResizableHandle/>
  <PJXResizablePanel size="60">Right panel</PJXResizablePanel>
</PJXResizableGroup>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `size` | `float \| None` | `None` | Initial size as a percentage of the group (e.g. `40` = 40 %). `None` → `flex-grow: 1` (equal share). Rendered as `data-size` and inline `style="flex-grow: {size}"`. |
    | `min` | `str \| float` | `0` | Minimum size. A number = percent of the group; `"120px"` = pixels; `"content"` = the panel's intrinsic min-content (so a fixed child stays visible at any viewport). |
    | `max` | `str \| float` | `100` | Maximum size. A number = percent; `"120px"` = pixels. (`"content"` is not valid for max.) |
    | `class_name` | `AttrValue` | `""` | Extra CSS class(es) on the root element. |
    | `content` | `str \| BaseComponent` | `""` | Panel body content. |

    Content floor — keeps the bottom strip visible regardless of viewport height:

    ```html
    <PJXResizableGroup direction="column">
      <PJXResizablePanel size="70">messages</PJXResizablePanel>
      <PJXResizableHandle/>
      <PJXResizablePanel size="30" min="content">workspace strip</PJXResizablePanel>
    </PJXResizableGroup>
    ```

??? note "DOM & classes"

    Root `<div class="pjx-resizable-group__panel" data-pjx-resizable-panel [data-size] data-min data-max style="flex-grow: ...">`. Place inside a `PJXResizableGroup`; a `PJXResizableHandle` between two panels enables drag-to-resize. Each panel in the group must be a direct child.

    **Classes:** `pjx-resizable-group__panel`. No own theming tokens; layout is controlled by `flex-grow`.

??? note "Python"

    ```python
    PJXResizablePanel(size=40, min=20, content="Left panel")
    ```

### PJXSkeleton

Placeholder shimmer blocks. **Assets:** `pjx_skeleton.css` only.

<!-- demo: PJXSkeleton -->

```html
<PJXSkeleton variant="text" lines="3"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `variant` | literal | `"text"` | `text` (stacked lines), `circle`, or `rect`. |
    | `lines` | `int` | `3` | For `text`, count of `pjx-skeleton__line` rows. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-skeleton-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-skeleton-shine` | `color-mix(in srgb, var(--pjx-color-text) 8%, var(--pjx-color-surface-alt))` |
    | `--pjx-skeleton-line-height` | `0.65rem` |
    | `--pjx-skeleton-line-gap` | `0.5rem` |
    | `--pjx-skeleton-circle-size` | `2.5rem` |
    | `--pjx-skeleton-rect-height` | `6rem` |
    | `--pjx-skeleton-rect-radius` | `var(--pjx-radius-md)` |
    | `--pjx-skeleton-duration` | `1.2s` |

??? note "DOM & classes"

    Root `.pjx-skeleton`; no JS API.

    **Classes:** `pjx-skeleton`; variant modifiers `pjx-skeleton--text`, `--circle`, `--rect`; `pjx-skeleton__line`, `pjx-skeleton__circle`, `pjx-skeleton__rect`.

??? note "Python"

    ```python
    PJXSkeleton(variant="text", lines=3)
    ```

### PJXSpinner

Inline loading indicator. **Assets:** `pjx_spinner.css` only.

<!-- demo: PJXSpinner -->

```html
<PJXSpinner size="sm" label="Loading data"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `size` | literal | `"md"` | `sm`, `md`, or `lg`. |
    | `label` | `str` | `"Loading"` | Visually hidden; exposed to assistive tech. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-spinner-sm` | `1.25rem` |
    | `--pjx-spinner-md` | `2rem` |
    | `--pjx-spinner-lg` | `2.75rem` |
    | `--pjx-spinner-track` | `color-mix(in srgb, var(--pjx-color-text-muted) 35%, transparent)` |
    | `--pjx-spinner-accent` | `var(--pjx-color-brand)` |

??? note "DOM & classes"

    Root `.pjx-spinner`; no JS API.

    **Classes:** `pjx-spinner`, `pjx-spinner--sm|md|lg`, `pjx-spinner__ring`, `pjx-spinner__label` (screen-reader-only).

??? note "Python"

    ```python
    PJXSpinner(size="sm", label="Loading data")
    ```

### PJXTabGroup

Thin shell that wraps a composed tab layout. Compose with [`PJXTabList`](#pjxtablist), [`PJXTab`](#pjxtab), and [`PJXTabPanel`](#pjxtabpanel). **Assets:** `pjx_tab_group.css`, `pjx_tab_group.js`.

<!-- demo: PJXTabGroup -->

```html
<PJXTabGroup>
  <PJXTabList>
    <PJXTab id="tg-t0" panel="tg-p0" selected="true">Overview</PJXTab>
    <PJXTab id="tg-t1" panel="tg-p1">Activity</PJXTab>
    <PJXTab id="tg-t2" panel="tg-p2" closeable="true">Settings</PJXTab>
  </PJXTabList>
  <PJXTabPanel id="tg-p0" tab="tg-t0"><p>Project summary and key metrics.</p></PJXTabPanel>
  <PJXTabPanel id="tg-p1" tab="tg-t1"><p>Recent commits and deploys.</p></PJXTabPanel>
  <PJXTabPanel id="tg-p2" tab="tg-t2"><p>Repository configuration.</p></PJXTabPanel>
</PJXTabGroup>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | Composed interior — typically a `PJXTabList` followed by one or more `PJXTabPanel`s. |

    **Panel mode (standalone triggers).** A `PJXTab` rendered *outside* a `PJXTabList` becomes a free-standing trigger: it gets button semantics and an `aria-current` active state instead of the tab strip, and it can live anywhere on the page. It pairs with its region by `panel=` (→ `aria-controls`); the engine resolves the trigger's group through the panel it controls. This replaces the former `PJXPanel`/`PJXPanelTrigger` pair. The `PJXTab` wrapper itself is the interactive element (`role="button"`, `tabindex="0"`), so its content should be inert — plain text or a `<span>` — exactly like list-mode tabs. The engine also backfills `aria-labelledby` on each panel at init from its controlling trigger, so `tab=` on `PJXTabPanel` is not required in panel mode.

    ```html
    <PJXTab panel="files-panel" selected="true">Files</PJXTab>
    <PJXTab panel="chat-panel">Chat</PJXTab>

    <PJXTabGroup id="workspace">
      <PJXTabPanel id="files-panel"><p>Uploaded assets.</p></PJXTabPanel>
      <PJXTabPanel id="chat-panel"><p>Team conversations.</p></PJXTabPanel>
    </PJXTabGroup>
    ```

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-tab-group-border` | `var(--pjx-color-border)` |
    | `--pjx-tab-group-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-tab-group-tab-active-fg` | `var(--pjx-color-text)` |
    | `--pjx-tab-group-tab-active-bg` | `color-mix(in srgb, var(--pjx-color-surface) 55%, var(--pjx-color-surface-alt))` |
    | `--pjx-tab-group-tab-active-border` | `var(--pjx-color-brand)` |
    | `--pjx-tab-group-panel-bg` | `var(--pjx-color-surface)` |

??? note "DOM & classes"

    Root `div.pjx-tab-group[data-pjx-tab-group]`. The interior is authored by the caller via `content`. `pjx_tab_group.js` delegates events on `.pjx-tab-group[data-pjx-tab-group]`.

    When an htmx swap replaces tabs or panels inside a group that stays on the page, the group links the new tabs on `htmx:afterSettle` and selects again: the tab that was selected before if its id is still there, else a tab rendered `selected`, else the first. That fires `pjx:reveal` with `reason: "api"` on the shown panel, unless the same panel element was already shown.

    **Nesting.** A `PJXTabGroup` may sit inside a `PJXTabPanel` of another group; each group selects, roves with the arrow keys and reselects after a swap only among its own tabs and panels.

    **Classes:** `pjx-tab-group`.

??? note "Python"

    ```python
    PJXTabGroup(
        content=(
            PJXTabList(
                content=(
                    PJXTab(
                        id="tg-t0", panel="tg-p0", selected=True, content="Overview"
                    ).render()
                    + PJXTab(id="tg-t1", panel="tg-p1", content="Activity").render()
                    + PJXTab(
                        id="tg-t2", panel="tg-p2", closeable=True, content="Settings"
                    ).render()
                )
            ).render()
            + PJXTabPanel(
                id="tg-p0", tab="tg-t0", content="<p>Project summary and key metrics.</p>"
            ).render()
            + PJXTabPanel(
                id="tg-p1", tab="tg-t1", content="<p>Recent commits and deploys.</p>"
            ).render()
            + PJXTabPanel(
                id="tg-p2", tab="tg-t2", content="<p>Repository configuration.</p>"
            ).render()
        ),
    )
    ```

### PJXTab

Single tab button. **Assets:** `pjx_tab.css`.

```html
<PJXTab id="t0" panel="p0" selected="true" icon="file">Overview</PJXTab>
<PJXTab id="t1" panel="p1" closeable="true">Activity</PJXTab>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `panel` | `str` | `""` | `id` of the associated `PJXTabPanel` (`aria-controls`). |
    | `icon` | `str` | `""` | Icon name passed to `PJXIcon`; shown before the label. |
    | `closeable` | `bool` | `False` | Renders a close button (`data-pjx-tab-close`). |
    | `pinned` | `bool` | `False` | Marks the tab as pinned; suppresses close button. |
    | `selected` | `bool` | `False` | Initially selected state (`aria-selected`, `tabindex=0`). |
    | `close_label` | `str` | `"Close"` | `aria-label` for the close button. |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | Tab label text or markup. |

??? note "DOM & classes"

    Root `div[role="tab"][data-pjx-tab].pjx-tab`. Selected state adds `pjx-tab--selected`; closeable adds `pjx-tab--closeable`; pinned adds `pjx-tab--pinned`. The `id` here must match the `tab` field on the corresponding `PJXTabPanel`.

??? note "Python"

    ```python
    PJXTab(id="t0", panel="p0", selected=True, icon="file", content="Overview")
    ```

### PJXTabList

Tab button list (the `role="tablist"` container). **Assets:** `pjx_tab_list.css`.

```html
<PJXTabList label="Project tabs">
  <PJXTab id="t0" panel="p0" selected="true">Overview</PJXTab>
  <PJXTab id="t1" panel="p1">Activity</PJXTab>
</PJXTabList>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `"Tabs"` | `aria-label` for the tab list — describes the set of tabs. |
    | `reorderable` | `bool` | `False` | Adds `data-pjx-tab-reorderable`; non-pinned tabs become drag-reorderable, and a focused tab can be moved with `Ctrl+ArrowLeft`/`Ctrl+ArrowRight`. |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | One or more `PJXTab` rendered strings. |

??? note "DOM & classes"

    Root `div[role="tablist"][aria-label][aria-orientation="horizontal"].pjx-tab-group__list` (reorderable: `[data-pjx-tab-reorderable]`).

    Reordering (drag, or `Ctrl+Arrow` on a focused tab) fires `pjx:tab:before-reorder`* then
    `pjx:tab:reorder` on the group root — `*` = cancelable, `detail = {id, from, to}` (indices
    among the tablist's own tabs). A `PJXTab(pinned=true)` is excluded from reordering.

??? note "Python"

    ```python
    PJXTabList(
        label="Project tabs",
        content=PJXTab(id="t0", panel="p0", selected=True, content="Overview").render()
        + PJXTab(id="t1", panel="p1", content="Activity").render(),
    )
    ```

### PJXTabPanel

Panel body associated with one tab. **Assets:** `pjx_tab_panel.css`.

```html
<PJXTabPanel id="p0" tab="t0"><p>Panel content.</p></PJXTabPanel>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `tab` | `str` | `""` | `id` of the owning `PJXTab` (`aria-labelledby`). |
    | `class_name` | `str` | `""` | Extra CSS class(es) appended to the root element. |
    | `content` | `str \| BaseComponent` | `""` | Panel body HTML or component. |

??? note "DOM & classes"

    Root `div[role="tabpanel"][data-pjx-region][hidden].pjx-tab-group__panel`. `hidden` is present on all panels; JS removes it from the selected one. `aria-labelledby` points to the owning tab's `id`.

??? note "Python"

    ```python
    PJXTabPanel(id="p0", tab="t0", content="<p>Panel content.</p>")
    ```

## Form controls

### PJXButton

Structural, themeable button. Composes [`PJXRegionLoader`](#pjxregionloader) for the inline loading state. **Assets:** `pjx_button.css` only.

<!-- demo: PJXButton -->

```html
<PJXButton content="Save" variant="primary"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `content` | `str \| BaseComponent` | `""` | Freeform button content (rendered raw); nest icons, text, or any markup here. The loading spinner auto-appends after this. |
    | `variant` | `str` | `"default"` | Class hook only → `pjx-button--{variant}`. No baked palette; style it yourself. |
    | `block` | `bool` | `False` | Full-width (`pjx-button--block`) instead of content-width. |
    | `loading` | `bool` | `False` | Renders a `<PJXRegionLoader/>` overlay and sets `aria-busy="true"`. |
    | `disabled` | `bool` | `False` | Sets the `disabled` attribute. |
    | `type` | literal | `"button"` | `button`, `submit`, or `reset`. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-button-bg` | `transparent` |
    | `--pjx-button-color` | `inherit` |
    | `--pjx-button-border` | `1px solid currentColor` |
    | `--pjx-button-radius` | `0.375rem` |
    | `--pjx-button-padding` | `0.5rem 0.875rem` |
    | `--pjx-button-gap` | `0.5rem` |
    | `--pjx-button-font-size` | `inherit` |
    | `--pjx-button-font-weight` | `500` |
    | `--pjx-button-bg-hover` | `var(--pjx-button-bg)` |
    | `--pjx-button-border-hover` | `currentColor` |

??? note "DOM & classes"

    Root `<button>` rendering `{{ content }}` verbatim. No JS API — pass `hx-*`/`@click` through `extra_attrs` (they land on the root). The default `.pjx-button` is visually neutral so it never fights your design system; paint variants via `.pjx-button--<variant>`.

    **Classes:** `pjx-button`; `pjx-button--block`; variant seams `pjx-button--<variant>`.

    An icon-only button (`content` is just a `PJXIcon`, which renders `aria-hidden`) has no accessible name on its own — pass `aria-label` through `extra_attrs`: `<PJXButton extra_attrs='{"aria-label": "Delete"}'><PJXIcon name="trash"/></PJXButton>`.

??? note "Python"

    ```python
    PJXButton(content="Save", variant="primary")
    ```

### PJXChipInput

Tag-style multi-value input. Each chip carries its own `<input type="hidden">` so values post with any enclosing form and removal is pure DOM removal. **Assets:** `pjx_chip_input.css`, `pjx_chip_input.js`.

<!-- demo: PJXChipInput -->

```html
<PJXChipInput name="tags" values='["python", "jinja2", "htmx"]' placeholder="Add tag…"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | — | `name` attribute on the hidden inputs and the `data-name` data attribute. |
    | `values` | `list[str]` | `[]` | Initial chip values. |
    | `placeholder` | `str` | `"Add…"` | Placeholder text in the text field. |
    | `remove_label` | `str` | `"Remove"` | `aria-label` on every remove button; also stored as `data-remove-label` so JS can copy it into dynamically built chips. |
    | `disabled` | `bool` | `False` | When `True`, no text field or remove buttons are rendered; `data-disabled` is set on the root. |

    **Notes:**

    - `values` are plain-text chip labels and are **HTML-escaped** on render (output is escaped by default — see [Escaping & slots](guide/components.md#escaping-and-slots)). Passing markup shows it as literal text, not HTML.
    - Duplicate entries are silently dropped (the field clears).
    - Chips added client-side exist only in the DOM until the form posts; an htmx swap of the surrounding region re-renders from server state.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-chip-input-gap` | `0.375rem` |
    | `--pjx-chip-input-chip-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-chip-input-chip-fg` | `var(--pjx-color-text)` |
    | `--pjx-chip-input-chip-radius` | `var(--pjx-radius-full)` |
    | `--pjx-chip-input-border` | `var(--pjx-color-border)` |
    | `--pjx-chip-input-focus` | `var(--pjx-color-border-focus)` |
    | `--pjx-chip-input-radius` | `var(--pjx-radius-md)` |
    | `--pjx-chip-input-padding` | `0.375rem 0.5rem` |

??? note "DOM & classes"

    Root `div.pjx-chip-input[data-pjx-chip-input][data-name][data-remove-label]`; state: `[data-disabled]`.
    Each chip: `span.pjx-chip-input__chip[data-pjx-chip]` containing a `.pjx-chip-input__label`, `input[type=hidden]`, and (when enabled) `button.pjx-chip-input__remove[data-pjx-chip-remove]`.
    Text field: `input.pjx-chip-input__field` with id `{{ id }}-field` (only rendered when not disabled), so a `<label for>` such as `PJXFormField(for_id=...)` can name it. The id is derived from the root id; it stays the same across re-renders, and so lets htmx give focus back after a swap, only when you pass an explicit `id=`.
    Events (bubble from root): `pjx:chip-input:before-add`* (detail `{value}`), `pjx:chip-input:add`, `pjx:chip-input:before-remove`* (detail `{value}`), `pjx:chip-input:remove` — `*` = cancelable. Commit triggers: `Enter`, `,`, `focusout`, `submit` (form submit commits pending text); Backspace on empty field removes the last chip.

    **Classes:** `pjx-chip-input`, `pjx-chip-input__chip`, `pjx-chip-input__label`, `pjx-chip-input__remove`, `pjx-chip-input__field`.

??? note "Python"

    ```python
    PJXChipInput(
        name="tags",
        values=["python", "jinja2", "htmx"],
        placeholder="Add tag…",
    )
    ```

### PJXFormField

Labelled control wrapper with help text and error state. **Assets:** `pjx_form_field.css` only.

<!-- demo: PJXFormField -->

```html
<PJXFormField label="Email address" for_id="demo-email" help="We'll never share your email with anyone." required="true">
  <input id="demo-email" type="email" name="email" placeholder="you@example.com">
</PJXFormField>
```

To label a builtin's inner control, point `for_id` at its derived id (see each builtin's DOM note) and give the builtin an explicit `id`:

```html
<PJXFormField label="Tags" for_id="tags-field">
  <PJXChipInput id="tags" name="tags" placeholder="Add tag…"/>
</PJXFormField>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `label` | `str` | `""` | Label text; renders `<label>` only when non-empty. |
    | `for_id` | `str` | `""` | When set, adds `for="{{ for_id }}"` to the label. |
    | `content` | `str \| BaseComponent` | `""` | Control HTML (an `<input>`, `<select>`, etc.). |
    | `help` | `str` | `""` | Help text shown below the control — suppressed when `error` is set. |
    | `error` | `str` | `""` | Error message; adds `pjx-form-field--error` to the root and a `role="alert"` paragraph with id `{{ id }}-error`. |
    | `required` | `bool` | `False` | Renders a `<span class="pjx-form-field__required" aria-hidden="true">*</span>` inside the label. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-form-field-gap` | `0.375rem` |
    | `--pjx-form-field-label-size` | `0.875em` |
    | `--pjx-form-field-label-color` | `var(--pjx-color-text)` |
    | `--pjx-form-field-help-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-form-field-error` | `#b3261e` |

??? note "DOM & classes"

    Root `div.pjx-form-field`; error state `div.pjx-form-field--error`. Help paragraph id: `{{ id }}-help`. Error paragraph id: `{{ id }}-error`, `role="alert"`. No JS.

    **Classes:** `pjx-form-field`, `pjx-form-field--error`, `pjx-form-field__label`, `pjx-form-field__required`, `pjx-form-field__control`, `pjx-form-field__help`, `pjx-form-field__error`.

??? note "Python"

    ```python
    PJXFormField(
        label="Email address",
        for_id="demo-email",
        content='<input id="demo-email" type="email" name="email" placeholder="you@example.com">',
        help="We'll never share your email with anyone.",
        required=True,
    )
    ```

### PJXPasswordInput

Password field with a show/hide toggle button. **Assets:** `pjx_password_input.css`, `pjx_password_input.js`.

<!-- demo: PJXPasswordInput -->

```html
<PJXPasswordInput name="password" placeholder="Enter your password" autocomplete="current-password" required="true"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | `"password"` | `name` on the `<input>`. |
    | `placeholder` | `str` | `""` | `placeholder` on the `<input>`; omitted when empty. |
    | `autocomplete` | `str` | `"current-password"` | `autocomplete` attribute. |
    | `required` | `bool` | `False` | When `True`, adds `required` to the `<input>`. |
    | `show_label` | `str` | `"Show password"` | Static `aria-label` on the toggle button; visibility state is conveyed by `aria-pressed` (ARIA toggle-button pattern). |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-password-input-border` | `var(--pjx-color-border)` |
    | `--pjx-password-input-radius` | `var(--pjx-radius-md)` |
    | `--pjx-password-input-focus` | `var(--pjx-color-border-focus)` |
    | `--pjx-password-input-toggle-color` | `var(--pjx-color-text-muted)` |
    | `--pjx-password-input-eye-size` | `1.25rem` |

??? note "DOM & classes"

    Root `div.pjx-password-input[data-pjx-password]`. Field: `input.pjx-password-input__field` with id `{{ id }}-field`. Toggle button: `button.pjx-password-input__toggle[data-pjx-password-toggle]`; `aria-pressed` reflects state (`"false"` when hidden, `"true"` when shown); `.pjx-password-input__toggle--on` class added when visible. No `pjx:*` events — state is readable from `aria-pressed` on the button. No JS API under `window.pjx`.

    **Classes:** `pjx-password-input`, `pjx-password-input__field`, `pjx-password-input__toggle`, `pjx-password-input__toggle--on`, `pjx-password-input__eye`.

??? note "Python"

    ```python
    PJXPasswordInput(
        name="password",
        placeholder="Enter your password",
        autocomplete="current-password",
        required=True,
    )
    ```

### PJXRosterPicker

Server-searched multi-picker: the user searches, picks from the rows the route sends back, and each pick becomes a removable chip with its own hidden input. **Assets:** `pjx_roster_picker.css`, `pjx_roster_picker.js`.

<!-- demo: PJXRosterPicker -->

Type part of a name, scroll the list for more, pick and remove. The three pickers take any number of people, one (a pick replaces the chip) and at most three. A docs page has no server, so a small inline script plays the search route from the [Roster Picker guide](guide/roster-picker.md#quick-start); the rows and each next page still arrive through real htmx swaps.

```python
PJXRosterPicker(
    id="team",
    name="members",
    candidates_url="/people",
    items=[
        PJXRosterItem(
            value="ada", label="Ada Lovelace", subtitle="Analyst", initials="AL"
        ),
    ],
)
```

Every prop, event, search-route rule and update shape is in the [Roster Picker guide](guide/roster-picker.md).

### PJXSegmentedControl

Pill-style radio group for mutually exclusive options. **Assets:** `pjx_segmented_control.css` only — no JS.

<!-- demo: PJXSegmentedControl -->

```html
<PJXSegmentedControl name="view" options='[["list", "List"], ["grid", "Grid"], ["table", "Table"]]' selected="grid"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | — | `name` on all radio inputs. |
    | `options` | `list[tuple[str, str]]` | `[]` | `(value, label)` pairs. Also accepts a JSON string when passed as a tag attribute. |
    | `selected` | `str` | `""` | Value of the pre-checked option. |
    | `disabled` | `bool` | `False` | When `True`, adds `disabled` to all radio inputs. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-segmented-control-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-segmented-control-border` | `var(--pjx-color-border)` |
    | `--pjx-segmented-control-radius` | `var(--pjx-radius-full)` |
    | `--pjx-segmented-control-gap` | `0.25rem` |
    | `--pjx-segmented-control-padding` | `0.25rem` |
    | `--pjx-segmented-control-active-bg` | `var(--pjx-color-surface)` |
    | `--pjx-segmented-control-active-fg` | `var(--pjx-color-text)` |
    | `--pjx-segmented-control-active-shadow` | `0 1px 3px rgb(0 0 0 / 0.12)` |
    | `--pjx-segmented-control-fg` | `var(--pjx-color-text-muted)` |
    | `--pjx-segmented-control-focus` | `var(--pjx-color-border-focus)` |

??? note "DOM & classes"

    Root `div.pjx-segmented-control[role="radiogroup"]`. Each option: `label.pjx-segmented-control__segment` > `input[type=radio].pjx-segmented-control__input` (visually hidden, `clip-path: inset(50%)`) with id `{{ id }}-option-{n}`, where `n` is the 0-based position in `options`, + `span.pjx-segmented-control__text`. The ids are derived from the root id and stay the same across re-renders only when you pass an explicit `id=`; with one, htmx gives focus back to the same radio after a swap. The id follows the position, not the value: if the options change order between renders, focus goes to the radio now at that position. CSS keys on `:checked + .pjx-segmented-control__text` for the active segment. No JS API.

    **Classes:** `pjx-segmented-control`, `pjx-segmented-control__segment`, `pjx-segmented-control__input`, `pjx-segmented-control__text`.

??? note "Python"

    ```python
    PJXSegmentedControl(
        name="view",
        options=[("list", "List"), ("grid", "Grid"), ("table", "Table")],
        selected="grid",
    )
    ```

### PJXSelect

A styled replacement for a bare `<select>`, single-choice or multi. A hidden native `<select>` carries the same options, so a plain form submit still posts a value without JS. **Assets:** `pjx_select.css`, `pjx_select.js`.

<!-- demo: PJXSelect -->

```html
<PJXSelect name="fruit" ... />
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | — | Required. Form field name, on both the root (`data-name`) and the native `<select>`. |
    | `options` | `list[SelectOption]` | — | Required. Each `SelectOption` has `value` and `label`. Plain dicts are coerced. |
    | `value` | `str \| list[str] \| None` | `None` | Current selection. Must be a list when `multiple=True`, a str otherwise; a value matching no option renders unselected. |
    | `multiple` | `bool` | `False` | Multi-select: checkbox per row, chip summary on the trigger. |
    | `placeholder` | `str` | `"Select…"` | Trigger text when nothing is selected. |
    | `filter_placeholder` | `str` | `"Search…"` | Placeholder of the search box (lists of more than 8 options), also its `aria-label`. |
    | `disabled` | `bool` | `False` | Marks the root, the trigger, the native `<select>`, and the filter input. |
    | `required` | `bool` | `False` | Forwards `required` to the native `<select>` and `aria-required="true"` to the trigger, since the native element is hidden and can't carry that on its own. |
    | `portal` | `bool` | `False` | Reparent the whole root to `document.body`, or to the open modal dialog that holds it, while open, so an `overflow: hidden`/`auto` ancestor can't clip the panel. Meanwhile the root leaves the layout, so the content around it closes up and a centred modal holding it can shift slightly; focus inside it stays there. If an htmx swap replaces its place while it is open, it is removed when it closes. |
    | `class_name` | `AttrValue` | `""` | Appended to the root's classes. |

    Panels with more than 8 options render a search input above the list; shorter lists render without one. The input is UI-only — it hides option buttons and never posts. Opening focuses that input when present, for both mouse and keyboard opens.

    In single-select mode, a `value` matching no option (including no value at all) renders a synthetic `<option value="" selected disabled hidden>` on the native `<select>` in addition to rendering unselected. Without it, an HTML `<select>` with no `option[selected]` reports its live `.value` as the first option even though nothing was chosen — this keeps that value honestly empty for anything reading it (validation, `required`, `formData.get(...)`).

    When the native `<select>` fails constraint validation on submit (e.g. `required` with nothing chosen), the browser has nothing visible to anchor its own validation bubble to, so the JS mirrors the failure onto the trigger instead: `aria-invalid="true"` and a `pjx-select--invalid` class, with focus moved to the trigger. Both clear as soon as a real selection is made. No default invalid styling ships — style `.pjx-select--invalid` (or `[aria-invalid="true"]` on the trigger) as needed.

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-select-bg` | `var(--pjx-color-surface)` |
    | `--pjx-select-fg` | `var(--pjx-color-text)` |
    | `--pjx-select-border` | `var(--pjx-color-border)` |
    | `--pjx-select-focus` | `var(--pjx-color-border-focus)` |
    | `--pjx-select-radius` | `var(--pjx-radius-md)` |
    | `--pjx-select-padding` | `0.375rem 0.5rem` |
    | `--pjx-select-panel-bg` | `var(--pjx-color-surface-alt)` |
    | `--pjx-select-panel-shadow` | `var(--pjx-shadow-md)` |
    | `--pjx-select-panel-min-w` | `12rem` |
    | `--pjx-select-panel-max-h` | `16rem` |
    | `--pjx-select-panel-z` | `300` |
    | `--pjx-select-option-hover` | `var(--pjx-color-surface-hover)` |
    | `--pjx-select-option-active` | `var(--pjx-color-brand-muted)` |

??? note "DOM & classes"

    Root `[data-pjx-select]`, carrying `data-name`, `data-placeholder`, plus `data-multiple` in multi mode, `data-disabled` when disabled, and `data-pjx-select-portal` when `portal=True`. Trigger: `[data-pjx-select-trigger]` with id `{{ id }}-trigger`, `aria-haspopup="listbox"`, `aria-expanded` synced by JS, `aria-required="true"` when `required=True`, and `aria-invalid`/`pjx-select--invalid` set by JS after a failed constraint check (cleared on the next selection, by the user or by `pjx.select.set`). Panel: `[data-pjx-select-panel]` with `role="listbox"`, `hidden` when closed; opening always sets its width to match the trigger's rendered width and writes inline `left`/`top` on top of that only when the panel would otherwise overflow the viewport (flip/clamp), removing everything on close. Options: `[data-pjx-select-option]` with `data-value`, `role="option"`, and `aria-selected` as the selection state. Filter: `[data-pjx-select-filter]` with id `{{ id }}-filter` (only rendered for more than 8 options), named by `aria-label` (from `filter_placeholder`), presentation-only — it hides option buttons and never changes selection; opening focuses it when present, from either a mouse or a keyboard open. A hidden native `<select name="…">` inside the root is the form's source of truth and is re-derived from the option buttons on every change, dispatching real `change`/`input` events on itself so `hx-trigger="change from:select"` and vanilla listeners still fire; without JS it submits on its own. The trigger and filter ids are derived from the root id and stay the same across re-renders only when you pass an explicit `id=`; with one, htmx gives focus back to the trigger or filter after a swap. With `portal=True` the ids move with the root, so they stay unique.

    With `portal=True`, opening reparents the whole root (not just the panel) to `document.body`, fixed at its pre-move screen position so the trigger doesn't visibly jump, and moves it back to its original parent on close — the same escape hatch `PJXTooltip`'s `portal` prop offers for a clipping `overflow: hidden`/`auto` ancestor. Inside an open modal `<dialog>` (`PJXModal`, `PJXDrawer`, or any `showModal()` dialog) the root moves into that dialog instead, because anything on `document.body` sits behind the dialog's top layer.

    Keyboard: ArrowDown/ArrowUp/Home/End move focus among options (wrapping); ArrowDown/ArrowUp/Enter/Space on the trigger open the panel and focus the filter input if present, otherwise an edge option; type-ahead jumps to the next option whose label starts with the typed prefix (case-insensitive, buffer resets after a pause); Enter/Space selects and closes in single mode, toggles and stays open in multi mode; Escape closes and returns focus to the trigger from anywhere inside the root, including the filter input.

    **Classes:** `pjx-select`, `pjx-select__trigger`, `pjx-select__label`, `pjx-select__chips`, `pjx-select__panel`, `pjx-select__filter`, `pjx-select__option`, `pjx-select__checkbox`. Chips reuse `pjx-chip-input__chip` / `pjx-chip-input__label`.

??? note "JavaScript API"

    | Call | Returns |
    | --- | --- |
    | `pjx.select.get(root)` | The selected option's value as a string, `""` when nothing is selected. With `multiple`, a new array of the selected values in option order, `[]` when none. |
    | `pjx.select.set(root, value, {silent})` | `undefined`. Selects the option whose value equals `String(value)` and unselects the rest; with `multiple`, `value` is a list. A value with no option, or `null`, selects nothing. The options, checkboxes, native `<select>` and trigger label are updated first, then one `input` and one `change` fire on the native `<select>`. |
    | `pjx.select.open(root)` | `true`. Opens the panel, as a click on the trigger does, and moves a `portal` select out. Focus does not move. |
    | `pjx.select.close(root)` | `true`. Closes the panel, clears the filter and puts a `portal` select back. Focus moves to the trigger only when it was in the panel. |

    `open` returns `false` and changes nothing when the select is disabled. `set` never moves focus and leaves an open panel open. `{ silent: true }` sets the value without the `input` and `change` events: a `change` listener that calls `set` needs it, or it calls itself without end. `set` also changes a disabled select: `disabled` stops the user, not your code. After an htmx swap replaces the select, look the root up again; a call on the old, detached root changes nothing on the page. All four throw `Error("pjx.select.<name>: expected a select root ([data-pjx-select])")` when `root` is anything but the select root.

??? note "Python"

    ```python
    PJXSelect(
        name="fruit",
        options=[
            SelectOption(value="a", label="Apple"),
            SelectOption(value="b", label="Banana"),
        ],
        value=["a", "b"],
        multiple=True,
    )
    ```

### PJXToggleSwitch

Accessible on/off toggle backed by a visually-hidden checkbox. **Assets:** `pjx_toggle_switch.css` only — no JS.

<!-- demo: PJXToggleSwitch -->

```html
<PJXToggleSwitch name="notifications" checked="true" label="Email notifications"/>
```

??? note "Props & API"

    | Field | Type | Default | Description |
    | --- | --- | --- | --- |
    | `name` | `str` | `""` | `name` attribute on the hidden checkbox. |
    | `value` | `str` | `"on"` | `value` attribute on the checkbox. |
    | `checked` | `bool` | `False` | When `True`, adds `checked` to the checkbox. |
    | `label` | `str` | `""` | Visible label text rendered after the track; omitted when empty. |
    | `disabled` | `bool` | `False` | When `True`, adds `disabled` to the checkbox. |

??? note "Style tokens"

    | Token | Default |
    | --- | --- |
    | `--pjx-toggle-switch-width` | `2.75rem` |
    | `--pjx-toggle-switch-height` | `1.5rem` |
    | `--pjx-toggle-switch-track` | `var(--pjx-color-border-strong)` |
    | `--pjx-toggle-switch-track-on` | `var(--pjx-color-brand)` |
    | `--pjx-toggle-switch-thumb` | `#fff` |
    | `--pjx-toggle-switch-radius` | `var(--pjx-radius-full)` |
    | `--pjx-toggle-switch-gap` | `0.5rem` |

??? note "DOM & classes"

    Root `label.pjx-toggle-switch` wrapping a visually-hidden `input[type=checkbox].pjx-toggle-switch__input` with id `{{ id }}-input` (uses `clip-path: inset(50%)`, not `display:none` — keeps focus and click). The id is derived from the root id and stays the same across re-renders only when you pass an explicit `id=`; with one, htmx gives focus back to the checkbox after a swap. CSS keys on `:checked + .pjx-toggle-switch__track` for the active state and `:focus-visible + .pjx-toggle-switch__track` for the ring. No JS API.

    **Classes:** `pjx-toggle-switch`, `pjx-toggle-switch__input`, `pjx-toggle-switch__track`, `pjx-toggle-switch__thumb`, `pjx-toggle-switch__label`.

??? note "Python"

    ```python
    PJXToggleSwitch(name="notifications", checked=True, label="Email notifications")
    ```

## Typography

These are classes in the theme sheet, not components, so they need `theme="default"` (or the sheet in your own `<head>`). Each line below is drawn with the class it names.

<!-- demo: Typography -->

See [Typography](guide/theming.md#typography) in the Theming guide for what each class sets and how they combine.
