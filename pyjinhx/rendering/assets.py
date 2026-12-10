"""L2.2 assets — delivery modes, emission, and the manifest of a request's assets.

Invariant: every component style pyjinhx puts on a page carries a
``data-pjx-asset`` token, and every tokened style ends up in ``<head>``.
``emit_assets()`` stamps the token on inline CSS so a style that lands inside a
swappable region is still visible to ``pjx.js``'s
``pjxLoadedAssets``/``pjxPromoteInlineAssets`` — the same token the client
already recognized is not paid for twice, and a style a swap would otherwise
delete is relocated to ``<head>`` before that can happen. Inline scripts carry
the token too, so a later request reports them and is not sent them again.

The two runtime blocks, ``<style id="pjx-theme">`` and
``<style id="pjx-style">``, are the exception: server-emitted once per cold
render, untokened, and never relocated by ``pjx.js``.
"""

import hashlib
import os
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from pyjinhx.document.template_blocks import InlineAsset

if TYPE_CHECKING:
    from pyjinhx.rendering.session import RenderSession


_BUILTIN_ASSET_DIR = Path(__file__).resolve().parent.parent / "builtins"


def _is_builtin_asset(path: Path) -> bool:
    """True when ``path`` ships inside ``pyjinhx.builtins`` rather than an app.

    A builtin's rule and the app rule restyling it are both single classes on
    the same element, so they tie at specificity and document order decides —
    emitting builtins first, everywhere CSS is emitted, is what lets a bare
    app selector reliably win that tie. This is the origin test that ordering
    is built on.
    """
    return path.resolve().is_relative_to(_BUILTIN_ASSET_DIR)


BUILTIN_ORIGIN_ATTR = ' data-pjx-origin="builtin"'


def _split_by_origin(paths: set[Path]) -> tuple[set[Path], set[Path]]:
    """Partition ``paths`` into (builtin, app) by origin."""
    builtin: set[Path] = set()
    app: set[Path] = set()
    for path in paths:
        (builtin if _is_builtin_asset(path) else app).add(path)
    return builtin, app


class AssetMode(str, Enum):
    """How a kind of asset reaches the page for one render."""

    INLINE = "inline"
    NONE = "none"
    # One member for both kinds: the asset kind already decides the tag shape
    # (<link rel="stylesheet"> vs <script src>), so a separate SRC member would
    # only create a way to set the wrong one on the wrong kind.
    LINK = "link"
    # Every component's asset, built into one file per kind at startup
    # (pyjinhx.client.bundle): a cold render links that file in place of the
    # runtime, and nothing else ever carries an asset of this kind.
    BUNDLE = "bundle"


def _inline_tags(
    paths: set[Path],
    open_tag: str,
    close_tag: str,
    *,
    origin_attr: str = "",
) -> list[str]:
    """Read each path and wrap its contents in the given tag pair, sorted by path.

    Sorted because the accumulator stores paths in a set, which has no stable
    iteration order; two renders of the same tree must produce byte-identical
    output. A path that cannot be read raises: an asset silently dropped from
    the page is a styling bug nobody can see in the response.

    Each tag carries a ``data-pjx-asset`` attribute, the same token
    ``X-PJX-Assets``/the OOB delta compute, so the client reports the asset as
    loaded on its next request and the server does not send it again.

    Args:
        origin_attr: Extra markup inserted right after ``data-pjx-asset``, e.g.
            ``' data-pjx-origin="builtin"'``. An inline style is promoted into
            ``<head>`` after any settle, so it needs the same origin marker the
            OOB fragments carry to land ahead of app CSS once there.
    """
    return [
        f'{open_tag} data-pjx-asset="{asset_token(path)}"{origin_attr}>'
        f"{path.read_text()}{close_tag}"
        for path in sorted(paths, key=str)
    ]


def _sorted_resolved(
    paths: Iterable[Path], resolver: Callable[[Path], str]
) -> tuple[str, ...]:
    """Return the URLs for the given asset paths, in path-sorted order.

    Sorted before resolving because the accumulator stores paths in a set,
    which has no stable iteration order, and two renders of the same tree must
    produce byte-identical output. A resolver that raises is left to raise — an
    asset silently dropped from the page fails invisibly in the browser.

    Raises:
        ValueError: If a path is an inline ``{#css#}``/``{#js#}`` block, which
            has no file of its own for a URL to point at.
    """
    for path in paths:
        if isinstance(path, InlineAsset):
            # ValueError, like the missing-resolver case: the value is the
            # wrong kind of asset for this mode, not the wrong Python type.
            raise ValueError(  # noqa: TRY004
                f"{path.template}: an inline {{#{path.kind}#}} block has no file "
                f"to link. Deliver it in INLINE or BUNDLE mode, or move it to "
                f"a sibling .{path.kind} file."
            )
    return tuple(resolver(path) for path in sorted(paths, key=str))


def _url_tags(
    paths: set[Path], resolver: Callable[[Path], str], template: str
) -> list[str]:
    """Format each resolved asset URL into the given tag, in path-sorted order."""
    return [template.format(url=url) for url in _sorted_resolved(paths, resolver)]


def _require_resolver(
    resolver: Callable[[Path], str] | None,
) -> Callable[[Path], str]:
    """Return the resolver, refusing to emit LINK tags without one.

    Raising rather than skipping the kind: a page quietly missing its
    stylesheets is harder to diagnose than a failed render.
    """
    if resolver is None:
        raise ValueError("LINK mode needs a resolver to build asset URLs")
    return resolver


def emit_assets(
    session: "RenderSession", *, resolver: Callable[[Path], str] | None = None
) -> str:
    """Return the markup for this session's accumulated assets, per delivery mode.

    Args:
        session: The RenderSession whose css_assets/js_assets were populated by
            accumulate_assets during the render, and whose css_mode/js_mode say
            how each kind is delivered.
        resolver: Maps an asset path to the URL it is served from, in the shape
            asset_manifest() takes. Required only when a kind is in LINK mode.

    Returns:
        Concatenated CSS tags then JS tags, newline-joined. The session's theme
        block (if any) comes first, then its runtime style block (if any) —
        both regardless of css_mode — then builtin CSS, then app CSS; the
        runtime script (if any) leads the JS tags. In BUNDLE mode the runtime
        script is the bundle's ``<script src>`` and no component asset is
        emitted; the bundle's ``<link>`` is in ``session.head_tags``, which
        ``place_head_tags`` puts in the page's ``<head>``. Empty string when both kinds are NONE or nothing was
        accumulated. Each inline component ``<style>`` and ``<script>`` carries
        a ``data-pjx-asset`` token; the ``pjx-theme`` and ``pjx-style`` blocks
        and the runtime script do not. The token of every component asset
        emitted is added to ``session.delivered_assets``.

    Raises:
        OSError: If an asset file is missing or unreadable under INLINE mode.
        ValueError: If a kind is in LINK mode and no resolver was given.
    """
    tags: list[str] = []
    # The theme only defines --pjx-* variables, so it goes before everything
    # that reads them: any later rule, builtin or app, can then override a
    # token — the same general-layer-first ordering builtins get over app CSS.
    if session.theme_style is not None:
        tags.append(session.theme_style)
    if session.runtime_style is not None:
        tags.append(session.runtime_style)
    # Builtin CSS always emits before app CSS: both are single-class selectors
    # on the same element and tie at specificity, so document order decides
    # the winner — putting builtins first is what lets a bare app selector
    # reliably beat the builtin it's restyling.
    builtin_css, app_css = _split_by_origin(session.css_assets)
    if session.css_mode is AssetMode.INLINE:
        tags += _inline_tags(
            builtin_css, "<style", "</style>", origin_attr=BUILTIN_ORIGIN_ATTR
        )
        tags += _inline_tags(app_css, "<style", "</style>")
    elif session.css_mode is AssetMode.LINK:
        css_resolver = _require_resolver(resolver)
        tags += _url_tags(
            builtin_css, css_resolver, '<link rel="stylesheet" href="{url}">'
        )
        tags += _url_tags(app_css, css_resolver, '<link rel="stylesheet" href="{url}">')
    if session.css_mode in (AssetMode.INLINE, AssetMode.LINK):
        session.delivered_assets.update(map(asset_token, session.css_assets))
    # Runtime first: component scripts may call into pjx/htmx as soon as they
    # execute, so the tag that defines them has to precede them.
    if session.runtime_script is not None and session.js_mode in (
        AssetMode.INLINE,
        AssetMode.BUNDLE,
    ):
        tags.append(session.runtime_script)
    if session.js_mode is AssetMode.INLINE:
        tags += _inline_tags(session.js_assets, "<script", "</script>")
    elif session.js_mode is AssetMode.LINK:
        tags += _url_tags(
            session.js_assets,
            _require_resolver(resolver),
            '<script src="{url}"></script>',
        )
    if session.js_mode in (AssetMode.INLINE, AssetMode.LINK):
        session.delivered_assets.update(map(asset_token, session.js_assets))
    return "\n".join(tags)


_HEAD_CLOSE = re.compile(r"</head\s*>", re.IGNORECASE)


def place_head_tags(session: "RenderSession", markup: str) -> str:
    """Return ``markup`` with the session's ``head_tags`` placed in its ``<head>``.

    The tags go right before the first ``</head>``, so they follow the
    layout's own head stylesheets as the inline styles emitted after the
    markup do. Markup with no ``</head>`` gets them ahead of it instead: a
    stylesheet linked before the content still applies before it paints.

    Args:
        session: The RenderSession whose ``head_tags`` inject_runtime set.
        markup: The finished markup of the outermost render.

    Returns:
        ``markup`` unchanged when the session has no head tags.
    """
    if not session.head_tags:
        return markup
    head_close = _HEAD_CLOSE.search(markup)
    if head_close is None:
        return f"{session.head_tags}\n{markup}"
    at = head_close.start()
    return f"{markup[:at]}{session.head_tags}\n{markup[at:]}"


@dataclass(frozen=True)
class AssetManifest:
    """The resolved asset URLs for one render, split by kind.

    Attributes:
        stylesheets: URLs of the render's CSS assets, in path order.
        scripts: URLs of the render's JS assets, in path order.
    """

    stylesheets: tuple[str, ...]
    scripts: tuple[str, ...]


def asset_manifest(
    session: "RenderSession", *, resolver: Callable[[Path], str]
) -> AssetManifest:
    """Return the resolved URLs of this session's accumulated assets.

    Kinds stay in separate tuples so a caller builds <link> and <script src>
    tags without re-inspecting file extensions. Independent of css_mode/
    js_mode: those govern emit_assets, not what the render used.

    Args:
        session: The RenderSession whose css_assets/js_assets were populated
            by accumulate_assets during the render.
        resolver: Maps an asset path to the URL it is served from.

    Returns:
        An AssetManifest of CSS then JS URLs, each in path-sorted order.
    """
    return AssetManifest(
        stylesheets=_sorted_resolved(session.css_assets, resolver),
        scripts=_sorted_resolved(session.js_assets, resolver),
    )


_hash_filename_cache: dict[tuple[str, float, int], str] = {}


def hashed_filename(path: Path, *, hash_len: int = 8) -> str:
    """Return a cache-busted filename such as ``button.a1b2c3d4.js``.

    Args:
        path: The asset file on disk to hash.
        hash_len: How many hex characters of the SHA-256 digest to keep.

    Returns:
        The file's stem, the truncated digest, and its suffix, dot-joined.

    Raises:
        OSError: If the file is missing or unreadable.
    """
    # Keyed on mtime as well as path so an edited asset re-hashes, while a
    # repeated render of an untouched tree never re-reads the file.
    key = (str(path.resolve()), path.stat().st_mtime, hash_len)
    cached = _hash_filename_cache.get(key)
    if cached is not None:
        return cached
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:hash_len]
    result = f"{path.stem}.{digest}{path.suffix}"
    _hash_filename_cache[key] = result
    return result


def asset_token(path: Path) -> str:
    """Return the opaque dedup token the client reports for this asset.

    The identity the ``data-pjx-asset`` attribute carries and ``X-PJX-Assets``
    reports back, so the server can tell an asset the browser already has from
    one it does not. Derived from the normalized path rather than the file's
    contents: an edited asset must keep the same identity, or every reactive
    response after an edit would append a second copy to the head instead of
    recognizing the one already there.
    """
    normalized = os.path.normpath(str(path)).replace("\\", "/")
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:16]


def resolver_with_hash(base_url: str, root: str) -> Callable[[Path], str]:
    """Build an asset resolver that embeds a content hash in each filename.

    The returned callable has the shape asset_manifest expects for its
    resolver, so a caller wires cache-busted URLs in with one argument.

    Args:
        base_url: URL prefix the asset tree is served from; a trailing slash
            is ignored.
        root: Directory the asset paths are laid out under; the part of a
            path below it is preserved in the URL.

    Returns:
        A callable mapping an asset path to its hashed URL, which raises
        OSError if the file is missing.
    """

    def resolve(path: Path) -> str:
        relative_dir = path.parent.relative_to(root)
        hashed = hashed_filename(path)
        prefix = base_url.rstrip("/")
        # relative_to returns Path(".") for a file sitting directly in root,
        # which would otherwise render as a "/./" segment in the URL.
        if relative_dir == Path("."):
            return f"{prefix}/{hashed}"
        return f"{prefix}/{relative_dir.as_posix()}/{hashed}"

    return resolve


def all_assets() -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    """Return every CSS and JS path declared by any component class.

    Registry-wide rather than session-scoped: a class contributes its assets
    whether or not it was rendered, which is what a build step bundling the
    whole asset tree needs, as opposed to asset_manifest's per-request view.

    Only classes imported by the time of the call are visible, since Python
    discovers subclasses as their modules execute — import the component
    package before calling this from a build script.

    Returns:
        The CSS paths then the JS paths, each deduped and in path-sorted
        order so repeated calls and repeated builds agree byte for byte.
    """
    # Imported here rather than at module scope: session imports this module
    # and component imports session, so a top-level import would cycle.
    from pyjinhx.components.base import all_component_classes

    css: set[Path] = set()
    js: set[Path] = set()
    for cls in all_component_classes():
        # A class that never went through descriptor resolution — an abstract
        # mixin, say — has no descriptor attribute at all, and contributes
        # nothing rather than failing the whole enumeration.
        descriptor = getattr(cls, "__pjx_descriptor__", None)
        if descriptor is None:
            continue
        css.update(descriptor.css_paths)
        js.update(descriptor.js_paths)
    return tuple(sorted(css, key=str)), tuple(sorted(js, key=str))
