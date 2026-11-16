<!--
  Template: tail ticket CAP.1 (capstone gap analysis). Filled by: decompose-spec, at seed
  (appended as a tail row when the chain has more than one implement-spec ticket) or at
  extend. Placeholders enargeia-toronto-native-sync docs/2_canonical_design_spec.md REQ-[A-Z]+-[0-9]+ 32
  T25 are filled on instantiation. An ordinary implement-spec contract; it CITES
  the spec, never copies it.
-->
# CAP.1 — capstone-gap-analysis

- **Sequence:** 51 of 59 · **Phase:** capstone · **Kind:** capstone
- **Tag:** capstone
- **base_branch:** current checkout
- **Depends on:** T25 (the last implement-spec ticket landed)
- **Run:** `implement-spec spec=docs/tickets/51_CAP.1__capstone-gap-analysis.md gap_analysis=true live_verification=false`
- **Gate status:** none
- **Live stage:** none

> **Independence is the point.** This is the one place the build is judged as a *whole*. Do
> the verdicts in a fresh context, from the composed final tree and the spec — **before**
> reading any per-ticket run ledger — so a per-ticket lens cannot hide a cross-cutting gap.

- **Production mutations:** none
- **Size budget:** 500 changed lines excl. generated reports; bounded40000-token coordinator context including14000 tokens for implementation/tests/review/orientation. Exact used report/code/source slices are measured before dispatch.

## Goal
Prove, or disprove with evidence, that the composed build of 34 tickets
satisfies `docs/2_canonical_design_spec.md` as a whole: one verdict per requirement, a coverage matrix, and a
seam hunt that a per-ticket gap analysis structurally cannot see.

## Load (read these — do not re-read others)
- `docs/2_canonical_design_spec.md` in full (every §, every cross-cutting invariant, the out-of-scope list).
- `docs/tickets/00_MANIFEST.md` (the chain, the requirement-ID → ticket index, the invariants).
- The composed final tree: `git diff <pinnedBaseSha>...<chainTip>` and the real final files.
- `docs/tickets/DEFERRALS.md` (what was consciously owed). **Do not** read `docs/build/runs/*`
  until every verdict is recorded — that is the anti-bias rule.

## In scope — deliverables
1. `docs/build/COVERAGE_MATRIX.csv` — one row per requirement id, columns EXACTLY:
   `id, level, spec_section, class, verdict, evidence, owning_tickets, tests, adrs, routing, note,
   required_domain, achieved_domain, owed_legs, accepted_scope` (the last four appended, never
   renamed). `verdict` ∈ BM-VERDICT-01: MET / MET-DIFFERENTLY(ADR-nnn|RISK-id) /
   MET-ENGINEERED(D-id;…) / PARTIAL / MISSING / AT-RISK-INTEGRATION / WAIVED(ADR-nnn) /
   N/A-RATIONALE, parameters `;`-separated; domains are BM-STATUS-01 layer words; `evidence` is
   never blank for MET or MET-DIFFERENTLY (a `path:line`, a test node id, or an ADR id).
2. `docs/build/CAPSTONE_GAP_ANALYSIS.md` — method + commands; a roll-up by verdict and by
   requirement family; the **seam hunt** (inter-ticket seams, dual-owned fields, cross-cutting
   requirements "subsumed by" something else, any composed path never run green end-to-end);
   the top gaps with the routing decision for each (fix in CAP.3 / accept as deviation /
   defer with a `DEFERRALS.md` row). Satisfies the capstone requirements of `docs/2_canonical_design_spec.md`.

## Out of scope
- Closing the gaps (CAP.3 owns closure) and composed execution (CAP.2 owns it). Reconciliation
  backlog/spec/integration (REC.1–REC.3 own those).

## Acceptance criteria
- [ ] every requirement id matching `REQ-[A-Z]+-[0-9]+` has exactly one matrix row with a verdict *(deterministic)*
- [ ] every MET / MET-DIFFERENTLY row cites concrete evidence (path:line / test / ADR) *(deterministic)*
- [ ] every MET-DIFFERENTLY row names an existing ADR or RISK row that names the id *(deterministic)*
- [ ] every MET-ENGINEERED row has non-empty `owed_legs`, each an OPEN/PARTIAL D-row that names the id *(deterministic)*
- [ ] no MET row cites an OPEN/PARTIAL D-row, and `achieved_domain ≥ required_domain` for every MET row *(deterministic)*
- [ ] every WAIVED row names an accepted ADR that quotes the operator verbatim and has a `## Revisit trigger` *(deterministic)*
- [ ] the verdicts were recorded before any `docs/build/runs/*` was read (stated in the report) *(agentic)*
- [ ] *(live-read)* The artifact this row writes cites the live state it describes: the CI read of every open PR in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id, `date -u`, result, sha256) no older than 24 h at the commit. A statement about production state with no such citation is removed, not written.
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR
No new implementation ownership. All original IDs below are acceptance consumers only; sole owners remain in the manifest.
The capstone/gap-analysis ids of `docs/2_canonical_design_spec.md` (matching `REQ-[A-Z]+-[0-9]+`).

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants` — the matrix re-checks each.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- This ticket owns `COVERAGE_MATRIX.csv`'s column set and applies the BM-VERDICT-01 vocabulary;
  downstream tickets consume them by name and never rename columns. A scoped operator
  acceptance never raises a verdict (`accepted_scope` set ⇒ verdict ≤ MET-ENGINEERED).

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.

A fresh independent CAP coordinator uses bounded read-only lenses explicitly allowed by decompose-spec: (1) source/identity/event originals and code, (2) persistence/security/witness/transport, (3) provider/UX/operator, (4) evaluation/economics/growth and all original/conditional obligations. Run at most two lenses concurrently, each≤40000 estimated tokens and≤0.35 actual W; each loads its exact owned ticket closures/current code and complete original requirement/OL slices, returns clause-level evidence/verdict/owed-leg rows. All narrative §§0–13 and appendices are covered across lenses plus deterministic full ID/locator conservation. Coordinator reads complete compact verdict/seam reports (budget12000 tokens), manifest/matrix routing (6000), selected conflict/original checks (8000), and review/orientation/final synthesis (14000), all within one40000-token cap including the header allowance, never whole-dumps the303799-byte narrative/1.16MB registry/code. Every independent verdict precedes any run-ledger read. A lens over budget is subdivided at the same capability seams; one full multidisciplinary assessment, no self-certification.
