"""The bundle minifiers drop comments and whitespace and nothing else."""

from __future__ import annotations

import pytest

from pyjinhx.client import read_pjx_runtime, read_vendored_htmx
from pyjinhx.client.minify import minify_css, minify_js


@pytest.mark.parametrize(
    ("source", "minified"),
    [
        ("let a = 1 ;  // trailing\nlet b = 2", "let a=1;let b=2"),
        ("/* gone */ f( a , b )", "f(a,b)"),
        ("/*! MIT */\nf()", "/*! MIT */\nf()"),
        # A line break that may end a statement stays: ASI reads it.
        ("let x = 1\nlet y = x\n++x", "let x=1\nlet y=x\n++x"),
        ("function f() { return\n1 }", "function f(){return\n1}"),
        # Spaces that keep two tokens from fusing into another one.
        ("a + +b; a - -b; a + ++b", "a+ +b;a- -b;a+ ++b"),
        ("1 .toString(); a ? .5 : 1", "1 .toString();a? .5:1"),
        ("a < !--b; a-- > b", "a< !--b;a-- >b"),
        ("a / /re/g.lastIndex", "a/ /re/g.lastIndex"),
        # Literals are copied as written.
        ("s = 'a  //  b' + \"/* c */\"", "s='a  //  b'+\"/* c */\""),
        ("t = `a  ${ b  +  c }  // d`", "t=`a  ${b+c}  // d`"),
        ("t = `x ${`in // ${'s'}`} y`", "t=`x ${`in // ${'s'}`} y`"),
        ("t = `${ {k: 1}.k }`", "t=`${{k:1}.k}`"),
        ("r = /a  b\\/[/ ]/g", "r=/a  b\\/[/ ]/g"),
        ("return /a  b/.test(s)", "return/a  b/.test(s)"),
        # After a name, a bracket or a string, "/" divides.
        ("x = a / b / c; y = (a) / 2; z = o.in / 2", "x=a/b/c;y=(a)/2;z=o.in/2"),
        ("class K { #p = 1; static s = 2 }", "class K{#p=1;static s=2}"),
        ("v = o?.a ?? b; o ??= {}", "v=o?.a??b;o??={}"),
    ],
)
def test_minify_js(source: str, minified: str):
    assert minify_js(source) == minified


@pytest.mark.parametrize("source", ["s = 'open", "t = `open", "/* open"])
def test_minify_js_returns_what_it_cannot_read_unchanged(source: str):
    assert minify_js(source) == source


def test_minify_js_shrinks_the_runtime():
    assert len(minify_js(read_pjx_runtime())) < len(read_pjx_runtime())
    assert len(minify_js(read_vendored_htmx())) <= len(read_vendored_htmx())


@pytest.mark.parametrize(
    ("source", "minified"),
    [
        ("/* c */\n.a ,\n.b > .c {\n  color : red ;\n}\n", ".a,.b>.c{color :red;}"),
        # The space before a pseudo-class is a descendant combinator.
        (".a :hover, .b:hover { x: 1 }", ".a :hover,.b:hover{x:1}"),
        ("a { color: red !important }", "a{color:red!important}"),
        ("a { width: calc( 100% - 2px ) }", "a{width:calc( 100% - 2px )}"),
        (
            "@media screen and (min-width: 600px) { a { b: c } }",
            "@media screen and (min-width:600px){a{b:c}}",
        ),
        ('a { content: "x  /* y */" }', 'a{content:"x  /* y */"}'),
        ("a { b: url( x  y.png ) }", "a{b:url( x  y.png )}"),
        # A custom property's value is kept as written, bar its outer space.
        (":root { --a:  1px ,  2px ; --e: ; }", ":root{--a:1px ,  2px;--e: ;}"),
        # A comment is no whitespace: it joins ".a.b" but must not join "a b".
        (".a/**/.b { }", ".a/**/.b{}"),
        ("a/**/b{}", "a/**/b{}"),
        ("a /**/ b{}", "a b{}"),
        (".a/**/{x:1}", ".a{x:1}"),
        ("/*! MIT */\na{}", "/*! MIT */ a{}"),
        (".x { & .y { z: 1 } }", ".x{& .y{z:1}}"),
    ],
)
def test_minify_css(source: str, minified: str):
    assert minify_css(source) == minified


@pytest.mark.parametrize("source", ["a { content: 'open }", "a {} /* open"])
def test_minify_css_returns_what_it_cannot_read_unchanged(source: str):
    assert minify_css(source) == source
