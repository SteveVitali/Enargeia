# ruff: noqa: E501 -- control table rows quote exact source lines
"""CODEORG10B removal/mutation controls on an isolated copy (tree path fixed).

Each control applies its edits to the copy, runs the listed tests from inside the copy (the copy
first on sys.path; engine.__file__ recorded) and must turn them from passing to failing. Usage:
python controls.py <out.json> [control ids...]
"""

import json
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/scratch-10b/controls/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg10b/.venv/bin/python"
C = "engine/synthetic/corpus"
T = "tests/engine/synthetic/corpus"
OWN = f"{T}/test_ownership.py"
CHK = "tests/engine/synthetic/test_checkout.py"
DEP = "tests/architecture/test_dependency_rules.py"
FUT = "from __future__ import annotations\n"
CONTROLS = [
    # --- the corpus ownership guard (shared import scan, recursive walk) -------------------
    ("own-seeded-absolute-import", [(f"{C}/factory.py", FUT, FUT + "from engine.synthetic import review_journey\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-seeded-relative-import", [(f"{C}/references.py", FUT, FUT + "from ..review_journey import load_journey\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-seeded-import-module", [(f"{C}/specs.py", FUT, FUT + "import importlib\n_J = importlib.import_module('engine.synthetic.review_journey')\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-seeded-fromlist", [(f"{C}/sources.py", FUT, FUT + "_S = __import__('engine.schemas', fromlist=['validator'])\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-seeded-constant-name", [(f"{C}/generation_inputs.py", FUT, FUT + "_NAME = 'engine.schemas.registry'\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-seeded-nested-subpackage", [(f"{C}/nested/__init__.py", None, "from ....schemas import validator\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    ("own-journey-entry-dropped", [(OWN, "    review_journey.__name__,\n", "")],
     [f"{OWN}::test_a_seeded_review_journey_import_is_reported"]),
    ("own-vacuous-retarget", [(OWN, "    review_journey.__name__,\n", '    "engine.REMOVED",\n')],
     [f"{OWN}::test_every_forbidden_import_names_an_importable_module"]),
    ("own-schemas-internals-dropped", [(OWN, '    *(f"{schemas.__name__}.{name}" for name in sorted(SCHEMAS_SUBMODULES)),\n', "")],
     [f"{OWN}::test_a_seeded_second_registry_or_validator_import_is_reported"]),
    ("own-walk-not-recursive", [(OWN, '    for path in sorted(root.rglob("*.py")):', '    for path in sorted(root.glob("*.py")):')],
     [f"{OWN}::test_a_seeded_import_in_a_nested_subpackage_is_reported"]),
    ("own-relative-forms-unresolved", [(OWN, "            for name in reaching(text, target, module=module, is_package=is_package)", "            for name in reaching(text, target)")],
     [f"{OWN}::test_a_seeded_review_journey_import_is_reported"]),
    ("imports-dunder-package-unresolved", [("tests/support/imports.py", '        if node.id == "__package__":', '        if node.id == "__never__":')],
     [f"{OWN}::test_a_seeded_review_journey_import_is_reported[relative-import-module-dunder-package]", f"{OWN}::test_a_seeded_second_registry_or_validator_import_is_reported[relative-import-module-dunder-package]"]),
    ("own-seeded-dunder-package-import", [(f"{C}/factory.py", FUT, FUT + "import importlib\n_J = importlib.import_module('..review_journey', __package__)\n")],
     [f"{OWN}::test_no_second_owner_is_imported"]),
    # --- the five exception names are real public names of the corpus ----------------------
    ("dep-exception-name-renamed-in-corpus", [(f"{C}/__init__.py", '    "resolve_historical_scope_vector",\n]', '    "resolve_historical_scope_vector_renamed",\n]')],
     [f"{DEP}::test_the_exception_names_are_public_names_of_the_corpus"]),
    # --- checkout-only reads through engine.checkout ------------------------------------
    ("chk-corpus-counts-parents", [(f"{C}/sources.py", "        return ((repository_root() if root is None else root) / document.path).read_bytes()", "        return ((Path(__file__).resolve().parents[3] if root is None else root) / document.path).read_bytes()")],
     [f"{CHK}::test_the_corpus_reads_through_the_checkout_locator", f"{CHK}::test_no_synthetic_module_counts_parent_directories"]),
    ("chk-missing-checkout-not-a-source-path-refusal", [(f"{C}/sources.py", "    except OSError as exc:  # CheckoutNotFoundError is a FileNotFoundError", "    except PermissionError as exc:")],
     [f"{CHK}::test_a_missing_checkout_refuses_the_corpus_and_generation_inputs"]),
    # --- the deliberate output change: the reason names the current registry ----------------
    ("reason-text-reverted", [(f"{C}/specs.py", '    "declared type D201 EffectAllocationManifest ({}) is not registered in schema_registry "\n    "(engine.schemas selects no such schema); not validated, never substituted (D-DATA00F1-2)"', '    "declared type D201 EffectAllocationManifest ({}) is not registered in f0_registry (DATA00F0 "\n    "selected no such schema); not validated, never substituted (D-DATA00F1-2)"')],
     [f"{T}/test_corpus.py::test_an_unregistered_declared_schema_is_recorded_with_its_current_owner"]),
    # --- the corpus inventory oracle uses the one ordered-inventory comparison ----------------
    ("inventory-diff-order-off", [(f"{C}/factory.py", "    if not problems and diff.first_difference is not None:", "    if False:")],
     [f"{T}/test_adverse.py", f"{T}/test_second_audit.py"]),
    # --- the dependency rules still forbid any production import of the corpus --------------
    ("dep-seeded-production-import-of-the-corpus", [("engine/use_policy/vocabulary.py", FUT, FUT + "from engine.synthetic.corpus import build_corpus\n")],
     [f"{DEP}::test_production_never_imports_the_synthetic_fixture_realm"]),
    ("dep-seeded-production-import-of-an-exception-name", [("engine/use_policy/vocabulary.py", FUT, FUT + "from engine.synthetic.corpus import prepare_generation_inputs\n")],
     [f"{DEP}::test_production_never_imports_the_synthetic_fixture_realm"]),
    # --- each patch target still intercepts (bind the name so the patch cannot reach it) -----
    ("patch-factory-SOURCE_DOCUMENTS", [(f"{C}/factory.py", "    for document in SOURCE_DOCUMENTS:\n", "    for document in _sources.SOURCE_DOCUMENTS:\n")],
     [f"{T}/test_adverse.py"]),
    ("patch-factory-EXPECTED_UNRESOLVED", [(f"{C}/factory.py", "        pinned = EXPECTED_UNRESOLVED.get(resolution.at)", "        pinned = _PINNED.get(resolution.at)"), (f"{C}/factory.py", "\n\nclass FixtureFactoryRefusal(", "\n_PINNED = EXPECTED_UNRESOLVED\n\n\nclass FixtureFactoryRefusal(")],
     [f"{T}/test_adverse.py::test_the_pinned_unresolved_set_is_an_exact_oracle"]),
    ("patch-factory-SCHEMA_DOCUMENTS", [(f"{C}/factory.py", "    document = next((d for d in SCHEMA_DOCUMENTS if d.uri == uri), None)", "    document = next((d for d in _DOCS if d.uri == uri), None)"), (f"{C}/factory.py", "\n\nclass FixtureFactoryRefusal(", "\n_DOCS = SCHEMA_DOCUMENTS\n\n\nclass FixtureFactoryRefusal(")],
     [f"{T}/test_adverse.py::test_a_schema_document_at_another_digest_is_refused"]),
    ("patch-references-verify_fixture_identity", [(f"{C}/references.py", "            verify_fixture_identity(identity, body)\n", "            _VERIFY(identity, body)\n"), (f"{C}/references.py", "\n\nclass ResolutionStatus(", "\n_VERIFY = verify_fixture_identity\n\n\nclass ResolutionStatus(")],
     [f"{T}/test_adverse.py::test_c202_identities_go_only_through_fund02"]),
    ("patch-generation-inputs-_own_resolver", [(f"{C}/generation_inputs.py", "        resolver = _own_resolver(corpus, documents)\n", "        resolver = ReferenceResolver(documents, corpus.resolver.c202_locator)\n")],
     [f"{T}/test_a3.py::test_a_missing_current_body_fails_preparation", f"{T}/test_second_audit.py::test_each_receipt_resolves_to_its_own_body"]),
    ("patch-generation-inputs-CONSUMED_FIELDS", [(f"{C}/generation_inputs.py", "    for name, selector in CONSUMED_FIELDS:\n        try:\n            fields[name]", "    for name, selector in _FIELDS:\n        try:\n            fields[name]"), (f"{C}/generation_inputs.py", '\nHISTORICAL_SELECTOR: Final = "/body/scope_vector"\n', '\n_FIELDS = CONSUMED_FIELDS\nHISTORICAL_SELECTOR: Final = "/body/scope_vector"\n')],
     [f"{T}/test_a3.py"]),
    ("patch-generation-inputs-A3_BINDING", [(f"{C}/generation_inputs.py", "        binding = load(A3_BINDING, raw).plain", "        binding = load(_BINDING, raw).plain"), (f"{C}/generation_inputs.py", '\nOPERATION: Final = "arch_c04_4"\n', '\n_BINDING = A3_BINDING\nOPERATION: Final = "arch_c04_4"\n')],
     [f"{T}/test_a3.py", f"{T}/test_second_audit.py"]),
    ("patch-generation-inputs-_pinned_documents", [(f"{C}/generation_inputs.py", "    documents = _pinned_documents()\n    wrapper = _committed_wrapper(record, documents)", "    documents = _PINNED()\n    wrapper = _committed_wrapper(record, documents)"), (f"{C}/generation_inputs.py", "\n\ndef _committed_wrapper(", "\n\n_PINNED = _pinned_documents\n\n\ndef _committed_wrapper(")],
     [f"{T}/test_second_audit.py"]),
]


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
for cid, edits, tests in CONTROLS:
    if only and cid not in only:
        continue
    base_code, base_line = run(tests)
    saved: dict[Path, str | None] = {}
    try:
        for rel, old, new in edits:
            path = TREE / rel
            if path not in saved:
                saved[path] = path.read_text() if path.exists() else None
            if old is None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(new)
            else:
                text = path.read_text()
                assert text.count(old) == 1, (cid, rel, text.count(old))
                path.write_text(text.replace(old, new))
        code, line = run(tests)
    finally:
        for path, text in saved.items():
            if text is None:
                path.unlink()
                if not any(path.parent.iterdir()):
                    path.parent.rmdir()
            else:
                path.write_text(text)
    ok = base_code == 0 and code != 0
    results["controls"].append(
        {"id": cid, "files": sorted({e[0] for e in edits}), "tests": tests, "intact": base_line, "mutated": line, "decisive": ok}
    )
    print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line, flush=True)
with open(sys.argv[1], "w") as handle:
    json.dump(results, handle, indent=1)
print(ident, sum(c["decisive"] for c in results["controls"]), "/", len(results["controls"]))
