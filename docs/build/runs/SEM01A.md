# SEM01A — C201 packet intake, selective receipts and evidence needs

Spec: docs/tickets/131_SEM01A__c201-packet-intake-selective-receipts-and-evidence-needs.md (incl. the 2026-12-24T09:57:53Z coordinator dispatch note)
Base: ca8f439d (the coordinator's SEM01A dispatch on the DISC03C tip 956b1fa1)
Branch: sem01a-work (worktree /Users/stevenvitali/Enargeia-wt/sem01a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized mid-run (the trace counts 2 compactions); the obligations carried forward in full)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T09:57:53Z (dispatch)
Closed: see the PHASE LOG done entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem01a.md, worker-common.md), the ticket in
full with its dispatch note, the packet companions (contract.factored.json decoded in full; its 109
selections for C201 `SemanticPacket`/`ConsumerReceipt`/`EvidenceNeed`/`NativeAcceptedBatchRef`, C202
`C201Packet`/`SemanticEvidenceView`, F1 `UseEvaluation`, E201 C201-UI14 and SEM-C01 wires and
capabilities), the LEDGER head through OPEN FINDINGS and the last PHASE LOG entries, manifest rows
129-132, ADR-133/139/150/170/172, architecture.md and conventions.md (relevant sections), and every
DEFERRALS row and note naming SEM01A, NativeBatchReady, the C201 packet, receipts, EvidenceNeed,
C201-UI14 or SEM-C01 (D-DISC03C-3, -11, -12, -14, D-DATA02B-3, D-DISC04-1..9, D-OPS03-10).
Rule slips: DEFERRALS rows outside those were read by grep and headings, not in full; ACTIVE_WORK.md,
EXECUTION_PROTOCOL §2 and the manifest's global rules section were not re-read in full.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-DISC-0011 | MET-ENGINEERED / fixture-verified (C201 packets consumed into receipts that never claim activation; selective receipts; C201-UI14 over the shared protocol); staging and live legs D-SEM01A-4 |
| REQ-P2-SEM-0001 | MET-ENGINEERED / fixture-verified (task-scoped C202 evidence views over exactly one accepted packet; evidence needs as proposals with no fetch; SEM-C01 over the shared protocol); staging and live legs D-SEM01A-4 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_evidence_views.py (parent ref, kind, version and fingerprint equal the recorded packet's; SEAM-FINGERPRINT-MISMATCH refused before authoring; selection receipt names exactly the consumed refs; `unassessed` denominator, no sample count; validation re-checks the parent and receipt; no authority upgrade: a withdrawn use blocks); test_packet_consumption.py (receipt never activation; exact refs; duplicates name the first receipt) |
| AC2 | fixture-verified | test_packet_consumption.py (a metadata-only packet naming a batch is rejected; a metadata packet has no batch), test_evidence_views.py (needs proposed, bounded, `auto_fetch_authority` false, handed to the inbox before recording; unavailable inbox refuses), test_no_fetch_boundary.py (no fetching package is importable from the library) |
| AC-UI | met-engineered at direct HTTP; staging and mounted-browser legs D-SEM01A-4 | test_semantic_intake_routes.py (binding of the 10 routes, typed 503, list/item/history/receipts, redeliver and validate with If-Match and exact target, assemble, 400/403/404/409/412/422, use-not-current omission and 403, tenantless 403, lost answer); the panel mounts in the meaning module (budget test passes); no browser spec drives it |
| AC-AUTH | engineered | test_materialized_closure.py decodes the pinned packet and follows every `$ref` of the interpreted roots through the current design bytes: every definition reached is a packet selection with exactly its current body; source SHA-256 pins hold. Stop condition not triggered (0 missing) |
| universal | locally-green | commands below; ci pending |

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 380 files |
| `pytest tests/engine/execution tests/architecture tests/engine/native_acceptance tests/engine/semantic_intake tests/engine/workbench` | 2352 passed, 0 skipped (21 min; PostgreSQL throwaway container) |
| `npm run test:unit` | 246 passed |
| Playwright layout-accessibility, common-inspection | 22 passed; bundle 1,489 + 150,150 + 1,955 = 153,594 of 153,600 |
| Playwright refresh-acquisition, document-extraction, native-acceptance (the refactored panels) | 9 passed |
| build-memory validator (pin ca89962), tree and history `--range 956b1fa1..HEAD` | tree 0 violations (19 warnings, pre-existing); `--staged` closeout 0 violations; range result in the PHASE LOG worker hand-back |

## Mutants (isolated scratch copy /private/tmp/claude-501/s/634250339942/scratchpad/m-sem01a/src, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/m-sem01a/src/engine/__init__.py; runner m-sem01a/run.py, log mutants.log)

23 of 23 killed. D-DISC03C-14: B2 (stage re-check under the lock removed) killed by
test_concurrent_staging.py; B9 (batch dropped from the seed id) by test_handoff_pg.py; B3 (`<=` → `<` at
the capture boundary) by test_interpretation_order_pg.py. Semantic intake: S1 view fingerprint/kind/
version check, S2 metadata packet naming a batch, S3 batch locator, S4 stream version, S5 coverage, S6
batch identity, S7 admission tenant, S8 act per kind, S9 purpose, S10 all-zero digest placeholder, S11
incompatible continuity, S12 identity reuse, S13 rejected is final, S14 assemble only accepted, S15
assemble use current, S16 validate use current, S17 `max_bytes`, S18 exact command target, S19 list
omission of use-not-current, S20 closed packet schema. The closure test fails when a selection is
dropped or its body summarized (checked in-process, engine.__file__ the worktree's).

## Fixes and changes outside the new packages

- `tests/support/semantic_intake.py` imports siblings relatively (mypy saw `support.*` and
  `tests.support.*` twice otherwise).
- The acquisition, extraction and native acceptance wrapper panels became `RecordPanel` configurations
  (`*-records.ts`); behaviour unchanged (their browser specs pass). The pure renames were staged into
  c3a29944 with the old contents, so that one intermediate commit does not build the frontend; 330e5747
  and later do.
- The batch's `contract_ref` is an F2 `VersionRef` (`{id, version}`); the consumer compares the packet's
  stream version exactly (found by the PG test over real accepted rows).

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM01A-1 |
| Production `References` resolver | D-SEM01A-2 |
| Admission evidence inbox | D-SEM01A-3 |
| AC-UI staging and browser legs | D-SEM01A-4 |
| Readings to confirm | D-SEM01A-5 |
| Dedicated forms, load on selection (6 bytes of budget left) | D-SEM01A-6 |
| Delivery caller (outbox consumer) | D-SEM01A-7, D-DISC03C-3 |
| Producer packet builder and batch fingerprint | D-DISC03C-11 PARTIAL |
| Kernel outbox lease/retry/completion protocol absent | reported, not built (D-DISC03C-3) |

## Repair round 1 (ADR-176)

Branch: sem01a-fix1 (worktree /Users/stevenvitali/Enargeia-wt/sem01a), round diff base 975fd85e (the PR #76 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker).
Inputs: the independent review (CHANGES REQUIRED: MAJOR-1, MINOR-1..5, NIT-1..5) and the adversarial audit
(findings 1-9; its probes reused as shipped tests where they fit) from the coordinator's scratchpad, and the
coordinator's surviving mutant s9.
Read: the repair brief and the common brief; AGENTS.md (the SEM01A and DISC03C notes); ADR-175; the SEM01A
DEFERRALS section and the rows it names; the ticket's dispatch note; the C201 `SemanticPacket`, `Envelope`,
`UseEvaluationRef`, `NativeAcceptedBatchRef`, `NativeAcceptedBatchV2`, `NativeAcceptancePolicyBinding` and
`NativeObservationV2` definitions, the E201 `HistoryEntry` and `NativeIntakeInspection` definitions; the
native acceptance store binding, the batch body and `read_native_batch`; the DISC03A coverage rule; the shared
precondition path. Rule slips: the full DEFERRALS file, the packet companions and the manifest's global rules
were not reread (selective reads, as the brief allows).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-1 / audit 2: redeliver and repeated deliver of an accepted packet skip current use | `_duplicate` judges use and refs of an accepted packet (403/412, nothing recorded); `target_head` of `c201_ui14_5` 403 `use_not_current` | test_admission_binding.py::test_a_redelivery_after_withdrawal_is_refused_and_records_nothing (completed shortcut after current denial), ::test_a_repeated_delivery_after_withdrawal_is_refused (cached permit after withdrawal), ::test_a_redelivery_of_a_packet_whose_ref_is_no_longer_verified_is_stale; test_currency_and_guards.py::test_a_redelivery_after_withdrawal_is_refused_at_its_precondition, ::test_a_redelivery_admitted_before_withdrawal_is_refused_after_it | F-R1a, F-R1b, F-R1c killed |
| audit 1 (HIGH): admission never bound to the packet's sources | `SemanticIntake.admission`: catalog objects and stream sources (`References.stream_sources`) are review candidates | ::test_a_catalog_object_the_review_does_not_cover_is_rejected, ::test_a_stream_acquiring_from_an_uncovered_object_is_rejected, ::test_a_stream_whose_sources_are_not_verified_blocks_the_packet, ::test_a_hold_on_the_packets_own_source_blocks_it; PG test_native_batch_ready_pg.py::test_a_hold_on_a_source_of_the_batchs_stream_blocks_its_packet | F-R2a, F-R2b killed |
| audit 1: native admission not the batch's store evaluation | `SemanticIntake.batch_binding` (sidecar batch and decision, exact F1 evaluation, epochs, observation resources, source epoch); re-checked at assembly and validation | ::test_a_batch_not_stored_under_the_packets_admission_is_rejected[7 cases], ::test_a_stored_evaluation_other_than_the_recorded_review_is_rejected, ::test_a_batch_withdrawn_after_assembly_blocks_the_view; PG `other-source-epoch` | F-R2c..j killed |
| audit 3 / review NIT-4: epoch, envelope version, locator unjudged | `policy_epoch_unsupported`, `policy_epoch_mismatch`, `envelope_schema_unsupported`, `admission_locator_mismatch` (rejected) | ::test_an_unsupported_epoch_envelope_or_locator_is_rejected[6 cases] | F-R3a..d killed |
| audit 4 / review NIT-5: a reused command replaces a view | same request answers the recorded view; another is `view_identity_reused` | test_view_identity_and_needs.py::test_the_same_command_and_request_answers_the_recorded_view, ::test_another_request_under_a_recorded_command_is_a_conflict | F-R4 killed |
| audit 5: partial inbox failure orphans needs | need ids from packet, act, task, bytes and selectors; recorded needs reused | ::test_a_retry_after_a_partial_hand_over_proposes_the_same_needs, ::test_one_need_identity_is_recorded_once | F-R5a, F-R5b killed |
| audit 6: coverage used as `population_ref` but not consumed | always in `consumed_refs` | ::test_the_selection_receipt_names_the_coverage_bound_as_population | F-R6 killed |
| review MINOR-1 R2: tenantless owner refusal untested | none (behaviour correct) | test_currency_and_guards.py::test_the_owner_refuses_a_tenantless_grant_on_every_read_and_command; HTTP 404 ::test_a_tenantless_grant_never_reaches_the_owner_over_http | Rv-R2 killed |
| MINOR-1 R3: view item/history read after withdrawal | none | ::test_the_view_item_and_history_reads_are_refused_after_withdrawal | Rv-R3 killed |
| MINOR-1 R6: `sem_c01_6` exact target | none | ::test_a_validation_names_exactly_its_view[5 cases] | Rv-R6 killed |
| MINOR-1 R7: validate If-Match after a validation | none | ::test_a_validation_head_taken_before_a_validation_is_stale | Rv-R7 killed |
| NIT-1 / coordinator s9, R8-R10 | none | test_view_identity_and_needs.py::test_a_tampered_stored_view_is_never_valid[6 cases] | Co-S9, Rv-R8, Rv-R9, Rv-R10 killed |
| NIT-2 R5/R11, audit 8: bounds and silent truncation | `MAX_SELECTORS` used; truncation named in `excluded_scope_reasons` | ::test_extraction_selectors_are_bounded_and_the_rest_named, ::test_selectors_within_the_bound_are_all_proposed; test_currency_and_guards.py::test_an_identifier_is_bounded | F-A8a, F-A8b, Rv-R5 killed |
| MINOR-2: stored batch bodies outside the closure | ADR-176 §7; `OMITTED_PRODUCER_BODIES` with owned interface and DISC03C conformance tests | test_materialized_closure.py::test_every_omitted_producer_body_is_named_with_its_owned_interface | — (records) |
| MINOR-3: invented `EvidenceBudgetProposal` schema URI and fallback | removed; `record_ref` refuses a kind with no contract schema; reading in D-SEM01A-5 | test_currency_and_guards.py::test_a_record_kind_with_no_contract_is_never_rendered | F-M3 killed |
| MINOR-4: stream kind and digest | kind pinned (`STREAM_REF_KIND` = `STREAM_KIND`); PG test uses the real stream ref; D-SEM01A-2 "how to verify" extended | test_admission_binding.py::test_a_stream_ref_of_another_kind_never_matches_the_batch; PG `other-stream-kind` | F-MIN4 killed |
| MINOR-5: ADR-175 "mounted-shell" | corrected by ADR-176 §11 (ADR-175 unchanged); D-SEM01A-4 note | — | — |
| NIT-3: every history entry `c201_ui14_5` | per-action operation; delivery keeps `c201_ui14_5` (D-SEM01A-7 note) | ::test_history_names_the_operation_that_made_each_entry | F-N3 killed |
| NIT-5: `before` from a selection receipt | previous intake receipt | test_admission_binding.py::test_a_redelivered_duplicate_names_its_previous_intake_receipt | — (pinned by the test) |
| audit 7: re-stamped retry a conflict | duplicate by id, effect key and fingerprint (07 §3.1) | ::test_a_producer_retry_with_a_restamped_envelope_is_a_duplicate | F-A7 killed |
| audit 9: NUL packet id; unverified EvidenceRefs in needs | NUL refused at decode; EvidenceRefs deferred to the inbox (D-SEM01A-3 note) | ::test_a_nul_in_any_packet_string_is_refused_and_nothing_is_recorded | F-NUL killed |

Mutants: 37 runs on isolated `git archive 7a39192a` copies (`engine.__file__` inside each copy, checked per
mutant), each running `tests/engine/semantic_intake` and `tests/engine/workbench/semantic_intake` offline with
`-x`: 37 killed (28 fix-removal mutants, the reviewer's surviving R2, R3, R5, R6, R7, R8, R9, R10, and the
coordinator's s9). Runner and results: scratchpad `sem01a-fix1/mut/run.py`.
Fail-before: the new and changed tests on a `git archive 975fd85e` copy. Two shims let collection run there:
a local `STREAM_REF_KIND` constant, and the route support without `clock=`. The library suites: 31 of the new
tests failed. The route suite: 4 failed (the redelivery precondition and post, history operations, no
invented schema). The
other new tests pass on the base because they pin guards that were already correct (tenantless, view reads
after withdrawal, validate target and head, identifier bound, tampers). The mutants above kill each of them.

Corrections to the first run's records: the AC-UI row above lists "tenantless 403" in
test_semantic_intake_routes.py. No such test existed. It is now test_currency_and_guards.py (owner level). Over
HTTP the shared scope check answers 404 first. ADR-175's "mounted-shell layer" is corrected by ADR-176 §11.

Existing assertions: none changed. Test-support builders changed (ADR-176, last paragraph of the Decision):
- the stream kind;
- the admission locator;
- the packet epoch;
- the full `store_batch` inspection;
- `stream_sources`;
- the PG `other-stream` setup.

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 380 files |
| `pytest tests/engine/semantic_intake tests/engine/workbench/semantic_intake` | 158 passed (PostgreSQL through Docker) |
| `pytest tests/engine/semantic_intake tests/engine/workbench tests/engine/native_acceptance tests/architecture` | 2140 passed, 1 failed, 0 skipped (16 min 30 s; PostgreSQL through Docker, 32 GB free). The failure was the codec sole-owner guard: the new NUL check escaped pointer tokens by hand. It now uses `engine.codec.escape`. After that fix, `pytest tests/architecture tests/engine/semantic_intake tests/engine/workbench/semantic_intake` gave 506 passed; nothing else imports the changed module |
| `npm --prefix frontend run test:unit` | 246 passed |
| Playwright | not run: no frontend file changed (bundle unchanged at 153,594 of 153,600) |
| build-memory validator (pin ca89962), tree and `--range 956b1fa1..HEAD` | tree: 0 violations (19 warnings, pre-existing); range: see the PHASE LOG entry |
