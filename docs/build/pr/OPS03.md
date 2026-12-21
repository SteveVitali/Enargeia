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

## Continuation (D-FUND04-2)

**Summary.** The owned deferral D-FUND04-2 (durable policy registry) is done only as far as the installed
schema allows, so it is **PARTIAL** (ADR-132). `PolicyRegistry(..., store=)` hands each accepted write's
F1 SourceResource/FieldPolicy/AdmissionDecision records to a record store before its in-process state
commits; `engine.use_policy.DatabaseRecordStore` writes them as tenantless `g2_contract.validated_record`
rows (type and identity checked, one commit point per write allocated by the scope's
`knowledge_high_water`, `supersedes` edges, `semantic_head` compare-and-set, inserts only) and stores
sealed evaluations as unversioned `F1.UseEvaluation` rows. A refused store write refuses the registry
write whole; a lost commit outcome fails the registry closed (`policy_service_unavailable`).

**Stopped on (installed-schema constraints, D-OPS03-9 for the operator):** F1.LifecycleTransition and
F1.ExceptionCase (no `g2_contract.schema_catalog` row, core_base.sql:53 with :502-506; J1 documents of
those types need actual F1.UseEvaluation/F6.RetentionDisposition rows, core_tail.sql:221-230), the FUND04
delegation/hold/entitlement records (no catalog row) and the registry's record facts (decision purpose
class and recorder, resource proposer). The authority therefore stays in process: no restart-safe or
multi-process authority, and the gate's epoch is the in-process one.

**Grants:** none (the dispatch note defers grants to F-018); the writer's owed minimum is recorded on
D-AMEND01-2/D-OPS02-1 (incl. USAGE on `j1_contract`, which every `validated_record` insert needs).

| D-FUND04-2 point | status | evidence |
|---|---|---|
| same API, one evaluator, no second registry | met | `registry.py` `store=`; evaluator unchanged |
| whole suite against PostgreSQL | partial | 355 tests x 2 backends, each store equal to its registry at teardown |
| append-only versions / supersession | partial | inserts, head CAS, edges (mutants M1, M2, M10, M16 killed); 4 types only |
| prospective decisions | met (rules) | rules run before the store |
| epoch advance visible to the next gate | partial | in process; durable sequence visible after restart (M4) |
| unversioned F1.UseEvaluation rows | met | `record_evaluation` (M5, M9) |
| commit order of decisions and exceptions | partial | dense commit points, serialized writers (M3); exceptions unstored |
| restart-safe | partial | records survive a restart; authority does not |

**Deferrals:** D-FUND04-2 → PARTIAL; D-REPAIR01A-3 → DONE (as-of #65); opened D-OPS03-9; notes on
D-AMEND01-2, D-OPS02-1, D-FUND03-2, D-OPS03-1 (not taken).
**Changed existing tests (flagged, intent kept):** three registry constructions now use
`tests.support.use_policy.new_registry` so they run on both backends (ADR-132 §6); no assertion changed.
**Verification:** make lint 0; make test exit 0 at 1e847385 (Python incl. PostgreSQL 5739 passed, 0
skipped; review checker 356; frontend unit 217; Chromium 133); tests/engine/use_policy 734 passed;
fail-before on 839545a7 (module absent); 16 single-check mutants on isolated copies, all killed (one after
strengthening its test); a fresh independent review's 5 majors repaired, residuals in ADR-132. See docs/build/runs/OPS03.md, "Continuation (D-FUND04-2)", for the full evidence.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
