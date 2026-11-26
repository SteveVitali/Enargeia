# CODEORG01 — NOT CLOSED handoff for the grouped independent review

- **Written:** 2026-11-26T01:27:46Z by the CODEORG01 integration worker (claude-code/claude-opus-5-5/subagent).
- **Frozen package:** branch `codeorg01-work`, deliverables commit `38bf3820cef911e43090f50d0d23bbba930e39d1`; this handoff and the
  final verification record are in the following commit (`git log codeorg01-work`).
- **Base / reviewed commit:** `df428f29583c075f5b3bff5eb41922e0d49becb0` (product code identical to the
  slice-audit commit `ffbaf5a6`).
- **Status:** **not closed.** No BUILD_INDEX row, done PHASE LOG entry, CURRENT STATE change or
  DEFERRALS flip of D-CODEORG01-1 has been made. AC4–AC6 need the coordinator's grouped review,
  Phase-4 dispositions, admission and chain integration first.

## Artifacts

| Deliverable | Path |
|---|---|
| 1. Review and register | `docs/engineering/code-organization-review.md`; `docs/engineering/review/{inventory,findings}.json` |
| 2. Architecture, exact map, navigation | `docs/engineering/architecture.md`; `docs/engineering/review/module-map.json` |
| 3. Conventions, README link | `docs/engineering/conventions.md`; `README.md` |
| 4. Migration plan, support modes | `docs/engineering/migration-plan.md`; `docs/engineering/review/{baseline-support.json,probe_support.py}` |
| 5. Corrective contract drafts | `docs/build/planning/v09/code-organization/corrective/115f…115r_CODEORG02…14__*.md` |
| 6. ADR and notes | `docs/adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md`, `docs/adr/README.md` (regenerated); `…/corrective/proposed-integration.md` (manifest rows, plan extension, dated A2/AGENTS/worker-context/consumer notes) |
| Checks | `docs/engineering/review/check_review.py` (inventory, map, landed, discover) and `test_check_review.py` (14 removal-sensitive controls on an isolated copy) |
| Run ledger | `docs/build/runs/CODEORG01.md` |
| DEFERRALS | appended D-CODEORG01-2 (regex dialect) and D-CODEORG01-3 (identity store growth → ADMIN02) |

## Verification (final, on the deliverables commit)

| Check | When (UTC) | Result |
|---|---|---|
| `check_review.py inventory` / `map` | 2026-11-26T01:12:38Z | PASS / PASS |
| `test_check_review.py` (14 removal-sensitive controls, isolated copy, module identity asserted) | 01:12:38Z–01:13:04Z | 14 passed |
| `make test` (pytest incl. PostgreSQL via Docker; node unit; Playwright) | 01:13:04Z–01:27:18Z | 2556 passed; 108/108; 31 passed |
| `make test-pg-teardown` | 01:27:18Z–01:27:26Z | pass (container and volume confirmed absent) |
| `make lint` | 01:11:23Z–01:11:45Z | exit 0 |
| explicit `ruff check`, `ruff format --check`, `mypy --strict` on `docs/engineering/review/` | 01:11:45Z | pass |
| build-memory validator, tree / history (`--staged`) | before the commit | tree: 0 violations, 18 warnings (REPAIR01D req-index stamps; F-040 host); history: 0 violations |
| original checkout editable import (`UV_PROJECT_ENVIRONMENT` unset) | 01:12:40Z | `/Users/stevenvitali/Enargeia/engine/__init__.py` |
| baseline before any change (same product code) | 00:23:34Z–00:59:06Z | lint pass; 2556 / 108 / 31; teardown pass |
| wheel probe outside the checkout | 00:54:28Z, re-run 00:55:04Z | see `docs/engineering/review/baseline-support.json` |

Host load average was ~40–50 throughout; no timing test failed, so no standalone reruns were needed.
Hosted CI has not run: the coordinator pushes.

## Unresolved matters

1. **AC4/AC5 are not met until review:** the thirteen contracts are drafts; their fresh Phase-4
   review, size admission (coordinator preflight) and chain integration are the coordinator's.
2. **Size risk:** CODEORG05 (≈240k), CODEORG11 (≈230k), CODEORG10/13 (≈220k) are the largest
   estimates; each contract names its split line if the preflight exceeds the admitted window.
3. **D-CODEORG01-1** is assessed (deliberate exception, INT-01); the worker flips it to DONE at close.
4. **Validator tree mode on this macOS host** (F-040) reports warnings unrelated to this change
   (REPAIR01D requirement-index stamps, historical v0.3 files); hosted Linux CI is authoritative.
5. `check_review.py landed` has only its negative case exercised (it refuses the reviewed tree); its
   positive case first runs in CODEORG03.

## What the reviewer should challenge

- **Coverage (AC1):** the union of the four slice reports and this worker's reads; the inventory's
  explicit outside-root entries (45 discovered targets) and the groups' exclusion reasons; whether
  discovery misses a dependency form (e.g. paths built from several string pieces; the regex sees
  `docs/build/planning/v09` but not a file joined to it later).
- **Target readability:** package names (`codec`, `database`, `security`, `control`, `use_policy`,
  `schemas`, `synthetic`, `workbench`, `checkout`), the kept contract-ID names (review doc §"Cryptic
  names"), and whether `engine.synthetic` inside `engine/` (APP-03 adaptation) is the right call.
- **Coupling:** `database → security` (only for `tenant_transaction`'s sealed `Decision`); the
  `engine.control` extraction; Django isolation in `engine.security.middleware` while `passwords`
  still imports Django's hasher.
- **Migration completeness:** ADR-069 §5 (re-pin `artifact_path`, refuse old evidence) and §6 (keep
  the lock-key preimage); no aliases; historical scripts under `docs/build/**` left importing old
  paths; registry merge (APP-04) keeping provenance values while dropping `j0_registry`.
- **Unnecessary abstraction:** the shared migration runner (CODEORG05), `engine.checkout`, the
  identity mixin/flow split (CODEORG07).
- **Test preservation:** every contract requires a collected-test old→new map, an assertion
  inventory where files are regrouped, patch-target interception proofs and seeded-violation
  controls for every guard it touches; check these are strong enough for CODEORG11 and CODEORG14.
- **Rejected/routed findings:** FOUNDATION-SRC-17, -33, APP-25 (rejected); FOUNDATION-SRC-31, APP-13
  (routed); the rejected half of FOUNDATION-SRC-07 (HTTP status stays in the safe-failure contract).
- **Sequencing:** 13 tickets before ADMIN01A2 versus fewer, larger tickets.

## Proposed manifest and consumer amendments

All in `docs/build/planning/v09/code-organization/corrective/proposed-integration.md`: the 13 chain
rows (115f–115r, after 115c and before 115b), the plan-extension text, the dated ADMIN01A2 note
(fork from CODEORG14; path translation; APP-18 module list ownership), one shared path-translation
note for later contracts, the AGENTS.md and worker-context dated sections, and the stale
`docs/build/README.md` read-boundary note.

## Context usage

Self-estimated (the harness does not expose an exact counter): about 470k tokens of context
consumed by this worker so far, including the four slice reports (~60k), DEFERRALS, skill text,
targeted source reads, and the authored artifacts. Resuming for close needs the review handbacks,
re-verification and closeout; the coordinator should re-admit the remaining leg against this figure.

## Repair round — 2026-11-26T03:00:31Z (fresh repair worker, claude-code/claude-opus-5-5/subagent)

Two fresh independent reviews (whole deliverable; decompose-spec Phase 4 of the corrective contracts)
returned CHANGES REQUIRED. The layout was judged coherent and was not redesigned. Every finding was
fixed in the CODEORG01 artifacts on branch `codeorg01-repair` (worktree
`/Users/stevenvitali/Enargeia-wt/codeorg01-repair`, forked from
`origin/stevenvitali/enargeia-v09-codeorg01` at 5c9df418). No runtime package, test or frontend file
changed. ADR-069 is unchanged; ADR-070 amends it. The ADR index was regenerated.

| Finding | Outcome |
|---|---|
| M1 `landed` could not verify 9/13 tickets | Fixed. Delete rows check that the old path is gone. New `file` rows (move/merge/create/delete): 116 rows for the identity flow modules, test moves, frontend src/test moves and test regrouping. Map rows now agree with the contracts: identity moves whole in CODEORG06, `engine/foundation` deletion goes to CODEORG08, data00f0 `__init__`/re-export edges and `engine/data` go to CODEORG10, and the data00f0 tests go to `synthetic/contract_cases` with the validator tests moved by file rows in CODEORG09. That last change also fixed five test-file collisions the simulation found. `map` now simulates an ideal landing of every ticket in chain order. It refuses (a) a change row already true before its ticket (no vacuous pass), (b) a row that cannot be applied, and (c) any `landed` problem left after the ideal landing. Positive and negative controls run per ticket in `test_check_review.py`: 18 pass after an ideal landing, and 36 fail with their first or last change row left unlanded. Stale path literals are scanned in the text itself. `retained_references` names the two historical literals that CODEORG04 keeps. |
| M2 ADR-069 §2 vs DATA03B | Decided in ADR-070 §1. There is one named exception: DATA03B's fixed A3 adapter may import exactly `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError` and `HistoricalScopeUnavailable` from `engine.synthetic.corpus`, and receives the sealed corpus from its caller. The exception lives in module-map `import_exceptions` and in the dependency-rules test's fail-closed exception table (CODEORG02 builds it empty; DATA03B adds the row). The CODEORG02/10 contracts and architecture.md were updated, and a DEFERRALS note on D-DATA00F1-4 was appended. |
| M3 AC1 outside-root targets not exact | Fixed. The checker now folds `Path` `/` expressions from constants (`PLAN / "effective-index.json"`, `ROOT / PLANNING / "fit.json"`, `V09 / …`) and resolves `import x` after a `sys.path` insert to `dir/x.py`. It refuses directory-level and computed references that have no row in the new 7-row `computed_references` table (exact files read from the code). Directory entries are refused except `docs/adr`, which `measure.py` lists whole. The inventory has 57 exact outside-root entries, with `catalog.py` and `registry_inputs.py` added as consumers. The review document's claim was corrected (dated note in its Coverage section). New controls: a folded-only file, a folded consumer, a computed-reference row, a directory entry, and the live tool imported via `sys.path`. |
| M4 PR-Identity | Each of the 18 contracts has exactly one own-line `PR-Identity: <ID>`. |
| mypy on test_check_review.py | Fixed. `mypy --strict docs/engineering/review/` was not a pass at 5c9df418 (test_check_review.py:45, `str | None` → `Path`). The earlier handoff and review rows recorded a pass; that record was wrong. It passes now. |
| [checked] labels | conventions.md marks rules **[checked]** (today, with the command) or **[planned check: <test>]**, readable without ticket knowledge. architecture.md separates "checked today" (`check_review.py map`/`landed`) from "planned" (`tests/architecture/`). |
| Django via database → security | ADR-070 §3 makes the security package root light (identity names through PEP 562 `__getattr__`; it never imports `passwords` or `middleware`). CODEORG06 proves this with a child-process test with a seeded control. The durable identity store is placed in `engine/database` and implements the identity store interface; ADMIN02 adds the `workbench → database` edge by ADR (ADR-070 §4; DEFERRALS note on D-CODEORG01-3). |
| FOUNDATION-SRC-33 / APP-25 | Recorded that `data00f1/sources.py:207-224` is a deliberate exact-type freeze/thaw variant. APP-25's docstring action now lands in CODEORG10 (docstring only). |
| APP-08 (major) | Landed in CODEORG02: a `docs/README.md` "Start here" section; the research index is kept as history. |
| "schema" ×3 | SQL packages are renamed `engine.database.core_contract` and `engine.database.storage` (fixtures `core_contract_db`; `CORE_CONTRACT_CHANGES`), applied across the map, guides, contracts and findings (ADR-070 §2). |
| check_review.py not in CI | CODEORG02 deliverable 9: `inventory`, `map`, ruff/format/mypy on the review scripts in `make lint`; the self-test in `make test`; CI `fetch-depth: 0`. |
| test_install_pg.py:122 literal | CODEORG04 keeps the literal and adds a same-path variant; both are `retained_references`. |
| findings line evidence | All 107 findings now have `path:line` evidence (53 added from the slice reports and checked against the source; a few report anchors corrected). |
| Phase-4 minors | CODEORG03A: results and exception types preserved, with the `key_order=`/`unordered=` and per-copy `PointerError` differences kept as parameters/subclasses and differentially tested. CODEORG04: permanent lock-key value test; `completion_owner` test migration (test_artifact.py:108). D201 digest: one owner `engine.codec.conformance`, one ticket CODEORG09. CODEORG09/10 data00f0 `__init__` and APP-27 aligned. APP-19 exact replacement strings are listed in CODEORG12A and 13A. CODEORG12A loads `tests/support/django.py`; CODEORG13A loads the browser specs/helpers it moves. proposed-integration §4 cites the real frontend file rows. CODEORG06 Django check runs in a subprocess. "Named in the tests below" is replaced by named tests in 09 and 10. D-REPAIR01D-2 gap (5) is done (not declined) in CODEORG14. FOUNDATION-SRC-21 is cited by id in each move ticket. The test-support layer may import every engine package. |
| Sizing | Re-estimated with fixed reading (250 KB) and trimmed ADR loads (only ADRs the moved code cites; the workbench and client code cite none). Five contracts exceeded ~250k (03 ≈ 254k, 05 ≈ 307k, 11 ≈ 358k, 12 ≈ 250k, 13 ≈ 259k) and were split: 03A/03B, 05A/05B, 11A/11B, 12A/12B, 13A/13B (18 contracts, 187k–246k; table in proposed-integration.md §7). |

Verification (dates from `date -u`; host load average ≈ 40, so wall times are long):

| Check | When (UTC) | Result |
|---|---|---|
| `check_review.py inventory` | 02:32:25Z and 02:57:40Z–03:00:09Z | PASS (0 problems) |
| `check_review.py map` (incl. the 18-ticket landing simulation) | 02:57:40Z–03:00:09Z | PASS (0 problems) |
| `check_review.py landed --ticket {CODEORG02, CODEORG03A, CODEORG14} --rev HEAD` on the unchanged tree | same | FAIL as required (17 / 343 / 11 problems) |
| `test_check_review.py` (75 tests: 21 controls + 18 ideal-landing passes + 36 one-row-unlanded failures, isolated copies with asserted module identity) | 02:47:15Z–02:57:40Z | 75 passed. An earlier run (02:32–02:46Z) had 2 failures: the negative control for a symbol row also defined by an entry point, and a merge-declaration row. Both were control-semantics bugs, fixed before this run. |
| `ruff check`, `ruff format --check`, `mypy --strict` on `docs/engineering/review/` | 02:47Z | pass / pass / pass (mypy was failing at 5c9df418, see above) |
| build-memory history validator over `origin/stevenvitali/enargeia-v09-codeorg01..HEAD` | see run ledger | see run ledger |
| Full PG/browser suites | — | not rerun: no product, test-suite or frontend file changed (review/plan artifacts only) |


Unresolved / for the coordinator: the corrective contracts and proposed-integration.md are still
drafts. The manifest rows, AGENTS/worker-context notes and DEFERRALS row flips stay
coordinator-owned. CODEORG10 (≈ 246k) and CODEORG07 (≈ 236k) are near the window and name their
split seam. The `landed` simulation is a model of an ideal landing (it rewrites consumers
textually), not a proof that a real landing is complete: each ticket still runs its suites and
`landed` on its real head.
