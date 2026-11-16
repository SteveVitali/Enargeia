<!--
  Template: tail ticket REC.2 (spec reconciliation). Filled by: decompose-spec at seed/extend.
  Placeholders filled on instantiation. An ordinary implement-spec contract that invokes
  reconcile-build.
-->
# REC.2 — spec-reconciliation

- **Sequence:** 56 of 59 · **Phase:** reconcile · **Kind:** reconcile
- **Tag:** reconcile
- **base_branch:** current checkout
- **Depends on:** REC.1
- **Run:** `implement-spec spec=docs/tickets/56_REC.2__spec-reconciliation.md live_verification=false`
- **Gate status:** none
- **Live stage:** none

- **Production mutations:** none
- **Size budget:** 500 changed lines excl. generated reports; bounded40000-token coordinator context including14000 tokens for implementation/tests/review/orientation. Exact used report/code/source slices are measured before dispatch.

## Goal
Reconcile what the build actually shipped with `docs/2_canonical_design_spec.md`: tag every landed deliverable,
propose the amendments that fold reality back into the spec, and apply only the ticked ones.

## Load (read these — do not re-read others)
- **Invoke `reconcile-build mode=spec`** and follow it completely.
- `docs/2_canonical_design_spec.md` (and its `spec_src/` + `BUILD.sh` if it is generated), `docs/build/BUILD_INDEX.md`,
  each landed ticket's deliverables, `docs/adr/` (the ADR set), the manifest amendment log.

## In scope — deliverables
1. `docs/build/TICKET_VS_SPEC.md` — each landed ticket's deliverables tagged
   in-spec / spec-implied / ticket-added, each with a disposition (fold-back as a new id /
   note in an appendix / leave as implementation detail).
2. `docs/build/SPEC_RECONCILIATION_PLAN.md` — proposed amendments with target file, anchor,
   before/after, and a tick state; fold-back ids appended to their families; the ADR set vs
   the spec's ADR appendix. Amendments are applied **only where ticked**, always through
   `spec_src/` when it exists, each with a manifest `## Spec amendments applied` line and an ADR.

## Out of scope
- The backlog (REC.1) and integration plan (REC.3). Applying unticked amendments.

## Acceptance criteria
- [ ] every landed ticket's deliverables are tagged and dispositioned in `TICKET_VS_SPEC.md` *(deterministic)*
- [ ] applied amendments are exactly the ticked ones, each with a manifest amendment line + ADR, through `spec_src/` when present *(deterministic)*
- [ ] the ADR set equals the spec's ADR appendix (or the difference is a dispositioned row) *(deterministic)*
- [ ] *(live-read)* The artifact this row writes cites the live state it describes: the CI read of every open PR in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id, `date -u`, result, sha256) no older than 24 h at the commit. A statement about production state with no such citation is removed, not written.
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
No new implementation ownership. All original IDs below are acceptance consumers only; sole owners remain in the manifest.
The spec-reconciliation ids of `docs/2_canonical_design_spec.md` (matching `REQ-[A-Z]+-[0-9]+`).

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Amend the source, never
  a generated spec artifact directly.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- This ticket owns `TICKET_VS_SPEC.md` and `SPEC_RECONCILIATION_PLAN.md`.

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.
