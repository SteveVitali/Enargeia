# ruff: noqa: E501 -- control table rows quote exact source lines
"""Removal/mutation controls on an isolated copy (run from anywhere; tree path fixed)."""

import json
import subprocess
import sys
from pathlib import Path

TREE = Path("/Users/stevenvitali/Enargeia-wt/codeorg09-scratch/controls/tree")
PY = "/Users/stevenvitali/Enargeia-wt/codeorg09/.venv/bin/python"
D201 = "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13"
CONTROLS = [
    (
        "checkout-marker-ignored",
        "engine/checkout.py",
        '    return isinstance(project, dict) and project.get("name") == CHECKOUT_PROJECT',
        "    return True",
        ["tests/engine/schemas/test_checkout.py"],
    ),
    (
        "checkout-searches-ancestors",
        "engine/checkout.py",
        "    root = package.parent\n",
        "    root = next((p for p in package.parents if _declares_project(p / _MARKER)), package.parent)\n",
        ["tests/engine/schemas/test_checkout.py"],
    ),
    (
        "documents-count-parents",
        "engine/schemas/documents.py",
        "(repository_root() if root is None else root)",
        "(Path(__file__).resolve().parents[2] if root is None else root)",
        ["tests/engine/schemas/test_checkout.py"],
    ),
    (
        "ownership-guard-not-narrowed",
        "tests/engine/data/data00f1/test_ownership.py",
        'f"{schemas.__name__}."',
        '"engine.data.data00j0"',
        ["tests/engine/data/data00f1/test_ownership.py"],
    ),
    (
        "ownership-root-submodule-branch-off",
        "tests/engine/data/data00f1/test_ownership.py",
        "if alias.name in SCHEMAS_SUBMODULES",
        "if False",
        ["tests/engine/data/data00f1/test_ownership.py"],
    ),
    (
        "ownership-forbids-the-root",
        "tests/engine/data/data00f1/test_ownership.py",
        'f"{schemas.__name__}."',
        'f"{schemas.__name__}"',
        ["tests/engine/data/data00f1/test_ownership.py"],
    ),
    (
        "d201-digest-literal-repeated",
        "engine/database/storage/artifacts.py",
        'D201_CONTRACTS_SCHEMA_ID = "urn:enargeia:phase2:D201:contracts:1"',
        f'D201_CONTRACTS_SCHEMA_ID = "urn:enargeia:phase2:D201:contracts:1"\n_LOCAL_PIN = "{D201}"',
        ["tests/engine/schemas/test_sources.py"],
    ),
    (
        "d201-path-redefined-in-storage",
        "engine/database/storage/artifacts.py",
        'D201_CONTRACTS_SCHEMA_ID = "urn:enargeia:phase2:D201:contracts:1"',
        'D201_CONTRACTS_SCHEMA_ID = "urn:enargeia:phase2:D201:contracts:1"\nD201_CONTRACTS_PATH = "docs/design/engine-phase2/D201-contracts.json"',
        [
            "tests/engine/database/storage/test_artifacts.py::test_the_registration_takes_the_codec_d201_contracts_digest"
        ],
    ),
    (
        "singleton-inner-recheck-removed",
        "engine/schemas/singleton.py",
        "                value = self._value\n                if value is None:\n                    value = self._build()\n                    self._value = value\n",
        "                value = self._build()\n                self._value = value\n",
        [
            "tests/engine/schemas/test_e1_repairs.py::test_the_registry_is_built_once_on_concurrent_first_access",
            "tests/engine/data/data00f0/test_e1_repairs.py::test_the_registry_and_validator_are_built_once_on_concurrent_first_access",
        ],
    ),
    (
        "singleton-reset-ignores-restore",
        "engine/schemas/singleton.py",
        "            self._value = restore",
        "            self._value = None",
        [
            "tests/engine/schemas/test_e1_repairs.py::test_the_reset_seam_forgets_only_the_cached_registry"
        ],
    ),
    (
        "composition-identity-by-value",
        "engine/schemas/registry.py",
        "        a is not b for a, b in zip(entries[: len(closure)], closure, strict=True)",
        "        a != b for a, b in zip(entries[: len(closure)], closure, strict=True)",
        ["tests/engine/schemas/test_registry.py::test_composition_requires_the_very_j0_entries"],
    ),
    (
        "inventory-diff-order-off",
        "engine/schemas/registry.py",
        "        first = next(\n",
        "        first = None and next(\n",
        ["tests/engine/schemas/test_registry.py"],
    ),
    (
        "build-bypasses-register-patch-target",
        "engine/schemas/registry.py",
        "    registry = register(first, selections)\n",
        "    registry = EMPTY.extend(first, selections)\n",
        [
            "tests/engine/schemas/test_e1_repairs.py::test_the_registry_is_built_once_on_concurrent_first_access"
        ],
    ),
    (
        "validator-subschema-walk-misses-map",
        "engine/schemas/validator.py",
        "        if key in SUBSCHEMA_MAP_KEYWORDS and isinstance(value, dict):",
        "        if key in SUBSCHEMA_MAP_KEYWORDS - {'properties'} and isinstance(value, dict):",
        ["tests/engine/schemas/test_validator.py"],
    ),
]


REPAIR_CONTROLS = [
    (
        "pinned-inventory-repeat-unreported",
        "engine/schemas/registry.py",
        '        problems.append("pinned inventory repeats a selection")\n',
        "        pass\n",
        ["tests/engine/schemas/test_registry.py::test_a_repeated_pinned_inventory_row_is_reported"],
    ),
    (
        "inventory-diff-ignores-repeats",
        "engine/schemas/registry.py",
        "    if not missing and not unexpected and unique:",
        "    if not missing and not unexpected:",
        [
            "tests/engine/schemas/test_registry.py::test_inventory_diff_reports_membership_and_the_first_order_difference"
        ],
    ),
    (
        "schemas-module-walks-parent-parent",
        "engine/schemas/documents.py",
        "(repository_root() if root is None else root)",
        "(Path(__file__).resolve().parent.parent.parent if root is None else root)",
        ["tests/engine/schemas/test_checkout.py::test_no_schemas_module_counts_parent_directories"],
    ),
]
if len(sys.argv) > 2 and sys.argv[2] == "repair":
    CONTROLS = REPAIR_CONTROLS


def run(tests):
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests],
        cwd=TREE,
        env={"PYTHONPATH": str(TREE), "PATH": "/usr/bin:/bin"},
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
results = {"engine_file": ident, "controls": []}
for cid, rel, old, new, tests in CONTROLS:
    path = TREE / rel
    pristine = path.read_text()
    assert pristine.count(old) == 1, (cid, pristine.count(old))
    base_code, base_line = run(tests)
    path.write_text(pristine.replace(old, new))
    try:
        code, line = run(tests)
    finally:
        path.write_text(pristine)
    ok = base_code == 0 and code != 0
    results["controls"].append(
        {"id": cid, "file": rel, "intact": base_line, "mutated": line, "decisive": ok}
    )
    print(("OK  " if ok else "BAD ") + cid, "|", base_line, "|", line)
with open(sys.argv[1], "w") as handle:
    json.dump(results, handle, indent=1)
print(ident)
