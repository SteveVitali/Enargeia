# DATA02A — single canonical transaction, effect and frontier kernel

Spec: docs/tickets/128_DATA02A__single-canonical-transaction-effect-and-frontier-kernel.md (incl. the 2026-12-23T21:10:10Z coordinator dispatch note)
Base: 80fc1357 (DISC04 tip aa61e6b6 + the coordinator's DATA02A dispatch commit)
Branch: data02a-work (worktree /Users/stevenvitali/Enargeia-wt/data02a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc04 while #72 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T21:11:28Z (the run's first `date -u`)
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole, every dated note through DISC03B), SETUP.md, worker-context.md, docs/tickets/DEFERRALS.md
(the rule preamble, every section heading, and in full every row and note bearing on this ticket:
D-DATA00F1-1..6, D-FUND06-1..8, D-OPS02-1/-2, D-AMEND01-1..3, D-ADMIN01B-1..5, D-OPS03-10), the LEDGER
head through CURRENT STATE, the open findings named in the dispatch (F-018, F-050, F-051) and the last
PHASE LOG entries, the manifest's global sections (How to build through Out of scope) and row 128, the
ticket in full (initial load and again at gap closure), the four mandatory packet files in full
(companion.json decoded with its own rule: 120 selections, 4 owned edges, every dictionary value;
owning-sections.md; schema.sql; requirements-owner.json), architecture.md and conventions.md (relevant
sections). The companion's selected D201/D202 fixture nodes are byte-equal to the installed files (D202's
installed SHA-256 is 203b05c6…, the companion's 97f273ef… is the effective-index overlay identity).

## Requirements

| id | disposition |
|---|---|
| original slice DATA02 | contributor (TX-A, effects, groups, frontiers; DATA08 owns the composed A-stateful acceptance) |
| REQ-P2-ARCH-0001 | consumer only (owner DATA03B); TX-A and vector validation contribute at the engineered/fixture layers |
| REQ-P2-RES-0001 | consumer only (owner RES01B) |
| REQ-P2-RES-0005 | consumer only (owner RES03) |
| REQ-P2-RES-0010 | consumer only (owner RES04C) |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | engineered | `engine.canonical_commits`: the decoder (one validator, codec fingerprint, exact participant set), the one dispatch port (exact `validator_version`, one current revision per id; none installed: never executed), TX-A over the kernel's `require_effect_authority`, frontiers, exact artifacts; test_proposal_decoding.py (16), test_subtype_dispatch.py (10) |
| AC2 | fixture-verified | the nine cases below; test_knowledge_vectors.py (17), test_atomic_acceptance_pg.py (15), test_effect_identity_pg.py (10), test_transaction_guards_pg.py (26), test_commit_races_pg.py (3), test_commit_inspection_pg.py (5) |
| AC3 | staging-verified layer: mounted fixture run only (D-DATA02A-9) | tests/engine/workbench/commits/test_commit_routes_pg.py (16) against a real PostgreSQL store; frontend/tests/browser/canonical-commits.spec.ts (4, keyboard): blocked without owner, first use with an empty collection, collection precondition, the commit, receipt/history/dependencies, stale-head refusal keeping the draft, lost answer → outcome unknown → lookup unknown; shipped runtime 503 |
| AC4 | fixture-verified (staging leg D-DATA02A-9) | changed digest (effect_conflict before any shortcut), stale head and fence, changed policy epoch/control/barrier, cancellation (before: refused; after: retained), lost COMMIT (`CommitOutcomeUnknown`, reconciled by the same proposal), completed-shortcut negatives (replay refused without current gates, old fence refused) |
| AC5 | engineered | ticket reread at gap closure; source/fixture/runtime/human/public distinctions recorded (ADR-162 Consequences, D-DATA02A-1..9); no J01, truth, cost, public or commercial claim |
| universal | engineered | verification table below; 22 own mutants killed; ADR-162/163; DEFERRALS section; requirement ids in the PR |

### The nine fixture cases

| case | behaviour | layer |
|---|---|---|
| D201 schema_examples/21 (missing-B-participant) | implemented: schema-valid yet refused `participant_set` by the pure decoder before any statement | fixture-verified |
| D201 schema_examples/23 (refenced-same-effect) | implemented: after attempt-1 (registry correction_registry/5) commits and both jobs are re-fenced to 2, the exact instance returns the original G2 receipt with zero writes, every participant and the read binding judged now | fixture-verified |
| D201 x-designed-fixtures/13 (V14) | implemented: old fence rejected; exactly one group under two concurrent submissions (committed DB, SERIALIZABLE retry); cancel-after-accept keeps the fact; a lost COMMIT is outcome unknown and reconciles to the one receipt | fixture-verified (single host; multiprocess crash D-DATA02A-9) |
| D202 scenarios/18 (R19) | implemented: staged head h1 vs current h2 → `stale_head`; then fence 1 vs 2 → `stale_fence`; zero effects and zero outboxes; replan under the current head is the caller's | fixture-verified |
| D202 scenarios/31 (R32) | implemented: one participant per owner, complete allocation, one group receipt equal to the registry's G2 receipt in members/vectors/frontier, the trace's change sets and frontiers; any B failure writes no side | fixture-verified |
| D202 scenarios/32 (R33) | implemented: {A2,B1} with A2→B3 is inconsistent naming (B,3); never advanced | fixture-verified (pure `check_vector`; DB path tested on the D201 trace state) |
| D202 scenarios/33 (R34) | implemented: {A3,B3} with group A3/B4 is torn, naming (B,4) | fixture-verified (pure) |
| D202 scenarios/34 (R35) | implemented as example 23 | fixture-verified |
| D202 scenarios/35 (R36) | conflict leg implemented (same key changed lineage digest: `effect_conflict`, reservation kept); the "records supersedes" leg is schema-only here (no field in `CanonicalChangeEffect`, D-DATA02A-7) | fixture-verified / schema-only |

## Gap table (contract and operating clauses)

| clause | disposition |
|---|---|
| Deliverable 1 (sole TX-A/effect/group/frontier writer; consume prior owners) | `engine.canonical_commits`; codec, one validator, kernel guard, witness reused; no second writer, codec or evaluator |
| Deliverable 2 (protocol and storage adapters; typed unknown/blocked/unavailable) | `CommitRefusal` dispositions; unavailable vs inconsistent vectors; `CommitOutcomeUnknown` |
| Deliverable 3 (API/admin co-delivery) | `engine.workbench.commits`, five routes; commit installed only with a subtype (dispatch note) |
| Deliverable 4 (tests, self-review, gap closure) | as below; reread done |
| Owned edges (ActivationBinding, ContentManifest, ImpactManifest, DependencyManifest) | opaque: resolved by exact identity and digest only; bodies to the subtype validator; generic tests use the explicit trusted handler |
| Dispatch: pinned SQL untouched, no new objects, no grant | none edited or added; tests act as the throwaway installation owner; D-DATA02A-3/-4 |
| Dispatch: names by responsibility, layer table, map, checker | `engine/canonical_commits/`, `engine/workbench/commits/`; dependency-rules test, module map, Django-free list, architecture.md; check_review inventory/map/live PASS |
| Dispatch: tenant scope (ADR-133 §5, ADR-139 §1) | groups visible only when every member job is the tenant's; no-tenant grant 403 |
| Dispatch: bundle | 153,071 of 153,600 compressed; dedicated views D-DATA02A-5 |
| Dispatch: no import of extraction/acquisition/native_contracts/discovery | none (layer table forbids it) |
| Operating rules (clock, CI, status, tests, harness, history, deferrals, reporting) | `date -u` used; ci pending; layers stated; no living-record pins; harness above; append-only records; DEFERRALS appended; no unrun pass claimed |
| Layout preflight (B45) | follows architecture.md/conventions.md; tests mirror code; support in tests/support and the area's support.py; conftests fixtures only |

## Verification

| command | result |
|---|---|
| `make lint` (ruff, format, mypy strict, tsc, eslint, prettier, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux engine tools tests/support` | 0 issues (343 files) |
| `pytest tests/engine/canonical_commits tests/engine/workbench/commits tests/engine/workbench/inventory tests/engine/workbench/commands tests/architecture docs/engineering/review/test_check_review.py tests/engine/workbench/test_workbench_server.py` | 1020 passed |
| `pytest tests/engine/canonical_commits/test_atomic_acceptance_pg.py` (after the read-only scope tests) | 15 passed |
| `pytest tests/engine/workbench -m "not pg"` | 1089 passed |
| frontend unit (`npm run test:unit`) | 244 passed |
| Playwright `canonical-commits.spec.ts` | 4 passed |
| Playwright `layout-accessibility.spec.ts`, `common-inspection.spec.ts` | 22 passed; transfer [1,463, 149,653, 1,955] = 153,071 of 153,600 |
| `check-build-memory.sh .` | exit 0, no violations (19 warnings, all pre-existing reqindex warnings of other tickets) |
| `check-build-memory.sh . --range "$(git merge-base origin/main HEAD)..HEAD"` | exit 1: 6 append-position violations at LEDGER.md 1120-1125, all from ancestor coordinator commits before this run's base (the DISC03B merge-forward into DISC04); none from this branch |
| `check-build-memory.sh . --range "80fc1357..HEAD"` | exit 0, no violations |
| Disk | 22-26 GB free throughout (floor 12) |

## Mutants

Isolated copies (`git archive <tip> | tar -x`), `PYTHONPATH=<copy>`, run inside the copy with
`engine.__file__` checked inside it, copies deleted after. 22 mutants on 94bceab0: 21 killed; M21 (the
read-only scope's barrier check removed) survived because the kernel guard also refuses a barriered owning
scope; read-only scope tests were added and M21 re-run on bdfa10c2: killed. 22/22 killed.
M01 participant set, M02 fingerprint check, M03 frontier requirement, M04 unavailable frontier, M05
dispatch digest, M06 effect conflict, M07 replay without gates, M08 cancellation generation, M09 expected
heads, M10 allocation owners, M11 co-member frontier, M12 root tenant, M13 required acts, M14 read
bindings judged, M15 commit provided without a subtype, M16 cross-tenant visibility, M17 guard root, M18
binding epoch, M19 participant root, M20 inline allocation equality, M21 read scope control, M22 manifest
accepted once.

## Rule slips

- One DEFERRALS section heading was first written with a guessed time (22:25:00Z) and corrected to the
  clock's 22:13:13Z before any commit.
- Two of this run's own new test expectations were corrected after the first run (the replan refusal is
  `manifest_accepted`, checked before the heads; the Operation state of a completed commit is
  `succeeded`, and the owner's `producer_state` was changed from `accepted`, which the shared protocol
  reads as "admitted only", to `succeeded`). No fixture, digest, pinned value or landed test was edited.
