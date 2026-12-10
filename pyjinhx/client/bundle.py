"""BUNDLE asset mode: every asset a page can need, built into one file per kind.

The JS bundle is the app's ``bundle_js_before`` files, the runtime (htmx,
pjx.js, the loading indicator and the page loader, in ``inject_runtime``'s
order), builtin component JS, app component JS, then ``bundle_js_after``. The
CSS bundle is ``bundle_css_before``, the theme sheet when the theme is on,
the runtime style, builtin component CSS, app component CSS, then
``bundle_css_after``. Component assets are path-sorted within their origin,
and an inline ``{#css#}``/``{#js#}`` block is read like a file.

Each part is minified (``pyjinhx.client.minify``) unless ``bundle_minify`` is
off, which leaves it as written after a comment naming its file. Each file is
named by a digest of its bytes, so its URL can be cached for good: an edit
makes a new URL rather than a stale hit.
"""

from __future__ import annotations

import gzip
import hashlib
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import TYPE_CHECKING

from pyjinhx.client import (
    read_loading_indicator_js,
    read_page_loader_js,
    read_pjx_runtime,
    read_pjx_style_css,
    read_pjx_theme_css,
    read_vendored_htmx,
)
from pyjinhx.client.minify import minify_css, minify_js
from pyjinhx.rendering.assets import _split_by_origin, all_assets

if TYPE_CHECKING:
    # Type-only: config sits above the client tier and passes its settings in.
    from pyjinhx.config import PjxSettings

BUNDLE_URL_PREFIX = "/_pjx/bundle."
"""Path every bundle is served under, followed by ``<digest>.<js|css>``."""


@dataclass(frozen=True)
class BundleFile:
    """One built bundle and what serving it needs.

    Attributes:
        body: The bundle's bytes.
        gzipped: ``body`` gzip-compressed, for a client that accepts it.
        digest: Hex digest of ``body``; part of ``url``.
        url: The path the bundle is served from.
        media_type: The ``Content-Type`` it is served with.
    """

    body: bytes
    gzipped: bytes
    digest: str
    url: str
    media_type: str


@dataclass(frozen=True)
class AssetBundle:
    """The JS and CSS bundles built from one settings object."""

    js: BundleFile
    css: BundleFile


def _origin_ordered(paths: Iterable[Path]) -> list[Path]:
    """Builtin paths then app paths, each sorted by path."""
    builtin, app = _split_by_origin(set(paths))
    return sorted(builtin, key=str) + sorted(app, key=str)


def _labelled(path: Path) -> tuple[str, str]:
    """``path``'s file name and contents, one part of a bundle.

    The file name only: the bundle is public, the server's layout is not.
    """
    return PurePath(str(path)).name, path.read_text(encoding="utf-8")


def _bundle_file(
    parts: Sequence[tuple[str, str]],
    extension: str,
    separator: str,
    media_type: str,
    minify: Callable[[str], str] | None,
) -> BundleFile:
    """Join ``parts`` into one served file, each minified or after its label."""
    if minify is None:
        joined = "".join(f"/* {label} */\n{text}\n{separator}" for label, text in parts)
    else:
        joined = "".join(f"{minify(text)}\n{separator}" for _, text in parts)
    body = joined.encode("utf-8")
    digest = hashlib.sha256(body).hexdigest()[:16]
    return BundleFile(
        body=body,
        # mtime=0 keeps the compressed bytes a function of the body alone.
        gzipped=gzip.compress(body, compresslevel=9, mtime=0),
        digest=digest,
        url=f"{BUNDLE_URL_PREFIX}{digest}.{extension}",
        media_type=media_type,
    )


def build_bundle(settings: PjxSettings) -> AssetBundle:
    """Build the JS and CSS bundles from every component class imported so far.

    Args:
        settings: Supplies the theme, the extra files to place before and
            after pyjinhx's own content, and whether to minify.

    Returns:
        The two bundles, byte-identical for identical inputs.

    Raises:
        OSError: If an asset or an extra file cannot be read.
    """
    css_paths, js_paths = all_assets()
    js_parts = [_labelled(Path(path)) for path in settings.bundle_js_before]
    js_parts += [
        ("htmx", read_vendored_htmx()),
        ("pjx.js", read_pjx_runtime()),
        ("loading_indicator.js", read_loading_indicator_js()),
        ("page_loader.js", read_page_loader_js()),
    ]
    js_parts += [_labelled(path) for path in _origin_ordered(js_paths)]
    js_parts += [_labelled(Path(path)) for path in settings.bundle_js_after]
    css_parts = [_labelled(Path(path)) for path in settings.bundle_css_before]
    if settings.theme == "default":
        css_parts.append(("pjx-theme", read_pjx_theme_css()))
    css_parts.append(("pjx-style", read_pjx_style_css()))
    css_parts += [_labelled(path) for path in _origin_ordered(css_paths)]
    css_parts += [_labelled(Path(path)) for path in settings.bundle_css_after]
    minify = settings.bundle_minify
    return AssetBundle(
        # Scripts that ran as separate tags now share one: the semicolon keeps a
        # file that ends without one from running into the next file's code.
        js=_bundle_file(
            js_parts,
            "js",
            ";\n",
            "text/javascript; charset=utf-8",
            minify_js if minify else None,
        ),
        css=_bundle_file(
            css_parts,
            "css",
            "",
            "text/css; charset=utf-8",
            minify_css if minify else None,
        ),
    )


_bundle: AssetBundle | None = None
_bundle_lock = threading.Lock()


def publish_bundle(bundle: AssetBundle | None) -> None:
    """Make ``bundle`` the one cold renders link and the bundle route serves."""
    global _bundle
    with _bundle_lock:
        _bundle = bundle


def current_bundle() -> AssetBundle | None:
    """The published bundle, or None when the app is not in bundle mode."""
    with _bundle_lock:
        return _bundle
