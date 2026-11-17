# v0.9.1 build — handoff from Claude Code (Opus 5.5) to Devin (SWE-2 High)

Recorded 2026-11-16T18:51:55Z by claude-code/claude-opus-5-5/coordinator, at the ticket boundary after
FUND01.2, per operator decision B4 ("FUND01.1 + FUND01.2 (Recommended)"). Live state is always the ledger
`docs/build/LEDGER.md` CURRENT STATE; this file is the one-time handoff record. Read
[SETUP.md](SETUP.md) for the checkout, read boundary and chain mechanics, which stay in force.

## State at handoff

| item | value |
|---|---|
| ledger | `projectStatus: PAUSED`, `pauseRequested: true` (the B4 pause), `nextTicket: FUND02.1`, `lastCompleted: FUND01.2`, `chainTip: stevenvitali/enargeia-v09-fund01.2` |
| open PRs (stacked, unmerged) | #3 `stevenvitali/enargeia-v09-fund01.1` → `stevenvitali/enargeia-v09`; #4 `stevenvitali/enargeia-v09-fund01.2` → `stevenvitali/enargeia-v09-fund01.1` |
| hosted CI at handoff | `ci: pass #4@9cc0430 (check 43932348754) · stack: #3 pass` before this record's commit; re-read after it |
| local checks | `make lint` clean; `make test` 215 passed (Docker harness, PostgreSQL 18.6) |
| build memory | `check-build-memory.sh .` 0 violations; history `06df9b10..9cc0430` 0 violations |
| landed | FUND01.1 (exact denied J1 base, PG18 harness, CI; ADR-001/002); FUND01.2 (sole integrated J1 installer `install`/`dry_run`/`verify_installation`/`require_complete_installation`, shared `j1_db` fixture; ADR-003/004) |

## Resuming in Devin (harness switch)

1. Clone `https://github.com/SteveVitali/Enargeia.git` (private; the operator grants Devin access) into a
   fresh directory. That fresh clone **is** the isolated read boundary (SETUP.md); a Devin machine never has
   the original checkout. Check out `stevenvitali/enargeia-v09-fund01.2` (the chainTip).
2. Clone `https://github.com/SteveVitali/agent-skills.git` and check out commit
   `e981ec57d487a2c41d416672483b5a4df15b1233`. Use its `skills/orchestrate-build`, `skills/implement-spec` and
   `skills/build-memory` (validator: `bash <agent-skills>/skills/build-memory/scripts/check-build-memory.sh .`,
   history mode `--range BASE..HEAD`; CI read:
   `bash <agent-skills>/skills/orchestrate-build/scripts/ci-boundary.sh --ledger docs/build/LEDGER.md --ticket <ID> --stack`).
   If a newer skills commit is used, record it in the harness-switch entry.
3. Environment (see the AGENTS.md "Engineering commands" section and ADR-001):
   - **Python 3.13.18 must be installed separately.** `uv` 0.12.6 cannot download that CPython build; CI uses
     `actions/setup-python` for the same reason. Then `make setup` (`uv sync --locked`).
   - **PostgreSQL:** Docker able to pull and run the digest-pinned `postgis/postgis:18-3.6` image (an
     **amd64-only** image), or `ENARGEIA_TEST_PG_DSN` pointing at a disposable PostgreSQL 18 + PostGIS 3.6
     server. Database tests fail loudly, never skip, when neither exists.
   - `gh` authenticated for the repo (branch push, PR create, check reads only).
4. Record the switch before dispatching anything, at this boundary:
   - Set CURRENT STATE `harness:` to the actual `<harness>/<model-id>/<tier>` (for example
     `devin/swe-2-high/<tier>`, using the model identifier Devin actually exposes), set `dispatchTarget:` to
     the tier really used, and set `pauseRequested: false` and `projectStatus: IN_PROGRESS` on the operator's
     resume instruction.
   - Append a PHASE LOG `harness-switch` entry: old `claude-code/claude-opus-5-5/coordinator` → new, the
     reason, and the operator's resume words verbatim.
   - Re-run orient, the validator and the CI read before the first Devin ticket (orchestrate-build §0).
   - Commits carry the trailer Devin's harness supplies for the actual model; never reuse the Claude trailer.
5. Then run FUND02.1 (`docs/tickets/107_FUND02.1__additive-platform-and-engine-storage-schema.md`) on
   branch `stevenvitali/enargeia-v09-fund02.1`, forked from the chainTip, PR targeting
   `stevenvitali/enargeia-v09-fund01.2`.

## Rules that carry over unchanged

- **One genuinely fresh context per ticket**, running the full installed implement-spec: plan, tests,
  implementation, self-review, an **independent review in a separate fresh context** (record its actual
  harness/model/effort), corrections, PR, CI read and durable closeout. Never accumulate tickets in one
  context.
- **mergePolicy OPERATOR:** never merge, approve or retarget a PR to `main`. The operator merges.
- Every worker reads the **full current `docs/tickets/DEFERRALS.md`** first, and AGENTS.md →
  `docs/build/planning/v09/worker-context.md` → the manifest globals and its own rows.
- Code and isolated testing only. No source acquisition, held data or metadata, permission renewal, new
  paid services or model calls, deployment, publication, production mutation or messages beyond the PR
  workflow. HUMAN markers H101–H105 stay PENDING; never infer an appointment, authority, label, budget,
  observation or acceptance. Fixture success is never runtime, source, human or commercial evidence.
- Distinguish locally passing checks from hosted CI; quote the `ci:` line ci-boundary prints.
- Every date from `date -u`; records append-only; secrets never in any ledger.

## Lessons from the first two tickets

- **ADRs cannot be edited once committed,** even on an unmerged branch: the history checker treats them as
  landed contracts. Get an ADR right before its first commit, or amend with a new ADR (as ADR-004 amends
  ADR-001). FUND01.1 had to squash its own unmerged branch and `--force-with-lease`; avoid that.
- **DEFERRALS status flips need a new date.** `check-history` accepts an OPEN→DONE flip only if the row gains
  a `date -u +%F` date it did not already contain, so a row cannot be flipped on the day it was opened.
  **D-FUND01.1-2 is verified by FUND01.2 (evidence already in the row) and must be flipped to DONE by the
  first boundary run on a date after 2026-11-16** — that is FUND02.1's run unless the operator does it first.
  Recorded as finding F-005.
- **The independent reviewer earns its cost:** it found a superuser/RLS bypass in the FUND01.1 test harness
  and two major gaps in FUND01.2 (column-grant detection; rolled-back dry-run evidence accepted as an
  installation). Keep it fresh and give it the contract and code, not the author's conclusions.
- CI runs once per PR head (`pull_request`); `push` runs only for `main` (ADR-004).

## Context budget — measured overrun of the 256k contract

The tickets were sized for a fresh, noncompacted 256k window. Measured on Opus 5.5 (1M window), these are
the subagent token totals Claude Code reported and the workers' own rough self-estimates:

| ticket | plan estimate | worker (self-reported) | its independent reviewer (self-reported) | harness total (worker + reviewer) |
|---|---|---|---|---|
| FUND01.1 | ≈93k | ≈180k | ≈157k | 374,544 |
| FUND01.2 | 89.6k | ≈300k | ≈185k (two rounds) | 463,348 |

The self-reports are rough, and an Opus worker with a 1M window had no reason to economize. Even so,
FUND01.2's worker alone likely exceeded 256k. A FUND01.2-sized ticket run the same way would not fit
Devin's window without compaction, and the contract forbids relying on compaction or dropping obligations.
The common mandatory reads alone are about 205 KB (AGENTS.md, worker-context, full DEFERRALS, manifest,
ledger, ticket, implement-spec SKILL, build-memory layout) before packet sources, code and test output.

Therefore, before each Devin dispatch (orchestrate-build §0 "dispatch-vs-sizing coherence" and the
authorization's sizing clause):

- Assess the complete-run budget for that ticket in the actual Devin harness. Read big files by exact
  section; keep test output terse (`pytest -q`, tail on failure).
- Run the independent review in its own fresh context so it does not consume the worker's window.
- Treat FUND02.1 as a measured pilot: record the actual peak context in its run ledger. If a worker nears its
  window, or the harness compacts or truncates, stop at that boundary, record it, and bring the evidence to
  the operator. Do not continue on a compacted context. The remedy is a bounded, independently reviewed
  scoped extension or split, decided before execution.

## Open items carried to later owners (ledger OPEN FINDINGS)

- F-001 — default PUBLIC USAGE on J1 types is never revoked (unreachable today) → FUND03 privilege isolation.
- F-003 — the canonical tenant policy on `j1_contract.document` leaves the J1 "dedicated shared writer"
  for tenantless rows no path without BYPASSRLS → FUND03 / OPS02.
- F-004 — the installer refuses any extension other than `plpgsql`; right for test databases, possibly too
  strict for a managed production database → OPS04 (noted in ADR-003).
- F-005 — the same-day flip limit above; D-FUND01.1-2 flip owed.
- Operator question (not blocking): ADR-003 reads AC1's "run full installation and rollback" as
  transactional rollback only, with no post-commit uninstall (dropping schemas is a custodian decision
  under G5). The operator may confirm or direct otherwise.

## 2026-11-16T19:04:45Z — switch deferred (decision B5)

The operator chose to run a few more tickets on the Claude Code / Opus 5.5 drive first (LEDGER GATE DECISIONS
B5). The procedure above still applies at the actual switch; that boundary refreshes the state table
(ledger keys, open PRs, CI line) in a new dated section here rather than editing the one above.

## 2026-11-17T00:03:55Z — state at the switch (after FUND04)

The Opus 5.5 drive ran FUND02.1, FUND02, FUND03 and FUND04 under decision B5 and paused at its proposed
seam. This section replaces the state table above for the switch; the procedure above is unchanged except
as noted here.

| item | value |
|---|---|
| ledger | `projectStatus: PAUSED`, `pauseRequested: true`, `nextTicket: SEM00F` (row 111), `lastCompleted: FUND04`, `chainTip: stevenvitali/enargeia-v09-fund04` |
| merged by operator | PRs #3–#8 into `main` (`main` at e47caca). See OPEN FINDINGS F-017. |
| pending PR | the FUND04 closeout + coordinator records, `stevenvitali/enargeia-v09-fund04` → `main` (operator merges) |
| local checks at the seam | `make lint` clean; `make test` 782 passed (PostgreSQL 18.6); validator and history 0 violations |
| landed ADRs | ADR-001 … ADR-012 |

Changes to the resume steps:

- **Base for the next ticket.** If the closeout PR is merged, fork SEM00F from `origin/main` and open its PR
  against `main`; record that base in the run ledger and the PHASE LOG `done` entry, and set `chainTip` to the
  new ticket branch at closeout as usual. If it is not yet merged, fork from
  `stevenvitali/enargeia-v09-fund04` and target that branch, so the PRs stack.
- **Consumer entrypoints.** Storage-database consumers call `fund02_1.require_complete_installation`;
  isolated installations call `isolation.require_isolated_installation` (AGENTS.md).
- **Every schema-adding ticket** must revoke PUBLIC USAGE on its own new types and extend `verify_isolation`
  (F-013).
- **CI read before closeout records exist:** use `ci-boundary.sh --pr <n> --stack` (F-016).
- **Regenerate the ADR index** after adding an ADR, before pushing (FUND03's first CI run failed on it).
- **Flip D-FUND01.1-2 to DONE** at the first boundary dated after 2026-11-16 (F-005).
- **Before SEM00F and the DATA00 tickets:** the coordinator flagged that rows 113 (DATA00F0) and 114
  (DATA00F1) have word-for-word identical scope text and leftover planning notes in their headers; review
  both contracts before dispatching them.
- **Before DISC03A:** confirm the owner of the G3 §6 fetch validator / archive / parser-sandbox threat cases
  (F-012).

Measured context, Opus 5.5 workers (estimates reported by the workers; harness totals include the reviewer):

| ticket | worker peak (est.) | reviewer (est.) | harness total |
|---|---|---|---|
| FUND02.1 | ≈200k | ≈120–150k | 426,045 |
| FUND02 | ≈190k | ≈181–200k | 382,971 |
| FUND03 | ≈290k | ≈150k peak | 502,142 |
| FUND04 | ≈230–260k | ≈211k (round 1) | 476,778 |

Every Opus worker exceeded the 89.6k target, and FUND01.2, FUND03 and FUND04 likely exceeded 256k. The
FUND02.1 pilot plan above (measure, stop at the boundary on approach or compaction) applies to SEM00F.

Note 2026-11-17T00:04:29Z: D-FUND01.1-2 has now been flipped to DONE by the coordinator; that resume step is complete.

## 2026-11-17T17:53:06Z — state at the switch (after DATA00F0)

This section supersedes the earlier "state at the switch" sections. The original procedure at the top still applies, except where this section changes it.

| item | value |
|---|---|
| ledger | `projectStatus: PAUSED`, `pauseRequested: true`, `nextTicket: DATA00F1` (row 114), `lastCompleted: DATA00F0`, `chainTip: stevenvitali/enargeia-v09-data00f0` (merged) |
| `main` | `53b2a31` (PRs #3–#14 merged by the operator). The wrap-up records PR that adds this section is merged last. |
| landed, in order | FUND01.1 #3 · FUND01.2 #4 · FUND02.1 #5 · FUND02 #6 · FUND03 #7 · FUND04 #8 · records #9/#10 · AMEND01 (110a) #11 · SEM00F #12 · DATA00J0 #13 · DATA00F0 + replacement-review repair #14 |
| decisions | ADR-001 … ADR-021; operator rulings LEDGER GATE DECISIONS B1–B22; amendments AM-01…AM-04 (docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md) |
| tests at the switch | `make lint` clean; `make test` 1299 passed (PostgreSQL 18.6) |
| unverified partial work | branch `stevenvitali/enargeia-v09-data00f1-opus-wip` (62d9959), the interrupted DATA00F1 worker (F-026). **Not a chain base and not evidence.** Re-run DATA00F1 from `main` in a fresh context. You may ignore that branch entirely. |

### Resume changes

- **Base.** The operator merges each PR soon after it is green. Fork each ticket from `origin/main` if the previous ticket's PR is merged. Otherwise fork from the previous ticket's branch and target it, so the PRs stack.
- **Harness switch.** Record it per the procedure above. Old harness: `claude-code/claude-opus-5-5/coordinator`.
- **Independent review in Devin.** Every ticket needs a review in a separate fresh context that gets the contract, sources and diff, never the author's conclusions. In Devin, run it as a separate Devin session (or a child session, if your harness provides one). Record its actual identity and model. Never let the author context review itself.
- **Effort is unverified (F-025).** Record the actual model, effort and harness as your harness reports them, and don't claim more.
- **Pre-dispatch duties still open:**
  - **SEC01 (124a):** preflight its size, and split at the egress vs sandbox/archive seam if it does not fit.
  - **ADMIN01A/B:** dated root notes and corrections are in their contracts. The corrections were not re-reviewed, because the subagent quota was exhausted. The ADMIN01A worker's independent review must cover them.
  - **F-018:** stop and ask the operator before any runtime grant on `job`, `outbox`, `evaluation_unit`, `origin_reference`, `effect_witness_binding` or `reconciliation_unit`.
  - **AM-04:** the first ticket that writes `engine_p2.engine_delivery` implements it (D-AMEND01-3).
  - **D-DATA00J0-2:** verified, opened 2026-11-17. Flip it to DONE at the first boundary dated after that.
- **Registry and validator.** Use `engine.data.data00f0` (`f0_registry`, `f0_validator`, `json_instance`). Never create a second registry, codec, digest or loader (AGENTS.md consumer notes).
- **Context: stop rather than compact.** Every Opus worker exceeded its plan estimate. Measure each Devin ticket, and if a run approaches the window or the harness compacts, stop at the boundary and report.

### Measured context (Opus 5.5; worker peak and reviewer are self-estimates; harness total includes the reviewer)

| ticket | plan | worker peak | reviewer | harness total |
|---|---|---|---|---|
| FUND01.1 | ≈93k | ≈180k | ≈157k | 374,544 |
| FUND01.2 | 89.6k | ≈300k | ≈185k | 463,348 |
| FUND02.1 | 89.6k | ≈200k | ≈150k | 426,045 |
| FUND02 | 89.6k | ≈190k | ≈200k | 382,971 |
| FUND03 | 89.6k | ≈290k | ≈150k | 502,142 |
| FUND04 | 89.6k | ≈230–260k | ≈211k | 476,778 |
| AMEND01 | ≈119k | ≈230k | ≈246k | 441,576 |
| SEM00F | 89.6k | ≈215k | ≈204k | 382,900 |
| DATA00J0 | 86.6k | ≈175k | ≈150k | 352,492 |
| DATA00F0 | 107.2k | ≈200k | ≈130k | 378,974 |

