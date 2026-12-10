# Asset Collection

PyJinHx automatically handles JavaScript and CSS file collection for components.

## Automatic Asset Discovery

Place asset files next to your component, under the same snake_case stem as its template:

```
components/ui/
├── my_widget.py      # MyWidget class
├── my_widget.pjx     # Template
├── my_widget.js      # Auto-collected JavaScript
└── my_widget.css     # Auto-collected CSS
```

Assets are automatically injected when the component renders. The default mode inlines them as `<style>` and `<script>` tags; [bundle mode](#bundle-mode) ships them all in two cached files instead.

A component can also carry its CSS and JS inside its template as `{#css ... #}` /
`{#js ... #}` blocks — see [Inline styles and scripts](components.md#inline-styles-and-scripts).
Everything on this page applies to them too, except `LINK` mode, which refuses a block
because it has no file to link. Bundle mode reads a block like a file.

### Naming Convention

| Class Name | JS File | CSS File |
|------------|---------|----------|
| `Button` | `button.js` | `button.css` |
| `ActionButton` | `action_button.js` | `action_button.css` |
| `MyWidget` | `my_widget.js` | `my_widget.css` |

The probe walks the inheritance chain the same way template resolution does, so `class DangerButton(PJXButton)` with no files of its own inherits `pjx_button.css`.

### Deduplication

Assets are collected once per render session. If the same component type is rendered multiple times, each asset is only included once.

### Injection Order

Rendered output follows this structure:

```html
<div id="root-component">...</div>
<style data-pjx-asset="...">/* component CSS — INLINE mode */</style>
<script data-pjx-asset="...">/* component JS — INLINE mode */</script>
```

- Assets are appended **after** the root component's markup, CSS first, then the
  runtime, then component JS, so the DOM exists when a script runs.
- **CSS** is stamped with a `data-pjx-asset` token — the invariant is that every style
  pyjinhx puts on a page carries one, and every tokened style ends up in `<head>`.
  `pjx.js` promotes an inline `<style>` there on load and after every htmx settle, so a
  style that lands inside a region a later swap replaces survives instead of being deleted
  with it, and the token also tells the server the browser already has the file (see
  [Swap-in assets](#swap-in-assets-the-delta)).
- **JS** carries the same token. `pjx.js` never relocates a `<script>` node (re-appending
  one would re-execute it), but it reports the token in `X-PJX-Assets`, so a later
  response does not send the script again.
- Nested component assets are aggregated and injected at the root level

### CSS Ordering Guarantee

A builtin's rule and the app rule restyling it (`class="pjx-popover__trigger
my-trigger"`, both a single class) tie at specificity, and a tied pair
resolves by document order. **Builtin CSS always emits before application
CSS** — in `emit_assets()`, in `missing_asset_oob()`'s post-paint fragments,
in the [bundle](#bundle-mode), and in how `pjx.js` relocates a late-arriving
builtin stylesheet into `<head>` — so a bare app selector reliably wins that
tie, in every delivery mode and at any point in a session, regardless of which
half happens to load first.

This only settles *ties*. A builtin rule that is already more specific than
the app's own (an `--open`/`--active` state class, say) still wins on
specificity, exactly as before — nothing here changes how specificity itself
is compared. If you need to beat a more-specific builtin rule, qualify your
selector with the builtin's class (`.pjx-popover__trigger.my-trigger { }`),
same as always.

`all_assets()` does not apply this ordering — it returns one alphabetically
sorted tuple across every registered component. A bundle you build from it
yourself needs builtin paths first; bundle mode already does that. See
[ADR 0003](../decisions/0003-builtin-css-ordering.md) for the full rationale.

## Asset Delivery Modes

| Mode | CSS | JS | Use case |
|------|-----|----|----------|
| `INLINE` (default) | `<style>` | inline `<script>` | Zero-config, development |
| `BUNDLE` | one `<link>` | one `<script src>` | Production: everything in two cached files |
| `LINK` | `<link rel="stylesheet">` | `<script src>` | Serve assets as static files, still per-render |
| `NONE` | silence | silence | You ship the assets and the runtime yourself |

In a wired app the delivery is a setting, `PjxSettings.assets`: `"inline"` (the default) or
`"bundle"`. See [Bundle mode](#bundle-mode).

`LINK` and `NONE` have no setting. Each is a per-`RenderSession` attribute pair,
`css_mode`/`js_mode`, which you set on the session the render uses; in a wired app that is
the one `PjxScopeMiddleware` opens per request (see
[Choosing a mode in a wired app](#choosing-a-mode-in-a-wired-app)).

`LINK` mode requires a `resolver` (a `Callable[[Path], str]` mapping an asset path to the URL
it's served from) — pass one to `emit_assets()`/`asset_manifest()`, or it raises `ValueError`.
`resolver_with_hash` (see [Cache-Busting](#cache-busting)) is a ready-made resolver.

```python
from pyjinhx import AssetMode, RenderSession

session = RenderSession()
session.css_mode = AssetMode.NONE
session.js_mode = AssetMode.NONE
```

When `NONE` mode is active no asset tags are emitted for that render, and a `NONE` JS mode
also stops the runtime injection.

### Swap-in assets (the delta)

Full-page renders emit assets once at the layout root. An OOB swap carries markup only — but a region appearing for the first time in this page's life still needs its stylesheet and its script, so the response composer ships the **difference**: the client reports the tokens it already has in `X-PJX-Assets`, `missing_asset_oob()` diffs that against what the walk's candidates require, and the shortfall is appended as head-targeted OOB fragments (`hx-swap-oob="beforeend:head"`, stamped `data-pjx-asset`) that `pjx.js` relocates on arrival. Nothing the client already reports is sent twice, and nothing the same response already inlined is sent twice either: a cold page, which carries no `X-PJX-Assets` header, gets each asset once.

!!! note "Which modes have a delta"
    Only `INLINE` sends one. `BUNDLE` and `NONE` send nothing: the bundle already holds every asset, and `NONE` means you ship them. `compose()` has no URL resolver to hand down, so a `LINK`-mode app ships no swap-in assets and must preload them from the layout shell (see [Layout Preload](#layout-preload-all-components)).

A component returned directly as an htmx fragment response (rather than nested inside a
full page) goes through the same `emit_assets()`/`missing_asset_oob()` pair as a full-page
render — its stylesheet is still tokened, so a poll-and-replace fragment (`hx-trigger="every
..."`, `hx-swap="outerHTML"`) never grows an unbounded pile of orphaned `<style>` nodes: each
swap's inline style is promoted to `<head>` on the next settle and deduped against the one
already there. In `INLINE` mode such a fragment carries its component's assets inline every
time; in `BUNDLE` mode it carries none.

### Client runtime (`pjx.js`)

Root full-page renders auto-inject the pyjinhx client runtime (`pjx.js`, vendored alongside a
pinned copy of htmx) unless the request already carries `X-PJX-Mounted`. In `INLINE` mode it
is an inline `<script>`; in `BUNDLE` mode it is the first thing in the JS bundle, and the
bundle's `<script src>` takes its place. `setup(app)` wires this for you — internally it is
`inject_runtime(session, request)`, which records the tag on the session for `emit_assets`
to include. You never call it yourself.

For a raw Jinja shell that renders outside pyjinhx's own pipeline, assemble the tags
yourself — see [Reactivity](../reactivity.md#ship-the-client-runtime) for the full snippet
and why each piece is there. In short: the readers return bare source with no `<script>`
wrapper, `pjx.js` needs htmx loaded first, and the result must be handed to the template as
`Markup` or Jinja will autoescape it into visible page text.

### CSP

Bundle mode emits no inline script: a cold page carries one `<script src>` and one `<link>`,
both same-origin, and no other response carries a script. A `script-src 'self'` policy covers
everything pyjinhx ships. Your own templates still need to follow it: an inline `<script>`
or an `on*=` handler attribute in markup is blocked as usual (the `PJXEmptyState` suggestion
chips use an `onclick`), and so are htmx's `hx-on`/`js:` expressions, which htmx evaluates
with `eval`.

`INLINE` mode inlines the runtime and every component script, so a strict `script-src`
needs `'unsafe-inline'` there.

## Bundle mode

```python
setup(app, components_root="./components", assets="bundle")
```

or `PJX_ASSETS=bundle` in the environment. When pyjinhx is configured — `setup()`, and again
as the app's lifespan starts — it builds two files from every registered component class:

| JS bundle, in order | CSS bundle, in order |
|---------------------|----------------------|
| `bundle_js_before` files | `bundle_css_before` files |
| htmx, `pjx.js`, the loading indicator, the page loader | the theme sheet, when `theme="default"` |
| builtin component JS, by path | `pjx-style` (the loading artifacts' CSS) |
| app component JS, by path | builtin component CSS, by path |
| `bundle_js_after` files | app component CSS, by path |
| | `bundle_css_after` files |

Each JS part ends with `;` so a file that omits its last semicolon cannot run into the next.
A component's `{#css#}`/`{#js#}` block is read like a file.

Both bundles are minified at build, before the digest and the gzip copy are made: comments
and the whitespace no token needs are removed, and nothing else changes. Strings, template
literals, regular expressions, `url()` bodies and custom property values are kept as written,
`/*! ... */` comments are kept for their license notices, and a line break that could end a
JS statement stays. A file the minifier cannot read to its end (an unterminated string or
comment) goes in as written. The minifier is pyjinhx's own, in pure Python, so a build needs
no Node toolchain. On the builtins plus the todo example the JS bundle goes from 321 KB
(89 KB gzipped) to 225 KB (62 KB gzipped), htmx being already minified, and the CSS bundle from
135 KB (23 KB gzipped) to 103 KB (16 KB gzipped).

To read a bundle while debugging, turn minification off with `bundle_minify=False` (or
`PJX_BUNDLE_MINIFY=0`): each part is then left as written, after a comment naming its file
(the name only, never its directory), so a line in the browser's devtools leads back to its
component.

Each bundle is named by a digest of its bytes and served at `/_pjx/bundle.<digest>.js` and
`/_pjx/bundle.<digest>.css`, ahead of the app's own routes, with
`Cache-Control: public, max-age=31536000, immutable`, gzipped (compressed once, at build) when
the client accepts it, and `404` for any other digest — a page from before a deploy asks for
bytes that no longer exist. An edit to any asset changes the digest, so the URL changes and no
cache keeps the old file.

A cold full-page render emits only the bundles. The CSS link, and a preload that starts
fetching the JS early, go right before the page's `</head>`, after your layout's own head
tags, so a first visit never paints unstyled. The script stays where `INLINE` mode puts its
assets, after the markup:

```html
<!DOCTYPE html>
<html>
  <head>
    <title>...</title>
<link rel="stylesheet" href="/_pjx/bundle.3f9c0a1b2c3d4e5f.css">
<link rel="preload" href="/_pjx/bundle.8a7b6c5d4e3f2a1b.js" as="script">
</head>
  <body>...</body>
</html>
<script src="/_pjx/bundle.8a7b6c5d4e3f2a1b.js"></script>
```

A page whose root component has no `</head>` gets the two `<link>` tags ahead of its markup
instead, which the browser files into the implicit `<head>`: the stylesheet still applies
before the content paints.

Fragments, OOB swaps and the reactive delta carry no asset at all.

### Your own files in the bundle

`bundle_js_before`/`bundle_js_after` and `bundle_css_before`/`bundle_css_after` take paths
(relative to the working directory) and add those files to the bundles in the order given.
"Before" files come ahead of everything pyjinhx ships, the runtime included, which is where
scripts and stylesheets in your layout's `<head>` run today; "after" files follow the last
component asset.

```python
setup(
    app,
    components_root="./components",
    assets="bundle",
    bundle_js_before=("static/js/vendor.js",),
    bundle_js_after=("static/js/app.js",),
    bundle_css_after=("static/css/site.css",),
)
```

The JS bundle's script sits at the end of the page, not in `<head>`. A file moved from
`<head>` into `bundle_js_before` therefore runs after the body has been parsed, not before:
keep a script in `<head>` if markup in the body calls it while the page loads. CSS has no such
catch: the CSS bundle is linked at the end of `<head>`, so `bundle_css_before` files cascade
after any stylesheet still linked in your `<head>`. A `defer` script moves into
`bundle_js_after` without a change in when it runs relative to the runtime.

### What bundle mode does not do

- **It is built once per configuration.** A class imported after the app starts is not in
  the bundle, and its assets reach no page: import every component module before the app
  starts (`setup(components_root=...)` registers the ones under that root). An edited asset
  needs a restart; keep `INLINE` for development.
- **It concatenates.** The files share one script, so a syntax error in one stops the rest,
  and two files declaring the same top-level `let`/`const`/`class` fail the whole bundle where
  two inline scripts failed only the second. In CSS, an `@import` that is not at the top of
  the bundle is ignored.
- **Its URLs are absolute.** The bundle route and the tags assume the app is served from `/`.

### Choosing a mode in a wired app

For `INLINE` or `BUNDLE`, pass `assets=` to `setup()`. For `NONE` (or `LINK`), set the modes
from inside the request scope, since `PjxScopeMiddleware` builds the session per request. A
FastAPI dependency runs there:

```python
from fastapi import Depends, FastAPI
from pyjinhx import AssetMode, setup
from pyjinhx.rendering.session import current_session  # not yet public


def silent_assets():
    session = current_session()
    session.css_mode = AssetMode.NONE
    session.js_mode = AssetMode.NONE


app = FastAPI(dependencies=[Depends(silent_assets)])
setup(app, components_root="./components")
```

!!! note "Not yet public"
    `current_session()` lives in `pyjinhx.rendering.session`, which is not exported from `pyjinhx`.

## Per-Render Manifest

!!! warning "`pyjinhx.rendering.assets` is not yet public"
    Everything in the rest of this page — `asset_manifest()`, `all_assets()`,
    `resolver_with_hash()`, `hashed_filename()`, `emit_assets()`, `place_head_tags()`,
    `asset_token()` — lives in `pyjinhx.rendering.assets`, which is **not** in `pyjinhx.__all__`. These are the only spelling
    for build-time asset enumeration today, so they are documented here, but the module path
    may change. Only `AssetMode` and `RenderSession` are public.

Inspect which assets a render used. `asset_manifest` takes any resolver shaped
`Callable[[Path], str]` — `resolver_with_hash` builds one that also cache-busts filenames:

```python
from pyjinhx.rendering.assets import asset_manifest, resolver_with_hash

resolver = resolver_with_hash("/static/components", root="./components")
manifest = asset_manifest(session, resolver=resolver)
# manifest.stylesheets, manifest.scripts
```

## Layout Preload (All Components)

Ship every component asset from the layout shell instead of per-page discovery. `all_assets()`
walks every registered component class (not just the ones a given render used) and returns its
CSS and JS paths, deduped and sorted:

```python
from pyjinhx.rendering.assets import all_assets, resolver_with_hash

resolver = resolver_with_hash("/static/components", root="./components")
css_paths, js_paths = all_assets()
head_tags = [f'<link rel="stylesheet" href="{resolver(p)}">' for p in css_paths]
head_tags += [f'<script src="{resolver(p)}"></script>' for p in js_paths]
```

Combine with `AssetMode.NONE` so neither the cold render nor an HTMX swap ships anything the
preloaded files already cover. [Bundle mode](#bundle-mode) does all of this for you, runtime
included.

!!! note "Import components before calling `all_assets()`"
    `all_assets()` only sees classes Python has already imported (it walks `BaseComponent`'s
    subclass tree), so import your component package — or call `setup(components_root=...)` —
    before calling it from a build script.

A component's `{#css#}`/`{#js#}` block appears in `all_assets()` as a path such as
`ui/card.pjx#css` (an `InlineAsset`). It supports `read_text()` and `read_bytes()`
only. It is not a file on disk, so `open()`, `stat()`, `shutil.copy()` or a static-file
server cannot read it: copy its `read_bytes()` instead. Its `.suffix` is `.css` or `.js`
and its `.name` is `card.css`, so you can classify assets by extension; `str()` keeps the
`card.pjx#css` form. Keep the object itself: `Path(asset)` re-wraps the string and loses
the inline reading.

## Cache-Busting

Embed content hashes in filenames:

```python
from pathlib import Path
from pyjinhx.rendering.assets import hashed_filename, resolver_with_hash

hashed_filename(Path("components/ui/button.js"))  # "button.a1b2c3d4.js"
resolver = resolver_with_hash("/static/components", root="./components")
```

## Asset helpers reference

| Symbol | Purpose |
|--------|---------|
| `emit_assets()` | Markup for a session's accumulated assets, per delivery mode |
| `place_head_tags()` | Put bundle mode's CSS link and JS preload in a page's `<head>` |
| `asset_manifest()` | Build an `AssetManifest` (resolved URLs) from a `RenderSession` |
| `all_assets()` | Every registered component's CSS/JS paths as `(css_paths, js_paths)` |
| `hashed_filename()` | Content-hash a `Path` for cache-busting (`hash_len=8` by default) |
| `asset_token()` | Opaque dedup token for an asset path (used by `X-PJX-Assets`) |
| `resolver_with_hash()` | Build a resolver that embeds a content hash in each URL |

See [Assets API](../api/assets-api.md) for signatures and examples.
