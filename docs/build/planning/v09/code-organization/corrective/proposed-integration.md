# CODEORG01 — proposed chain, manifest and consumer amendments (for the coordinator)

Prepared by the CODEORG01 integration worker (claude-code/claude-opus-5-5/subagent), 2026-11-26.
Updated 2026-11-26 after the independent recheck of the corrective contracts (ADR-071: fixes, the
CODEORG10A/10B split, re-measured sizing). The recheck admitted the contracts with those fixes, and
the coordinator authorized the mechanical installation below.
**Not adopted.** The coordinator installs these after the grouped independent review (whole
CODEORG01 deliverable + Phase 4 of every corrective contract). The worker edits none of the
coordinator-owned sections (manifest chain table, GATE DECISIONS, OPEN FINDINGS, RETURN PASS,
CURRENT STATE, harness line, other tickets' contracts).

## 1. Contracts to install

Move each draft from this directory to `docs/tickets/` unchanged after review (repairs, if any, by
the review's repair role). The repair round (2026-11-26, ADR-070 §7) split five tickets, and the
recheck fixes split CODEORG10 (ADR-071 §3); a split
pair shares one sequence prefix and differs by its ID suffix (the validator dedups on the ticket ID,
not the prefix; the grammar `NN[a-z]?_<ID>__<slug>.md` holds):

| Seq | Ticket | File | Depends on / forks from |
|---|---|---|---|
| 115f | CODEORG02 | `115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md` | CODEORG01 |
| 115g | CODEORG03A | `115g_CODEORG03A__engine-codec-package.md` | CODEORG02 |
| 115g | CODEORG03B | `115g_CODEORG03B__codec-tests-by-behaviour.md` | CODEORG03A |
| 115h | CODEORG04 | `115h_CODEORG04__engine-database-package-moves.md` | CODEORG03B |
| 115i | CODEORG05A | `115i_CODEORG05A__database-shared-migration-modules.md` | CODEORG04 |
| 115i | CODEORG05B | `115i_CODEORG05B__postgresql-test-support.md` | CODEORG05A |
| 115j | CODEORG06 | `115j_CODEORG06__engine-security-and-control-packages.md` | CODEORG05B |
| 115k | CODEORG07 | `115k_CODEORG07__security-identity-package-by-flow.md` | CODEORG06 |
| 115l | CODEORG08 | `115l_CODEORG08__engine-use-policy-package.md` | CODEORG07 |
| 115m | CODEORG09 | `115m_CODEORG09__engine-schemas-package.md` | CODEORG08 |
| 115n | CODEORG10A | `115n_CODEORG10A__engine-synthetic-review-journey-and-contract-cases.md` | CODEORG09 |
| 115n | CODEORG10B | `115n_CODEORG10B__engine-synthetic-corpus-and-generation-inputs.md` | CODEORG10A |
| 115o | CODEORG11A | `115o_CODEORG11A__schema-test-readability.md` | CODEORG10B |
| 115o | CODEORG11B | `115o_CODEORG11B__synthetic-test-readability.md` | CODEORG11A |
| 115p | CODEORG12A | `115p_CODEORG12A__engine-workbench-package.md` | CODEORG11B |
| 115p | CODEORG12B | `115p_CODEORG12B__workbench-tests-by-behaviour.md` | CODEORG12A |
| 115q | CODEORG13A | `115q_CODEORG13A__frontend-client-modules-and-test-layout.md` | CODEORG12B |
| 115q | CODEORG13B | `115q_CODEORG13B__frontend-client-unit-tests-by-behaviour.md` | CODEORG13A |
| 115r | CODEORG14 | `115r_CODEORG14__browser-test-architecture.md` | CODEORG13B |

Suffix 115e is skipped because unadopted historical 115e candidates exist
(`docs/build/planning/v09/admin01a-split/smaller/115e_ADMIN01A5__…`, the REPAIR01D plan's adoption
record); 115f–115r are unused in `docs/tickets/`. Each contract carries exactly one
`PR-Identity: <ID>` line for the guarded PR path (B48).

## 2. Manifest chain-table rows (insert immediately after the 115c row, before 115b)

```
| 115f | `115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md` | engineering-quality | ticket | Test support package, dependency-rules and codec sole-owner guards, harness layout, lint/type coverage, review checker in the gates | B45; CODEORG01 corrective |
| 115g | `115g_CODEORG03A__engine-codec-package.md` | engineering-quality | ticket | engine.codec with single JSON pointer and pinned loader | B45; CODEORG01 corrective |
| 115g | `115g_CODEORG03B__codec-tests-by-behaviour.md` | engineering-quality | ticket | Codec tests by behaviour | B45; CODEORG01 corrective |
| 115h | `115h_CODEORG04__engine-database-package-moves.md` | engineering-quality | ticket | engine.database moves, public seams, ADR-069 identity decisions, fixture names | B45; CODEORG01 corrective |
| 115i | `115i_CODEORG05A__database-shared-migration-modules.md` | engineering-quality | ticket | One migration runner/verifier/errors, definition and hygiene modules | B45; CODEORG01 corrective |
| 115i | `115i_CODEORG05B__postgresql-test-support.md` | engineering-quality | ticket | One contract-row builder, role connections, public harness methods | B45; CODEORG01 corrective |
| 115j | `115j_CODEORG06__engine-security-and-control-packages.md` | engineering-quality | ticket | engine.security and engine.control; Django adapter isolated; light package root | B45; CODEORG01 corrective |
| 115k | `115k_CODEORG07__security-identity-package-by-flow.md` | engineering-quality | ticket | Identity authority split by flow behind the same facade and one store interface | B45; CODEORG01 corrective |
| 115l | `115l_CODEORG08__engine-use-policy-package.md` | engineering-quality | ticket | engine.use_policy; cycle-free registry; pinned record schemas; engine/foundation removed | B45; CODEORG01 corrective |
| 115m | `115m_CODEORG09__engine-schemas-package.md` | engineering-quality | ticket | engine.schemas: one registry, one validator, checkout locator, one D201 digest constant | B45; CODEORG01 corrective |
| 115n | `115n_CODEORG10A__engine-synthetic-review-journey-and-contract-cases.md` | engineering-quality | ticket | engine.synthetic: review journey and contract cases; engine/semantics removed | B45; CODEORG01 corrective |
| 115n | `115n_CODEORG10B__engine-synthetic-corpus-and-generation-inputs.md` | engineering-quality | ticket | engine.synthetic: corpus and generation inputs; engine/data removed | B45; CODEORG01 corrective |
| 115o | `115o_CODEORG11A__schema-test-readability.md` | engineering-quality | ticket | Schema tests by invariant; no test-to-test imports | B45; CODEORG01 corrective |
| 115o | `115o_CODEORG11B__synthetic-test-readability.md` | engineering-quality | ticket | Synthetic tests by invariant; no test-to-test imports | B45; CODEORG01 corrective |
| 115p | `115p_CODEORG12A__engine-workbench-package.md` | engineering-quality | ticket | engine.workbench: urls/views/templates split; copy without ticket IDs; test server in support | B45; CODEORG01 corrective |
| 115p | `115p_CODEORG12B__workbench-tests-by-behaviour.md` | engineering-quality | ticket | Workbench tests by behaviour | B45; CODEORG01 corrective |
| 115q | `115q_CODEORG13A__frontend-client-modules-and-test-layout.md` | engineering-quality | ticket | Frontend api/polling/shell modules; copy without ticket IDs; unit/browser test layout | B45; CODEORG01 corrective |
| 115q | `115q_CODEORG13B__frontend-client-unit-tests-by-behaviour.md` | engineering-quality | ticket | Client unit tests split by behaviour | B45; CODEORG01 corrective |
| 115r | `115r_CODEORG14__browser-test-architecture.md` | engineering-quality | ticket | Feature-split Playwright specs, browser support owners, D-REPAIR01D-2 | B45; CODEORG01 corrective |
```

The independent checker should assert the contiguous table subsequence
`115a → 115d → 115c → 115f → 115g (03A, 03B) → … → 115r → 115b` in the row order above and the
effective dependency notes below; the numeric-prefix validator cannot prove suffix order.

## 3. Decomposition decision / plan extension (append, dated by the coordinator)

> **<date -u> — Phase-4 reviewed CODEORG01 corrective set (B45).** CODEORG01's reviewed findings,
> target layout (docs/engineering/architecture.md), conventions, migration plan, ADR-069 and its
> repair ADR-070 and recheck fixes ADR-071 are implemented by nineteen corrective tickets
> (115f–115r; CODEORG03, 05, 10, 11, 12 and 13 split into A/B at coherent seams), contiguous after 115c and before 115b ADMIN01A2. Each
> forks from the previous corrective branch; PR bases stack; no corrective ticket changes
> behaviour, wire/database identity or ownership. Effective chain: 115a → 115d → 115c → 115f CODEORG02 → 115g CODEORG03A → 115g CODEORG03B → 115h CODEORG04 → 115i CODEORG05A → 115i CODEORG05B → 115j CODEORG06 → 115k CODEORG07 → 115l CODEORG08 → 115m CODEORG09 → 115n CODEORG10A → 115n CODEORG10B → 115o CODEORG11A → 115o CODEORG11B → 115p CODEORG12A → 115p CODEORG12B → 115q CODEORG13A → 115q CODEORG13B → 115r CODEORG14 → 115b → 116 and the unchanged later
> chain/tail. All 37 major findings land in these tickets; minor landings are in
> docs/engineering/review/findings.json. `check_review.py map` simulates every ticket's ideal
> landing in this order. Exact admission per ticket by coordinator preflight under B43 (estimates
> in §7 and in each contract: 198k–252k).

## 4. Dated consumer notes (to append; never rewrite existing text)

**ADMIN01A2 (115b) contract:**

> **<date -u> — effective predecessor after the CODEORG corrective set.** ADMIN01A2 forks from the
> verified CODEORG14 chainTip (stevenvitali/enargeia-v09-codeorg14). Paths in this contract and in
> ADMIN01A1's records use the pre-reorganization names; translate them with
> docs/engineering/review/module-map.json (`engine/admin/admin01a1` → `engine/workbench`,
> `engine/foundation/fund03` → `engine/security`, `tests/engine/admin/admin01a1` →
> `tests/engine/workbench`). The frontend translation is the module-map.json `file` rows of
> CODEORG13A/13B/14: `frontend/src/client.ts` → `frontend/src/api/client.ts` (with `api/{json,
> registration,errors}.ts` and `polling/{schedule,visibility,pool,poll}.ts` split out),
> `frontend/tests/client.test.ts` → `frontend/tests/unit/{client-fakes.ts,api/*.test.ts,
> polling/*.test.ts}`, `frontend/tests/{response-lifetime,transport-refusal}.test.ts` →
> `frontend/tests/unit/api/`, `frontend/tests/shell.spec.ts` → the feature specs under
> `frontend/tests/browser/`, and the browser helpers → `frontend/tests/browser/support/`
> (`registration.ts`, `cdp.ts`, `response-body/`). Load docs/engineering/architecture.md and conventions.md; the preflight
> checks new code against them. ADMIN01A2 also owns serving the workbench module list from one
> owner (CODEORG01 finding APP-18) as part of its common inspection navigation.

**ADMIN01B (116), FUND05, OPS01, ADMIN02, DATA03B, REPAIR01A and every later contract naming an
old path** (one shared manifest note is enough):

> **<date -u> — CODEORG path translation.** Paths written before the CODEORG corrective set use
> ticket-coded packages. The authoritative translation is docs/engineering/review/module-map.json;
> e.g. `engine.foundation.fund02` → `engine.codec`, `fund01_2`/`fund02_1`/`amend01` →
> `engine.database.{core_contract,storage,row_security}`, `fund03.isolation` →
> `engine.database.isolation`, `fund04` → `engine.use_policy`, `data00f0.f0_validator` →
> `engine.schemas.schema_validator`, `data00f1.prepare_a3_inputs` →
> `engine.synthetic.corpus.prepare_generation_inputs`, `UNAVAILABLE_UNTIL_OPS01` →
> `engine.control.CONTROL_UNAVAILABLE` (OPS01 implements the witness behind `engine.control`).
> Owners, duties and DEFERRALS rows are unchanged.

**AGENTS.md (append a dated section; do not edit the existing "Engineering commands"):**

> ## <date -u> — engineering layout and conventions (B45, CODEORG01)
>
> The code map is docs/engineering/architecture.md and the rules are docs/engineering/conventions.md
> (ADR-069). Production paths and symbols are named by responsibility, never by ticket; new code
> follows the target layout there. Until each corrective ticket lands, the "Engineering commands"
> section above still describes the live paths; each CODEORG ticket appends a dated note listing
> what it moved (old → new, from docs/engineering/review/module-map.json). Do not add new code under
> `engine/foundation`, `engine/data`, `engine/semantics` or `engine/admin`.

**docs/build/planning/v09/worker-context.md (append):**

> **<date -u> — B45 layout preflight.** Every implementation worker reads
> docs/engineering/architecture.md and docs/engineering/conventions.md and records in its gap table
> that new or moved code follows the dependency rules, naming and test conventions (or cites the
> ADR that deviates). `tests/architecture/` (from CODEORG02) is part of the green gate.

**docs/build/README.md (build-memory marker; coordinator-owned):** its read-boundary sentence
(lines 20–24) predates the 2026-11-17 operator decision that lifted the scan rules (APP-08). A dated
note should point to AGENTS.md's 2026-11-17 entry.

## 5. ADR notes

ADR-037, ADR-040 and ADR-065 cite `frontend/tests/client.test.ts` tests by description or position;
ADR-016–034 and ADR-040–068 cite current package paths. ADRs are immutable: CODEORG13B records
the translation for those three in its run ledger, the other corrective tickets in their own new ADR
when they need one (ADR-069 and ADR-070 otherwise suffice), and nothing is rewritten.

## 6. DEFERRALS

- Appended by CODEORG01: D-CODEORG01-2 (regex dialect, owner build coordinator, trigger first new
  schema registration / REC.2) and D-CODEORG01-3 (identity store growth → ADMIN02).
- D-CODEORG01-1: assessed (deliberate exception, findings INT-01); the worker flips it to DONE at
  its own close after review.
- Recheck fixes (ADR-071): append a dated notes section, with no status change. D-DATA00F1-4 gets
  the exception's five names and the CODEORG10B owner of the corpus move. D-CODEORG01-3 gets the
  Django-free store interface at `engine.security.identity.store` (ADR-071 §4).
- D-REPAIR01D-2: routed to CODEORG14 (its own row stays OPEN until CODEORG14 closes it; all five gaps, including (5), are in CODEORG14's deliverable 4). Suggested
  dated note on the row: "<date> — routed by CODEORG01 to CODEORG14 (115r)".

## 7. Sizing (repair round, 2026-11-26)

The first estimates left out the fixed reading every worker does and the ADR ranges in the load
lists. Model, applied to every contract: reads = fixed reading 250 KB (AGENTS 32, full
DEFERRALS 75, SETUP 5, worker-context 6, manifest rules ≈ 20, ledger head ≈ 8, architecture 16,
conventions 10, migration plan 11, ADR-069 9, ADR-070 9, the contract 11, its map/findings rows ≈ 10,
the implement-spec skill ≈ 25) + the ticket's own inputs, at 3.5 bytes per token; edits = rewritten
(not `git mv`-ed) lines × 12 tokens; verification output 25k (30k where the browser suite and
`make workbench` run); closeout 15k; then a 15% review/repair margin. ADR loads were first trimmed
to the ADRs the moved code cites (`rg -o 'ADR-0[0-9]{2}'` over the ticket's code and tests), read as
Decision sections where the code cites them only for rationale; the workbench and client code cite
none, so CODEORG12A/13A load no transport ADR (13B reads only the three passages that cite client
tests by position). Before the repair, CODEORG03, 05, 11, 12 and 13 came out at about 254k, 307k,
358k, 250k and 259k under this model, so each was split at the seam the reviewers suggested (05: migration
modules | PostgreSQL test support; 11: schema tests | synthetic tests; 12: package, views and
templates | workbench test regrouping) or the same seam (03 and 13: production move | test
regrouping).

| Ticket | Reads KB (fixed + own) | Reads | Rewritten lines → tokens | Verification | Closeout | **Run (×1.15)** |
|---|---|---|---|---|---|---|
| CODEORG02 | 285 + 202 = 487 | 139k | 600 → 7k | 25k | 15k | **214k** |
| CODEORG03A | 285 + 213 = 498 | 142k | 500 → 6k | 25k | 15k | **216k** |
| CODEORG03B | 285 + 191 = 476 | 136k | 1,200 → 14k | 25k | 15k | **218k** |
| CODEORG04 | 285 + 305 = 590 | 169k | 800 → 10k | 25k | 15k | **252k** |
| CODEORG05A | 285 + 293 = 578 | 165k | 1,000 → 12k | 25k | 15k | **250k** |
| CODEORG05B | 285 + 284 = 569 | 163k | 1,000 → 12k | 25k | 15k | **247k** |
| CODEORG06 | 285 + 289 = 574 | 164k | 1,000 → 12k | 25k | 15k | **248k** |
| CODEORG07 | 285 + 223 = 508 | 145k | 2,500 → 30k | 25k | 15k | **247k** |
| CODEORG08 | 285 + 223 = 508 | 145k | 800 → 10k | 25k | 15k | **224k** |
| CODEORG09 | 285 + 301 = 586 | 167k | 900 → 11k | 25k | 15k | **251k** |
| CODEORG10A | 285 + 210 = 495 | 141k | 500 → 6k | 25k | 15k | **215k** |
| CODEORG10B | 285 + 158 = 443 | 127k | 400 → 5k | 25k | 15k | **198k** |
| CODEORG11A | 285 + 220 = 505 | 144k | 2,500 → 30k | 25k | 15k | **246k** |
| CODEORG11B | 285 + 177 = 462 | 132k | 2,500 → 30k | 25k | 15k | **232k** |
| CODEORG12A | 285 + 143 = 428 | 122k | 1,200 → 14k | 30k | 15k | **208k** |
| CODEORG12B | 285 + 162 = 447 | 128k | 1,800 → 22k | 25k | 15k | **218k** |
| CODEORG13A | 285 + 95 = 380 | 109k | 1,600 → 19k | 30k | 15k | **199k** |
| CODEORG13B | 285 + 180 = 465 | 133k | 2,500 → 30k | 25k | 15k | **233k** |
| CODEORG14 | 285 + 168 = 453 | 129k | 1,800 → 22k | 30k | 15k | **225k** |

**Recheck re-measurement (2026-11-26, ADR-071 §3).** The independent recheck measured CODEORG10 at
about 265k: its sources are ≈ 225 KB in full, not the 150 KB it was costed at, and the
implement-spec skill is 38.7 KB, not ≈ 25 KB. CODEORG10 is split at its named seam (review journey
+ contract cases | corpus), and both halves cost their sources in full. The fixed reading is
re-measured from the current bytes at 285 KB: AGENTS 32, full DEFERRALS 77, SETUP 5,
worker-context 7, manifest rules ≈ 20, ledger head ≈ 8, architecture 19, conventions 11,
migration plan 16, ADR-069 9, ADR-070 9, ADR-071 10, the contract 11, its map/findings rows ≈ 10,
implement-spec 39. Every row above is recomputed with it; the own inputs of the unsplit tickets
are unchanged. CODEORG04 (≈ 252k), CODEORG09 (≈ 251k), CODEORG05A (≈ 250k), CODEORG06 (≈ 248k),
CODEORG05B and CODEORG07 (≈ 247k) and CODEORG11A (≈ 246k) are at the ≈ 250k limit. Their contracts
say so. CODEORG07 names its seam; the others are admitted or split by the coordinator's measured
preflight through a reviewed scoped extend, with no seam pre-decided here.
