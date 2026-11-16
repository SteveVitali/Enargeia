<!--
  Template: tail ticket CAP.2 (capstone composed verification). Filled by: decompose-spec at
  seed/extend. Placeholders filled on instantiation. An ordinary implement-spec contract.
-->
# CAP.2 — capstone-composed-verification

- **Sequence:** 52 of 59 · **Phase:** capstone · **Kind:** capstone
- **Tag:** capstone
- **base_branch:** current checkout
- **Depends on:** CAP.1
- **Run:** `implement-spec spec=docs/tickets/52_CAP.2__capstone-composed-verification.md`
- **Gate status:** none
- **Live stage:** offline-only; isolated runtime safety proof requires HUMAN-H1/H2 and separately authorized RUNTIME.1 scope; experimental exposure additionally requires GATE-G2   <!-- set to none/offline-only when the build has no runtime surface -->

> Each additive ticket only ever exercised its own slice; the fully-composed path may never
> have run green. This ticket runs the **whole build as one unit**.

- **Production mutations:** none
- **Size budget:** 500 changed lines excl. generated reports; bounded40000-token coordinator context including14000 tokens for implementation/tests/review/orientation. Exact used report/code/source slices are measured before dispatch.

## Goal
Exercise the composed build of 34 tickets end-to-end and record the result, so
"enargeia-toronto-native-sync works as a whole" is proven empirically, not inferred from per-ticket greens.

## Load (read these — do not re-read others)
- `docs/build/CAPSTONE_GAP_ANALYSIS.md` and `docs/build/COVERAGE_MATRIX.csv` (CAP.1's output —
  especially the AT-RISK-INTEGRATION rows and the seam hunt).
- `docs/2_canonical_design_spec.md` § acceptance criteria and integration invariants.
- `docs/tickets/DEFERRALS.md` (the consciously-unwired seams).

## In scope — deliverables
1. A composed-final-state verification exercising the fully-wired path the additive tickets
   never covered — unit/integration and, where the build has one, the composed runtime run.
2. `docs/build/COMPOSED_E2E_REPORT.md` — what was driven, what was observed, and why it proves
   the behaviour; every unwired seam is an `xfail`/skip whose reason **starts with a
   `DEFERRALS.md` id**; an environment-blocked composed run is recorded (the exact blocker +
   what would close it) and routed to the operator — **never a fabricated green**.

## Out of scope
- Closing new gaps found here (route them to CAP.3). Reconciliation (REC.*).

## Acceptance criteria
- [ ] the composed path runs green, or every non-green is an xfail/skip whose reason starts with a `D-*` id *(deterministic)*
- [ ] `COMPOSED_E2E_REPORT.md` records commands + observed signals for each composed scenario *(agentic)*
- [ ] any environment block is recorded with what would close it and routed to the operator *(agentic)*
- [ ] *(live-read)* The artifact this row writes cites the live state it describes: the CI read of every open PR in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id, `date -u`, result, sha256) no older than 24 h at the commit. A statement about production state with no such citation is removed, not written.
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
No new implementation ownership. All original IDs below are acceptance consumers only; sole owners remain in the manifest.
The composed-verification / integration ids of `docs/2_canonical_design_spec.md` (matching `REQ-[A-Z]+-[0-9]+`).

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- This ticket owns `COMPOSED_E2E_REPORT.md`. Never mutate canonical/production state; use
  tagged/throwaway fixtures and clean up shared-store records from a written list.

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.

Run all48 I2 scenarios,24 original counterexamples,12 J1 seams and5 I4 rehearsals with exact original layers: source→baseline→use; correction/withdrawal/operator; subscription/usage/provider; failure/recovery/release; evaluation/economics/public authority. Execute in bounded scenario batches with actual final composed tree, independent OBS-A2-01 executor/continuity, current entry-point mutations and durable downstream readouts. No whole-model loading; batch≤40000 tokens/0.35W. Retain every failed/unavailable/unpassed live/human/public leg as exact D-prefixed skip plus owner/evidence/trigger, never generic blanket fixture reduction.

Successive scenario batches use fresh bounded executor contexts dispatched by the bounded coordinator. Each receives exact authorized source/code/scenario slices and returns a durable command/result/evidence/layer/remaining-gap report; contexts never accumulate prior batches. Coordinator integrates all batches into one complete composed assessment and exact48/24/12/5 coverage. Measure coordinator handbacks and each batch against40000 tokens/0.35W; scoped split before overflow, with no omitted scenario or evidence layer.
