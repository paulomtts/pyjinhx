"""Guards the 1.0 package layout: `pyjinhx` is the v2 engine and v0.x is gone (#540)."""

import ast
import importlib
import inspect
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import pyjinhx
import pyjinhx.builtins

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_EXPORTS = {
    # components & rendering
    "BaseComponent",
    "Slot",
    "Children",
    "component",
    "ReactiveComponent",
    "render",
    "RenderSession",
    # app wiring
    "setup",
    "PjxContext",
    "request_scope",
    # reactive authoring
    "mutates",
    "dirty",
    "MutationKey",
    "reactive_key",
    "PjxKey",
    "AppContext",
    # configuration
    "PjxSettings",
    "AssetMode",
}

ROSTER_EXPORTS = {
    "PJXRosterChip": "pyjinhx.builtins.pjx_roster_chip.pjx_roster_chip",
    "PJXRosterItem": "pyjinhx.builtins.pjx_roster_picker.item",
    "PJXRosterPicker": "pyjinhx.builtins.pjx_roster_picker.pjx_roster_picker",
    "PJXRosterResults": "pyjinhx.builtins.pjx_roster_results.pjx_roster_results",
}


def test_all_matches_expected_surface():
    assert set(pyjinhx.__all__) == EXPECTED_EXPORTS


@pytest.mark.parametrize("name", ["stubgen", "manifest"])
def test_the_documented_command_line_modules_exist(name):
    module = importlib.import_module(f"pyjinhx.{name}")
    assert callable(module.main)
    assert f"python -m pyjinhx.{name}" in (
        REPO_ROOT / "docs" / "reference" / "public-api.md"
    ).read_text(encoding="utf-8")


def test_all_has_no_duplicates():
    assert len(pyjinhx.__all__) == len(set(pyjinhx.__all__))


def test_every_exported_name_is_importable():
    missing = [name for name in pyjinhx.__all__ if not hasattr(pyjinhx, name)]
    assert missing == []


def test_render_is_a_free_function_not_a_class():
    assert inspect.isfunction(pyjinhx.render)
    assert not inspect.isclass(pyjinhx.render)


def test_private_and_v1_symbols_are_not_exported():
    for name in ("_OpenComponent", "Renderer", "Registry", "render_level"):
        assert name not in pyjinhx.__all__


def test_the_v0_package_is_gone():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("pyjinhx_v0")
    assert not (REPO_ROOT / "pyjinhx_v0").exists()


def test_only_pyjinhx_is_packaged():
    pyproject = tomllib.loads(
        (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    packages = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert packages == ["pyjinhx"]


def test_no_tracked_file_mentions_the_v0_staging_package():
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    skip = {
        "CHANGELOG.md",
        "docs/migration.md",
        "docs/superpowers/",
        "tests/packaging/test_package_layout.py",
    }
    offenders = []
    for rel in tracked:
        if any(rel.startswith(s) for s in skip):
            continue
        path = REPO_ROOT / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if "pyjinhx_v0" in text:
            offenders.append(rel)
    assert offenders == [], offenders


def test_no_tracked_file_mentions_the_old_v0_import_root():
    """Guards against ever reintroducing v0.x-shaped submodule names under `pyjinhx.*`.

    Only submodule names that were unique to the (now-deleted) v0.x tree are
    checked here — names like ``assets``, ``config``, ``context``,
    ``registry`` are legitimate v2 submodules and can't be used as a signal.
    """
    tracked = subprocess.run(
        ["git", "ls-files", "*.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    offenders = []
    for rel in tracked:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith(("import pyjinhx.", "from pyjinhx.")):
                module = stripped.split()[1]
                if module.split(".")[1] in {
                    "renderer",
                    "cache",
                    "base",
                    "finder",
                    "keys",
                    "mutations",
                    "tags",
                    "utils",
                }:
                    offenders.append(f"{rel}: {stripped}")
    assert offenders == [], offenders


def test_pyjinhx_resolves_to_the_v2_rebuild():
    session = importlib.import_module("pyjinhx.rendering.session")
    assert hasattr(session, "RenderSession")
    segments = importlib.import_module("pyjinhx.rendering.segments")
    assert hasattr(segments, "RE_PASCAL_CASE_TAG_NAME")


def test_pyjinhx_is_not_the_v0_package():
    """v0-only surface must be absent from the v2 package."""
    mod = importlib.import_module("pyjinhx")
    assert not hasattr(mod, "Renderer")
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("pyjinhx.renderer")


def test_no_tracked_file_mentions_pyjinhx2():
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    skip = {
        "CHANGELOG.md",
        "docs/superpowers/plans",
        "tests/packaging/test_package_layout.py",
    }
    offenders = []
    for rel in tracked:
        if any(rel.startswith(s) for s in skip):
            continue
        path = REPO_ROOT / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if "pyjinhx2" in text:
            offenders.append(rel)
    assert offenders == [], offenders


def test_reactive_response_is_gone():
    """#752 deleted ReactiveResponse outright — no export, no module, no shim."""
    assert not hasattr(pyjinhx, "ReactiveResponse")
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("pyjinhx.reactive.response")


def _symbols_in_public_api(heading: str) -> list[str]:
    """The backticked names in the first column of the table under `## <heading>`."""
    text = (REPO_ROOT / "docs" / "reference" / "public-api.md").read_text(
        encoding="utf-8"
    )
    _, found, rest = text.partition(f"## {heading}\n")
    if not found:
        return []
    section = rest.split("\n## ", 1)[0]
    return re.findall(r"^\| `(\w+)` \|", section, flags=re.MULTILINE)


def test_public_api_lists_every_graph_builtin():
    documented = _symbols_in_public_api("Builtin graph components")
    exported = {n for n in pyjinhx.builtins.__all__ if n.startswith("PJXGraph")}
    assert exported
    assert len(documented) == len(set(documented))
    assert set(documented) == exported
    assert [n for n in documented if not hasattr(pyjinhx.builtins, n)] == []


def test_public_api_lists_every_roster_builtin():
    documented = _symbols_in_public_api("Builtin roster picker components")
    assert documented
    assert len(documented) == len(set(documented))
    assert set(documented) == set(ROSTER_EXPORTS)
    assert [n for n in documented if not hasattr(pyjinhx.builtins, n)] == []


def test_every_adr_is_indexed_and_in_nav():
    decisions = REPO_ROOT / "docs" / "decisions"
    index = (decisions / "index.md").read_text(encoding="utf-8")
    nav = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    adrs = sorted(p.name for p in decisions.glob("[0-9][0-9][0-9][0-9]-*.md"))
    assert adrs
    assert [a for a in adrs if f"]({a})" not in index] == []
    assert [a for a in adrs if f"decisions/{a}" not in nav] == []


def test_roster_builtins_are_exported_in_order():
    names = pyjinhx.builtins.__all__
    start = names.index("PJXResizablePanel") + 1

    assert names[start : start + len(ROSTER_EXPORTS)] == list(ROSTER_EXPORTS)
    assert len(names) == len(set(names))


def test_roster_builtins_lazy_map_to_their_defining_modules():
    for name, module in ROSTER_EXPORTS.items():
        assert pyjinhx.builtins._lazy_imports[name] == (module, name)


def test_importing_builtins_does_not_import_roster_modules():
    # A fresh interpreter, because this test session has already imported them.
    modules = sorted(ROSTER_EXPORTS.values())
    code = (
        "import sys\n"
        "import pyjinhx.builtins\n"
        f"print([m for m in {modules!r} if m in sys.modules])\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_builtins_stub_matches_runtime_all():
    # Generic on purpose: a builtin added to only one of the two files fails here.
    stub = ast.parse(
        (REPO_ROOT / "pyjinhx" / "builtins" / "__init__.pyi").read_text(
            encoding="utf-8"
        )
    )
    stub_all: list[str] = []
    reexports: dict[str, tuple[str, str]] = {}
    for node in stub.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                # Only `import X as X` re-exports a name from a stub.
                if alias.asname == alias.name:
                    reexports[alias.name] = (node.module, alias.name)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__"
            for target in node.targets
        ):
            stub_all = ast.literal_eval(node.value)

    assert len(stub_all) == len(set(stub_all))
    assert set(stub_all) == set(pyjinhx.builtins.__all__)
    assert {name: reexports.get(name) for name in stub_all} == {
        name: pyjinhx.builtins._lazy_imports[name] for name in stub_all
    }


# Regression guard for issue #739.
#
# CPython auto-binds an imported submodule onto its parent package, so a module
# named ``pyjinhx/component.py`` overwrites the lazily-exported callable
# ``pyjinhx.component``. These tests run in fresh interpreters because the
# collision is only observable on a clean ``sys.modules``.


def _run(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )


def test_from_pyjinhx_import_component_is_callable():
    result = _run(
        "from pyjinhx import component\n"
        "assert callable(component), f'component is not callable: {type(component)!r}'\n"
        "assert not isinstance(component, type(__import__('sys'))), 'component resolved to a module'\n"
    )
    assert result.returncode == 0, result.stderr


def test_pyjinhx_dot_component_is_callable():
    result = _run(
        "import pyjinhx\n"
        "assert callable(pyjinhx.component), f'component is not callable: {type(pyjinhx.component)!r}'\n"
        "assert not isinstance(pyjinhx.component, type(__import__('sys'))), 'component resolved to a module'\n"
    )
    assert result.returncode == 0, result.stderr


def test_no_component_submodule_exists():
    result = _run(
        "import importlib.util\n"
        "assert importlib.util.find_spec('pyjinhx.component') is None, "
        "'pyjinhx.component submodule still exists and will shadow the export'\n"
    )
    assert result.returncode == 0, result.stderr


def test_request_scope_is_public_and_opens_a_scope():
    """Fails when `_lazy_imports` has no `request_scope` entry, or it points at
    the wrong module or name."""
    from pyjinhx import request_scope
    from pyjinhx.rendering import session as session_module

    assert request_scope is session_module.request_scope
    with request_scope() as session:
        assert isinstance(session, pyjinhx.RenderSession)
        assert session_module.current_session() is session


def test_public_request_scope_binds_a_given_session():
    """Fails when the public `request_scope` stops binding a caller's own
    session (for example if it were replaced by a wrapper that drops `session=`)."""
    from pyjinhx.rendering.session import current_session

    given = pyjinhx.RenderSession()
    with pyjinhx.request_scope(session=given) as session:
        assert session is given
        assert current_session() is given


def test_public_request_scope_restores_the_outer_session():
    """Fails when leaving a scope opened through `pyjinhx.request_scope` does not
    restore the session that was current before it."""
    from pyjinhx.rendering.session import current_session

    before = current_session()
    with pyjinhx.request_scope() as outer:
        with pyjinhx.request_scope() as inner:
            assert current_session() is inner
        assert current_session() is outer
    assert current_session() is before


def test_misspelled_export_still_raises_attribute_error():
    """Fails when `_PyjinhxModule.__getattr__` stops raising for names outside
    `_lazy_imports`."""
    with pytest.raises(AttributeError, match="request_scopes"):
        pyjinhx.request_scopes  # noqa: B018


def test_importing_pyjinhx_does_not_import_the_session_module():
    """Fails when `pyjinhx/__init__.py` imports `request_scope` (or anything from
    `pyjinhx.rendering.session`) eagerly instead of through `_lazy_imports`."""
    # A fresh interpreter, because this test session has already imported it.
    code = (
        "import sys\n"
        "import pyjinhx\n"
        "print('pyjinhx.rendering.session' in sys.modules)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_root_stub_matches_expected_exports():
    """Fails when a public name is missing from `pyjinhx/__init__.pyi`'s
    `__all__`, or has no `import X as X` re-export from its lazy-import module."""
    stub = ast.parse(
        (REPO_ROOT / "pyjinhx" / "__init__.pyi").read_text(encoding="utf-8")
    )
    stub_all: list[str] = []
    reexports: dict[str, tuple[str, str]] = {}
    for node in stub.body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                # Only `import X as X` re-exports a name from a stub.
                if alias.asname == alias.name:
                    reexports[alias.name] = (node.module, alias.name)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__"
            for target in node.targets
        ):
            stub_all = ast.literal_eval(node.value)

    assert len(stub_all) == len(set(stub_all))
    assert set(stub_all) == EXPECTED_EXPORTS
    assert {name: reexports.get(name) for name in stub_all} == {
        name: pyjinhx._lazy_imports[name] for name in stub_all
    }


def test_public_api_page_lists_every_export():
    """Fails when `docs/reference/public-api.md` has no table row for a public
    name, or its count sentence disagrees with the size of `__all__`."""
    text = (REPO_ROOT / "docs" / "reference" / "public-api.md").read_text(
        encoding="utf-8"
    )
    missing = [
        name
        for name in sorted(EXPECTED_EXPORTS)
        if f"\n| `{name}` |" not in text and f"\n| `{name}()` |" not in text
    ]

    assert missing == []
    assert f"These {len(EXPECTED_EXPORTS)} symbols" in text
