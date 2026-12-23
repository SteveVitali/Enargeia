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

## Repair round 1 (ADR-159)

Branch `disc04-fix1` from aa61e6b6 (worktree /Users/stevenvitali/Enargeia-wt/disc04; the DISC04 branch with
DISC03B repair round 1 merged forward, so `engine.acquisition` is ADR-153's). Harness:
claude-code/claude-opus-5-5/subagent. Started 2026-12-23T20:41:54Z (`date -u` at start). Inputs: the
independent review of 4cbd1d07 (CHANGES REQUIRED; probes and mutants.py), the adversarial audit of 4cbd1d07
(F1-F12), LEDGER F-052, ADR-158, ADR-149, DEFERRALS D-DISC04-*, D-SEC01-1/-2.

**Correction (2026-12-23T21:29:32Z), ADR-158 and this ledger's AC rows above:** at 4cbd1d07 extracted text was still
served after its evidence was withdrawn, altered or restricted (review MAJOR-2, audit F1), a malformed report
could be half recorded or recorded schema-invalid (MAJOR-1, F2), and the extractor took the raw bytes in
process (F3), so ADR-158 §§2, 3, 5 and the AC1/AC-AUTH evidence above overstated what held. The dispositions
stay MET-ENGINEERED; from this round the statements hold as ADR-159 states them.

| item | finding | change | test that fails when reverted (mutant) |
|---|---|---|---|
| R1 | review MAJOR-2, audit F1 | records.py `ArtifactRetention`, `evidence_artifact`; registry.py `_evidence_bytes` (F6), `text_access`, observe refusal; locators.py retained check for every kind; owner.py `_pages`/`_segments`, `_omit`; projection.py `withheld_ref` | test_text_outlives_no_evidence.py, test_text_access_and_inputs.py (f-R1a..f) |
| R2 | review MAJOR-1, audit F2, r27 | registry.py `_report_problems`/`_page_problems`/`_segment_problems`/`_report_value`, `_Staged`, `_stage`, `_version`, one-step commit in `execute` | test_whole_report_refusal.py (f-R2a..h, r27) |
| R3 | audit F3 | records.py `ExtractionInput.parsed/rendered`, `Extractor.renderer`; parsing.py `render_evidence`; registry.py input preparation | test_sandboxed_extractor_input.py (f-R3a, f-R3b) |
| R4 | audit F4 | locators.py `located_span`, `literal_matches`; geometry.py `original_box`, `region_within`; registry.py `_stage` | test_literals_match_their_spans.py (f-R4a, f-R4b) |
| R5 | audit F5, review MINOR-1 | registry.py `_Run.observations`, `observation`, `_resolves`, `_byte_facts` | test_recorded_evidence_and_clock.py (f-R5a..c) |
| R6 | audit F6 | registry.py `execute(clock=)`, deadline and future checks at the recording instant | test_recorded_evidence_and_clock.py (f-R6a, f-R6b) |
| R7 | audit F10, F11; review MINOR-3 | records.py `processor_value`; registry.py exact processor, `extractor_not_planned`, commit-time and review-time admission, `_field_states` `read`; owner.py `processor_admission_not_exact` | test_admission_at_every_act.py, test_text_access_and_inputs.py (f-R7a..f, c-m7, c-m8) |
| R8 | audit F9, review NIT | registry.py tenant-scoped `_commands` keys | test_admission_at_every_act.py `test_command_keys_are_the_tenants_own` (f-R8) |
| R9 | audit F8, review MINOR-5 | registry.py `resolve` outside the lock; one pointer parse per execution outside it | `test_no_sandboxed_parse_runs_under_the_registry_lock` (f-R9a, f-R9b) |
| R10 | audit F7, review MINOR-4/r25 | bootstrap.py `factory_allowed`, `fold`, case-folded `installed`; sandbox_imports/module_factories.py | test_sandbox_host_data.py three G3-SEC-08 tests (f-R10a, f-R10b, r25) |
| R11 | audit F12, review MINOR-6, r23 | owner.py `_nul_pointers`, selector 400; page_reading.py `_ABSENT`; record-panel encoding confirmed (refresh-acquisition.spec.ts "one path segment") | test_text_access_and_inputs.py, test_sandboxed_parsing.py (f-R11a..c, r20, r23) |
| R12 | F-052, review survivors | tests for m5, m7, m8, m12, r01, r07, r08, r09, r10, r15, r22, r23, r24, r25, r26, r27 | mutant table below |
| R13 | records | ADR-159; AGENTS note; DEFERRALS section (D-DISC04-8, D-DISC04-9; notes); this section; PR body; PHASE LOG | validators |

Not addressed (review NITs, recorded): the locator and review ref digests use `digest_of` rather than
`logical-artifact/1`; the public `locators.resolve` does not itself refuse a range bound to the other hash
subject (registry-built locators never mix them). Audit F5's smaller points (a planned run's deadline is the
planning instant; the declared page count is the caller's word) are readings in the D-DISC04-4 note.

Test corrections, stated plainly (each asserted behaviour this round makes wrong):
`test_byte_ranges_are_half_open_over_the_exact_bytes` and
`test_text_ranges_count_code_points_after_the_named_normalization` recorded the literal `"x"` at exact
ranges whose span differs (R4: the literal is now the span, `None` where unlocatable);
`test_missing_old_evidence_never_resolves_against_a_later_capture` likewise (`"%PDF"`);
`test_native_text_of_admitted_json_reaches_the_extractor` asserted the extractor received the raw bytes
(R3: it now asserts the strict parse). Fixture support changed with the semantics, not to pass a test:
`extraction_world` admits the exact extractor value (`EXTRACTOR_VALUE`), `ScriptedExtractor` carries
`identity` and a stand-in `renderer`, the world has a `FixtureRetention`; the route builders moved into the
route `support.py` unchanged.

### Mutants (git archive copy of 01c00e5a, engine from the copy, asserted; scratchpad disc04-fix1/probes/mutants.py)

69 mutants, each against tests/engine/extraction + tests/engine/workbench/extraction (the bootstrap ones
against tests/engine/parser_sandbox): 68 killed, 1 survived.

- The review's and the coordinator's 32 (c-m5, c-m7, c-m8, c-m12, r01-r28), adapted to the repaired text: 31
  killed, including every real survivor of the review's log (c-m5, c-m7, c-m8, c-m12, r01, r07, r08, r09,
  r10, r15, r22, r23, r24, r25, r26, r27). r14 survives and is equivalent: a run has at most two versions and
  a review of the planned version is refused, so every recorded review is of the current version.
- 37 repair mutants, each reverting one repair (f-R1a..f, f-R2a..h, f-R3a/b, f-R4a/b, f-R5a..c, f-R6a/b,
  f-R7a..f, f-R8, f-R9a/b, f-R10a/b, f-R11a..c): all 37 killed. f-R9b (the locator read holding the lock)
  first failed its test and then kept the pytest child alive through a non-daemon reader thread; that child
  (my own, by PID) was stopped, the reader made a daemon thread, and the re-run killed it in 10.9 s. f-R7c's
  0.1 s kill was checked by hand (the version-2 extractor is admitted, `DID NOT RAISE`).

### Verification (local, on 01c00e5a plus the daemon-thread test fix and the records)

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, mypy strict, wire check, TypeScript, ESLint, Prettier, review checker inventory/map/live) |
| `uv run mypy --platform linux` | Success, 330 source files |
| pytest extraction, workbench extraction, parser_sandbox, egress boundary + threat coverage, acquisition (with its 6 PostgreSQL tests on the Docker harness), workbench acquisition, architecture | 1062 passed, 1 skipped (RLIMIT_AS Linux only) |
| `pytest docs/engineering/review/test_check_review.py` | 356 passed |
| frontend unit (`npm run test:unit`) | 244 passed |
| Playwright document-extraction, refresh-acquisition, layout-accessibility | 19 passed; transfer at most 1,457 + 149,525 + 1,955 = 152,937 of 153,600 compressed bytes (budget unchanged; no frontend source changed this round) |
| build-memory validator (tree) on 6eefb60e | 0 violations, 19 warnings (the 18 pre-existing reqindex warnings and the BM-TRACE notice) |
| build-memory validator (`--range "$(git merge-base origin/main HEAD)..HEAD"`) on 6eefb60e | 0 violations, 0 warnings (45 record dates, 1592 changed protected lines judged) |

### Rule slips

None known. A `sleep` in a foreground command was moved to the background by the harness once (it only read
the mutants log); no other process was started or stopped but the mutant runner and its one hung child.
