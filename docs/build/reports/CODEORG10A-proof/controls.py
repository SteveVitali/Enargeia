# ruff: noqa: E501 -- control table rows quote exact source lines
"""CODEORG10A removal/mutation controls on an isolated copy (tree path fixed).

Each control applies one edit to the copy, runs the listed tests from inside the copy (the copy
first on sys.path; engine.__file__ recorded) and must turn them from passing to failing.
"""

import json
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/codeorg10a-scratch/controls/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg10a/.venv/bin/python"
DEP = "tests/architecture/test_dependency_rules.py"
OWN = "tests/engine/data/data00f1/test_ownership.py"
SCON = "tests/engine/schemas/test_consumers.py"
SE1 = "tests/engine/schemas/test_e1_repairs.py"
CLO = "tests/engine/synthetic/review_journey/test_closure.py"
CCON = "tests/engine/synthetic/contract_cases/test_consumers.py"
CONTROLS = [
    # --- the closure (synthetic-import) guard of the dependency rules ---------------------
    ("dep-seeded-production-import", "engine/use_policy/vocabulary.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nfrom engine.synthetic.review_journey import load_journey\n",
     [f"{DEP}::test_production_never_imports_the_synthetic_fixture_realm"]),
    ("dep-seeded-exception-row-second-importer", DEP,
     "SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = ()",
     'SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = (\n    SyntheticImportException("engine.use_policy.gate", "engine.synthetic.corpus", frozenset({"GenerationInputs"}), "ADR-070, ADR-071"),\n    SyntheticImportException("engine.use_policy.vocabulary", "engine.synthetic.corpus", frozenset({"GenerationInputs"}), "ADR-070, ADR-071"),\n)',
     [f"{DEP}::test_the_exception_table_equals_the_module_map_rows_that_record_an_importer"]),
    ("dep-seeded-exception-row-extra-name", DEP,
     "SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = ()",
     'SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = (\n    SyntheticImportException("engine.use_policy.gate", "engine.synthetic.corpus", frozenset({"build_corpus"}), "ADR-070, ADR-071"),\n)',
     [f"{DEP}::test_the_exception_table_equals_the_module_map_rows_that_record_an_importer"]),
    ("dep-synthetic-rule-off", DEP,
     "        if not is_synthetic(found.target, tree.layers):\n            continue\n        row = rows.get(found.importer)",
     "        if True:\n            continue\n        row = rows.get(found.importer)",
     [f"{DEP}::test_each_rule_reports_its_seeded_violation"]),
    ("dep-known-edge-may-cover-synthetic", DEP,
     "        if is_synthetic(edge.target, tree.layers):\n            problems.append(",
     "        if False:\n            problems.append(",
     [f"{DEP}::test_each_rule_reports_its_seeded_violation[known-edge-cannot-cover-a-synthetic-import]"]),
    ("dep-synthetic-layer-unmapped", DEP,
     '        "engine.synthetic": "synthetic",\n', "",
     [f"{DEP}::test_engine_imports_follow_the_layer_rules"]),
    ("dep-removed-edge-recurrence-off", DEP,
     "            if (found.importer, target) in removed:",
     "            if False:",
     [f"{DEP}::test_a_seeded_removed_edge_is_reported"]),
    ("dep-removed-edge-recurs-live", "engine/data/data00f0/__init__.py",
     None, "from .adapter import run_c202_adapter\n",
     [f"{DEP}::test_no_removed_edge_of_the_plan_recurs"]),
    # --- deliverable 6: data00f1 ownership guard ------------------------------------------
    ("own-journey-entry-dropped", OWN, "    review_journey.__name__,\n", "",
     [f"{OWN}::test_a_seeded_review_journey_import_is_a_second_owner"]),
    ("own-vacuous-retarget", OWN, "    review_journey.__name__,\n", '    "engine.REMOVED",\n',
     [f"{OWN}::test_every_forbidden_import_names_an_importable_module"]),
    ("own-package-submodule-branch-schemas-only", OWN,
     "    for package in (schemas, synthetic)", "    for package in (schemas,)",
     [f"{OWN}::test_a_seeded_review_journey_import_is_a_second_owner[journey-via-package]"]),
    ("own-seeded-import-in-corpus", "engine/data/data00f1/corpus.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nfrom engine.synthetic import review_journey\n",
     [f"{OWN}::test_no_second_owner_is_imported"]),
    # --- deliverable 6: schemas consumers guard -------------------------------------------
    ("scon-seeded-import-in-schemas", "engine/schemas/shape.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nfrom engine.synthetic import REALM as _SEEDED\n",
     [f"{SCON}::test_no_schemas_module_imports_the_synthetic_fixture_realm"]),
    ("scon-seeded-import-in-a-nested-schemas-module", "engine/schemas/nested/__init__.py",
     None, "from ...synthetic import review_journey\n",
     [f"{SCON}::test_no_schemas_module_imports_the_synthetic_fixture_realm"]),
    ("scon-vacuous-retarget", SCON,
     'SYNTHETIC = review_journey.__name__.rpartition(".")[0]', 'SYNTHETIC = "engine.REMOVED"',
     [f"{SCON}::test_the_realm_target_is_a_real_package"]),
    # --- deliverable 6: the schemas E1 import guard ---------------------------------------
    ("se1-seeded-import-in-schemas", "engine/schemas/shape.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nimport importlib\n_J = importlib.import_module('engine.synthetic.review_journey')\n",
     [f"{SE1}::test_no_schemas_module_reaches_the_review_journey"]),
    ("se1-vacuous-retarget", SE1,
     "JOURNEY_MODULE = review_journey.__name__", 'JOURNEY_MODULE = "engine.synthetic.REMOVED"',
     [f"{SE1}::test_the_import_guard_targets_the_review_journey_package"]),
    ("se1-string-constant-branch-off", SE1,
     "            if node.value.startswith(JOURNEY_MODULE) or last == JOURNEY_LEAF:",
     "            if False:",
     [f"{SE1}::test_the_import_guard_catches_every_form"]),
    ("se1-relative-submodule-marker-dropped", SE1,
     "    markers = (JOURNEY_MODULE, relative, f\"import {JOURNEY_LEAF}\")",
     "    markers = (JOURNEY_MODULE, f\"import {JOURNEY_LEAF}\")",
     [f"{SE1}::test_the_import_guard_catches_every_form[from relative submodule]"]),
    ("imports-fromlist-ignored", "tests/support/imports.py",
     "            if isinstance(fromlist, ast.List | ast.Tuple):",
     "            if False:",
     [f"{CLO}::test_a_seeded_production_import_of_the_journey_is_reported[fromlist]"]),
    ("imports-constant-name-ignored", "tests/support/imports.py",
     "            found.add(node.value)\n        elif isinstance(node, ast.Call) and node.args:",
     "            pass\n        elif isinstance(node, ast.Call) and node.args:",
     [f"{CLO}::test_a_seeded_production_import_of_the_journey_is_reported[name-held-in-a-constant]"]),
    # --- the review-journey closure guard -------------------------------------------------
    ("clo-seeded-production-import", "engine/use_policy/scope_rules.py",
     "from __future__ import annotations\n",
     "from __future__ import annotations\nfrom ..synthetic import review_journey as _j\n",
     [f"{CLO}::test_no_production_engine_module_imports_the_test_only_library"]),
    ("clo-vacuous-retarget", CLO, "JOURNEY = review_journey.__name__", 'JOURNEY = "engine.REMOVED"',
     [f"{CLO}::test_the_guard_target_is_the_review_journey_package"]),
    ("clo-walk-not-recursive", CLO, '    for path in sorted(root.rglob("*.py")):', '    for path in sorted(root.glob("*.py")):',
     [f"{CLO}::test_no_production_engine_module_imports_the_test_only_library"]),
    # --- the contract cases never import the review journey -------------------------------
    ("ccon-seeded-import", "engine/synthetic/contract_cases/conformance.py",
     "from engine.synthetic import REALM\n",
     "from engine.synthetic import REALM\nfrom engine.synthetic.review_journey import load_journey as _seeded\n",
     [f"{CCON}::test_the_package_never_imports_the_review_journey"]),
    # --- the shared import scan -----------------------------------------------------------
    ("imports-relative-unresolved", "tests/support/imports.py",
     "                base = _relative(module, is_package, node.level, node.module)",
     "                base = node.module or \"\"",
     [f"{CLO}::test_a_seeded_production_import_of_the_journey_is_reported[relative]"]),
    ("imports-dynamic-ignored", "tests/support/imports.py",
     "            found.add(name)\n            fromlist =",
     "            fromlist =",
     [f"{CLO}::test_a_seeded_production_import_of_the_journey_is_reported[relative-import-module]"]),
    ("imports-from-submodule-not-added", "tests/support/imports.py",
     '            found.update(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")\n', "",
     [f"{CLO}::test_a_seeded_production_import_of_the_journey_is_reported[from-package]"]),
    # --- checkout adoption, the inline-binding walk, the patch target ---------------------
    ("journey-counts-parents", "engine/synthetic/review_journey/source.py",
     "((repository_root() if root is None else root) / source.path)",
     "((Path(__file__).resolve().parents[3] if root is None else root) / source.path)",
     ["tests/engine/synthetic/test_checkout.py"]),
    ("inline-binding-pointer-unescaped", "engine/synthetic/review_journey/integrity.py",
     '    return "".join(f"/{escape(str(key))}" for key in keys)',
     '    return "".join(f"/{key}" for key in keys)',
     ["tests/engine/synthetic/review_journey/test_integrity.py::test_inline_binding_pointers_escape_their_tokens"]),
    ("patch-target-copy-bound-at-import", "engine/synthetic/contract_cases/conformance.py",
     "    own_row = copy.deepcopy(row)", "    own_row = _DEEPCOPY(row)",
     ["tests/engine/synthetic/contract_cases/test_repair01c_final_recheck.py::test_a_row_changed_between_the_check_and_the_copy_is_reported"]),
]
EXTRA = {
    # the patch-target control binds deepcopy at import, so monkeypatching ``copy`` no longer intercepts
    "patch-target-copy-bound-at-import": ("engine/synthetic/contract_cases/conformance.py", "import copy\n", "import copy\n_DEEPCOPY = copy.deepcopy\n"),
}


def run(tests):
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE), "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
        capture_output=True,
        text=True,
    )
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


ident = subprocess.run(
    [PY, "-c", "import engine;print(engine.__file__)"],
    cwd=TREE,
    env={"PYTHONPATH": str(TREE)},
    capture_output=True,
    text=True,
).stdout.strip()
assert ident == str(TREE / "engine/__init__.py"), ident
only = set(sys.argv[2:])
results = {"engine_file": ident, "controls": []}
for cid, rel, old, new, tests in CONTROLS:
    if only and cid not in only:
        continue
    path = TREE / rel
    created = old is None
    pristine = None if created else path.read_text()
    if not created:
        assert pristine.count(old) == 1, (cid, pristine.count(old))
    base_code, base_line = run(tests)
    extra = EXTRA.get(cid)
    extra_pristine = None
    try:
        if created:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new)
        else:
            path.write_text(pristine.replace(old, new))
        if extra:
            epath = TREE / extra[0]
            extra_pristine = epath.read_text()
            epath.write_text(extra_pristine.replace(extra[1], extra[2], 1))
        code, line = run(tests)
    finally:
        if created:
            path.unlink()
            path.parent.rmdir()
        else:
            path.write_text(pristine)
        if extra and extra_pristine is not None:
            (TREE / extra[0]).write_text(extra_pristine)
    ok = base_code == 0 and code != 0
    results["controls"].append(
        {"id": cid, "file": rel, "tests": tests, "intact": base_line, "mutated": line, "decisive": ok}
    )
    print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line, flush=True)
with open(sys.argv[1], "w") as handle:
    json.dump(results, handle, indent=1)
print(ident, sum(c["decisive"] for c in results["controls"]), "/", len(results["controls"]))
