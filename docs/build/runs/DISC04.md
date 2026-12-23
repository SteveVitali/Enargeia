# DISC04 — document extraction and evidence locator resolution

Spec: docs/tickets/127_DISC04__document-extraction-and-evidence-locator-resolution.md (incl. the 2026-11-17 amendment and the 2026-12-23T19:11:22Z coordinator dispatch note)
Base: af1893b6 (DISC03B tip 22f18626 + the coordinator's DISC04 dispatch commit)
Branch: disc04-work (worktree /Users/stevenvitali/Enargeia-wt/disc04); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc03b while #71 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T19:13:24Z (the run's first `date -u`)
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole, every dated note through DISC03B), SETUP.md, worker-context.md, docs/tickets/DEFERRALS.md
in full (lines 1-943, every section), the LEDGER head through OPEN FINDINGS, the B70-B77 gate decisions
and the last PHASE LOG entries, the manifest's global sections and the DISC04/SEC01 rows and plan
extensions, the ticket in full (initial load and again at gap closure), the five packet files in full
(contract.factored.json decoded with its own rule: 92 selections, every dictionary value), ADR-152,
architecture.md and conventions.md (relevant sections). Rows naming this work: D-SEC01-2 leg (c) and its
2026-12-23T05:14, 06:23 and 06:45 notes, D-DISC03B-8 (page reader), D-FUND05-7 (evidence/locator owner),
D-ADMIN01A2-2 with D-DISC03A-6/-7 and D-DISC03B-6 (bundle), D-DISC02-5 (fractions), D-DISC01A-5/-8.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-DISC-0008 | MET-ENGINEERED(D-DISC04-1, D-DISC04-2, D-DISC04-3): document/page/segment/locator records bind the exact evidence (identity and re-hashed digest) and extraction version; explicit geometry and half-open code-point/byte conventions with exact transform chains; unavailable/restricted/ambiguous resolution; a no-longer-retained object never resolves against a later capture (fixture-verified) |
| REQ-P2-DISC-0009 | MET-ENGINEERED(D-DISC04-3, D-DISC04-5): extraction scores keep their raw value, scale and calibration status apart from semantic truth; task-critical fields abstain unless calibrated and validated, or receive a supported independent review that never changes the literal (EX4); planning, actual start/finish and review clocks kept apart and never invented (fixture-verified) |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | tests/engine/extraction/test_unknown_pages_and_times.py (27): the six R3 correction instances keep their structural verdicts against the pinned definitions and the registry's rules refuse exactly the two negatives; missing page 7 `not_observed`, encrypted page 8 `unknown`, both `null` with truthful unavailable locators; planned runs claim no execution; seven dishonest reports quarantined whole (unresolved geometry evidence, a fabricated 1×1 placeholder, a missing page with geometry, a reasonless unknown, start/finish without events, an unrecorded event); finish before start, start before the plan, a start in the future; an extractor fault is `failed` with an unknown start; a PDF under a parsing method fails `format_not_admitted` before the extractor |
| AC2 | fixture-verified | tests/engine/extraction/test_locator_resolution.py (33): byte ranges half-open over the exact bytes; text ranges in code points after none/NFC/NFD (an astral character is one point, UTF-16 units refused, NFKC not admitted); the exact transform chain (inverse crop then the page's halving) resolves `exact`, six frame/box/transform departures `ambiguous`; the weaker of declared and computed answers kept; hash subjects bound to the retained bytes or the run's text; JSON pointers through the sandbox; withdrawn evidence `unavailable` even with a later capture retained; restricted evidence `restricted`; `001O` kept in every record and read, its field abstaining, reviewed without change; an uncalibrated usable recognition still abstains |
| AC-UI | staging-verified layer: mounted fixture only (D-DISC04-2) | tests/engine/workbench/extraction/test_extraction_routes.py (21) and frontend/tests/browser/document-extraction.spec.ts (2): the seven bindings; shipped runtime 503 on every route; empty lists complete in frame; a plan over HTTP (202) listed as its planned version; immutable versions (planned, then executed) of one run; pages, segments and paging; locator resolution and withdrawal; withheld text a partial page; independent review; self review 403; refusals 400/409/412/422/428; wrong kind 422; another tenant's records 404 with the unknown-id body; denied 403; unknown authority 503; same key replay and changed-body 409; a lost answer `outcome_unknown`, looked up `unknown`, never replayed as new. The mounted view reads the same documents as direct HTTP with the same session |
| AC-AUTH | engineered | Every interpreted body is in the packet closure (C201 extraction $defs, R3 instances, F1 UseEvaluation/UseScope, E201 wires and operation contracts) and is checked against the pinned C201 contract by the one validator over an extended registry (tests/engine/extraction/support.py); the owned interfaces used are landed: acquisition evidence (ADR-152), the desk's use reviews and the one evaluator (FUND04/DISC01B), the parser sandbox (SEC01), the shared command protocol (ADMIN01B) |

## Gap table (contract and operating clauses)

| clause | disposition |
|---|---|
| Deliverable 1 (producer types, semantic validation, sole dependencies) | `engine.extraction`; sole registry/validator (tests only), evaluator, sandbox, acquisition evidence, command protocol reused |
| Deliverable 2 (seven operations, editor/inspector/history/error/recovery) | `engine.workbench.extraction`; history = the extractions list's immutable versions (no UI12 history route); dedicated editors D-DISC04-6 |
| Deliverable 3 (schema/URN/version/digest, operation/purpose guards, fixtures) | exact kind/schema/version/digest on every reference; purpose `document extraction`; collection admission; no URI registered |
| Deliverable 4 (compound legs, downstream gates) | D-DISC04-1..7 opened; no actual data/human/public proof inferred |
| Amendment 2026-11-17 (every parse through SEC01) | `parsing.parse_evidence_json`; `ADOPTERS` updated; no archive opened; no fixture activation named |
| Dispatch: names by responsibility, layer table, map, checker | `engine/extraction/`, `engine/workbench/extraction/`; dependency-rules test, module map, Django-free list, architecture.md updated; check_review live/map/inventory PASS |
| Dispatch: in-process store behind a seam | `EvidenceSource`, `Extractor` seams; D-DISC04-1 |
| Dispatch: tenant scope, no grant | tenant-private records; platform scope refused 403; no grant, role or policy |
| Dispatch: bundle | 152,912 of 153,600 compressed bytes; no budget change |
| Dispatch: D-SEC01-2 notes (module-level imports, no fixture activation, site-packages, pwd/grp, two removal tests) | the extraction parses only through STRICT_JSON's module-level entry; site-packages and pwd/grp repaired with failing-before tests; the two removal tests recorded D-DISC04-7 |
| Operating rules (clock, CI, status, tests, harness, history, deferrals, reporting) | `date -u` used; ci pending; layers stated; no living-record pins; harness above; append-only records; DEFERRALS read in full and appended; no unrun pass claimed |
| Layout preflight (B45) | new code follows architecture.md/conventions.md; tests mirror the code; support in tests/support and the areas' support.py; conftests fixtures only |

## Verification

| command | result |
|---|---|
| `make lint` (ruff, format, mypy strict engine/tools/tests/support, tsc, eslint, prettier, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux engine/ tools/ tests/support/` | 0 issues (329 files) |
| `pytest tests/engine/extraction tests/engine/workbench/extraction` | 123 passed |
| `pytest tests/engine/parser_sandbox tests/engine/egress/test_library_boundary.py` | 284 passed, 1 skipped (RLIMIT_AS Linux-only) |
| non-pg sweep: extraction, workbench, acquisition, native_contracts, parser_sandbox, egress, architecture, admission, discovery, source_catalog (`-m "not pg"`) | 2807 passed, 1 failed (the threat map lacked the two new G3-SEC-08 tests; fixed, then 6 passed) |
| `pytest tests/architecture tests/engine/egress/test_library_boundary.py` | 357 passed |
| `pytest docs/engineering/review/test_check_review.py` | 356 passed |
| frontend unit (`npm run test:unit`) | 244 passed |
| Playwright `document-extraction.spec.ts` | 2 passed |
| Playwright `refresh-acquisition.spec.ts`, `layout-accessibility.spec.ts` | 16 passed; transfer [1,459, 149,498, 1,955] = 152,912 of 153,600 |
| Playwright `source-catalog`, `candidate-admission`, `discovery-campaigns`, `native-contracts` | 16 passed |
| `check-build-memory.sh .` | exit 0, no violations (19 warnings, all pre-existing reqindex warnings of other tickets) |
| `check-build-memory.sh . --range "$(git merge-base origin/main HEAD)..HEAD"` | exit 0, no violations (0 warnings; 52 record dates, 1541 protected lines judged) |
| PostgreSQL tests | none added or run; no new file reaches the server (F-050 does not affect them) |

## Mutants

Isolated copies (`git archive <tip> | tar -x`), `PYTHONPATH=<copy>`, run inside the copy with
`engine.__file__` checked inside it, copies deleted after. 24 mutants: the first pass killed 18;
the six survivors (never upgraded, uncalibrated recognition, evidence re-hashed, processor admission
kind, admission coverage, unplanned pages) got tests and were re-run: all killed. 24/24 killed.
M1 geometry evidence resolution, M2 finish before start, M3 range upper bound, M4 code points not
UTF-16, M5 transform chain, M6 weaker answer, M7 calibration, M8 representation digest, M9 self review,
M10 extractor as processor, M11 format gate, M12 unexpected page member, M13 withheld text, M14
completed downgrade, M15 missing page geometry, M16 retained-bytes hash, M17 site-packages, M18 evidence
re-hash, M19 admission kind, M20 admission coverage, M21 unplanned pages, M22 unlocated never exact,
M23 unavailable imports, M24 permit rechecked.

## DISC03B details depended on (ADR-152)

`AcquisitionRuns.evidence(realm, id, tenant_id=)`, `.evidence_list`, `.retained_bytes(evidence)`;
`Evidence.evidence_id/run_id/tenant_id/document/sha256/captured_at`; the evidence document members
`hash_value`, `media_type`, `availability`, `retention_ref` (F2 VersionRef id/version) and
`policy_binding.f1_evaluation.request_scope.resource_versions`; `PageReading` and the `PageReader`
protocol (`read(body, media_type, encoding)`; any exception quarantines the page; the public
`AcquisitionRuns.reader` attribute the tests set); in tests `acquisition_world`, `ok`, `page`,
`ScriptedExtractor`-free run steps (`plan`, `step`) and `AcquisitionWorld.stream.body()["retention_ref"]`.

## Rule slips

None known. Tests/support: `contract_world` and `acquisition_world` gained an `extract_processors`
parameter (an extract use review in the fixture world); the shared client's `prepare` gained an
optional `authority` argument; the acquisition panel became a configuration of the shared record view
(its spec passes unchanged).
