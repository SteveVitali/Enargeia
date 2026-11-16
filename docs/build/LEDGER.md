# Build ledger — the machine-state file
<!-- Archived exact pre-v09 ledger → docs/build/reports/ledger-archive/pre-v09-1fae47e7059eb823.md, sha256 1fae47e7059eb8239d35d72c223cf23ad1642cf53d410f4264d4c546a31ccd3e -->
<!-- Archived exact pre-SETUP head (lines 1–39) → docs/build/reports/ledger-archive/pre-setup-cb19e6ebe5daa56b.md, sha256 cb19e6ebe5daa56b00536c822333f45884fccb1891fbde1d36276be0526300d6 -->

> **OPERATING MODE.** Build AUTHORIZED and IN_PROGRESS (operator authorization 2026-11-16, verbatim in
> `docs/build/planning/v09/build-authorization-2026-11-16.md`). Recover from `AGENTS.md`, then
> `docs/build/planning/v09/SETUP.md` (paths, read boundary, harness, dispatch), then this head.
> Research, design adoption and decomposition stay DONE; do not restart them.
> - **Orient:** read the ledger head through OPEN FINDINGS, current RETURN PASS rows, last three PHASE LOG entries, and next manifest row/contract; never read growing run ledgers wholesale.
> - **Clock:** every new record uses actual `date -u`; source permissions and observation horizons are not advanced by a build clock.
> - **CI:** record current pushed-head checks and every open stack ancestor at each boundary; no stacking on red/pending/unknown. Local-only results are `locally-green`, never hosted success.
> - **Records:** preserve append-only history, exact gate words and per-AC evidence layers; no living-record count/status pins.
> - **Boundary:** the isolated build checkout defined in SETUP.md (a fresh clone of published `origin/main`, no held files or held metadata) is the only authorized read/validation/CI boundary. Never read, stat or enumerate the original `/Users/stevenvitali/Enargeia` checkout.
> - **Authority:** this build grants code and isolated testing only — no source acquisition, held data, permission renewal, paid services/model calls, deployment, publication, production mutation or messaging beyond the GitHub PR workflow. mergePolicy OPERATOR: never merge.
> - **Harness:** record the actual harness/model in CURRENT STATE, run headers, PHASE LOG and commit trailers; switch only at a ticket boundary on the operator's words.
> - **Digest:** boundaries preserve current CI, source/rights/human owed work and achieved layers. No live account, source, probe or production authority follows from a template.

## CURRENT STATE

```
projectStatus:   IN_PROGRESS        # NOT_STARTED | IN_PROGRESS | BLOCKED | PAUSED | DONE
nextTicket:      FUND02
lastCompleted:   FUND02.1
blockedOn:       (nothing)          # REAL blocks only; a pending gate is a RETURN PASS row
pauseRequested:  false
returnPass:      (none)             # comma-separated ticket ids only
manifest:        docs/tickets/00_MANIFEST.md
canonicalSpec:   docs/2_canonical_design_spec_v0.9.1.md
memoryRoot:      docs/build
dispatchTarget:  subagent
buildWorktree:   /Users/stevenvitali/Enargeia-v09-build
buildBranchBase: stevenvitali/enargeia-v09
pinnedBaseSha:   8dc9d694e060a2031e3e330ce6895392a10b14c8
chainTip:        stevenvitali/enargeia-v09-fund02.1
benchmarkSet:    PENDING_CREATE
autonomy:        auto
mergePolicy:     OPERATOR           # NONE | OPERATOR | AUTO-BOTTOM-UP
round:           1
harness:         claude-code/claude-opus-5-5/coordinator   # optional: <harness>/<model-id>/<tier>
updatedAt:       2026-11-16T20:16:41Z
```

## OPEN FINDINGS

(none — carry cross-ticket findings here; not per-ticket blocks)
- 2026-11-16T17:51:35Z · F-001 · from FUND01.1 · The original J1 SQL never revokes PostgreSQL's default PUBLIC USAGE on the types it creates. It is unusable today because schema USAGE is revoked; FUND01.1 tests assert exactly that. Owner to decide: whoever owns runtime grants (FUND01.2 final guards / FUND03 privilege isolation). Do not change the canonical base bytes. · OPEN
- 2026-11-16T17:51:35Z · F-002 · from FUND01.1 (coordinator brief error) · CI runs on both push and pull_request, so each PR head runs twice. Coordinator direction: limit `push` to `main`; FUND01.2 applies it as a recorded coordinator-directed change. · OPEN
- 2026-11-16T18:51:55Z · F-002 · resolution · FUND01.2 limited `push` to `main` (ADR-004; test pins the trigger block); PR #4 heads b6b5235 and 9cc0430 each ran exactly once as `pull_request`. · RESOLVED
- 2026-11-16T18:51:55Z · F-001 · routing · FUND01.2 did not change canonical bytes; its tests assert the type USAGE is the only non-owner privilege and unusable without schema USAGE. Owner: FUND03 (privilege isolation) decides any REVOKE. · OPEN
- 2026-11-16T18:51:55Z · F-003 · from FUND01.2 · The canonical tenant-isolation policy on `j1_contract.document` blocks every role that is neither superuser nor BYPASSRLS (owner included) from reading or writing tenantless rows, so the J1 "dedicated shared writer" has no path yet. Owner: FUND03 / OPS02. · OPEN
- 2026-11-16T18:51:55Z · F-004 · from FUND01.2 · The installer refuses any extension other than `plpgsql`; correct for test databases, possibly too strict for a managed production database (ADR-003). Owner: OPS04. · OPEN
- 2026-11-16T18:51:55Z · F-005 · from FUND01.2 · check-history accepts a DEFERRALS status flip only when the row gains a date it lacked, so a row cannot flip on its opening date. D-FUND01.1-2 is verified (evidence in the row) but stays OPEN; the first boundary run on a later date (FUND02.1 unless the operator acts first) flips it to DONE. Validator behavior is upstream agent-skills. · OPEN

## GATE DECISIONS

<!-- Append rows at the END, newest last. date = `date -u +%FT%TZ` at receipt; answer = the operator's
     exact words in quotes + channel; consequence = the recorder's labelled reading; kind ∈ decision |
     pre-authorization | confirmation | waiver | correction. A decomposition never writes a decision row. -->
| date | ticket | gate | item | answer (verbatim) | consequence | kind |
|---|---|---|---|---|---|---|
| 2026-11-16T17:02:28Z | SETUP | build-authorization | B1 | "I explicitly authorize SETUP and implementation of the accepted v0.9.1 build plan, including local development, isolated test environments, required verification, commits, branch pushes and stacked GitHub pull requests. This supersedes the earlier planning-only/no-implementation restrictions for this new phase." (Claude Code chat; full text in docs/build/planning/v09/build-authorization-2026-11-16.md; received at or before the stated read time) | Recorder's reading: build may run SETUP and tickets in an isolated checkout with stacked PRs. Grants no source/held/external/paid/deploy/publish/merge act, human appointment, truth label, budget or gate answer. | decision |
| 2026-11-16T17:02:28Z | SETUP | harness | B2 | "I want the bulk of this build to be done in Devin with their cheap SWE-2 High 256k context model (fine-tuned kimi k3, I believe from Cognition). But since it's a brand new repo, I want to do the first ticket or few with Claude Opus 5.5 1M on high effort to ensure we get the build and basic repo structure and stuff off to a good and robust start." (Claude Code chat) | Recorder's reading: initial tickets run in Claude Code on Claude Opus 5.5 (high effort); later tickets move to Devin SWE-2 High, each move a PHASE LOG harness-switch at a ticket boundary. The GPT-6 Astra/Sol allocation in the pasted resume prompt is not available in this harness and is not claimed. | decision |
| 2026-11-16T17:02:28Z | SETUP | hosted-ci | B3 | "Add CI in FUND01.1 (Recommended)" (Claude Code AskUserQuestion; option text: "Worker adds .github/workflows with a PG18 service container, pytest and the validator. Boundaries record real hosted check results.") | Recorder's reading: FUND01.1 adds a GitHub Actions workflow; uses the plan's included Actions quota on a private repo; no other paid service. | decision |
| 2026-11-16T17:02:28Z | SETUP | harness-scope | B4 | "FUND01.1 + FUND01.2 (Recommended)" (Claude Code AskUserQuestion; option text: "Together these produce the complete integrated J1 schema installation that everything else builds on. Natural seam to hand off at.") | Recorder's reading: the Opus 5.5 portion covers FUND01.1 and FUND01.2; the coordinator then prepares the Devin handoff and pauses at that boundary. | decision |
| 2026-11-16T19:04:45Z | FUND02.1 | harness-scope | B5 | "Don't worry about ticket splits just yet. Can you look at the upcoming tickets and let me know what they include? I think I want you to churn through a few more tickets with the current Claude-based orchestrate-build drive we're on currently before we switch over" (Claude Code chat) | Recorder's reading: lifts the B4 pause; the Opus 5.5 drive continues for a few more tickets before the Devin switch. Coordinator proposes the seam after FUND04 (completing the FUND02.1–FUND04 foundation core); the operator may stop it sooner or later. Ticket splits are not to be pursued now. DEVIN_HANDOFF.md stays the switch procedure; its state table is refreshed at the actual switch. | decision |

## RETURN PASS

| ticket | gates | what the operator must do | re-run line |
|---|---|---|---|

## PHASE LOG — Round 1

<!-- The LAST region and the only append target: new entries go at EOF; a new round opens
     `## PHASE LOG — Round <n>`. One entry per event, <= 2 KiB, no markup before the kind:
     `<date -u +%F> — <ID> <kind> — branch · PR · base · summary · **Verify:** … · **Deferrals:** … · **Deviations:** … · chainTip → … · next → …`
     with optional `· ci: … · layer: … · harness: …`. kind ∈ done | blocked | inserted | split | gate |
     pause | round | correction | restored | repair | harness-switch | retroactive. A repair names its gap:
     `repair — close: <what> (<worker>, why)` / `repair — ci: #<n> read pass`; a second close repair in a
     round sets blockedOn. -->

- 2026-11-12 — ROUND1 round — Seeded from `docs/2_canonical_design_spec.md`; 27 engineering tickets (candidate count, subject to frozen review), full CAP/GATE/REC/DOC tail; plan revisable by scoped extend before execution. No branch, PR, implementation or external act. **Verify:** candidate review and tree validation pending. **Deferrals:** none opened by code. **Deviations:** none adopted. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator
- 2026-11-12 — ROUND1 correction — Final reviewed seed replaces the preliminary count:34 engineering,8 ordinary full-tail contracts,7 gates,5 human markers,5 future skeletons;59 chain rows. Independent Phase-4 PASS and affected R1/R2/R3/C1 closures; exact reviewed inventory and full report in planning handoff. **Verify:** final saved-tree validation recorded in `planning/2026-11-12_decomposition-handoff.md`; no runtime proof. **Deferrals:** all original conditional/source/human/observation duties retained in manifest/DEFERRALS. **Deviations:** none to specification; isolated validator boundary and parser warning disposition recorded. No branch, PR, implementation or external act. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator

- 2026-11-16 — ROUND1 correction — Reviewed v0.9.1 seed after O204/O205 and approved A3; predecessor59 contracts unchanged/inactive; 99 engineering tickets plus full tail/markers/skeletons. No branch, PR, implementation or source/external act. Verify: independent review and actual saved-tree check evidence in HANDOFF.md. Deferrals: full old duties preserved with successor routing. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator
- 2026-11-16 — SETUP harness-switch — codex-desktop/model-not-exposed/coordinator → claude-code/claude-opus-5-5/coordinator · reason: operator assigned the first tickets to Claude Opus 5.5 (1M, high effort) in Claude Code; bulk later in Devin SWE-2 High · operator: "I want to do the first ticket or few with Claude Opus 5.5 1M on high effort to ensure we get the build and basic repo structure and stuff off to a good and robust start." (2026-11-16T17:02:28Z, claude-code chat)
- 2026-11-16 — SETUP done — branch stevenvitali/enargeia-v09 · PR none (base branch) · base 8dc9d694 · Durable fresh clone /Users/stevenvitali/Enargeia-v09 of published origin/main (commit, tree 6f77d2d0, 1877 tracked files and canonical/packet/prompt SHA256 all equal the handoff); worktree /Users/stevenvitali/Enargeia-v09-build; isolated read boundary recorded in planning/v09/SETUP.md. No baseline build/test exists (documentary tree). benchmarkSet left PENDING_CREATE (no agentic benchmark needed yet). **Verify:** unmodified check-build-memory.sh on the actual worktree exit 0, 0 violations, 0 warnings, before the SETUP edits. **Deferrals:** none. **Deviations:** durable clone instead of the temp /var/folders checkout (macOS sweeps it; build spans weeks); fallback the operator named. chainTip → stevenvitali/enargeia-v09 · next → FUND01.1 · ci: none-declared (locally-green) · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — HUMAN-H101 gate — Scheduled at SETUP; readout readouts/HUMAN-H101.md PENDING. Isolated checkout part established under operator authorization B1; verifier/continuity owner and runtime environment not appointed. Blocks OPS04, PROOF04. Code tickets proceed under the marker's D-row rule. · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — HUMAN-H102 gate — Readout readouts/HUMAN-H102.md PENDING; trigger before each source act; none scheduled by isolated tickets. · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — HUMAN-H103 gate — Readout readouts/HUMAN-H103.md PENDING; trigger before actual label/outcome collection. · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — HUMAN-H104 gate — Readout readouts/HUMAN-H104.md PENDING; trigger before each budget-dependent actual act. · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — HUMAN-H105 gate — Readout readouts/HUMAN-H105.md PENDING; trigger at mounted workbench journeys before human/accessibility claims. · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — FUND01.1 done — branch stevenvitali/enargeia-v09-fund01.1 · PR #3 · base stevenvitali/enargeia-v09@4486e0da · Exact denied J1 base (original lines 1-1213, sha256 88bc676d…) packaged and byte-verified with BASE identity, ordered statements, assembly binding, declared/catalog inventories, type/constraint snapshot and fail-closed LATER_GUARDS probe for FUND01.2; uv Python 3.13.18 + psycopg 3.3.8 toolchain, Makefile, shared PG18 harness (tests/conftest.py), GitHub Actions CI with PG18 service and pinned validator. **Verify:** make lint clean; make test 96 passed on PostgreSQL 18.6 (postgis/postgis:18-3.6 digest 4a43e3c3…); fresh-context independent review (1 major harness defect + 5 minors fixed); validator tree + history 4486e0da..HEAD exit 0 · **Deferrals:** opened D-FUND01.1-1 (P, HUMAN-H101), D-FUND01.1-2 (H, FUND01.2); closed none · **Deviations:** none to SQL/spec; ADR-001 toolchain/harness/CI, ADR-002 artifact interface · chainTip → stevenvitali/enargeia-v09-fund01.1 · next → FUND01.2 · ci: pass #3@78f62b7 (check 43921585441; check 43921572098) · layer: fixture-verified (runtime withheld, D-FUND01.1-1) · harness: claude-code/claude-opus-5-5/subagent
- 2026-11-16 — FUND01.2 done — branch stevenvitali/enargeia-v09-fund01.2 · PR #4 · base stevenvitali/enargeia-v09-fund01.1@06df9b10 · Sole integrated J1 installation: FUND01.1 base via load_base() + byte-pinned tail (lines 1214-1853), full SHA 45f3d52f… and pinned 645-statement order; atomic install/dry_run (READ COMMITTED, singleton lock, refuses non-empty/incompatible targets, grants nothing); verify_installation (declared objects, later guards, final functions, 44 contract typed guards, catalog rows, no runtime privileges, pinned definition digest); evidence binds assembly_binding(). CI push limited to main (F-002, ADR-004). **Verify:** make lint clean; make test 215 passed on PostgreSQL 18.6 (also via ENARGEIA_TEST_PG_DSN); independent review 2 major + 7 minor fixed and rechecked; validator tree + history 06df9b10..HEAD exit 0 · **Deferrals:** opened D-FUND01.2-1 (P, HUMAN-H101); D-FUND01.1-2 verified and annotated, DONE flip blocked same-day by check-history status-date (flip at next boundary); D-FUND01.1-1 open · **Deviations:** none to SQL/spec; ADR-003, ADR-004; F-001 left to FUND03 · chainTip → stevenvitali/enargeia-v09-fund01.2 · next → FUND02.1 · ci: pass #4@b6b5235 (check 43931718098) · stack: #3 pass · layer: fixture-verified (runtime withheld, D-FUND01.2-1) · harness: claude-code/claude-opus-5-5/subagent
- 2026-11-16 — FUND01.2 pause — branch stevenvitali/enargeia-v09-fund01.2 · PR #4 · base stevenvitali/enargeia-v09-fund01.1@06df9b10 · Opus portion complete per operator decision B4 ("FUND01.1 + FUND01.2 (Recommended)"); coordinator confirmed the FUND01.2 close (ledger, BUILD_INDEX, runs/pr, ADR-003/004) and paused for the Devin harness switch. Handoff: planning/v09/DEVIN_HANDOFF.md (environment, harness-switch steps, lessons, measured context overrun vs the 256k contract). · **Verify:** check-build-memory 0 violations; history 06df9b10..9cc0430 0 violations; make lint clean; make test 215 passed (PG 18.6); chain descends from origin/main 8dc9d694 · **Deferrals:** D-FUND01.1-2 verified, DONE flip owed at the next later-dated boundary (F-005); D-FUND01.1-1, D-FUND01.2-1 OPEN under HUMAN-H101 · **Deviations:** none · ci: pass #4@9cc0430 (check 43932348754) · stack: #3 pass · chainTip → stevenvitali/enargeia-v09-fund01.2 · next → FUND02.1 after operator resume in Devin · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — FUND02.1 pause — pause lifted on operator decision B5 (verbatim in GATE DECISIONS); Opus 5.5 drive continues, proposed seam after FUND04. pauseRequested → false, projectStatus → IN_PROGRESS · ci: pass #4@9220a1b (check 43933512924) · stack: #3 pass · chainTip → stevenvitali/enargeia-v09-fund01.2 · next → FUND02.1 · harness: claude-code/claude-opus-5-5/coordinator
- 2026-11-16 — FUND02.1 done — branch stevenvitali/enargeia-v09-fund02.1 · PR #5 · base stevenvitali/enargeia-v09-fund01.2@f9137cfc · Exact byte-pinned platform overlay (313 stmts, sha256 6ab3d5b1…) then D201 (109 stmts, ea84e76e…) installed after the exact J1 installation, once, one transaction under the shared migration lock, plus the D201-assigned schema_catalog row; PostGIS 3.6 in public is an admin prerequisite; verify proves J1 unchanged except the exact 5-key D201 delta (restores FUND01.2's pinned digest), storage digest 56d6d7bc…, bodies compile, no grants, memberless NOSUPERUSER NOBYPASSRLS owner, no undeclared rules/collations/options. **Verify:** make lint clean; make test 344 passed on PostgreSQL 18.6 / PostGIS 3.6.4; independent review 2 major + 10 minor/nit fixed, recheck 2 minor/nit fixed; validator tree + history f9137cfc..HEAD exit 0 · **Deferrals:** opened D-FUND02.1-1 (P, HUMAN-H101), D-FUND02.1-2 (D, canonical check_page_tokens defect, operator amendment); D-FUND01.1-2 flip still same-day blocked (F-005) · **Deviations:** none to canonical bytes; overlay stmt 59 executed with check_function_bodies off (fails closed), operator confirmation pending with ADR-003 rollback reading; ADR-005, ADR-006 · chainTip → stevenvitali/enargeia-v09-fund02.1 · next → FUND02 · ci: pass #5@bc59cbe (check 43947467338) · stack: #4 #3 pass · layer: fixture-verified (runtime withheld, D-FUND02.1-1) · harness: claude-code/claude-opus-5-5/subagent
