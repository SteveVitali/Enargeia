# ruff: noqa: E501  (the mutant table holds exact source lines)
"""FUND05 repair round 1 receipts: fail-before reverts and mutants, one at a time, in an isolated
copy.

Usage (from the worktree root, with the project interpreter):

    python docs/build/reports/FUND05-proof/repair-round-1-mutants.py <scratch-dir> <out.json>

The script extracts ``git archive HEAD`` into ``<scratch-dir>`` once, proves the copy's ``engine``
package is the one imported (``engine.__file__`` inside the copy), runs the baseline, then for each
row replaces exactly one occurrence of its text, runs the repair-round suites from inside the copy
with ``PYTHONPATH=<copy>`` and restores the file. A row is killed when the suites fail.

Rows of kind ``revert`` restore the pre-repair behaviour of one fix (its fail-before proof); rows of
kind ``removal`` delete one new check; rows of kind ``survivor`` are the review/audit survivors of
bc754747..f39235c8 re-run against the new tests (the argued-equivalent ones are marked). One pytest
process at a time; the copy is removed at the end.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SUITES = [
    "tests/engine/ontology",
    "tests/engine/workbench/ontology_registry",
    "tests/engine/workbench/inventory",
    "tests/engine/workbench/operations/test_operations_purpose_binding.py",
    "tests/engine/workbench/operations/test_owned_route_transport.py",
    "tests/engine/workbench/commands/test_closed_dispatch.py",
]
R = "engine/ontology/registry.py"
C = "engine/ontology/conformance.py"
S = "engine/ontology/signatures.py"
P = "engine/ontology/profiles.py"
K = "engine/ontology/compatibility.py"
D = "engine/workbench/commands/dispatcher.py"
V = "engine/workbench/commands/service.py"
B = "engine/workbench/commands/submission.py"
W = "engine/workbench/resources.py"
J = "engine/workbench/ontology_registry/projection.py"
INV = "engine/workbench/inventory/owner.py"

# (id, kind, finding, file, old, new)
ROWS = [
    # MAJOR A: pinned dependents
    ("pinned-resolution", "revert", "MAJOR A", C,
     "        return types(type_id, version) or pinned.get((type_id, version))",
     "        return types(type_id, version)"),
    ("dependents-check-on-supersession", "revert", "MAJOR A", R,
     "        and pinned(superseded.ref)\n", "        and False\n"),
    # MAJOR B: independent evaluators
    ("evaluator-independence", "revert", "MAJOR B", R,
     "    if actor_id in state.evaluators(candidate):",
     "    if (found := state.approval(candidate)) is not None and found.reviewer_id == actor_id:"),
    ("evaluator-independence-removed", "removal", "MAJOR B", R,
     "    if actor_id in state.evaluators(candidate):", "    if False:"),
    # MAJOR C: purpose
    ("purpose-check", "removal", "MAJOR C", D,
     "        if declared is not None and purpose != declared:", "        if False:"),
    ("purpose-check-submission", "removal", "MAJOR C", B,
     "    registry.require_purpose(operation_id, target.purpose)\n", ""),
    ("purpose-check-precondition", "removal", "MAJOR C", V,
     "        self.registry.require_purpose(target.operation_id, target.purpose)\n        now = self.clock()",
     "        now = self.clock()"),
    ("purpose-check-lookup", "removal", "MAJOR C", V,
     "            self.registry.require_purpose(target.operation_id, target.purpose)\n            scope = self.scope_for(",
     "            scope = self.scope_for("),
    # MAJOR D: grain of a subtype subject
    ("subject-own-grain", "revert", "MAJOR D", C,
     '        or got.get("identity_scope") != own.grain.id',
     '        or got.get("identity_scope") != declared.grain.id'),
    ("subtype-grain-equal", "removal", "MAJOR D", C,
     "        or own.grain != declared.grain\n", ""),
    # Minors
    ("horizon-shape", "revert", "minor signatures", S,
     "        if type(h) is not str or h not in HORIZONS:", "        if h not in HORIZONS:"),
    ("cardinality-subject-identity", "revert", "minor conformance", C,
     '            _subject_identity(proposal.get("subject")),',
     '            encode(proposal.get("subject")),'),
    ("observation-not-past", "removal", "minor profiles", P,
     "            if observed_at >= now:", "            if False:"),
    ("clock-monotonic", "removal", "minor profiles", P,
     "        if self._clock is not None and now < self._clock:", "        if False:"),
    ("naive-time", "removal", "minor profiles", P,
     "    if type(moment) is not datetime or moment.utcoffset() is None:", "    if False:"),
    ("pseudonym-keyed", "revert", "minor disclosure", W,
     '    return "principal " + key.digest(PSEUDONYM_PURPOSE, scoped)[:12]',
     '    return "principal " + __import__("hashlib").sha256(actor_id.encode()).hexdigest()[:12]'),
    ("pseudonym-tenant-scoped", "removal", "minor disclosure", W,
     "    scoped = encode([reader.tenant_id, reader.realm, actor_id]).decode()",
     "    scoped = actor_id"),
    ("command-id-withheld", "revert", "minor disclosure", J,
     '        "operation_id": receipt(event.command_id) or WITHHELD_OPERATION,',
     '        "operation_id": receipt(event.command_id) or event.command_id,'),
    ("review-ref-no-reviewer", "revert", "minor disclosure", R,
     '            "command_id": self.command_id,', '            "reviewer_id": self.reviewer_id,'),
    ("inventory-history-pseudonym", "revert", "minor disclosure", INV,
     '                "actor_display": actor_display(event.actor_id, grant, self.pseudonyms),',
     '                "actor_display": event.actor_id,'),
    ("capability-own-purpose", "revert", "minor capability GET", INV,
     "    return inventory.read(operation_id, grant, identifier, query, now, permits)",
     "    return inventory.read(operation_id, grant, identifier, query, now)"),
    ("feature-state-permitted-only", "revert", "minor capability GET", INV,
     '            installed = [op for op in ops if self.installed(op)]\n            if len(installed) == len(ops):',
     '            installed = [op for op in row["operation_ids"] if self.installed(op)]\n            if len(installed) == len(row["operation_ids"]):'),
    ("purpose-grant-unknown-omission", "removal", "minor capability GET", INV,
     "                unknown = unknown or allowed is None", "                pass"),
    ("metric-finite", "removal", "minor _metric", INV,
     "math.isfinite(value[k]) and ", ""),
    # Survivors of the review and audit (bc754747..f39235c8)
    ("value-on-relation", "survivor", "test gap", C,
     '            out.append(Problem("/value", "value_on_relation"))\n', "            pass\n"),
    ("object-required", "survivor", "test gap", C,
     '            out.append(Problem("/object", "object_required"))\n', "            pass\n"),
    ("retired-not-dependable", "survivor", "test gap", R,
     "        if record is None or module.states[record.version.version] == RETIRED:",
     "        if record is None:"),
    ("metric-closed-members", "survivor", "test gap", INV,
     "        set(value) != _METRIC_MEMBERS\n        or ", "        "),
    ("dependency-set-breaking", "survivor", "test gap", K,
     'Change("dependencies", "changed", True)', 'Change("dependencies", "changed", False)'),
    ("approval-cancelled-by-reject", "survivor", "argued equivalent before MAJOR B", R,
     "            elif review.decision in (\"reject\", \"request_changes\"):\n                found = None",
     "            elif review.decision in (\"reject\", \"request_changes\"):\n                pass"),
    ("reject-clears-approval", "survivor", "argued equivalent before MAJOR B", R,
     '            elif review.decision in ("reject", "request_changes"):',
     '            elif review.decision in ("reject",):'),
    ("etag-counts-reviews", "survivor", "argued equivalent (every review appends an event)", R,
     '                "reviews": len(self.reviews),\n', ""),
]  # fmt: skip


def run(copy: Path) -> tuple[int, str]:
    env = {**os.environ, "PYTHONPATH": str(copy)}
    command = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *SUITES]
    done = subprocess.run(command, cwd=copy, env=env, capture_output=True, text=True, check=False)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    failed = [line for line in lines if line.startswith("FAILED")]
    return done.returncode, (failed[0] if failed else (lines[-1] if lines else ""))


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
    baseline, summary = run(copy)
    receipts: dict[str, object] = {
        "commit": head.stdout.strip(),
        "engine_file": engine_file,
        "suites": SUITES,
        "baseline_exit": baseline,
        "baseline": summary,
        "rows": [],
    }
    rows: list[dict[str, object]] = []
    for name, kind, finding, file, old, new in ROWS:
        path = copy / file
        original = path.read_text(encoding="utf-8")
        found = original.count(old)
        if found != 1:
            rows.append({"id": name, "kind": kind, "applied": False, "occurrences": found})
            continue
        path.write_text(original.replace(old, new, 1), encoding="utf-8")
        try:
            code, first = run(copy)
        finally:
            path.write_text(original, encoding="utf-8")
        rows.append(
            {
                "id": name,
                "kind": kind,
                "finding": finding,
                "file": file,
                "exit": code,
                "killed": code != 0,
                "first_failure": first,
            }
        )
        print(name, "killed" if code else "SURVIVED", first, flush=True)
    receipts["rows"] = rows
    shutil.rmtree(copy)
    Path(out).write_text(json.dumps(receipts, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
