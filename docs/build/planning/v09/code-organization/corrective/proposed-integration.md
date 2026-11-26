# CODEORG01 — proposed chain, manifest and consumer amendments (for the coordinator)

Prepared by the CODEORG01 integration worker (claude-code/claude-opus-5-5/subagent), 2026-11-26.
**Not adopted.** The coordinator installs these after the grouped independent review (whole
CODEORG01 deliverable + Phase 4 of every corrective contract). The worker edits none of the
coordinator-owned sections (manifest chain table, GATE DECISIONS, OPEN FINDINGS, RETURN PASS,
CURRENT STATE, harness line, other tickets' contracts).

## 1. Contracts to install

Move each draft from this directory to `docs/tickets/` unchanged after review (repairs, if any, by
the review's repair role):

| Seq | Ticket | File | Depends on / forks from |
|---|---|---|---|
| 115f | CODEORG02 | `115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md` | CODEORG01 |
| 115g | CODEORG03 | `115g_CODEORG03__engine-codec-package.md` | CODEORG02 |
| 115h | CODEORG04 | `115h_CODEORG04__engine-database-package-moves.md` | CODEORG03 |
| 115i | CODEORG05 | `115i_CODEORG05__database-shared-migration-modules-and-pg-test-support.md` | CODEORG04 |
| 115j | CODEORG06 | `115j_CODEORG06__engine-security-and-control-packages.md` | CODEORG05 |
| 115k | CODEORG07 | `115k_CODEORG07__security-identity-package-by-flow.md` | CODEORG06 |
| 115l | CODEORG08 | `115l_CODEORG08__engine-use-policy-package.md` | CODEORG07 |
| 115m | CODEORG09 | `115m_CODEORG09__engine-schemas-package.md` | CODEORG08 |
| 115n | CODEORG10 | `115n_CODEORG10__engine-synthetic-fixture-packages.md` | CODEORG09 |
| 115o | CODEORG11 | `115o_CODEORG11__schema-and-synthetic-test-readability.md` | CODEORG10 |
| 115p | CODEORG12 | `115p_CODEORG12__engine-workbench-package.md` | CODEORG11 |
| 115q | CODEORG13 | `115q_CODEORG13__frontend-client-modules-and-unit-tests.md` | CODEORG12 |
| 115r | CODEORG14 | `115r_CODEORG14__browser-test-architecture.md` | CODEORG13 |

Suffix 115e is skipped because unadopted historical 115e candidates exist
(`docs/build/planning/v09/admin01a-split/smaller/115e_ADMIN01A5__…`, the REPAIR01D plan's adoption
record); 115f–115r are unused in `docs/tickets/`.

## 2. Manifest chain-table rows (insert immediately after the 115c row, before 115b)

```
| 115f | `115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md` | engineering-quality | ticket | Test support package, dependency-rules and codec sole-owner guards, harness layout, lint/type coverage | B45; CODEORG01 corrective |
| 115g | `115g_CODEORG03__engine-codec-package.md` | engineering-quality | ticket | engine.codec with single JSON pointer and pinned loader | B45; CODEORG01 corrective |
| 115h | `115h_CODEORG04__engine-database-package-moves.md` | engineering-quality | ticket | engine.database moves, public seams, ADR-069 identity decisions, fixture names | B45; CODEORG01 corrective |
| 115i | `115i_CODEORG05__database-shared-migration-modules-and-pg-test-support.md` | engineering-quality | ticket | One migration runner/verifier/errors; shared PostgreSQL test support | B45; CODEORG01 corrective |
| 115j | `115j_CODEORG06__engine-security-and-control-packages.md` | engineering-quality | ticket | engine.security and engine.control; Django adapter isolated | B45; CODEORG01 corrective |
| 115k | `115k_CODEORG07__security-identity-package-by-flow.md` | engineering-quality | ticket | Identity authority split by flow behind the same facade | B45; CODEORG01 corrective |
| 115l | `115l_CODEORG08__engine-use-policy-package.md` | engineering-quality | ticket | engine.use_policy; cycle-free registry; pinned record schemas | B45; CODEORG01 corrective |
| 115m | `115m_CODEORG09__engine-schemas-package.md` | engineering-quality | ticket | engine.schemas: one registry, one validator, checkout locator | B45; CODEORG01 corrective |
| 115n | `115n_CODEORG10__engine-synthetic-fixture-packages.md` | engineering-quality | ticket | engine.synthetic: review journey, contract cases, corpus | B45; CODEORG01 corrective |
| 115o | `115o_CODEORG11__schema-and-synthetic-test-readability.md` | engineering-quality | ticket | Schema/synthetic tests by behaviour; no test-to-test imports | B45; CODEORG01 corrective |
| 115p | `115p_CODEORG12__engine-workbench-package.md` | engineering-quality | ticket | engine.workbench: urls/views/templates split; test server in support | B45; CODEORG01 corrective |
| 115q | `115q_CODEORG13__frontend-client-modules-and-unit-tests.md` | engineering-quality | ticket | Frontend api/polling/shell modules; unit/browser test layout | B45; CODEORG01 corrective |
| 115r | `115r_CODEORG14__browser-test-architecture.md` | engineering-quality | ticket | Feature-split Playwright specs, browser support owners, D-REPAIR01D-2 | B45; CODEORG01 corrective |
```

The independent checker should assert the contiguous table subsequence
`115a → 115d → 115c → 115f … 115r → 115b` and the effective dependency notes below; the
numeric-prefix validator cannot prove suffix order.

## 3. Decomposition decision / plan extension (append, dated by the coordinator)

> **<date -u> — Phase-4 reviewed CODEORG01 corrective set (B45).** CODEORG01's reviewed findings,
> target layout (docs/engineering/architecture.md), conventions, migration plan and ADR-069 are
> implemented by thirteen corrective tickets CODEORG02–CODEORG14 (115f–115r), contiguous after 115c
> and before 115b ADMIN01A2. Each forks from the previous corrective branch; PR bases stack; no
> corrective ticket changes behaviour, wire/database identity or ownership. Effective chain:
> 115a → 115d → 115c → 115f → 115g → 115h → 115i → 115j → 115k → 115l → 115m → 115n → 115o → 115p
> → 115q → 115r → 115b → 116 and the unchanged later chain/tail. All 37 major findings land in
> these tickets; minor landings are in docs/engineering/review/findings.json. Exact admission per
> ticket by coordinator preflight under B43 (estimates in each contract: 150k–240k).

## 4. Dated consumer notes (to append; never rewrite existing text)

**ADMIN01A2 (115b) contract:**

> **<date -u> — effective predecessor after the CODEORG corrective set.** ADMIN01A2 forks from the
> verified CODEORG14 chainTip (stevenvitali/enargeia-v09-codeorg14). Paths in this contract and in
> ADMIN01A1's records use the pre-reorganization names; translate them with
> docs/engineering/review/module-map.json (`engine/admin/admin01a1` → `engine/workbench`,
> `engine/foundation/fund03` → `engine/security`, `frontend/src/client.ts` → `frontend/src/{api,polling}`,
> `frontend/tests/*` → `frontend/tests/{unit,browser}`, `tests/engine/admin/admin01a1` →
> `tests/engine/workbench`). Load docs/engineering/architecture.md and conventions.md; the preflight
> checks new code against them. ADMIN01A2 also owns serving the workbench module list from one
> owner (CODEORG01 finding APP-18) as part of its common inspection navigation.

**ADMIN01B (116), FUND05, OPS01, ADMIN02, DATA03B, REPAIR01A and every later contract naming an
old path** (one shared manifest note is enough):

> **<date -u> — CODEORG path translation.** Paths written before the CODEORG corrective set use
> ticket-coded packages. The authoritative translation is docs/engineering/review/module-map.json;
> e.g. `engine.foundation.fund02` → `engine.codec`, `fund01_2`/`fund02_1`/`amend01` →
> `engine.database.{core_schema,storage_schema,row_security}`, `fund03.isolation` →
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
ADR-016–034 and ADR-040–068 cite current package paths. ADRs are immutable: CODEORG13 and the other
corrective tickets record the translation in their own new ADR (or ADR-069 suffices), and nothing
is rewritten.

## 6. DEFERRALS

- Appended by CODEORG01: D-CODEORG01-2 (regex dialect, owner build coordinator, trigger first new
  schema registration / REC.2) and D-CODEORG01-3 (identity store growth → ADMIN02).
- D-CODEORG01-1: assessed (deliberate exception, findings INT-01); the worker flips it to DONE at
  its own close after review.
- D-REPAIR01D-2: routed to CODEORG14 (its own row stays OPEN until CODEORG14 closes it). Suggested
  dated note on the row: "<date> — routed by CODEORG01 to CODEORG14 (115r)".
