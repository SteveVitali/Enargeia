# ruff: noqa: E501 -- control table rows quote exact source text
"""CODEORG11B removal/mutation controls on an isolated copy (tree path fixed).

Each control edits the copy, runs the listed tests from inside the copy (the copy first on
sys.path; engine.__file__ recorded) and must turn them from passing to failing. Two kinds:
``EDITS`` (exact text replacements) and ``PATCH_TARGETS``: every ``setattr(<target>, "<name>"``
inside the named test function, or in the named conftest fixture, is redirected to a throwaway
``SimpleNamespace`` so the patch cannot reach the module; a test that still passed would not
depend on its patch intercepting. Usage: python controls.py <out.json> [control ids...]
"""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/codeorg11b-scratch/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg11b/.venv/bin/python"
SYN = "tests/engine/synthetic"
C, K = f"{SYN}/contract_cases", f"{SYN}/corpus"
ARCH = "tests/architecture/test_support_imports.py"
GI = f"{K}/test_generation_inputs.py"

EDITS = [
    (
        "fixtures-only-synthetic-area-dropped",
        [(ARCH, '    "tests/engine/synthetic/",\n', "")],
        [
            f"{ARCH}::test_the_synthetic_tests_are_a_fixtures_only_area[corpus-a-type-from-the-conftest]"
        ],
    ),
    (
        "seeded-conftest-import-in-a-synthetic-test",
        [
            (
                f"{K}/test_inventory.py",
                "from __future__ import annotations\n",
                "from __future__ import annotations\n\nfrom .conftest import Rebuild  # noqa: F401\n",
            )
        ],
        [f"{ARCH}::test_no_test_imports_moved_support_from_a_conftest_or_a_test_module"],
    ),
    (
        "seeded-test-module-import-in-a-synthetic-test",
        [
            (
                f"{C}/test_report_passing.py",
                "from __future__ import annotations\n",
                "from __future__ import annotations\n\nfrom .test_conformance import NEGATIVE_LOCATIONS  # noqa: F401\n",
            )
        ],
        [f"{ARCH}::test_no_test_imports_moved_support_from_a_conftest_or_a_test_module"],
    ),
    (
        "output-text-reverted",
        [
            (
                "engine/synthetic/corpus/generation_inputs.py",
                '"not a sealed schema-validated build"',
                '"not a sealed f0-validated build"',
            )
        ],
        [
            f"{K}/test_corpus_seal.py::test_an_unsealed_corpus_without_problems_is_named_not_schema_validated"
        ],
    ),
    (
        "field-rename-reverted",
        [("engine/synthetic/contract_cases/conformance.py", "schema_validated", "f0_validated")],
        [f"{C}/test_report_passing.py::test_the_validator_record_is_named_schema_validated"],
    ),
    (
        # The read-ahead patch does not change the outcome (the test passes either way), so its
        # interception is shown by making the patched Popen fail: only a reached patch fails it.
        "patch-subprocess-popen-intercepts",
        [
            (
                f"{C}/test_non_json_rows.py",
                "        process = popen(*args, **kwargs)\n",
                "        raise RuntimeError('the patched Popen was reached')\n",
            )
        ],
        [f"{C}/test_non_json_rows.py::test_shared_row_writer_can_finish_before_parent_reads"],
    ),
    (
        # A never-called spy: redirecting it cannot fail the test, so its interception is shown
        # by seeding the violation it guards (preparation reading the corpus's own resolver).
        "patch-corpus-resolver-intercepts",
        [
            (
                "engine/synthetic/corpus/generation_inputs.py",
                "        resolver = _own_resolver(corpus, documents)\n",
                "        resolver = corpus.resolver\n",
            )
        ],
        [f"{GI}::test_preparation_never_uses_the_corpus_resolver"],
    ),
    (
        "realm-literal-changed",
        [("engine/synthetic/__init__.py", '"synthetic-fixture"', '"synthetic-fixture-2"')],
        [f"{C}/test_conformance.py::test_the_qualification_withholds_runtime_claims"],
    ),
]

# (control id, file, enclosing function or fixture, tests to run)
PATCH_TARGETS = [
    (
        "patch-conformance-copy",
        f"{C}/test_case_forgery.py",
        "test_a_row_changed_between_the_check_and_the_copy_is_reported",
        None,
    ),
    (
        "patch-verify-fixture-identity",
        f"{K}/test_c202_resolution.py",
        "test_c202_identities_go_only_through_the_codec",
        None,
    ),
    (
        "patch-own-resolver-holding",
        GI,
        "test_a_body_under_the_missing_identity_would_be_refused_not_used",
        None,
    ),
    ("patch-own-resolver-missing-body", GI, "test_a_missing_current_body_fails_preparation", None),
    ("patch-own-resolver-swapped", GI, "test_each_receipt_resolves_to_its_own_body", None),
    ("patch-consumed-fields", GI, "test_a_missing_current_field_fails_preparation", None),
    ("patch-pinned-documents", GI, "test_preparation_checks_the_pinned_node_hash", None),
    ("patch-passed-forced", GI, "test_preparation_rereads_the_committed_wrapper", None),
    (
        "patch-passed-forced-reordered",
        GI,
        "test_preparation_refuses_a_member_reordered_wrapper",
        None,
    ),
    (
        "patch-passed-forced-digest",
        GI,
        "test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked",
        None,
    ),
    (
        "patch-expected-unresolved",
        f"{K}/test_reference_resolution.py",
        "test_the_pinned_unresolved_set_is_an_exact_oracle",
        None,
    ),
    (
        "patch-schema-documents",
        f"{K}/test_record_schemas.py",
        "test_a_schema_document_at_another_digest_is_refused",
        None,
    ),
    (
        "patch-rebuild-source-documents",
        f"{K}/conftest.py",
        "rebuild_corpus",
        [
            f"{K}/test_record_identity.py::test_a_changed_wrapper_digest_is_refused",
            f"{K}/test_reference_resolution.py::test_a_wrong_reference_is_reported",
        ],
    ),
    (
        "patch-altered-binding",
        f"{K}/conftest.py",
        "altered_binding",
        [
            f"{GI}::test_wrapper_digest_is_checked_before_mapping",
            f"{GI}::test_each_candidate_equality_is_decisive[first-equality]",
        ],
    ),
]


def redirect(text: str, function: str) -> str:
    """Redirect every setattr target inside ``function`` to a throwaway namespace."""
    node = next(
        n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == function
    )
    lines = text.splitlines(keepends=True)
    segment = "".join(lines[node.lineno - 1 : node.end_lineno])
    pattern = re.compile(r'setattr\(\s*([\w.]+)\s*,\s*"(\w+)"')
    changed, count = pattern.subn(
        lambda m: f'setattr(__import__("types").SimpleNamespace({m.group(2)}=None), "{m.group(2)}"',
        segment,
    )
    assert count, function
    return "".join(lines[: node.lineno - 1]) + changed + "".join(lines[node.end_lineno :])


def run(tests: list[str]) -> tuple[int, str]:
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", *tests],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE), "PATH": "/usr/bin:/bin", "HOME": "/tmp"},
        capture_output=True,
        text=True,
    )
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


def main() -> None:
    ident = subprocess.run(
        [PY, "-c", "import engine;print(engine.__file__)"],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE)},
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert ident == str(TREE / "engine/__init__.py"), ident
    only = set(sys.argv[2:])
    controls = [(cid, edits, tests) for cid, edits, tests in EDITS]
    for cid, path, function, tests in PATCH_TARGETS:
        controls.append((cid, [(path, None, function)], tests or [f"{path}::{function}"]))
    results = {"engine_file": ident, "controls": []}
    for cid, edits, tests in controls:
        if only and cid not in only:
            continue
        base_code, base_line = run(tests)
        saved: dict[Path, str] = {}
        try:
            for rel, old, new in edits:
                path = TREE / rel
                saved.setdefault(path, path.read_text())
                text = path.read_text()
                if old is None:
                    text = redirect(text, new)
                else:
                    assert old in text, (cid, rel)
                    text = text.replace(old, new)
                path.write_text(text)
            code, line = run(tests)
        finally:
            for path, text in saved.items():
                path.write_text(text)
        ok = base_code == 0 and code != 0
        results["controls"].append(
            {
                "id": cid,
                "files": sorted({e[0] for e in edits}),
                "tests": tests,
                "intact": base_line,
                "mutated": line,
                "decisive": ok,
            }
        )
        print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line, flush=True)
    with open(sys.argv[1], "w") as handle:
        json.dump(results, handle, indent=1)
    print(ident, sum(c["decisive"] for c in results["controls"]), "/", len(results["controls"]))


if __name__ == "__main__":
    main()
