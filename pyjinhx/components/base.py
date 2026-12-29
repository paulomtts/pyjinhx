"""The component base class: a strict Pydantic model with mandatory field declaration.

All components reject undeclared kwargs at construction time. This keeps the core
lightweight and lets the renderer avoid walking arbitrary instance attributes.

Imports pydantic at module scope. Also holds ClassDescriptor, the frozen
per-class fact sheet resolved once per class. The render() convenience method
also reaches upward into pipeline.py and session.py, but only from inside the
method body — a module-level edge to pipeline.py would be a circular import,
since pipeline.py imports BaseComponent at import time. The import graph is enforced statically by tests/packaging/test_import_graph.py.
"""

import itertools
import json
import logging
import re
import sys
import types
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, ClassVar, Union, get_args, get_origin

from markupsafe import Markup
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)
from pydantic.fields import FieldInfo

from pyjinhx.components.importer import first_line, loaded_document
from pyjinhx.document.scanner import (
    BlockSyntaxError,
    has_markup,
    pascal_to_snake,
    python_block,
    read_document,
    reworded,
)
from pyjinhx.document.template_blocks import inline_assets

if TYPE_CHECKING:
    # Type-only: the runtime import lives inside render() to avoid the cycle
    # with pipeline.py.
    from pyjinhx.rendering.session import RenderSession

logger = logging.getLogger("pyjinhx")


@dataclass(frozen=True, slots=True)
class ClassDescriptor:
    """Per-class resolution results, immutable after creation.

    Holds the single template probe result, asset paths (resolved per-kind up
    the MRO), slot fields, the children target, strict mode flag, and
    provenance mapping (kind → ancestor class).
    """

    template_path: Path
    slot_fields: frozenset[str]
    children_field: str | None
    css_paths: tuple[Path, ...]
    js_paths: tuple[Path, ...]
    strict: bool
    provenance: Mapping[str, type]
    has_stale_def_header: bool = False
    """Whether the resolved template still carries a ``{#def#}`` header this
    class-based component ignores. Answered once, when ``template_path`` is
    resolved, so no render pays for the probe."""
    json_coercible_fields: frozenset[str] = frozenset()
    """Declared fields whose annotation makes them JSON-coercion candidates —
    see :func:`pyjinhx.components.base._is_json_coercible_annotation`. Resolved
    once per class at registration, mirroring ``slot_fields``."""
    inline_class: str | None = None
    """The class whose ``template`` string is the template, or ``None`` for a
    ``.pjx`` file. When set, ``template_path`` is that class's ``.py`` module."""


_auto_id_counter = itertools.count(1)


def _auto_id() -> str:
    """Generate a process-unique component id (``pjx-<n>``)."""
    return f"pjx-{next(_auto_id_counter)}"


def has_auto_id(component: "BaseComponent") -> bool:
    """Whether this instance's ``id`` came from the default factory.

    Pydantic records the names the caller actually passed in ``model_fields_set``,
    so an absent ``id`` there is one ``_auto_id()`` minted — ``pjx-1``, ``pjx-2``,
    and so on, a fresh value per instance.
    """
    return "id" not in component.model_fields_set


def _warn_on_literal_id_default(
    cls: "type[BaseComponent]", id_field: FieldInfo
) -> None:
    """Complain when ``cls`` gives ``id`` one fixed value instead of a factory.

    The base field's ``default_factory`` is the whole reason two components of
    the same class never share an id. A literal default replaces it with one
    value every instance of the class carries, so a template that renders the
    class twice registers both under the same key and the first instance is
    quietly dropped from the request's instance registry. Nothing else in the
    render path notices — the markup still comes out right and only a later
    resolve()-by-id returns the wrong instance — so the class definition is the
    last honest place to say something.

    Silent for ``auto_id = False`` classes: those already refuse to construct
    without an explicit id, so the declared default never reaches an instance
    and the opt-out is deliberate and loud on its own.
    """
    if not cls.auto_id:
        return
    if id_field.default_factory is not None or id_field.is_required():
        return
    logger.warning(
        "%s declares id = %r, a single literal shared by every instance instead "
        "of the per-instance auto-id. Two of these rendered in one request "
        "collide in the instance registry and the first one is lost. Use "
        "Field(default_factory=...) or require callers to pass a distinct id.",
        cls.__name__,
        id_field.default,
    )


_ATTR_NAME_RE = re.compile(r"[A-Za-z@:][A-Za-z0-9_.:@-]*")


def validate_attr_value(value: str) -> str:
    """Reject values that could break out of a double-quoted HTML attribute.

    Belt-and-suspenders construction-time guard complementing autoescape:
    autoescape handles text content, but attribute quoting is structural and
    must be caught before the value reaches the template.
    Post-construction mutation bypasses this check.
    """
    if '"' in value:
        raise ValueError("attribute values must not contain '\"'")
    return value


def validate_extra_attrs(value: dict[str, str]) -> dict[str, str]:
    """Reject attribute names/values that could break out of an HTML attribute.

    Values with one quote type are fine: emission picks the other quote.
    Values with both are inexpressible.
    """
    for name, attr_value in value.items():
        if not _ATTR_NAME_RE.fullmatch(name):
            raise ValueError(f"extra_attrs name {name!r} is not a valid attribute name")
        if '"' in attr_value and "'" in attr_value:
            raise ValueError("attribute values must not contain both '\"' and \"'\"")
    return value


AttrValue = Annotated[str, AfterValidator(validate_attr_value)]
ExtraAttrs = Annotated[dict[str, str], AfterValidator(validate_extra_attrs)]


class PjxSlot:
    """Escape-hatch marker (in a field's ``Annotated`` metadata) forcing a field
    to be a raw-HTML slot — its string value is emitted unescaped (invariant 6,
    the autoescape exemption). Use via the ``Slot`` alias.

    Rarely needed: a field annotated with a component type is a slot already,
    with no marker. Reach for this when the field is a plain ``str`` that should
    still be emitted as markup, or when a union is too ambiguous to detect.

    ``children=True`` additionally flags the field as the target for a
    PascalCase tag's nested children (use via the ``Children`` alias) — a
    routing decision about which field receives nested markup, independent of
    whether the field is a slot.

    Purely descriptive at this layer: nothing here escapes, wraps or renders.
    The render-time half (Markup-wrapping strings, opaque component nodes) is
    L1 work and lives above base.py in the import graph.
    """

    def __init__(self, children: bool = False) -> None:
        self.children = children


def _is_slot_field(cls: type, field_name: str) -> bool:
    """True when ``field_name`` is a raw-HTML slot on ``cls``.

    Three independent qualifications, OR'd: the field is the model's designated
    children field, it carries a :class:`PjxSlot` marker in its ``Annotated``
    metadata, or its annotation names a component (see
    :func:`_is_component_typed_annotation`). Unknown field names are not slots.

    The marker is looked for in two places. Pydantic hoists metadata into
    ``field.metadata`` only from the outermost ``Annotated``, so a field spelled
    ``Slot | None`` arrives with empty metadata and the marker still nested
    inside the union; unwrapping the annotation the way
    :func:`_is_component_typed_annotation` does recovers it. A union that keeps
    more than one non-``None`` type is too ambiguous to read a marker out of.
    """
    if field_name == getattr(cls, "_pjx_children_field", None):
        return True
    fields = getattr(cls, "model_fields", {})
    field = fields.get(field_name)
    if field is None:
        return False
    if any(isinstance(m, PjxSlot) for m in field.metadata):
        return True
    annotation = field.annotation
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) == 1:
            inner_metadata = getattr(args[0], "__metadata__", ())
            if any(isinstance(m, PjxSlot) for m in inner_metadata):
                return True
    return _is_component_typed_annotation(field.annotation)


def _is_json_coercible_annotation(annotation: Any) -> bool:
    """A field is a JSON-coercion candidate if, once ``None`` is stripped from
    a ``T | None`` union, exactly one type remains and it's ``list``, ``dict``,
    or a ``BaseModel`` subclass. Unions that keep ``str`` (e.g. ``str | list``,
    and ``Slot``/``Children``) are left alone — a JSON-looking string there is
    ambiguous, and for a slot it is almost certainly literal markup."""
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) != 1:
            return False
        annotation = args[0]
    origin = get_origin(annotation) or annotation
    if origin in (list, dict):
        return True
    return isinstance(origin, type) and issubclass(origin, BaseModel)


def _is_component_typed_annotation(annotation: Any) -> bool:
    """True when ``annotation`` names a component — bare, nullable, or as the
    element type of a ``list``/``dict``.

    Unwrapping mirrors :func:`_is_json_coercible_annotation`: ``None`` is
    stripped from a union, and a union that still holds more than one type is
    ambiguous and declines. ``str | Component`` therefore does not count — the
    string half has its own opt-in through :class:`PjxSlot`.
    """
    if get_origin(annotation) in (Union, types.UnionType):
        args = [a for a in get_args(annotation) if a is not type(None)]
        if len(args) != 1:
            return False
        annotation = args[0]
    origin = get_origin(annotation)
    if origin is list:
        type_args = get_args(annotation)
        return bool(type_args) and _is_component_typed_annotation(type_args[0])
    if origin is dict:
        type_args = get_args(annotation)
        return len(type_args) == 2 and _is_component_typed_annotation(type_args[1])
    return isinstance(annotation, type) and issubclass(annotation, BaseComponent)


_pascal_to_snake = pascal_to_snake


def _defining_module_file(cls: type) -> Path:
    """The source file of the module that defined ``cls``."""
    module = sys.modules.get(cls.__module__)
    file = getattr(module, "__file__", None)
    if file is None:
        raise NotImplementedError(
            f"{cls.__name__} is defined in module {cls.__module__!r}, which has "
            f"no file on disk; template and asset resolution have no directory "
            f"to probe from."
        )
    return Path(file)


def _defining_module_dir(cls: type) -> Path:
    """Directory of the module that defined ``cls``."""
    return _defining_module_file(cls).parent


def _has_inline_template(cls: type) -> bool:
    """Whether ``cls``'s own body assigns its ``template`` string.

    Only the class's own namespace counts, so a subclass is never mistaken
    for the owner of what it inherits. A pydantic field named ``template`` is
    not there either: pydantic moves field defaults off the class.
    """
    return isinstance(vars(cls).get("template"), str)


def _template_candidate(cls: type) -> Path:
    """Compute the expected template path for ``cls``: class_name.pjx in its module directory."""
    return _defining_module_dir(cls) / f"{_pascal_to_snake(cls.__name__)}.pjx"


def _asset_candidate(cls: type, kind: str) -> Path:
    """Compute the expected asset path for ``cls``: class_name.<kind> in its module directory."""
    return _defining_module_dir(cls) / f"{_pascal_to_snake(cls.__name__)}.{kind}"


def _resolution_ancestors(cls: type) -> list[type]:
    """``cls``'s MRO, nearest first, truncated before ``BaseComponent``.

    The classes willing to inherit a template (or, per-kind, an asset) from.
    ``BaseComponent`` itself is excluded: it never gets a descriptor — pydantic
    does not fire ``__pydantic_init_subclass__`` for the class that declares the
    hook — so it has no template to lend.
    """
    ancestors: list[type] = []
    for klass in cls.__mro__:
        if klass is BaseComponent:
            break
        ancestors.append(klass)
    return ancestors


def _walk_template(cls: type) -> tuple[Path, type | None]:
    """The template MRO walk, run once and reported in full.

    Returns ``(path, owner)``: the template ``cls`` renders with, and the
    ancestor a probe proved owns it — or ``None`` when the answer came from the
    last ancestor's candidate, which is returned *without* a probe (ADR 0007's
    budget). An unprobed candidate has no proven owner, so it names none.

    An ancestor that carries an inline ``template`` owns it before any file
    is probed for that ancestor; the path is then its ``.py`` module. That
    check reads the class namespace only, so it adds no probe.

    Single source of truth for the walk: `_resolve_template_path` and
    `_resolve_provenance` both read this one result, so adding provenance costs
    zero extra `is_file` calls.
    """
    *probed, last = _resolution_ancestors(cls)
    for ancestor in probed:
        if _has_inline_template(ancestor):
            return _defining_module_file(ancestor), ancestor
        candidate = _template_candidate(ancestor)
        if candidate.is_file():
            return candidate, ancestor
    if _has_inline_template(last):
        return _defining_module_file(last), last
    return _template_candidate(last), None


def _missing_template_error(cls: type) -> LookupError:
    """The error for a component whose template is nowhere on disk.

    Returns the exception rather than raising it: the resolvers deliberately
    answer with an unprobed candidate path, and only the caller that tries to
    load that file knows the answer was wrong. The message lists every class
    the template could have come from next to the exact path it would have
    been read from, nearest first, so the fix is either creating one of those
    files or renaming the one that is misspelled.

    Pure path arithmetic — no probes. Building this message costs nothing
    beyond what `_template_candidate` already does for each ancestor.
    """
    probed = "\n".join(
        f"  {ancestor.__name__} -> {_template_candidate(ancestor)}"
        for ancestor in _resolution_ancestors(cls)
    )
    return LookupError(
        f"{cls.__name__} has no template: no class it inherits from has a .pjx "
        f"file beside the module that defines it, so there is nothing to "
        f"render.\nPaths probed, nearest first:\n{probed}"
    )


def _walk_asset(cls: type, kind: str) -> tuple[Path | None, type | None]:
    """The MRO walk for one asset kind, run once and reported in full.

    Returns ``(path, owner)``: the nearest ancestor's co-located ``.<kind>``
    file and the ancestor that owns it, or ``(None, None)`` when no ancestor
    has one.

    Every ancestor is probed, including the last. The template walk can return
    its final candidate unprobed because a component must render *something*,
    so a path is the answer either way; an asset is optional, so claiming an
    unprobed path would attach a stylesheet that is not there.
    """
    for ancestor in _resolution_ancestors(cls):
        candidate = _asset_candidate(ancestor, kind)
        if candidate.is_file():
            return candidate, ancestor
    return None, None


def _resolve_template_path(cls: type) -> Path:
    """The template ``cls`` renders with: the nearest ancestor's candidate that exists on disk.

    Walking supports subclasses: ``class DangerButton(PJXButton)`` becomes a
    three-line class instead of a copied template that drifts. The last ancestor's
    candidate is returned without a probe — it is the answer whether or not the
    file is there.
    """
    return _walk_template(cls)[0]


def _resolve_slot_fields(cls: type) -> frozenset[str]:
    """The declared fields of ``cls`` that are raw-HTML slots.

    A type-level fact, resolved once per class at registration: which fields
    are slots, not which one receives a tag's nested children (that precedence
    is L1's). Declared fields only — ``model_extra`` is never walked, so the
    strict core keeps its promise that undeclared keys stay untouched.
    """
    fields = getattr(cls, "model_fields", {})
    return frozenset(name for name in fields if _is_slot_field(cls, name))


def _resolve_json_coercible_fields(cls: type) -> frozenset[str]:
    """The declared fields of ``cls`` whose annotation is a JSON-coercion
    candidate, resolved once per class at registration alongside
    ``slot_fields`` — see :func:`_is_json_coercible_annotation`.
    """
    fields = getattr(cls, "model_fields", {})
    return frozenset(
        name
        for name, field in fields.items()
        if _is_json_coercible_annotation(field.annotation)
    )


def _resolve_children_field(cls: type) -> str | None:
    """The declared field a PascalCase tag's body content lands on, or ``None``.

    Precedence, highest first:
    1. the single field flagged ``PjxSlot(children=True)`` (the ``Children`` alias);
    2. the ``_pjx_children_field`` class override, when set (MRO-inherited);
    3. a field literally named ``content``;
    4. the single field carrying a bare ``PjxSlot()`` marker.
    Anything else — no slots, or two-plus unflagged slots with no ``content``
    and no override — is ambiguous and resolves to ``None``. Ambiguity is not an
    error here: no caller has asked for a target yet, so whoever eventually needs
    one raises when it gets ``None``.

    An override naming a field that is not declared resolves to that name as
    written, matching v0.x, which does not validate existence either.

    Declared fields only — ``model_extra`` is never walked, matching
    :func:`_resolve_slot_fields`.
    """
    fields = getattr(cls, "model_fields", {})
    flagged = [
        name
        for name, field in fields.items()
        if any(isinstance(m, PjxSlot) and m.children for m in field.metadata)
    ]
    if len(flagged) > 1:
        raise ValueError(
            f"{cls.__name__}: multiple fields flagged PjxSlot(children=True) "
            f"({', '.join(flagged)}); only one may receive tag children"
        )

    override = getattr(cls, "_pjx_children_field", None)
    if override is not None:
        if flagged and flagged[0] != override:
            raise ValueError(
                f"{cls.__name__}: _pjx_children_field={override!r} conflicts with "
                f"PjxSlot(children=True) on {flagged[0]!r}; declare only one"
            )
        return override

    if flagged:
        return flagged[0]
    if "content" in fields:
        return "content"

    slots = [
        name
        for name, field in fields.items()
        if any(isinstance(m, PjxSlot) for m in field.metadata)
    ]
    return slots[0] if len(slots) == 1 else None


def _resolve_asset_paths(cls: type) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
    """The co-located stylesheet and script ``cls`` ships with, each resolved by
    its own nearest-ancestor walk.

    Each kind yields a one-element tuple when a file was found and an empty one
    when it was not. The walks are independent: a subclass can keep its parent's
    stylesheet while defining its own script, or have neither.
    """
    css_path, _ = _walk_asset(cls, "css")
    js_path, _ = _walk_asset(cls, "js")
    return (
        () if css_path is None else (css_path,),
        () if js_path is None else (js_path,),
    )


def _resolve_strict(cls: type[BaseModel]) -> bool:
    """The ADR 0006 mode, recorded once per class so pipeline.py branches per class instead of per render."""
    return cls.model_config.get("extra") == "forbid"


def _resolve_provenance(cls: type) -> Mapping[str, type]:
    """Which ancestor supplied each resolved kind — ADR 0010's free provenance,
    for error messages and the dependency graph.

    A kind appears only when a probe proved a file exists. The template key is
    omitted when the walk ended on the unprobed fallback, and the css/js keys
    when no ancestor had the file at all — in both cases no ancestor was proven
    to own anything, so naming one would be a guess.
    """
    owners: dict[str, type] = {}
    _, template_owner = _walk_template(cls)
    if template_owner is not None:
        owners["template"] = template_owner
    for kind in ("css", "js"):
        _, owner = _walk_asset(cls, kind)
        if owner is not None:
            owners[kind] = owner
    return owners


def _bind_block_document(
    cls: type, template_path: Path, owner: type | None, source: str
) -> type | None:
    """The class the ``{#python`` block document at ``template_path`` belongs
    to, or ``owner`` unchanged when ``source`` holds no block.

    The walk hands over an unprobed candidate without naming an owner, so the
    last ancestor stands in: it is the class the document is named for.

    Raises:
        TypeError: The document is not the file its class lives in, or it
            also has a ``{#def#}`` header, or it has no markup.
    """
    # Imported here for the cycle props_header has with this module.
    from pyjinhx.components.props_header import props_header_line

    named = owner or _resolution_ancestors(cls)[-1]
    try:
        block = python_block(source, str(template_path))
    except BlockSyntaxError as error:
        raise reworded(
            error, str(template_path), f"{named.__name__}'s document: {error.msg}"
        ) from error
    if block is None:
        return owner
    owner_file = _defining_module_file(named)
    if owner_file.resolve() != template_path.resolve():
        raise TypeError(
            f"{template_path}:{block.open_line}: this document holds a "
            f"{{#python block, and {named.__name__} is defined in {owner_file}. "
            f"A component's class is in one of them; remove one."
        )
    line = props_header_line(source)
    if line is not None:
        raise TypeError(
            f"{template_path}:{line}: a document with a {{#python block cannot "
            f"also have a {{#def#}} header. The class declares the props; "
            f"remove the header."
        )
    if not has_markup(source):
        raise TypeError(
            f"{template_path}:{block.open_line}: this document has a {{#python "
            f"block and no markup. Write the template after the block."
        )
    return named


def _resolve_class_descriptor(cls: type[BaseModel]) -> ClassDescriptor:
    """Build the ClassDescriptor for ``cls`` by invoking all resolver helpers.

    Each kind's walk runs exactly once here and feeds both the path field and
    its provenance entry; calling the single-purpose resolvers side by side
    would probe the same ancestors twice.
    """
    template_path, template_owner = _walk_template(cls)
    inline_class = (
        template_owner.__name__
        if template_owner is not None and _has_inline_template(template_owner)
        else None
    )
    if inline_class is not None and template_path.suffix == ".pjx":
        assert template_owner is not None
        raise TypeError(
            f"{template_path}:{first_line(template_owner)}: "
            f"{template_owner.__name__} assigns `template`, but a component "
            f"class in a .pjx document cannot carry an inline template; give "
            f"it its own file."
        )

    # Imported here, not at module scope: props_header imports _OpenComponent
    # from this module, so a top-level import would close the cycle.
    from pyjinhx.components.props_header import template_has_props_header

    try:
        source = read_document(template_path, inline_class)
    except OSError:
        # The probe may hand over a path nobody has proven exists; loading
        # the template reports that itself.
        source = None

    if source is not None and inline_class is None and "{#python" in source:
        template_owner = _bind_block_document(
            cls, template_path, template_owner, source
        )

    # A classless class was *built from* its header, so its header is not
    # stale — only hand-written classes can be carrying a leftover one.
    has_stale_def_header = (
        source is not None
        and not getattr(cls, "_pjx_classless", False)
        and template_has_props_header(source)
    )

    css_path, css_owner = _walk_asset(cls, "css")
    js_path, js_owner = _walk_asset(cls, "js")
    # Blocks come from the template this class renders, not from an MRO walk:
    # a block lives inside that one document. Each follows its sibling file,
    # so a component carrying both ships the file's rules first.
    inline_css, inline_js = (
        (None, None)
        if source is None
        else inline_assets(template_path, source, inline_class)
    )
    css_paths = tuple(path for path in (css_path, inline_css) if path is not None)
    js_paths = tuple(path for path in (js_path, inline_js) if path is not None)
    provenance = {
        kind: owner
        for kind, owner in (
            ("template", template_owner),
            ("css", css_owner),
            ("js", js_owner),
        )
        if owner is not None
    }
    slot_fields = _resolve_slot_fields(cls)
    json_coercible_fields = _resolve_json_coercible_fields(cls)
    children_field = _resolve_children_field(cls)
    declared_fields = getattr(cls, "model_fields", {})
    # A children_field reached via the override or the flagged-field branch is
    # a slot by construction: _is_slot_field already matches on those same two
    # conditions. The one precedence branch this does not cover is a bare
    # field literally named "content" with no PjxSlot marker and no override
    # (rule 3) — _is_slot_field intentionally does not special-case that name,
    # so it is exempted here rather than silently made a slot as a side effect
    # of field-resolution (that would be a render-time/opacity decision, out
    # of scope for #369).
    assert (
        children_field is None
        or children_field not in declared_fields
        or children_field in slot_fields
        or children_field == "content"
    ), f"{cls.__name__}: children_field {children_field!r} is not a slot field"
    return ClassDescriptor(
        template_path=template_path,
        inline_class=inline_class,
        slot_fields=slot_fields,
        json_coercible_fields=json_coercible_fields,
        children_field=children_field,
        css_paths=css_paths,
        js_paths=js_paths,
        strict=_resolve_strict(cls),
        provenance=provenance,
        has_stale_def_header=has_stale_def_header,
    )


def rebuild_class_descriptor(cls: type[BaseModel]) -> None:
    """Recompute ``cls``'s ClassDescriptor from scratch and swap it in.

    The one place a descriptor is recomputed after registration. Because the
    descriptor is frozen, refreshing it means building a new one and rebinding
    the class attribute — nothing is ever edited in place, so a render holding
    the old object keeps a coherent view of the class it started with.

    Callable only: dev-reload machinery decides *when* to invalidate, and this
    watches nothing.
    """
    cls.__pjx_descriptor__ = _resolve_class_descriptor(cls)  # pyright: ignore[reportAttributeAccessIssue]


class BaseComponent(BaseModel):
    """Base for all components: strict field validation with auto-id support."""

    model_config = ConfigDict(extra="forbid")

    auto_id: ClassVar[bool] = True

    # Declared without a value: a value here would sit on the class, and a
    # subclass declaring a *field* named ``template`` would then shadow it —
    # pydantic warns about that and loses the field's default in subclasses.
    template: ClassVar[str]
    """The component's template, written in the class instead of a ``.pjx``.

    One plain string literal, assigned in the class body. pyjinhx reads it
    back from the module's source, so its line numbers in errors and
    tracebacks are the lines of the ``.py`` file. Use a raw string
    (``r\"\"\"…\"\"\"``) whenever the template holds a backslash: in a plain
    string an escape such as ``\\n`` changes the markup *and* shifts every
    reported line after it.

    An edit to the string is picked up on the next render without a
    re-import, but it is an edit to a ``.py`` file, so a dev server that
    restarts on ``*.py`` changes restarts for it too.
    """

    __pjx_descriptor__: ClassVar[ClassDescriptor]

    _pjx_replace: ClassVar[bool] = False

    _pjx_cache_policy: ClassVar[Any] = None
    """This class's cross-request cache policy, exactly as ``cache=`` gave it:
    a CachePolicy overriding the process default, False for no cross-request
    caching, or None when the class said nothing (which is not the same answer
    as False — resolving None against the default belongs to whoever reads it).

    Typed loosely on purpose: CachePolicy lives under reactive/, and the render
    spine may not import reactive/ at all. The two readers give the value its
    meaning — render_cache.resolve_render_tier2 for the render cache and
    reactive's _resolve_tier2 for the load cache — and ReactiveComponent
    re-declares this attribute with the precise type where that import is legal.
    """

    _pjx_stale_header_warned: ClassVar[bool] = False
    """Set the first time this class's stale ``{#def#}`` header is reported, so
    the complaint is made once and not once per render."""

    _pjx_children_field: ClassVar[str | None] = None
    """Explicit children-target override. ``None`` means "infer" — see
    :func:`_resolve_children_field`."""

    id: str = Field(
        default_factory=_auto_id,
        description="The unique ID for this component. Auto-generated when omitted.",
    )

    def pjx_props(self) -> dict[str, Any]:
        """This component's own validated field values, one shallow snapshot.

        Component-valued fields keep their live instances instead of being
        dumped: dumping them would walk into a child's slots and eventually
        stringify markup, which is exactly what ADR 0003's opacity rule
        forbids. Any other nested model is a plain data value, so it dumps.
        """
        props: dict[str, Any] = {}
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, BaseComponent):
                props[name] = value
            elif isinstance(value, str) and _is_slot_field(type(self), name):
                # `.props.x` is the sanctioned read of a child's own values, so
                # it must hand back the same raw-markup string the render
                # context would; a non-slot str stays escapable.
                props[name] = Markup(value)
            elif isinstance(value, list):
                props[name] = list(value)
            elif isinstance(value, dict):
                props[name] = dict(value)
            elif isinstance(value, BaseModel):
                props[name] = value.model_dump()
            else:
                props[name] = value
        return props

    def render(self, session: "RenderSession | None" = None) -> str:
        """Render this component to a finished HTML string.

        Args:
            session: RenderSession to render under. Defaults to the session
                bound by the active request_scope(), or — outside any scope —
                to the fresh RenderSession the free render() builds.

        Returns:
            The component's rendered markup.
        """
        # Imported here, not at module scope: pipeline.py imports BaseComponent at
        # import time, so a module-level edge back into it is a real circular
        # import. The others carry no cycle, but stay local for symmetry.
        from pyjinhx.client.inject import inject_runtime
        from pyjinhx.rendering.pipeline import render as _render
        from pyjinhx.rendering.session import current_session

        active = current_session()
        target = session or active
        if target is not None and target is active:
            # render() is where assets get emitted, so a handler that renders to
            # a string itself has already produced its final markup by the time
            # the adapter sees the return value — the runtime has to land in the
            # session now or it never lands at all. Only inside a request scope:
            # a bare Component().render() in library code stays pure markup.
            # inject_runtime() self-guards on mounted requests, a second call,
            # and non-inline JS, so the object-return path cannot double-inject.
            inject_runtime(target, target.pjx_request)
        return _render(self, target)

    def __init_subclass__(
        cls, *, pjx_replace: bool = False, cache: Any = None, **kwargs: Any
    ) -> None:
        """Consume the ``pjx_replace`` and ``cache`` class kwargs before they
        reach ``object.__init_subclass__``, which accepts no keyword arguments.

        Assigned on every subclass, never merely inherited: a subclass of a
        replacing component is a new class that has not asked to replace
        anything, and a leaked ``True`` would hand it someone else's tag. Same
        for caching — a subclass that inherited a parent's policy would be
        cached against state it never declared.
        """
        cls._pjx_replace = bool(pjx_replace)
        # Stored exactly as given, not coerced: None means "no answer, use the
        # process default" and an explicit False means "never", and bool() would
        # collapse the two into one.
        cls._pjx_cache_policy = cache
        super().__init_subclass__(**kwargs)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        """Validate reserved fields and build the ClassDescriptor."""
        super().__pydantic_init_subclass__(**kwargs)
        if "auto_id" in cls.model_fields:
            raise TypeError(
                f"auto_id must remain a ClassVar[bool]; found instance field on "
                f"{cls.__name__}. Write `auto_id = False` or "
                f"`auto_id: ClassVar[bool] = False` — an unqualified annotation "
                f"turns it into a model field and silently disables the opt-out."
            )
        id_field = cls.model_fields.get("id")
        if id_field is None:
            raise TypeError(
                f"{cls.__name__} removes the reserved id field; id must stay a "
                f"str model field so auto-id and id validation keep working."
            )
        if id_field.annotation is not str:
            raise TypeError(
                f"{cls.__name__} redeclares the reserved id field as "
                f"{id_field.annotation}; id must remain typed str so "
                f"_validate_id and _require_explicit_id keep their meaning."
            )
        _warn_on_literal_id_default(cls, id_field)
        rebuild_class_descriptor(cls)

    @model_validator(mode="before")
    @classmethod
    def _require_explicit_id(cls, data: object) -> object:
        """Runs before field defaults, so it is the only hook that can see an
        omitted ``id`` and stop ``default_factory`` from silently filling it."""
        if cls.auto_id:
            return data
        if isinstance(data, dict) and data.get("id"):
            return data
        raise ValueError(f"{cls.__name__} sets auto_id = False, so id is required")

    @model_validator(mode="before")
    @classmethod
    def _coerce_json_string_attrs(cls, data: object) -> object:
        """A tag attribute always arrives as a string (Jinja renders the tag
        before it's parsed). For a field typed ``list``/``dict``/a ``BaseModel``,
        a JSON-looking string (``{...}``/``[...]``) is parsed before Pydantic
        sees it, so ``<Child sources="{{ sources | tojson }}"/>`` just works
        instead of every such component hand-rolling the same ``BeforeValidator``.

        Declared fields only: this never reads or writes ``model_extra``, so the
        strict core keeps its promise that undeclared keys are never walked."""
        if not isinstance(data, dict):
            return data
        for name in cls.model_fields:
            value = data.get(name)
            if not isinstance(value, str):
                continue
            text = value.strip()
            if not text or text[0] not in "{[":
                continue
            if name not in cls.__pjx_descriptor__.json_coercible_fields:
                continue
            try:
                data[name] = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{cls.__name__}.{name}: invalid JSON attribute value"
                ) from exc
        return data

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, value: object) -> str:
        if not value:
            return _auto_id()
        return str(value)


class _OpenComponent(BaseComponent):
    """A BaseComponent variant that accepts undeclared keyword arguments.

    Extra keys pass validation and land in model_extra instead of raising.
    Classless components (built by {#def#} headers and component()) subclass
    this to allow pass-through attributes their generated schema doesn't
    declare.
    """

    model_config = ConfigDict(extra="allow")


# A slot holds literal markup, one component, or a homogeneous collection of
# components. Collection members are components only: a bare string inside a
# list has no slot semantics of its own, so it fails validation here rather
# than reaching a template that cannot say anything useful about it.
_SlotValue = str | BaseComponent | list[BaseComponent] | dict[str, BaseComponent]

# Escape hatch for a string field that must be emitted as raw markup. A
# component-typed annotation is a slot without any of this.
Slot = Annotated[_SlotValue, PjxSlot()]

# Tag-body routing: names the field that receives a PascalCase tag's nested
# markup. Orthogonal to slot-ness.
Children = Annotated[_SlotValue, PjxSlot(children=True)]


def all_component_classes() -> list[type]:
    """Every live BaseComponent subclass, nested ones included.

    Pydantic keeps a reference to every class it built, so one from a refused
    import or a reloaded module is still listed; `_is_live` leaves it out.
    """
    found: list[type] = []
    seen: set[type] = set()
    stack = list(BaseComponent.__subclasses__())
    while stack:
        cls = stack.pop()
        if cls in seen:
            continue
        seen.add(cls)
        if _is_live(cls):
            found.append(cls)
        stack.extend(cls.__subclasses__())
    return found


def _is_live(cls: type) -> bool:
    """Whether ``cls`` still counts as registered.

    Only a class from a ``.pjx`` document or built from a header can go stale,
    as its file is imported or turned into a class again; every other class
    is live.
    """
    # Built from a header, so no module statement ever bound it to a name: it
    # lives while its tag does, until its file turns out to be a document.
    if getattr(cls, "_pjx_classless", False):
        from pyjinhx.components.discovery import get_class

        template = getattr(
            getattr(cls, "__pjx_descriptor__", None), "template_path", None
        )
        if template is not None and loaded_document(template) is not None:
            return False
        return get_class(_pascal_to_snake(cls.__name__)) is cls
    module = sys.modules.get(cls.__module__)
    file = getattr(module, "__file__", None)
    if not cls.__dict__.get("_pjx_document") and not (file and file.endswith(".pjx")):
        return True
    if not file:
        return False
    # A block run by `python -m` is not vouched for by the import hook.
    loaded = loaded_document(file)
    if loaded is None or loaded[0] != cls.__module__:
        return False
    if "<locals>" in cls.__qualname__ or "[" in cls.__qualname__:
        return True
    bound: object = module
    for part in cls.__qualname__.split("."):
        bound = getattr(bound, part, None)
    return bound is cls
