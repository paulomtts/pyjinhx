"""L2.2.2: INLINE/NONE emission of accumulated assets at the top-level serialize."""

from pathlib import Path

from pyjinhx.rendering.assets import (
    BUILTIN_ORIGIN_ATTR,
    AssetMode,
    asset_token,
    place_head_tags,
)
from pyjinhx.rendering.session import RenderSession

_TEMPLATE_DIR = Path(__file__).parents[3] / "fixtures" / "templates"


def test_asset_mode_members_are_inline_none_link_and_bundle():
    assert AssetMode.INLINE.value == "inline"
    assert AssetMode.NONE.value == "none"
    assert AssetMode.LINK.value == "link"
    assert AssetMode.BUNDLE.value == "bundle"
    assert set(AssetMode) == {
        AssetMode.INLINE,
        AssetMode.NONE,
        AssetMode.LINK,
        AssetMode.BUNDLE,
    }


def test_session_defaults_both_kinds_to_inline():
    session = RenderSession()
    assert session.css_mode is AssetMode.INLINE
    assert session.js_mode is AssetMode.INLINE


import pytest

from pyjinhx.rendering.assets import emit_assets


def _session(tmp_path: Path) -> RenderSession:
    return RenderSession()


def test_inline_emits_style_and_script_with_exact_file_contents(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.js_assets.add(js)

    out = emit_assets(session)

    token = asset_token(css)
    assert f'<style data-pjx-asset="{token}">.box {{ color: red; }}</style>' in out
    js_token = asset_token(js)
    assert f"<script data-pjx-asset=\"{js_token}\">console.log('box');</script>" in out


def test_inline_css_is_tokened_so_a_swapped_style_can_be_relocated(tmp_path):
    """The token is what makes an inline style visible to pjxLoadedAssets and
    pjxPromoteInlineAssets on the client — without it a style that lands
    inside a swapped region is neither reported as loaded nor moved to head."""
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    session = _session(tmp_path)
    session.css_assets.add(css)

    out = emit_assets(session)

    assert f'data-pjx-asset="{asset_token(css)}"' in out


def test_inline_js_is_tokened_so_the_client_reports_it_loaded(tmp_path):
    """pjx.js reports every [data-pjx-asset] in X-PJX-Assets; an untokened
    cold-render script is unknown to the delta, which sends it again and the
    browser runs it twice."""
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.js_assets.add(js)

    out = emit_assets(session)

    assert f'<script data-pjx-asset="{asset_token(js)}">' in out


def test_emission_records_what_it_delivered(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.js_assets.add(js)

    emit_assets(session)

    assert session.delivered_assets == {asset_token(css), asset_token(js)}


def test_none_mode_delivers_nothing(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.css_mode = AssetMode.NONE

    emit_assets(session)

    assert session.delivered_assets == set()


def test_none_mode_emits_nothing_for_that_kind(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.js_assets.add(js)
    session.css_mode = AssetMode.NONE
    session.js_mode = AssetMode.NONE

    assert emit_assets(session) == ""


def test_mixed_modes_emit_css_only(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.js_assets.add(js)
    session.js_mode = AssetMode.NONE

    out = emit_assets(session)

    assert "<style" in out
    assert "<script>" not in out


def test_emission_order_is_sorted_by_path_and_stable(tmp_path):
    for name, body in (("z.css", ".z {}"), ("a.css", ".a {}"), ("m.css", ".m {}")):
        (tmp_path / name).write_text(body)
    session = _session(tmp_path)
    session.css_assets.update(
        {tmp_path / "z.css", tmp_path / "a.css", tmp_path / "m.css"}
    )

    first = emit_assets(session)

    assert first.index(".a {}") < first.index(".m {}") < first.index(".z {}")
    assert emit_assets(session) == first


def test_missing_asset_file_raises(tmp_path):
    session = _session(tmp_path)
    session.css_assets.add(tmp_path / "gone.css")

    with pytest.raises(OSError):
        emit_assets(session)


def test_no_assets_emits_empty_string(tmp_path):
    assert emit_assets(_session(tmp_path)) == ""


def _stub_resolver(path: Path) -> str:
    """Resolver of the shape #552 will thread in: path -> served URL."""
    return f"/static/{path.name}"


def test_link_mode_emits_stylesheet_links_sorted_by_path(tmp_path):
    session = _session(tmp_path)
    session.css_assets.update(
        {tmp_path / "z.css", tmp_path / "a.css", tmp_path / "m.css"}
    )
    session.css_mode = AssetMode.LINK
    session.js_mode = AssetMode.NONE

    out = emit_assets(session, resolver=_stub_resolver)

    assert out == (
        '<link rel="stylesheet" href="/static/a.css">\n'
        '<link rel="stylesheet" href="/static/m.css">\n'
        '<link rel="stylesheet" href="/static/z.css">'
    )


def test_link_mode_emits_script_src_tags_sorted_by_path(tmp_path):
    session = _session(tmp_path)
    session.js_assets.update({tmp_path / "z.js", tmp_path / "a.js"})
    session.css_mode = AssetMode.NONE
    session.js_mode = AssetMode.LINK

    out = emit_assets(session, resolver=_stub_resolver)

    assert out == (
        '<script src="/static/a.js"></script>\n<script src="/static/z.js"></script>'
    )


def test_resolver_that_raises_propagates_out_of_emit_assets(tmp_path):
    def boom(path: Path) -> str:
        raise FileNotFoundError(path)

    session = _session(tmp_path)
    session.css_assets.add(tmp_path / "gone.css")
    session.css_mode = AssetMode.LINK

    with pytest.raises(FileNotFoundError):
        emit_assets(session, resolver=boom)


def test_link_css_with_inline_js_emits_both_css_first(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    session = _session(tmp_path)
    session.css_assets.add(css)
    session.js_assets.add(js)
    session.css_mode = AssetMode.LINK

    out = emit_assets(session, resolver=_stub_resolver)

    assert out == (
        '<link rel="stylesheet" href="/static/box.css">\n'
        f"<script data-pjx-asset=\"{asset_token(js)}\">console.log('box');</script>"
    )


from dataclasses import replace

from pyjinhx.components.base import BaseComponent, ClassDescriptor
from pyjinhx.rendering.pipeline import render, render_level
from pyjinhx.rendering.segments import serialize
from pyjinhx.rendering.session import accumulate_assets, request_scope

TEMPLATES = str(Path(__file__).parents[3] / "fixtures" / "templates")


def _plain_descriptor(owner: type) -> ClassDescriptor:
    """Hand-built descriptor pointed at the shared plain_div.html fixture."""
    return ClassDescriptor(
        template_path=_TEMPLATE_DIR / "basic/plain_div.html",
        slot_fields=frozenset(),
        children_field=None,
        css_paths=(),
        js_paths=(),
        strict=True,
        provenance={"template": owner},
    )


class EmitBox(BaseComponent):
    """Component rendered against a hand-built descriptor, not MRO discovery."""


class EmitSibling(BaseComponent):
    """Second class used to prove a shared asset inlines exactly once."""


EmitBox.__pjx_descriptor__ = _plain_descriptor(EmitBox)
EmitSibling.__pjx_descriptor__ = _plain_descriptor(EmitSibling)


def _with_assets(cls, *, css=(), js=()):
    cls.__pjx_descriptor__ = replace(
        cls.__pjx_descriptor__, css_paths=tuple(css), js_paths=tuple(js)
    )
    return cls


def _accumulating_session() -> RenderSession:
    session = RenderSession()
    session.on_rendered.append(accumulate_assets)
    return session


def test_render_inlines_accumulated_css_and_js(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    js = tmp_path / "box.js"
    js.write_text("console.log('box');")
    _with_assets(EmitBox, css=[css], js=[js])
    session = _accumulating_session()

    out = render(EmitBox(), session)

    token = asset_token(css)
    assert f'<style data-pjx-asset="{token}">.box {{ color: red; }}</style>' in out
    js_token = asset_token(js)
    assert f"<script data-pjx-asset=\"{js_token}\">console.log('box');</script>" in out


def test_render_with_none_modes_returns_plain_markup(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    _with_assets(EmitBox, css=[css])
    session = _accumulating_session()
    session.css_mode = AssetMode.NONE
    session.js_mode = AssetMode.NONE

    out = render(EmitBox(), session)

    assert "<style>" not in out
    assert "<script>" not in out


def test_shared_asset_inlined_exactly_once(tmp_path):
    css = tmp_path / "shared.css"
    css.write_text(".shared { color: blue; }")
    _with_assets(EmitBox, css=[css])
    _with_assets(EmitSibling, css=[css])
    session = _accumulating_session()

    render(EmitBox(), session)
    out = render(EmitSibling(), session)

    assert out.count(".shared { color: blue; }") == 1


def test_render_without_assets_equals_plain_serialize():
    """With nothing accumulated, render()'s output is exactly serialize(level).
    Reuses one component instance across both calls: auto_id is minted once at
    construction (a process-wide counter), so two separate instances would
    differ by id regardless of asset emission."""
    _with_assets(EmitBox)
    component = EmitBox()

    out = render(component, _accumulating_session())
    expected = serialize(render_level(component, _accumulating_session()))

    assert out == expected


def test_render_level_alone_carries_no_inlined_tags(tmp_path):
    css = tmp_path / "box.css"
    css.write_text(".box { color: red; }")
    _with_assets(EmitBox, css=[css])
    session = _accumulating_session()

    level = render_level(EmitBox(), session)

    assert "<style>" not in serialize(level)
    assert session.css_assets == {css}


import threading


def test_concurrent_scopes_do_not_leak_emitted_assets(tmp_path):
    red = tmp_path / "red.css"
    red.write_text(".red {}")
    blue = tmp_path / "blue.css"
    blue.write_text(".blue {}")
    results: dict[str, str] = {}
    barrier = threading.Barrier(2)

    def run(name: str, asset: Path, mode: AssetMode) -> None:
        session = RenderSession()
        session.on_rendered.append(accumulate_assets)
        session.css_mode = mode
        with request_scope(session=session):
            session.css_assets.add(asset)
            barrier.wait()
            results[name] = render(EmitSibling(), session)

    _with_assets(EmitSibling)
    threads = [
        threading.Thread(target=run, args=("a", red, AssetMode.INLINE)),
        threading.Thread(target=run, args=("b", blue, AssetMode.NONE)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert ".red {}" in results["a"]
    assert ".blue {}" not in results["a"]
    assert "<style>" not in results["b"]


def test_sorted_resolved_sorts_paths_by_str_before_resolving():
    from pyjinhx.rendering.assets import _sorted_resolved

    seen: list[Path] = []

    def resolver(path: Path) -> str:
        seen.append(path)
        return f"/static/{path.name}"

    paths = {Path("/a/z.css"), Path("/a/b.css"), Path("/a/m.css")}

    assert _sorted_resolved(paths, resolver) == (
        "/static/b.css",
        "/static/m.css",
        "/static/z.css",
    )
    assert seen == [Path("/a/b.css"), Path("/a/m.css"), Path("/a/z.css")]


def test_sorted_resolved_lets_a_raising_resolver_propagate():
    from pyjinhx.rendering.assets import _sorted_resolved

    def resolver(path: Path) -> str:
        raise OSError("gone")

    with pytest.raises(OSError):
        _sorted_resolved({Path("/a/b.css")}, resolver)


def test_link_mode_without_resolver_raises_value_error(tmp_path):
    session = _session(tmp_path)
    session.css_assets.add(tmp_path / "box.css")
    session.css_mode = AssetMode.LINK

    with pytest.raises(ValueError, match="LINK mode needs a resolver"):
        emit_assets(session)


def test_link_mode_css_and_js_together_sorted_independently_and_css_first(tmp_path):
    session = _session(tmp_path)
    session.css_assets.update({tmp_path / "z.css", tmp_path / "a.css"})
    session.js_assets.update({tmp_path / "z.js", tmp_path / "a.js"})
    session.css_mode = AssetMode.LINK
    session.js_mode = AssetMode.LINK

    out = emit_assets(session, resolver=_stub_resolver)

    assert out == (
        '<link rel="stylesheet" href="/static/a.css">\n'
        '<link rel="stylesheet" href="/static/z.css">\n'
        '<script src="/static/a.js"></script>\n'
        '<script src="/static/z.js"></script>'
    )


def test_link_mode_js_resolver_raise_propagates(tmp_path):
    """A resolver raising on the JS branch is not swallowed by the CSS branch
    having already succeeded."""

    def boom(path: Path) -> str:
        raise FileNotFoundError(path)

    session = _session(tmp_path)
    session.js_assets.add(tmp_path / "gone.js")
    session.css_mode = AssetMode.NONE
    session.js_mode = AssetMode.LINK

    with pytest.raises(FileNotFoundError):
        emit_assets(session, resolver=boom)


def test_link_mode_repeated_calls_are_byte_identical(tmp_path):
    session = _session(tmp_path)
    # Enough members that a set's iteration order would plausibly differ from
    # sorted order, so an unsorted implementation cannot pass by luck.
    session.css_assets.update(
        {tmp_path / name for name in ("z.css", "a.css", "m.css", "b.css", "q.css")}
    )
    session.js_assets.update(
        {tmp_path / name for name in ("z.js", "a.js", "m.js", "b.js", "q.js")}
    )
    session.css_mode = AssetMode.LINK
    session.js_mode = AssetMode.LINK

    first = emit_assets(session, resolver=_stub_resolver)
    second = emit_assets(session, resolver=_stub_resolver)

    assert first == second
    assert first.index("/static/a.css") < first.index("/static/m.css")
    assert first.index("/static/m.css") < first.index("/static/z.css")
    assert first.index("/static/q.css") < first.index("/static/a.js")


# --- Builtin CSS must emit before app CSS, so a bare app selector wins
# any specificity tie against a builtin one regardless of accumulation order.
#
# The builtin dir is monkeypatched to a subtree that sorts *after* the app
# paths alphabetically ("zzz-builtins" > "aaa.css"), so a passing test proves
# the origin-based reorder is doing the work, not an accident of path sort.


def _builtin_dir_under(tmp_path: Path, monkeypatch) -> Path:
    from pyjinhx.rendering import assets as assets_module

    builtin_dir = tmp_path / "zzz-builtins"
    builtin_dir.mkdir()
    monkeypatch.setattr(assets_module, "_BUILTIN_ASSET_DIR", builtin_dir)
    return builtin_dir


def test_builtin_css_is_emitted_before_app_css_regardless_of_path_sort_order(
    tmp_path, monkeypatch
):
    builtin_dir = _builtin_dir_under(tmp_path, monkeypatch)
    builtin_css = builtin_dir / "widget.css"
    builtin_css.write_text(".pjx-widget { padding: 0; }")
    app_css = tmp_path / "aaa.css"
    app_css.write_text(".app-thing { padding: 8px; }")
    session = _session(tmp_path)
    session.css_assets.update({app_css, builtin_css})

    out = emit_assets(session)

    assert out.index(".pjx-widget") < out.index(".app-thing")


def test_builtin_css_ordering_holds_with_multiple_paths_on_each_side(
    tmp_path, monkeypatch
):
    builtin_dir = _builtin_dir_under(tmp_path, monkeypatch)
    builtin_css = builtin_dir / "widget.css"
    builtin_css.write_text(".pjx-widget {}")
    app_a = tmp_path / "a.css"
    app_a.write_text(".a {}")
    app_z = tmp_path / "z.css"
    app_z.write_text(".z {}")
    session = _session(tmp_path)
    session.css_assets.update({app_a, app_z, builtin_css})

    out = emit_assets(session)

    builtin_index = out.index(".pjx-widget")
    assert builtin_index < out.index(".a {}")
    assert builtin_index < out.index(".z {}")


def test_inline_builtin_css_carries_the_origin_marker(tmp_path, monkeypatch):
    """Emission order alone doesn't survive promotion.

    An inline style is tokened, so pjx.js relocates it into <head> after a
    settle — and there it is placed by origin, not by the order it was
    emitted in. Without the marker a builtin style promoted out of a fragment
    would append after app CSS and lose the tie emission had just won.
    """
    builtin_dir = _builtin_dir_under(tmp_path, monkeypatch)
    builtin_css = builtin_dir / "widget.css"
    builtin_css.write_text(".pjx-widget {}")
    app_css = tmp_path / "aaa.css"
    app_css.write_text(".app-thing {}")
    session = _session(tmp_path)
    session.css_assets.update({app_css, builtin_css})

    out = emit_assets(session)

    assert f'data-pjx-asset="{asset_token(builtin_css)}"{BUILTIN_ORIGIN_ATTR}>' in out
    assert f'data-pjx-asset="{asset_token(app_css)}">' in out


def test_emit_assets_puts_runtime_script_before_component_scripts(tmp_path):
    script = tmp_path / "widget.js"
    script.write_text("widget();")
    session = _session(tmp_path)
    session.js_assets = {script}
    session.runtime_script = "<script>RUNTIME</script>"

    html = emit_assets(session)

    assert html.index("RUNTIME") < html.index("widget();")


def test_emit_assets_skips_runtime_script_when_js_mode_is_not_inline(tmp_path):
    session = _session(tmp_path)
    session.js_mode = AssetMode.NONE
    session.runtime_script = "<script>RUNTIME</script>"

    assert emit_assets(session) == ""


# --- #959: nested .render() must not re-emit the runtime bundle / asset tags ---
#
# Real nesting means the child's .render() call happens while the parent's
# own render() is still on the stack — not two sequential top-level calls
# concatenated afterward (that's Task 5's regression scenario, and must keep
# emitting twice). The only way user/template code reaches back into Python
# *during* the parent's own render_level() is from inside Jinja template
# evaluation itself, so the parent's template calls a Jinja global that
# renders the child mid-build.

from markupsafe import Markup


class _NestedChild(BaseComponent):
    """Childless leaf, rendered standalone or nested mid-build by the parent."""


_NestedChild.__pjx_descriptor__ = _plain_descriptor(_NestedChild)


class _NestedParent(BaseComponent):
    """A parent whose template renders a child mid-build via a Jinja global."""


_NestedParent.__pjx_descriptor__ = ClassDescriptor(
    template_path=_TEMPLATE_DIR / "nesting/nested_emit_parent.html",
    slot_fields=frozenset(),
    children_field=None,
    css_paths=(),
    js_paths=(),
    strict=True,
    provenance={"template": _NestedParent},
)


def _render_parent_with_nested_child(session: RenderSession) -> str:
    """Render a parent whose template calls back into Python, mid-build, to
    render a child component — the child's .render() runs while the parent's
    own render() call is still on the stack, i.e. real re-entrancy, not two
    sequential top-level calls."""

    def render_nested_child() -> Markup:
        return Markup(_NestedChild().render(session))

    session.jinja_env.globals["render_nested_child"] = render_nested_child
    try:
        return _NestedParent().render(session)
    finally:
        del session.jinja_env.globals["render_nested_child"]


def test_nested_render_emits_runtime_bundle_exactly_once():
    with request_scope() as session:
        out = _render_parent_with_nested_child(session)

    assert session.runtime_script is not None
    assert out.count(session.runtime_script) == 1, out


def test_nested_render_emits_component_asset_tags_exactly_once(tmp_path):
    css = tmp_path / "nested.css"
    css.write_text(".nested { color: red; }")
    js = tmp_path / "nested.js"
    js.write_text("console.log('nested');")

    with request_scope() as session:
        session.css_assets.add(css)
        session.js_assets.add(js)
        out = _render_parent_with_nested_child(session)

    token = asset_token(css)
    assert (
        out.count(f'<style data-pjx-asset="{token}">.nested {{ color: red; }}</style>')
        == 1
    )
    js_token = asset_token(js)
    assert (
        out.count(
            f"<script data-pjx-asset=\"{js_token}\">console.log('nested');</script>"
        )
        == 1
    )


def test_single_top_level_render_still_emits_runtime_and_assets(tmp_path):
    css = tmp_path / "solo.css"
    css.write_text(".solo { color: blue; }")

    with request_scope() as session:
        session.css_assets.add(css)
        out = _NestedChild().render(session)

    assert session.runtime_script is not None
    assert out.count(session.runtime_script) == 1
    token = asset_token(css)
    assert (
        out.count(f'<style data-pjx-asset="{token}">.solo {{ color: blue; }}</style>')
        == 1
    )


def test_repeated_independent_top_level_renders_each_emit_assets(tmp_path):
    css = tmp_path / "repeat.css"
    css.write_text(".repeat { color: green; }")

    with request_scope() as session:
        session.css_assets.add(css)
        first = _NestedChild().render(session)
        second = _NestedChild().render(session)

    # Each independent top-level render is its own finished fragment: the
    # depth gate must not turn the second one into bare markup.
    assert session.runtime_script is not None
    assert first.count(session.runtime_script) == 1
    assert second.count(session.runtime_script) == 1
    token = asset_token(css)
    assert (
        second.count(
            f'<style data-pjx-asset="{token}">.repeat {{ color: green; }}</style>'
        )
        == 1
    )


# --- BUNDLE mode's head tags ---


def _with_head_tags(tags: str | None) -> RenderSession:
    session = RenderSession()
    session.head_tags = tags
    return session


def test_head_tags_go_before_the_closing_head():
    session = _with_head_tags('<link rel="stylesheet" href="/b.css">')

    placed = place_head_tags(
        session, "<html><head><title>t</title></head><body/></html>"
    )

    assert placed == (
        '<html><head><title>t</title><link rel="stylesheet" href="/b.css">\n'
        "</head><body/></html>"
    )


def test_head_tags_match_the_closing_head_in_any_case():
    session = _with_head_tags("<link>")

    assert place_head_tags(session, "<HEAD></HEAD ><p>x</p>") == (
        "<HEAD><link>\n</HEAD ><p>x</p>"
    )


def test_head_tags_go_ahead_of_markup_without_a_head():
    session = _with_head_tags("<link>")

    assert place_head_tags(session, "<header>h</header><p>x</p>") == (
        "<link>\n<header>h</header><p>x</p>"
    )


def test_no_head_tags_leave_the_markup_untouched():
    markup = "<html><head></head><body/></html>"

    assert place_head_tags(_with_head_tags(None), markup) == markup
