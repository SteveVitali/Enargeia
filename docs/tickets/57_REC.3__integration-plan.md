<!--
  Template: tail ticket REC.3 (integration plan). Filled by: decompose-spec at seed/extend.
  Placeholders filled on instantiation. An ordinary implement-spec contract that invokes
  reconcile-build.
-->
# REC.3 — integration-plan

- **Sequence:** 57 of 59 · **Phase:** reconcile · **Kind:** reconcile
- **Tag:** reconcile
- **base_branch:** current checkout
- **Depends on:** REC.2
- **Run:** `implement-spec spec=docs/tickets/57_REC.3__integration-plan.md live_verification=false`
- **Gate status:** none
- **Live stage:** none

- **Production mutations:** none
- **Size budget:** 500 changed lines excl. generated reports; bounded40000-token coordinator context including14000 tokens for implementation/tests/review/orientation. Exact used report/code/source slices are measured before dispatch.

## Goal
Give the operator a copy-pasteable plan to land the stacked chain: the PR graph, a read-only
merge dry-run, strategies, rollback, post-merge verification, and the seed of the next round.

## Load (read these — do not re-read others)
- **Invoke `reconcile-build mode=integration`** and follow it completely.
- `docs/build/BUILD_INDEX.md` (the PR graph and bases), `docs/build/LEDGER.md` (`mergePolicy`,
  `chainTip`, `pinnedBaseSha`), `docs/build/BACKLOG.csv` (what lands later).

## In scope — deliverables
1. `docs/build/INTEGRATION_PLAN.md` — the PR graph with each PR's current check state
   (`merge-dryrun.sh --ci`: pass / fail with the check and first failing line / pending / none,
   and the `date -u` of the read); the external state (`main`'s head, PRs merged since the chain
   began — who, when —, open PRs that are not chain rows, whether the chain descends from `main`);
   a **read-only** merge dry-run (never merges); merge strategies; a copy-pasteable operator
   procedure in which a step that merges a red PR says so; rollback; post-merge verification.
2. A release-notes draft derived from `BUILD_INDEX.md`.
3. `docs/build/planning/<date -u +%F>_decision-memo.md` (skeleton) seeding the next
   `decompose-spec mode=extend` round.

## Out of scope
- Actually merging (the operator does that) and fixing CI (reading it is in scope — the
  *(live-read)* AC). The backlog (REC.1) and spec reconciliation (REC.2).

## Acceptance criteria
- [ ] `INTEGRATION_PLAN.md` shows the PR graph with every PR's check state and the date of the read, the external state, and a read-only merge dry-run that performs no merge *(deterministic)*
- [ ] a release-notes draft and a `planning/<date -u +%F>_decision-memo.md` seed exist *(deterministic)*
- [ ] *(live-read)* The artifact this row writes cites the live state it describes: the CI read of every open PR in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id, `date -u`, result, sha256) no older than 24 h at the commit. A statement about production state with no such citation is removed, not written.
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
No new implementation ownership. All original IDs below are acceptance consumers only; sole owners remain in the manifest.
The integration ids of `docs/2_canonical_design_spec.md` (matching `REQ-[A-Z]+-[0-9]+`).

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. The dry-run is read-only;
  it never merges.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- This ticket owns `INTEGRATION_PLAN.md` and seeds the next round's `planning/` memo.

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.
