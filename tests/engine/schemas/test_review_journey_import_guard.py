"""No ``engine.schemas`` module reaches the review journey, in any import form.

The guard is the shared import scan (``tests/support/imports.py``), run with each module's own
dotted name so relative and ``__name__``/``__package__``-relative dynamic imports resolve, plus two
text checks the scan does not model (the journey's dotted name or ``import <leaf>`` in the text,
and a string constant naming the journey). Its target is the loaded package's own name (a module
object), never a literal that a rename could leave matching nothing.

See ADR-016 and E1-07-004.
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from engine import schemas, synthetic
from engine.schemas import registry as registry_module
from engine.synthetic import review_journey
from tests.support.imports import reaching

PACKAGE = Path(schemas.__file__).parent
JOURNEY_MODULE = review_journey.__name__
JOURNEY_PACKAGE, _, JOURNEY_LEAF = JOURNEY_MODULE.rpartition(".")
# The module the seeded forms are read as (relative forms resolve against it).
SEEDED_MODULE = registry_module.__name__


def review_journey_import_violations(
    text: str, *, module: str, is_package: bool = False
) -> list[str]:
    """Every way the source ``text`` of ``module`` can reach the review journey."""
    hits = reaching(text, JOURNEY_MODULE, module=module, is_package=is_package)
    # The dotted name without its first component also catches a relative submodule import
    # (``from ..synthetic.review_journey import ...``) as text.
    relative = JOURNEY_MODULE.partition(".")[2]
    hits += [m for m in (JOURNEY_MODULE, relative, f"import {JOURNEY_LEAF}") if m in text]
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            last = node.value.rsplit(".", 1)[-1]
            if node.value.startswith(JOURNEY_MODULE) or last == JOURNEY_LEAF:
                hits.append(f"string {node.value!r}")
    return hits


# Relative forms climb from SEEDED_MODULE (``engine.schemas.registry``) to the ``engine`` root.
_UP = "." * len(SEEDED_MODULE.split("."))
_RELATIVE = JOURNEY_MODULE.partition(".")[2]  # the journey below the root: synthetic.review_journey
_PACKAGE_LEAF = JOURNEY_PACKAGE.partition(".")[2]  # synthetic

JOURNEY_IMPORT_FORMS = [
    pytest.param(f"import {JOURNEY_MODULE}", id="import"),
    pytest.param(f"import {JOURNEY_MODULE} as x", id="import-as"),
    pytest.param(f"from {JOURNEY_PACKAGE} import {JOURNEY_LEAF}", id="from-package-import"),
    pytest.param(
        f"from {JOURNEY_PACKAGE} import (\n    {JOURNEY_LEAF} as fixture,\n)",
        id="from-package-import-as",
    ),
    pytest.param(f"from {JOURNEY_MODULE} import load_journey", id="from-module-import"),
    pytest.param(f"from {JOURNEY_MODULE}.source import resolve_pointer", id="from-submodule"),
    pytest.param(f"from ..{_RELATIVE} import load_journey", id="from-relative-submodule"),
    pytest.param(
        f"from ..{_PACKAGE_LEAF} import (\n    {JOURNEY_LEAF} as rj,\n)",
        id="from-relative-package-import-parenthesized",
    ),
    pytest.param(
        f'import importlib\nimportlib.import_module("{JOURNEY_MODULE}")', id="import-module"
    ),
    pytest.param(f'__import__("{JOURNEY_MODULE}")', id="dunder-import"),
    pytest.param(
        f'import importlib\nimportlib.import_module(".{JOURNEY_LEAF}", "{JOURNEY_PACKAGE}")',
        id="import-module-relative",
    ),
    # The guard's text and string-constant checks also catch this form (its literal holds the
    # journey's dotted tail), so this seed alone does not decide the scan's ``__name__`` branch;
    # the direct scan control below does (ADR-092).
    pytest.param(
        f'import importlib\nimportlib.import_module("{_UP}{_RELATIVE}", __name__)',
        id="import-module-relative-to-dunder-name",
    ),
]


@pytest.mark.parametrize("form", JOURNEY_IMPORT_FORMS)
def test_the_import_guard_catches_every_form(form: str) -> None:
    assert review_journey_import_violations(form, module=SEEDED_MODULE), form


PARENTHESIZED_RELATIVE = f"from ..{_PACKAGE_LEAF} import (\n    {JOURNEY_LEAF} as rj,\n)"
NAME_RELATIVE = f'import importlib\nimportlib.import_module("{_UP}{_RELATIVE}", __name__)'


def test_a_parenthesized_relative_import_is_caught_by_the_shared_scan() -> None:
    """Removal-sensitive control: no text marker or string constant names the journey in this
    form, so only the shared scan, resolving the relative module against the importing module,
    reports it (the text-only guard missed it)."""
    assert reaching(PARENTHESIZED_RELATIVE, JOURNEY_MODULE, module=SEEDED_MODULE) == [
        JOURNEY_MODULE
    ]
    markers = (JOURNEY_MODULE, _RELATIVE, f"import {JOURNEY_LEAF}")
    assert [m for m in markers if m in PARENTHESIZED_RELATIVE] == []
    assert not any(isinstance(n, ast.Constant) for n in ast.walk(ast.parse(PARENTHESIZED_RELATIVE)))


def test_a_relative_import_module_against_dunder_name_is_resolved() -> None:
    """Removal-sensitive control of the scan's ``__name__`` package argument: the relative name
    resolves against the importing module's own dotted name (``__package__`` would not reach
    the journey from here)."""
    assert reaching(NAME_RELATIVE, JOURNEY_MODULE, module=SEEDED_MODULE) == [JOURNEY_MODULE]


def test_the_import_guard_allows_unrelated_text() -> None:
    allowed = [
        "from engine.codec import canonical_json",
        '"""The review journey fixture library is test-only (ADR-016)."""',
        f"from {JOURNEY_PACKAGE} import REALM",
        f'import importlib\nimportlib.import_module("{_UP}codec", __name__)',
    ]
    for text in allowed:
        assert review_journey_import_violations(text, module=SEEDED_MODULE) == [], text


def test_the_import_guard_targets_the_review_journey_package() -> None:
    """A vacuous retarget (a name no package has) fails here."""
    assert importlib.import_module(JOURNEY_MODULE) is review_journey
    assert synthetic.__name__ == JOURNEY_PACKAGE
    assert importlib.import_module(SEEDED_MODULE) is registry_module


def test_no_schemas_module_reaches_the_review_journey() -> None:
    modules = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
    assert modules
    for path in modules:
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        is_package = parts[-1] == "__init__"
        name = ".".join([schemas.__name__, *parts[: -1 if is_package else None]])
        text = path.read_text(encoding="utf-8")
        assert review_journey_import_violations(text, module=name, is_package=is_package) == [], (
            path.name
        )
