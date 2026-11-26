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
