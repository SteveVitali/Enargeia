PR-Identity: OPS03

## OPS03 — controlled-copy retention, policy lineage and propagation

Contract: `docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md`
(with the 2026-12-21T19:17:56Z dispatch note). Base: dcfb5fc8 (OPS02 tip d7efabde + dispatch).
Requirements stamped: **REQ-POL-0002**, **REQ-POL-0005** (engineered and fixture-verified layers;
staging-verified and live-executed legs stay at their gates).

### Summary

- **`engine.provenance`** (new layer `provenance -> use_policy, control`): the sole F6 lawful-retention,
  policy-lineage and propagation-run authority. F6 records are checked by the existing policy-record
  validator plus their semantic invariants. It provides: lineage completeness and bounded impact; serving
  barriers installed only under the current-control witness; retention dispositions and residual checks;
  twelve-layer propagation runs with consumer adapters (a missing adapter or an incomplete impact
  never completes a run); recipient repair with sealed `notify_correction` evaluations; restore and replay
  decided from current state only; and the all-input `release` check (lineage, tenant scope, barrier,
  then the one gate).
- **`engine.workbench.containment`**: `c201_ui17_1` lineage impact, `c201_ui17_3` containment (install a
  proposed barrier or advance a run one bounded step), `c201_ui17_4` recovery plans and the
  `c201_ui17_2` recovery-runs read on the shared command protocol (purpose `operations containment`).
  The shipped runtime connects nothing, so every route is a typed 503.
- **Mounted view** `frontend/src/containment/containment-panel.tsx` under `/workbench/operations`.
- **`engine.use_policy.sealable_epoch`**: a policy epoch that the codec cannot seal is
  `policy_service_unavailable`, never an exception (D-REPAIR01A-3, ADR-131).

### Design decisions

ADR-130: the provenance authority and UI17 owner, with their readings (barrier versioning, layer
consumers and copy classes, run-state derivation, residual classes, restore/replay, tenant scope and
the containment command). ADR-131: the unsealable epoch. One existing test was changed with its intent
kept (`test_sealing_limits.py`, ADR-131). The RecoveryPlanDraft decoder is shared with the rehearsal
owner. There is no new validator, evaluator, gate, control witness or scheduler, and no grant (F-018).

### Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 twelve layers, barrier first, copies not omitted | engineered, fixture | fixture | met | `tests/engine/provenance/test_propagation.py`, `test_barriers.py`, `test_recovery_and_release.py` |
| AC2 residual only if the disposition permits | engineered, fixture | fixture | met | `test_dispositions.py`, `test_propagation.py` |
| AC3 no resurrection, explicit replay, no uncontrolled-deletion claim | engineered, fixture | fixture | met | `test_recovery_and_release.py`, `test_recipients.py` |
| AC4 missing adapter blocks; semantic leg required | engineered, fixture | fixture | met | `test_propagation.py` (each of the 12 layers; semantic owner absent) |
| AC-UI four operations, shared handler, mounted view | staging | fixture | met-engineered (D-OPS03-4) | `tests/engine/workbench/containment/test_containment_routes.py`, `frontend/tests/browser/suppression-recovery.spec.ts` |
| AC-LAYERS | per requirement | engineered, fixture | met-engineered (D-OPS03-4, D-OPS03-5) | ADR-130, DEFERRALS |
| universal | agentic | — | CI pending (coordinator) | lint, tests, 40 killed mutants (`docs/build/reports/OPS03-proof/mutants.log`) |

### Verification

`make lint` exit 0. The full local `make test` result is in `docs/build/runs/OPS03.md` (evidence
log). Fail-before: every new test module fails on base dcfb5fc8. Mutants: 40 of 40 single-check
removals were killed on an isolated copy. An independent fresh-context review returned CHANGES
REQUIRED; its majors were repaired (afc3565b) and its remaining minors are recorded (D-OPS03-6/-8).

### Deferrals

- **Opened:** D-OPS03-1 (durable F6 store), D-OPS03-2 (durable recovery plans), D-OPS03-3 (layer
  consumers and the semantic impact seam), D-OPS03-4 (staging), D-OPS03-5 (live erasure workflow),
  D-OPS03-6 (readings), D-OPS03-7 (UI17 read gap), D-OPS03-8 (durable execution of runs).
- **Met but not flipped:** D-REPAIR01A-3. It needs `as-of #<this PR>` and is left to the coordinator.
- **Not done:** D-FUND04-2 (the durable policy registry). It is a continuation item.
- **Noted:** D-FUND04-3, D-FUND06-7, D-FUND03-2, D-AMEND01-2, D-OPS02-1, D-ADMIN01A1-1/-2,
  D-ADMIN01B-1.

### Not done or unverified

- The durable policy registry (D-FUND04-2).
- Any staging, live, human or source evidence.
- Hosted CI, which the coordinator reads at push.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
