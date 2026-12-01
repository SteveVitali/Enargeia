# ruff: noqa: E501  (the mutant table holds exact source lines)
"""FUND05 mutation receipts: remove each new safety check, one at a time, in an isolated copy.

Usage (from the worktree root, with the project interpreter):

    python docs/build/reports/FUND05-proof/mutants.py <scratch-dir> <out.json>

The script extracts ``git archive HEAD`` into ``<scratch-dir>`` once, proves the copy's ``engine``
package is the one imported (``engine.__file__`` inside the copy), runs the baseline tests, then
for each mutant replaces exactly one occurrence of the check's text, runs the named tests from
inside the copy with ``PYTHONPATH=<copy>`` and restores the file. A mutant is killed when its
tests fail. One pytest process at a time; the copy is removed at the end.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ONT = "tests/engine/ontology"
ROUTES = "tests/engine/workbench/ontology_registry/test_registry_routes.py"
INVENTORY = "tests/engine/workbench/inventory/test_capability_inventory.py"

MUTANTS = [
    ("review-independence", "engine/ontology/registry.py",
     "    if state.head.author_id == actor_id:\n        out.append(\"independent_review_required\")",
     "    pass", [f"{ONT}/test_registry_lifecycle.py"]),
    ("activation-independence", "engine/ontology/registry.py",
     "    if candidate.author_id == actor_id:\n        out.append(\"independent_activation_required\")",
     "    pass", [f"{ONT}/test_registry_lifecycle.py"]),
    ("held-horizon", "engine/ontology/registry.py",
     "    if HELD_HORIZONS & set(candidate.version.horizon_ids):\n        out.append(\"horizon_held\")",
     "    pass", [f"{ONT}/test_horizon_families.py"]),
    ("dependency-active", "engine/ontology/registry.py",
     "        out.append(\"dependency_not_active\")", "        pass",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("activation-breaking-declared", "engine/ontology/registry.py",
     "        out.append(\"undeclared_breaking_change\")", "        pass",
     [f"{ONT}/test_registry_lifecycle.py", f"{ONT}/test_compatibility.py"]),
    ("registration-breaking-declared", "engine/ontology/compatibility.py",
     "        return Problem(pointer, \"undeclared_breaking_change\")", "        return None",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("review-required", "engine/ontology/registry.py",
     "        out.append(\"review_required\")", "        pass",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("approval-cited-exactly", "engine/ontology/registry.py",
     "            if approval is None or readouts != (approval.ref,):",
     "            if approval is None:", [f"{ONT}/test_registry_lifecycle.py"]),
    ("rubric-cited", "engine/ontology/registry.py",
     "        if rubric != REVIEW_RUBRIC:", "        if False:",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("impact-cited", "engine/ontology/registry.py",
     "        if impact_ref != impact(state, candidate, action)[0]:", "        if False:",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("revision-names-head", "engine/ontology/registry.py",
     "            if version.parent_ref != module.versions[-1].ref:", "            if False:",
     [f"{ONT}/test_registry_lifecycle.py", ROUTES]),
    ("retired-is-final", "engine/ontology/registry.py",
     "    if state.retired:\n        return [\"module_retired\"]\n    out = []\n    if state.lifecycle",
     "    out = []\n    if state.lifecycle", [f"{ONT}/test_registry_lifecycle.py"]),
    ("decoder-closed-members", "engine/ontology/signatures.py",
     "                self.fail(f\"{pointer}/{name}\", \"additional_property\")", "                pass",
     [f"{ONT}/test_module_versions.py", ROUTES]),
    ("own-type-unversioned", "engine/ontology/signatures.py",
     "            return [Problem(pointer, \"own_type_ref_versioned\")]", "            return []",
     [f"{ONT}/test_module_versions.py"]),
    ("dependency-type-exact", "engine/ontology/signatures.py",
     "    if dependency is None or (ref.version, ref.digest) != (dependency.version, dependency.digest):",
     "    if dependency is None:", [f"{ONT}/test_module_versions.py"]),
    ("literal-type-closed", "engine/ontology/signatures.py",
     "    if s.literal_type is not None and s.literal_type not in LITERAL_TYPES:",
     "    if False:", [f"{ONT}/test_module_versions.py"]),
    ("subject-grain", "engine/ontology/conformance.py",
     "    if declared is None or got.get(\"identity_scope\") != declared.grain.id:",
     "    if declared is None:", [f"{ONT}/test_assertion_conformance.py"]),
    ("output-grain", "engine/ontology/conformance.py",
     "        out.append(Problem(\"/output_grain\", \"grain_mismatch\"))", "        pass",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("decimal-never-cast", "engine/ontology/conformance.py",
     "        if isinstance(held, JsonNumber):", "        if False:",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("no-extension-json", "engine/ontology/conformance.py",
     "    out.extend(Problem(f\"{pointer}/{k}\", \"unvalidated_extension\") for k in value if k not in names)",
     "    pass", [f"{ONT}/test_assertion_conformance.py"]),
    ("native-never-upgraded", "engine/ontology/conformance.py",
     "            native = True  # unknown native evidence: retained, never a canonical literal",
     "            native = False", [f"{ONT}/test_assertion_conformance.py"]),
    ("inactive-module-not-canonical", "engine/ontology/conformance.py",
     "        out.append(Problem(\"/predicate/version\", \"module_not_active\"))", "        pass",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("clock-signature", "engine/ontology/conformance.py",
     "        out.append(Problem(f\"{pointer}/shape\", \"temporal_mode_mismatch\"))", "        pass",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("one-cardinality", "engine/ontology/conformance.py",
     "        if seen.setdefault(slot, held) != held:", "        if False:",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("codebook-forward-only", "engine/ontology/profiles.py",
     "                raise ProfileRefusal(\"retroactive_remap\")", "                pass",
     [f"{ONT}/test_source_profiles.py"]),
    ("codebook-coded-predicate", "engine/ontology/profiles.py",
     "            raise ProfileRefusal(\"predicate_not_coded\")", "            pass",
     [f"{ONT}/test_source_profiles.py"]),
    ("count-frame-grain", "engine/ontology/compatibility.py",
     "            and a.grain == frame.grain\n", "", [f"{ONT}/test_compatibility.py"]),
    ("consumer-breaking", "engine/ontology/compatibility.py",
     "        if touched:", "        if False:", [f"{ONT}/test_compatibility.py"]),
    ("component-schema-validated", "engine/workbench/inventory/owner.py",
     "    if not result.valid:", "    if False:", [INVENTORY]),
    ("capability-installed", "engine/workbench/inventory/owner.py",
     "        available = self.installed(operation_id)", "        available = True", [INVENTORY]),
    ("ontology-read-current-scope", "engine/workbench/ontology_registry/owner.py",
     "    grant = service.scope_for(context, MEANING_PURPOSE, operation_id, now)",
     "    grant = service.scope_for(context, MEANING_PURPOSE, \"ont_reg_1\", now)", [ROUTES]),
    ("ontology-transport-head", "engine/workbench/ontology_registry/owner.py",
     "        return TargetHead(state.etag, (wire(state.head.ref),))",
     "        return TargetHead(\"fixed\", (wire(state.head.ref),))", [ROUTES]),
    ("owner-route-engine-key", "engine/workbench/views/owned_routes.py",
     "            raise CommandRefusal(\"invalid_request\", 400, \"engine_key_unavailable\")",
     "            pass", [ROUTES]),
    ("approval-independence", "engine/ontology/registry.py",
     "    if approval is not None and approval.reviewer_id == actor_id:\n        out.append(\"independent_approval_required\")",
     "    pass", [f"{ONT}/test_registry_lifecycle.py", ROUTES]),
    ("approval-impact-bound", "engine/ontology/registry.py",
     "            if first and approval.impact_ref != impact_ref:", "            if False:",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("dependents-keep-serving", "engine/ontology/registry.py",
     "            if self._dependents_locked(realm, module_id):\n                raise RegistryRefusal(\"conflict\", \"dependents_active\")\n            self._require_evidence(state, active, \"suspend\", *evidence)",
     "            self._require_evidence(state, active, \"suspend\", *evidence)",
     [f"{ONT}/test_registry_lifecycle.py"]),
    ("type-active-only", "engine/ontology/registry.py",
     "        if found is None or found[0].state_of(found[1]) != ACTIVE:", "        if found is None:",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("structure-check", "engine/ontology/conformance.py",
     "    out: list[Problem] = list(structure(proposal))", "    out: list[Problem] = []",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("payload-closed", "engine/ontology/conformance.py",
     "_PAYLOAD_MEMBERS.get(str(kind), (\"kind\",)), out)", "_PAYLOAD_MEMBERS.get(str(kind), (\"kind\",)), [])",
     [f"{ONT}/test_assertion_conformance.py"]),
    ("codebook-first-not-past", "engine/ontology/profiles.py",
     "            if binding.valid_from < now or (", "            if (",
     [f"{ONT}/test_source_profiles.py"]),
    ("health-typed", "engine/workbench/inventory/owner.py",
     "        or not all(_count(value[k]) for k in counts)\n", "", [INVENTORY]),
    ("installed-needs-owner", "engine/workbench/runtime.py",
     "        if operation_id in ONTOLOGY_COMMANDS and self.ontology is None:", "        if False:",
     [INVENTORY]),
    ("impact-served", "engine/workbench/ontology_registry/projection.py",
     "    links.append(_link(\"impact_classification\", compatibility.classification))", "    pass",
     [ROUTES]),
    ("history-pseudonym", "engine/workbench/ontology_registry/projection.py",
     "    return \"principal \" + hashlib.sha256(actor_id.encode()).hexdigest()[:12]",
     "    return actor_id", [ROUTES]),
]  # fmt: skip


def run(copy: Path, tests: list[str]) -> int:
    env = {**os.environ, "PYTHONPATH": str(copy)}
    command = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests]
    done = subprocess.run(command, cwd=copy, env=env, capture_output=True, text=True, check=False)
    return done.returncode


def main(scratch: str, out: str) -> None:
    copy = Path(scratch)
    if copy.exists():
        shutil.rmtree(copy)
    copy.mkdir(parents=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    archive = subprocess.run(["git", "archive", "HEAD"], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(copy)], input=archive.stdout, check=True)
    probe = subprocess.run(
        [sys.executable, "-c", "import engine; print(engine.__file__)"],
        cwd=copy, env={**os.environ, "PYTHONPATH": str(copy)},
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    engine_file = probe.stdout.strip()
    assert engine_file.startswith(str(copy.resolve())) or engine_file.startswith(str(copy)), (
        engine_file
    )
    tests = sorted({t for *_, ts in MUTANTS for t in ts})
    receipts = {
        "commit": head.stdout.strip(),
        "engine_file": engine_file,
        "baseline_exit": run(copy, tests),
        "mutants": [],
    }
    for name, file, old, new, targets in MUTANTS:
        path = copy / file
        original = path.read_text(encoding="utf-8")
        found = original.count(old)
        if found != 1:
            receipts["mutants"].append({"id": name, "applied": False, "occurrences": found})
            continue
        path.write_text(original.replace(old, new, 1), encoding="utf-8")
        try:
            code = run(copy, targets)
        finally:
            path.write_text(original, encoding="utf-8")
        receipts["mutants"].append(
            {"id": name, "file": file, "tests": targets, "exit": code, "killed": code != 0}
        )
    shutil.rmtree(copy)
    Path(out).write_text(json.dumps(receipts, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
