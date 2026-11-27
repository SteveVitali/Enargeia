"""Scratch-copy removal controls of CODEORG08: each check this ticket adds or touches fails when
its guarded property (or the check itself) is removed in a copy, and the intact copy passes.

Usage: python controls.py <checkout> <scratch dir> > controls.json

The copy holds ``engine/``, ``tests/``, ``docs/`` and ``pyproject.toml``; pytest runs from inside
it (so the copy's ``engine`` is first on ``sys.path``) with the checkout's interpreter. Each
control records the mutated file, the selected tests, the exit status and the copy's
``engine.__file__``.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

CHECKOUT, SCRATCH = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
UP = "tests/engine/use_policy/"
LOAD = UP + "test_record_schema_loading.py"
STRUCT = UP + "test_module_structure.py"
SUPPORT = "tests/architecture/test_support_imports.py"
DR = "tests/architecture/test_dependency_rules.py"
DJ = "tests/architecture/test_django_free_imports.py"
SEALS = "tests/engine/security/test_single_objects.py"
RS = "engine/use_policy/record_schemas.py"
EV = "engine/use_policy/evaluation.py"

# (control, file, old text, new text, tests, expected exit)
CONTROLS = [
    ("intact", None, None, None, [UP, SUPPORT, DR, DJ, SEALS], 0),
    (
        "eager-load-at-import",
        RS,
        "\n__all__ = [",
        "\n_EAGER = _documents()  # seeded\n__all__ = [",
        [LOAD + "::test_importing_the_package_reads_no_resource_and_first_use_reads_it_once"],
        1,
    ),
    (
        "pin-not-checked",
        RS,
        "document = load_pinned_views(raw, RECORD_SCHEMAS_SHA256, RECORD_SCHEMAS_RESOURCE).plain",
        'document = __import__("json").loads(raw)  # seeded',
        [LOAD + "::test_a_changed_byte_is_refused_by_the_pin_before_parsing"],
        1,
    ),
    (
        "not-cached",
        RS,
        "                _loaded = documents",
        "                pass  # seeded",
        [LOAD + "::test_concurrent_first_uses_parse_once"],
        1,
    ),
    (
        "mutable-table",
        "engine/use_policy/vocabulary.py",
        "ACT_DIMENSIONS: Final[Mapping[str, frozenset[str]]] = MappingProxyType(",
        "ACT_DIMENSIONS: Final[Mapping[str, frozenset[str]]] = dict(",
        [STRUCT + "::test_every_public_module_table_is_immutable"],
        1,
    ),
    (
        "registry-entitlement-cycle",
        "engine/use_policy/entitlement.py",
        '\n\n__all__ = ["entitlement_excess"]',
        "\n\ndef _seeded() -> object:\n    from .registry import PolicyRegistry\n\n    return"
        ' PolicyRegistry\n\n\n__all__ = ["entitlement_excess"]',
        [STRUCT + "::test_the_module_graph_has_no_cycle"],
        1,
    ),
    (
        "second-seal-binding",
        EV,
        "    _seal,\n",
        "    _SEALED,\n    _seal,\n",
        [STRUCT + "::test_the_seal_is_one_object_bound_only_by_the_gate"],
        1,
    ),
    (
        "unescaped-ref-walker",
        RS,
        "        node = resolve_pointer(document, fragment)",
        "        node = document\n"
        "        for part in fragment.strip('/').split('/') if fragment.strip('/') else ():\n"
        "            node = node[part]",
        [LOAD + "::test_an_escaped_token_resolves_through_the_codec_pointer"],
        1,
    ),
    (
        "fixtures-only-area-rule-off",
        SUPPORT,
        'FIXTURES_ONLY_AREAS = ("tests/engine/use_policy/",)',
        "FIXTURES_ONLY_AREAS: tuple[str, ...] = ()",
        [SUPPORT + "::test_a_fixtures_only_area_reports_every_conftest_or_test_module_import"],
        1,
    ),
    (
        "world-not-a-moved-name",
        SUPPORT,
        '        "World",\n        "Available",\n',
        "",
        [SUPPORT + "::test_each_seeded_support_import_is_reported"],
        1,
    ),
    (
        "internal-subpackage-advice-names-the-subpackage",
        DR,
        "import from {public_seam(package)})",
        "import from {package})",
        [DR + "::test_each_rule_reports_its_seeded_violation"],
        1,
    ),
    (
        "seeded-leak-left-bound",
        SEALS,
        '        vars(engine).pop("seeded_seal_leak", None)\n',
        "",
        [SEALS + "::test_a_seeded_binding_in_a_module_nobody_imported_is_reported"],
        1,
    ),
    (
        "evaluator-loads-django",
        EV,
        "from engine.codec import NativeRef\n",
        "import django.conf  # seeded\nfrom engine.codec import NativeRef\n",
        [DJ],
        1,
    ),
    (
        "evaluator-imports-security",
        EV,
        "from engine.codec import NativeRef\n",
        "from engine.codec import NativeRef\nfrom engine.security import evaluate  # seeded\n",
        [DR + "::test_engine_imports_follow_the_layer_rules"],
        1,
    ),
    (
        "lifecycle-walk-stops-early",
        UP + "test_evaluation.py",
        "    for frm, to, actor, role, reviewer in LIFECYCLE_PATH:",
        "    for frm, to, actor, role, reviewer in LIFECYCLE_PATH[:-1]:",
        [UP + "test_evaluation.py::test_lifecycle_stage_gates_acts_but_never_grants"],
        1,
    ),
    (
        "fixture-resource-not-synthetic",
        "tests/support/use_policy.py",
        '"host": "synthetic.example",',
        '"host": "toronto.example",',
        [UP + "test_gate.py::test_fixture_resources_are_unrelated_to_toronto"],
        1,
    ),
    (
        "unknown-owner-not-recorded",
        "tests/support/use_policy.py",
        'def unknown(owner: str = "operator")',
        'def unknown(owner: str = "assessor")',
        [UP + "test_registry.py::test_unknown_owner_known_value_is_valid_scope"],
        1,
    ),
]


def fresh_copy() -> Path:
    copy = SCRATCH / "ctrl"
    shutil.rmtree(copy, ignore_errors=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "node_modules")
    for name in ("engine", "tests", "docs"):
        shutil.copytree(CHECKOUT / name, copy / name, ignore=ignore)
    shutil.copy2(CHECKOUT / "pyproject.toml", copy / "pyproject.toml")
    return copy


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text("utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path}: expected exactly one {old!r}")
    path.write_text(text.replace(old, new), "utf-8")


results = []
for control, target, old, new, tests, expected in CONTROLS:
    copy = fresh_copy()
    if target is not None:
        assert old is not None and new is not None
        replace(copy / target, old, new)
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=copy,
        capture_output=True,
        text=True,
        check=False,
    )
    where = subprocess.run(
        [sys.executable, "-c", "import engine; print(engine.__file__)"],
        cwd=copy,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    summary = [line for line in done.stdout.splitlines() if " passed" in line or " failed" in line]
    results.append(
        {
            "control": control,
            "mutation": target,
            "tests": tests,
            "exit": done.returncode,
            "summary": summary[-1:],
            "engine": where,
            "as_expected": done.returncode == expected
            and where == str(copy / "engine/__init__.py"),
        }
    )
shutil.rmtree(SCRATCH / "ctrl", ignore_errors=True)
print(
    json.dumps(
        {"controls": results, "all_as_expected": all(r["as_expected"] for r in results)}, indent=1
    )
)
