<!--
  Template: tail ticket DOC.1 (repo-docs refresh). Filled by: decompose-spec at seed/extend.
  Placeholders filled on instantiation. An ordinary implement-spec contract that invokes
  refresh-repo-docs (the human-facing docs).
-->
# DOC.1 — repo-docs-refresh

- **Sequence:** 58 of 59 · **Phase:** docs · **Kind:** docs
- **Tag:** docs
- **base_branch:** current checkout
- **Depends on:** REC.3
- **Run:** `implement-spec spec=docs/tickets/58_DOC.1__repo-docs-refresh.md live_verification=false`
- **Gate status:** none
- **Live stage:** none

- **Production mutations:** none
- **Size budget:** 500 changed lines excl. generated reports; bounded40000-token coordinator context including14000 tokens for implementation/tests/review/orientation. Exact used report/code/source slices are measured before dispatch.

## Goal
Converge enargeia-toronto-native-sync's human-facing docs onto what the composed build actually does, so a
reader following the README/guides/examples gets a correct result.

## Load (read these — do not re-read others)
- **Invoke `refresh-repo-docs`** and follow it completely, honoring `docs/README.md`'s mode
  table (`generated` → fix source/regenerate; `frozen`/`historical`/`append-only` →
  report-only; `docs/tickets/` and `docs/build/` default to historical).
- `docs/build/BUILD_INDEX.md` and `docs/build/COVERAGE_MATRIX.csv` for what shipped.

## In scope — deliverables
1. README(s), `docs/` (living), CHANGELOG, guides, examples corrected against the composed
   build — stale fixed, cruft removed, gaps filled, every claim verified against the code.

## Out of scope
- Agent-facing docs (`AGENTS.md` / `CLAUDE.md`) — DOC.2 owns those. Historical/frozen build
  memory is report-only, never rewritten.

## Acceptance criteria
- [ ] `refresh-repo-docs`' detector reports no broken references after the run *(deterministic)*
- [ ] every changed claim is verified against the current code (no fabricated content) *(agentic)*
- [ ] *(live-read)* The artifact this row writes cites the live state it describes: the CI read of every open PR in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id, `date -u`, result, sha256) no older than 24 h at the commit. A statement about production state with no such citation is removed, not written.
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
No new implementation ownership. All original IDs below are acceptance consumers only; sole owners remain in the manifest.
The docs ids of `docs/2_canonical_design_spec.md`, if any (matching `REQ-[A-Z]+-[0-9]+`).

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`. Never hand-edit a
  generated doc; fix its source and regenerate.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- Runs after reconciliation so the docs describe the reconciled build, not a mid-flight state.

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.
