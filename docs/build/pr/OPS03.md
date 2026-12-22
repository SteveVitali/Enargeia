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

## Repair round 1 (ADR-133)

Repairs the independent review's major and the adversarial audit's four majors and six minors on
dcfb5fc8..ae8a8a40 (all latent: nothing is connected in the shipped runtime). Branch `ops03-fix1` from
2410d95f. Requirement ids unchanged: REQ-POL-0002, REQ-POL-0005 (engineered and fixture-verified only).

- **Barrier before cleanup, for real (R1):** a run starts and advances only behind a barrier that names
  its directive and withholds every affected manifest (with its closure) at `serve` from every audience;
  a tenant barrier fronts only its tenant's manifests, a product barrier never fronts
  (`barrier_scope_mismatch`, 409).
- **Release bound to its evaluation (R2):** the evaluation must name exactly the released output and
  cover its closure's resources, field policies and (permit) decisions, else `evaluation_inputs`.
- **Erased stays erased (R3):** per-manifest erasure/withdrawal from every disposition version and every
  run naming it, consulted by release, restore and replay over the closure; retention follows the
  disposition's current head; a retired barrier or newer permission re-opens nothing.
- **No cross-tenant disclosure (R4, R5):** impact traverses the caller's view (no `outside_caller_scope`);
  tenantless barriers and runs are refused through UI17 (403 `platform_scope_required`, D-OPS03-10);
  runs over another tenant's data are absent; the recovery read counts only the caller's barriers and
  dispositions; replay and restore apply the tenant rule.
- **Residuals and copies (R6):** a residual rests only on an affected manifest's disposition (a coarse one
  also on the barrier's control disposition); an `uncontrolled` report inventories its copies.
- **Durable store (R7):** one current version per record across registry scopes (advisory lock + cross-scope
  head check); an interruption at COMMIT fails the store and registry closed.
- **Runs (R8, nit):** `add_repair` refuses mid-step; `max_notice_attempts` counts notice duties.
- **UI parity (R9):** the containment view sends only operator-entered values (digests, cut, witness,
  frontier, controls, elapsed bound, retention version, reference lists); the basis field says it is
  control basis.
- **R10:** a `resource_use` barrier binds every version of its resource IDs (ADR-108's reading).

**Records:** ADR-133 corrects ADR-130 §§2, 4, 6, 7, 8, 10 and records ADR-132's acceptance. DEFERRALS:
opened D-OPS03-10; notes on D-OPS03-1/-6/-7/-8/-9 and D-FUND04-2.
**Changed existing tests (flagged, intent kept):** listed in ADR-133.
**Verification:** make lint 0; make test 0 (Python incl. PostgreSQL 5774 passed, 0 skipped; review checker
356; frontend unit 217; Chromium 133); fail-before on a copy of 2410d95f (34 provenance/containment, 2
durable, 2 Chromium failures); 37 single-check removal mutants plus 2 UI mutants on isolated copies, all
killed (docs/build/reports/OPS03-proof/repair1-mutants.log); the audit's and review's 19 probes: 19
reproduce on 2410d95f, 17 refused on this tip (the remaining two are a non-asserting probe and the
by-design `SourceResource` append). See docs/build/runs/OPS03.md, "Repair round 1".

## Repair round 2 (ADR-134)

Repairs the focused re-review of repair round 1 (one major, three minors, nits; all latent: nothing is
connected in the shipped runtime). Branch `ops03-fix2` from 69be004f. Requirement ids unchanged.

- **Erasure by artifact (NEW-1, AC3):** erased, withdrawn and superseded hold for the output bytes, not
  one manifest version: a sibling manifest of the same output, a closure using those bytes as an input
  and a restore item paired with another manifest (`artifact_not_the_manifests`) are withheld, and a
  new manifest cannot claim a withheld output (`output_<state>`); a rebuilt output version records and
  releases.
- **Ordered disposition heads (MINOR-A):** a version is a canonical decimal above the head; an older one
  is refused, so recording order cannot re-open retention.
- **Corrections supersede (MINOR-B):** a correcting or replacing directive withholds the old body from
  release and restore as well as replay, and withholds what was derived from it (operator reading,
  D-OPS03-6).
- **Residuals name their manifest (MINOR-C):** a residual rests only on its own affected manifest's
  current disposition (a coarse one may rest on the barrier's control disposition).
- **Nits:** the recovery read judges the disposition's head; ADR-133 §5's barrier wording corrected; the
  registry fails closed only when a write may have reached the store (`RecordStore.last_outcome_unknown`);
  a cross-scope deadlock abort is a `StoreConflict` (pinned by a real two-connection deadlock).

**Records:** ADR-134 corrects ADR-133 §§3, 5, 6 and its nits. DEFERRALS notes on D-OPS03-1/-6/-8/-10 and
D-FUND04-2 (no status change).
**Changed existing tests (flagged, intent kept):** three residual tests name `manifest=rv("LM-A")`; their
refusals are unchanged.
**Verification:** see docs/build/runs/OPS03.md, "Repair round 2": fail-before on a copy of 69be004f (25
failed); 17 single-check removal mutants, all killed (docs/build/reports/OPS03-proof/repair2-mutants.log);
the review, audit and re-review probes: 23 refused, 6 pass by design or as recorded readings.

## Repair round 3 (ADR-135)

Repairs the independent re-review of repair round 2 (three minors, nits; all latent: nothing is
connected in the shipped runtime). Branch `ops03-fix3` from 8f7a6363. Requirement ids unchanged.

- **Any-order disposition versions (MINOR-1):** any unseen canonical decimal version (at most 64 digits,
  else `version_too_long`) is accepted, kept in version order, and the head is the highest; a delete at any
  version erases whatever the arrival order, and a manifest pinned to a late version resolves.
- **Only erasure crosses tenants (MINOR-2):** another tenant's withdrawal or correction of the same output
  bytes neither withholds, refuses nor is reported to a caller; the running tenant and the shared view still
  see it; erasure still holds for everyone, reported only as `erased`.
- **Strongest state pinned:** an erased sibling behind a corrected one reads `erased` everywhere (kills the
  `found or ...` mutant).
- **Nits:** replay is `corrected` only when no withdrawal holds (as release); a coarse residual may name only
  an affected manifest.
- **MINOR-3 recorded:** unversioned outputs cannot be rebuilt to a new version (D-OPS03-6 reading; no change).

**Records:** ADR-135 corrects ADR-134 §§1, 2, 4. DEFERRALS notes on D-OPS03-6 and D-OPS03-1 (no status change).
**Changed existing tests (flagged, intent kept):** `test_a_dispositions_head_is_its_highest_version` now
accepts the older version and still asserts the head stays the highest and the release is not executable.
**Verification:** make lint 0; make test 0 (Python incl. PostgreSQL 5814 passed, 0 skipped; review checker 356;
frontend unit 217; Chromium 133); fail-before on a copy of 8f7a6363 (13 failed); 15 single-check mutants, all
killed (docs/build/reports/OPS03-proof/repair3-mutants.log); probes: only the six targeted re-review-2 gaps flip,
every other probe unchanged. See docs/build/runs/OPS03.md, "Repair round 3".

## Coordinator verification

- Coordinator scratch mutants (copies, `engine.__file__` inside the copy), all killed unless noted: first run 844ba679 (a run advancing past
  an expired budget; a recipient repair without current control); continuation c381f586 (head compare-and-set skipped; body identity
  check skipped); round 1 5e0e5f4f (per-step barrier binding recheck removed; a completed delete downgraded to withdrawn); round 2
  06bf3b3c (a disposition version equal to the head: equivalent; the artifact state taking the first manifest's state: survived, then
  pinned in round 3); round 3 b0c112f4 (another tenant's erasure not counted; versions ordered as text).
- Independent review (CHANGES REQUIRED) and adversarial audit (unsafe paths, all latent) of dcfb5fc8..ae8a8a40, repaired in round 1;
  fresh focused re-reviews of rounds 1 (CHANGES REQUIRED: erasure per manifest, not artifact), 2 (READY WITH MINORS: out-of-order
  delete, cross-tenant artifact states) and 3 (READY). Their residual readings are on D-OPS03-6 for the operator.
- Operator decision B71: D-OPS03-9's storage home is a new policy-registry schema, built at OPS04 (D-FUND04-2's remaining legs).
- CI: 50897212236 (839545a7), 50913786073 (ae8a8a40), 50937873883 (69be004f), 50950294677 (8f7a6363; 39-minute test step) all
  success; the CI job limit is 60 minutes (ADR-129). CI on the round-3 head 2d317235: run 50960050224 success
  (Python 5814, review checker 356, Chromium 133, build-memory tree and history clean; 24 min).
- Ready for the operator. Held for the operator: D-OPS03-6 (F6 readings), D-OPS03-7 (UI17 read routes), D-OPS03-10 (platform
  scope), F-018/D-OPS02-1 (grants); D-OPS03-9/D-FUND04-2 rest at OPS04 (B71).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
