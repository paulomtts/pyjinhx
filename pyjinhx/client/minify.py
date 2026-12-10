"""Conservative JS and CSS minifiers for the bundles: comments and whitespace only.

Neither renames, reorders or rewrites a token, so the output is the input's
token stream with less space between the tokens. Strings, template literals,
regular expressions and ``url()`` bodies are copied as written, ``/*!``
comments are kept for their license notices, and a JS line break survives
wherever dropping it could change where a statement ends.

Input the scanner cannot read to the end (an unterminated string, template or
comment) is returned unchanged rather than guessed at.
"""

from __future__ import annotations

_JS_LINE_BREAKS = frozenset("\n\r\u2028\u2029")
_JS_SPACE = frozenset(" \t\v\f\ufeff\u00a0") | _JS_LINE_BREAKS
# After one of these, or before one of the closers, a line break cannot be
# the end of a statement, so it can go.
_JOIN_AFTER = frozenset(";{(,[")
_JOIN_BEFORE = frozenset(")]};,")
# The previous token decides whether a "/" opens a regular expression. A word
# ending in one of these keywords is followed by an expression, not a divisor.
_REGEX_AFTER_WORDS = frozenset(
    {
        "await",
        "case",
        "delete",
        "do",
        "else",
        "in",
        "instanceof",
        "new",
        "of",
        "return",
        "throw",
        "typeof",
        "void",
        "yield",
    }
)
# After a closing bracket or a string, "/" divides.
_DIVISION_AFTER = frozenset(")]'\"`")
# Pairs that would fuse into another token, or into a comment, if the space
# between them went: "a + +b", "a - -b", "a / /re/", "1 .x", "a ? .5 : b",
# "a < !--b" (an HTML-like comment) and "a-- >b".
_KEEP_SPACE_PAIRS = frozenset(
    {("+", "+"), ("-", "-"), ("/", "/"), ("/", "*"), ("?", "."), ("<", "!"), ("-", ">")}
)


class _Unreadable(Exception):
    """The scanner hit the end of the source inside a literal or comment."""


def _is_word_char(char: str) -> bool:
    return char.isalnum() or char in "_$\\#" or ord(char) > 127


def _scan_quoted(source: str, start: int) -> int:
    """Index just past the string literal opening at ``start``."""
    quote = source[start]
    index = start + 1
    while index < len(source):
        char = source[index]
        if char == "\\":
            # A line continuation may be "\r\n": skip both halves.
            index += 3 if source.startswith("\r\n", index + 1) else 2
            continue
        if char == quote:
            return index + 1
        if char in "\n\r":
            raise _Unreadable
        index += 1
    raise _Unreadable


def _scan_regex(source: str, start: int) -> int | None:
    """Index just past the regex literal opening at ``start``, or None if none.

    None when a line ends before the closing slash: the "/" was a divisor.
    """
    index = start + 1
    in_class = False
    while index < len(source):
        char = source[index]
        if char in _JS_LINE_BREAKS:
            return None
        if char == "\\":
            index += 2
            continue
        if char == "[":
            in_class = True
        elif char == "]":
            in_class = False
        elif char == "/" and not in_class:
            index += 1
            while index < len(source) and _is_word_char(source[index]):
                index += 1
            return index
        index += 1
    return None


class _JsWriter:
    """Writes tokens, each preceded by the least whitespace that keeps it apart."""

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.last = ""
        self.word = ""
        self.pending = ""

    def space(self, kind: str) -> None:
        if kind == "\n" or not self.pending:
            self.pending = kind

    def write(self, token: str, *, word: str = "") -> None:
        first = token[0]
        if self.pending and self.last:
            if self.pending == "\n" and not (
                self.last in _JOIN_AFTER or first in _JOIN_BEFORE
            ):
                self.parts.append("\n")
            elif (_is_word_char(self.last) and _is_word_char(first)) or (
                (self.last, first) in _KEEP_SPACE_PAIRS
                or (self.last.isdigit() and first == ".")
            ):
                self.parts.append(" ")
        self.pending = ""
        # A keyword after "." is a property name ("x.in / 2"), not a keyword.
        self.word = word if self.last != "." else ""
        self.parts.append(token)
        self.last = token[-1]

    def regex_allowed(self) -> bool:
        if not self.last:
            return True
        if _is_word_char(self.last):
            return self.word in _REGEX_AFTER_WORDS
        return self.last not in _DIVISION_AFTER


def _minify_js(source: str) -> str:
    out = _JsWriter()
    # One entry per open "${": the brace depth its closing "}" returns to.
    template_depths: list[int] = []
    depth = 0
    index = 0
    resume_template = False
    while index < len(source) or resume_template:
        if resume_template:
            resume_template = False
            index = _copy_template(source, index, out, template_depths, depth)
            continue
        char = source[index]
        if char in _JS_SPACE:
            out.space("\n" if char in _JS_LINE_BREAKS else " ")
            index += 1
        elif source.startswith("//", index):
            end = index
            while end < len(source) and source[end] not in _JS_LINE_BREAKS:
                end += 1
            out.space("\n")
            index = end
        elif source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end == -1:
                raise _Unreadable
            comment = source[index : end + 2]
            if comment.startswith("/*!"):
                out.write(comment)
                out.space("\n")
            else:
                out.space("\n" if any(c in _JS_LINE_BREAKS for c in comment) else " ")
            index = end + 2
        elif char in "'\"":
            end = _scan_quoted(source, index)
            out.write(source[index:end])
            index = end
        elif char == "`":
            out.write("`")
            index = _copy_template(source, index + 1, out, template_depths, depth)
        elif char == "/" and out.regex_allowed():
            end = _scan_regex(source, index)
            if end is None:
                out.write("/")
                index += 1
            else:
                out.write(source[index:end])
                index = end
        elif _is_word_char(char):
            end = index + 1
            while end < len(source) and _is_word_char(source[end]):
                end += 1
            word = source[index:end]
            out.write(word, word=word)
            index = end
        elif char == "{":
            depth += 1
            out.write("{")
            index += 1
        elif char == "}":
            if template_depths and template_depths[-1] == depth:
                template_depths.pop()
                out.write("}")
                index += 1
                resume_template = True
                continue
            depth -= 1
            out.write("}")
            index += 1
        else:
            out.write(char)
            index += 1
    return "".join(out.parts)


def _copy_template(
    source: str, index: int, out: _JsWriter, template_depths: list[int], depth: int
) -> int:
    """Copy a template literal's text from ``index`` to its end or its next ``${``."""
    start = index
    while index < len(source):
        char = source[index]
        if char == "\\":
            index += 2
            continue
        if char == "`":
            out.parts.append(source[start : index + 1])
            out.last = "`"
            out.word = ""
            return index + 1
        if source.startswith("${", index):
            out.parts.append(source[start : index + 2])
            out.last = "{"
            out.word = ""
            template_depths.append(depth)
            return index + 2
        index += 1
    raise _Unreadable


def minify_js(source: str) -> str:
    """Return ``source`` without its comments and with the least whitespace.

    Args:
        source: A script, as one ``<script>`` would run it.

    Returns:
        The minified script, or ``source`` unchanged when a string, template,
        regex or comment in it is left open.
    """
    try:
        return _minify_js(source)
    except _Unreadable:
        return source


# Whitespace on either side of these is never significant. Not ":" (it starts
# a pseudo-class, so "a :hover" differs from "a:hover"), not "(" (where
# "and (" would become the function "and("), and not "+", "-" or "~" (calc()
# needs the spaces around its operators).
_CSS_JOIN = frozenset("{};,>")
_CSS_SPACE = " \t\n\r\f"


def _css_string_end(source: str, start: int) -> int:
    """Index just past the CSS string opening at ``start``."""
    quote = source[start]
    index = start + 1
    while index < len(source):
        char = source[index]
        if char == "\\":
            index += 2
            continue
        if char == quote:
            return index + 1
        if char == "\n":
            raise _Unreadable
        index += 1
    raise _Unreadable


def _custom_property_end(source: str, start: int) -> int:
    """Index of the ``;`` or ``}`` that ends the value starting at ``start``."""
    depth = 0
    index = start
    while index < len(source):
        char = source[index]
        if char in "'\"":
            index = _css_string_end(source, index)
            continue
        if char == "\\":
            index += 2
            continue
        if char in "([{":
            depth += 1
        elif char in ")]}" and depth:
            depth -= 1
        elif char in ";}":
            return index
        index += 1
    return index


def _merges(before: str, after: str) -> bool:
    """Whether ``before`` and ``after`` would read as one token if adjacent."""
    return all(
        char.isalnum() or char in "-_\\.%#" or ord(char) > 127
        for char in before + after
    )


def _minify_css(source: str) -> str:
    parts: list[str] = []
    pending = False
    index = 0
    while index < len(source):
        char = source[index]
        # CSS whitespace only: a no-break space is part of an identifier.
        if char in _CSS_SPACE:
            pending = True
            index += 1
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end == -1:
                raise _Unreadable
            comment = source[index : end + 2]
            index = end + 2
            if not comment.startswith("/*!"):
                # A comment separates tokens without being whitespace:
                # ".a/**/.b" is ".a.b", while "a/**/b" must not become "ab".
                after = source[index : index + 1]
                if (
                    parts
                    and not pending
                    and after
                    and after not in _CSS_SPACE
                    and _merges(parts[-1][-1], after)
                ):
                    parts.append("/**/")
                continue
            token = comment
        elif char in "'\"":
            end = _css_string_end(source, index)
            token = source[index:end]
            index = end
        elif source.startswith("--", index) and (not parts or parts[-1][-1] in "{;"):
            # A custom property's value is read as written, by var() and by
            # getPropertyValue() alike, so only its outer whitespace may go.
            colon = source.find(":", index)
            if colon == -1:
                raise _Unreadable
            end = _custom_property_end(source, colon + 1)
            value = source[colon + 1 : end].strip(_CSS_SPACE)
            token = f"{source[index:colon].rstrip(_CSS_SPACE)}:{value or ' '}"
            index = end
        elif source[index : index + 4].lower() == "url(" and (
            source[index + 4 :].lstrip(_CSS_SPACE)[:1] not in ("'", '"')
        ):
            end = source.find(")", index)
            if end == -1:
                raise _Unreadable
            token = source[index : end + 1]
            index = end + 1
        else:
            token = char
            index += 1
        if pending and parts:
            last = parts[-1][-1]
            # After ":" the space goes, unless it is the whole value ("a: ;").
            if not (
                last in _CSS_JOIN
                or token[0] in _CSS_JOIN
                or token[0] == "!"
                or (last == ":" and token[0] not in ";}")
            ):
                parts.append(" ")
        pending = False
        parts.append(token)
    return "".join(parts)


def minify_css(source: str) -> str:
    """Return ``source`` without its comments and with the least whitespace.

    Args:
        source: A stylesheet.

    Returns:
        The minified stylesheet, or ``source`` unchanged when a string, a
        ``url(`` or a comment in it is left open.
    """
    try:
        return _minify_css(source)
    except _Unreadable:
        return source
