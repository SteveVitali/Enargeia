# Run ledger — REPAIR01B FUND02 C202 fixture identity and codec bounds, and D203 schema registry repairs

- **Spec:** `docs/tickets/113a_REPAIR01B__fund02-c202-fixture-identity-codec-bounds-and-d203-registry-repairs.md` (as revised by the 2026-11-18 Phase-4 review; read in full at start and again at 4.1)
- **Base:** `main` @ `61484df5` plus the coordinator records commits `2353fb6f` and `a729254b` (branch head at start `a729254b496bba5e1347ba39ce1cf675e9ae35c9`)
- **Branch:** `stevenvitali/enargeia-v09-repair01b`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** devin-cli/claude-opus-5-5/subagent (model and effort self-reported and unverified, F-025: this worker believes it is a Claude Opus model; the effort setting is not observable from inside the session)
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-18T00:49:55Z (first clock read; the mandatory reads began a few minutes earlier)
- **Closed:** 2026-11-18T01:08:40Z
- **ci:** pass #19@63d5924 (check 44213091640) · read at 2026-11-18T01:08:40Z via `ci-boundary.sh --pr 19 --stack` on the pushed code head 63d5924 (PR #19 → main; no other open stack PR, DATA00F0 and earlier rows are merged). The closeout commit is re-read after push. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). Rows touched by this ticket:
- **D-FUND02-2** (V, cross-runtime conformance): not closed (no second runtime). Dated note appended, as the contract requires: the encode-side token refusal and the 128-container nesting bound join its cross-runtime corpus. Stays OPEN.
- **D-REPAIR01B-1** (X, durable schema-registry owner): not closed (the coordinator's). Dated note: ADR-022 corrects ADR-017 and points here. Stays OPEN.
- **D-REPAIR01B-2** (X, REC.2 member-order note): not this ticket's; unchanged.
- **D-DATA00J0-2** (V): not flipped here; REPAIR01C (113b) re-runs its evidence and flips it (contract Notes).
- **D-FUND02-1**, **D-SEM00F-1/2**, **D-DATA00J0-1**: not unblocked (FUND05/ADMIN01, H102/H103, SEM04E/SEM05, DATA00J1–J3/PROOF04). The HUMAN-H101..H105 P rows stay PENDING.

**Opened:** none. **Closed:** none. **Noted:** D-FUND02-2, D-REPAIR01B-1.

## Requirements

None owned or contributed (FUND02 and DATA00J0 own none). The duties are the contract's deliverables:
1. `verify_fixture_identity` under the C202 logical subject (E1-04-001/006).
2. Canonicalization closed at the 4096 token bound by an encode refusal (E1-04-002).
3. One declared, stack-independent nesting bound in parse and encode (E1-04-003).
4. AST sole-owner guard with a reviewed allowlist (E1-04-004/007).
5. Decisive tests for the C201Ref id bound and native-handle type guard (E1-04-005).
6. Exact nested-root identity (E1-07-001).
7. `$ref` targets must be schemas (E1-07-002).
8. No file `$ref` into a nested-root document (E1-07-003).
9. J0 import guard catches every SEM00F form (E1-07-004).
10. Helper differential test (E1-07-005, duplication accepted).
11. `j0_registry()` built once under concurrency (J0 leg of E1-02-003).
12. Public immutability test and ADR-018 correction (E1-07-009).
13. ADR-022 amending ADR-007/017/018 (incl. E1-07-006 → D-REPAIR01B-1).
14. Dated notes in runs/FUND02.md (E1-04-006) and runs/DATA00J0.md (E1-07-008).
15. Consumer re-check.

## Acceptance criteria

AC1–AC7, AC-DISABLED, AC-LAYERS and the universal phase-gate AC, as written in the ticket (layers: AC1/AC2/AC4 engineered + fixture-verified; AC3/AC5/AC6 engineered; AC7/AC-DISABLED fixture-verified).

## Plan

1. FUND02 `producers.verify_fixture_identity`: C202 logical subject with envelope/own-digest checks; whole body otherwise.
2. FUND02 `cjson`: `MAX_NESTING_DEPTH = 128`; parse pre-scans brackets outside strings (regex) before `json.loads`; `encode` becomes iterative with an explicit depth count and refuses canonical tokens > 4096; no `RecursionError` handling left.
3. `test_ownership.codec_violations` → AST check (string folding over constants/`+`/f-strings/`%`/`.format`/`.join`/module names; fund02-import detection; hashlib + sorted dumps with allowlist).
4. DATA00J0 `sources.NESTED_ROOT_URIS` + `nested_root_problems` checked in `extend`; `resolve_ref` refuses non-schema targets and relative-file refs into nested-root documents; `j0_registry()` lock + `_reset_for_tests()`.
5. New tests in `tests/engine/foundation/fund02/test_e1_repairs.py` and `tests/engine/data/data00j0/test_e1_repairs.py`; replace the tautological C202 test in `test_producers.py`.
6. Records: ADR-022, index, DEFERRALS notes, dated run notes, consumer re-check.

## Test matrix

| item / AC | tests |
|---|---|
| 1 / AC1 | fund02 `test_e1_repairs.py`: `test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope`, `test_the_digest_carrying_records_split_into_identities_and_the_five_named` (independent walker, 71 = 66 + 5), `test_any_altered_field_envelope_member_or_own_digest_is_refused` (all 66 records), `test_c202_artifact_identity_is_decisive` (replaces the tautological test), `test_registry_envelopes_d201_identities_and_the_sem00f_journey_still_verify`, `test_a_d201_version_ref_keeps_the_whole_body_subject` |
| 2 / AC2 | `test_the_audit_token_is_refused_on_encode_not_emitted_unparseable`, `test_canonicalize_is_idempotent_wherever_it_succeeds_at_the_token_bound` (4094–4096 sweep: leading/trailing zeros, exponents, signs), `test_encode_refuses_exactly_the_canonical_tokens_longer_than_the_bound[4096/4097]`, `test_codec_vectors_still_pass` |
| 3 / AC2 | `test_a_value_at_the_bound_parses_encodes_and_digests_from_deep_callers[0/450/600]`, `test_one_level_more_is_refused_by_both_with_reject_nesting_depth[0/450/600]`, `test_no_recursion_error_escapes_and_none_is_mapped`, `test_the_bound_covers_every_committed_document_a_landed_consumer_parses` |
| 4 / AC3 | `test_the_ast_guard_flags_shapes_that_evade_a_substring_check[10 shapes]`, `test_the_ast_guard_still_allows_real_consumers`, `test_the_dumps_allowlist_is_exact_and_not_stale`; existing `test_ownership.py` offender/consumer and whole-tree tests |
| 5 / AC3 | `test_c201_ref_id_length_bound_is_exact`, `test_native_handle_type_guard_is_decisive` |
| 6 / AC4 | data00j0 `test_e1_repairs.py`: `test_a_relabelled_nested_root_document_is_refused_by_identity[F6/attacker]`, `test_an_undeclared_nested_root_document_is_refused`, `test_the_declared_nested_root_table_is_exactly_f2` |
| 7 / AC4 | `test_a_ref_into_a_non_schema_value_is_refused`, `test_the_audit_probe_ref_to_a_string_is_reported_by_closure` |
| 8 / AC4 | `test_a_file_ref_into_the_nested_root_document_is_refused_in_both_readings[4]`, `test_f2_is_still_reached_by_its_uri_and_same_document_refs_keep_resolving`, `test_no_registered_body_uses_a_file_ref_into_a_nested_root_document` |
| 9 / AC5 | `test_the_import_guard_catches_every_form[9 forms]`, `test_the_import_guard_allows_unrelated_text`, `test_no_j0_module_reaches_sem00f` |
| 10 / AC5 | `test_pointer_resolution_agrees_with_the_sem00f_helper`, `test_value_comparison_agrees_with_the_sem00f_helper` |
| 11 / AC4 | `test_j0_registry_is_built_once_on_concurrent_first_access` (fresh subprocess, 8 threads behind a barrier, patched counting `register`), `test_reset_for_tests_forgets_only_the_cached_registry` |
| 12 / AC5 | `test_values_returned_by_public_accessors_do_not_alter_the_registry`, `test_the_private_body_is_reachable_only_outside_the_public_api` |
| AC6/AC7 | `git diff --stat` over protected paths; full `make test` (non-PG and PG) |

## Progress

- 2026-11-18T00:49:55Z Phase 0 reads done; baseline `make test` 1299 passed (PG 18.6).
- Step 0: every finding reproduced on `a729254b` (see Evidence log); none had been closed by a later commit.
- Phase 2 implementation and tests; Phase 3 self-review (on-disk discipline; see Independent review); Phase 4 gap table below; Phase 5 full suite green.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| 1 C202 logical subject (AC1) | engineered + fixture-verified | fixture-verified | met | `producers.py` `verify_fixture_identity`; AC1 tests above (66 verify, 5 refused, every mutation refused, SEM00F journey + 21 D201 + registry envelopes verify) |
| 2 token bound closed (AC2) | engineered + fixture-verified | fixture-verified | met | `cjson._number_token`; sweep + audit token tests; codec vectors and corpus unchanged (`test_vectors.py`, `test_codec_vectors_still_pass`) |
| 3 nesting bound (AC2) | engineered + fixture-verified | fixture-verified | met | `cjson.MAX_NESTING_DEPTH`, `_check_nesting`, iterative `_encode`; depth tests from 0/450/600 frames; no `RecursionError` in the module |
| 4 AST guard + allowlist (AC3) | engineered | engineered | met | `test_ownership.py` `codec_violations`, `DUMPS_DIGEST_ALLOWLIST`; ADR-022 §4 |
| 5 decisive guards (AC3) | engineered | engineered | met | characterization tests; mutants killed (Evidence log) |
| 6 nested-root identity (AC4) | engineered + fixture-verified | fixture-verified | met | `sources.NESTED_ROOT_URIS`/`nested_root_problems`, `registry.extend`; code `document-identity` |
| 7 `$ref` lands on schema (AC4) | engineered + fixture-verified | fixture-verified | met | `registry.resolve_ref`; closure probe with re-hashed C201 copy |
| 8 no file ref into nested root (AC4) | engineered + fixture-verified | fixture-verified | met | `registry.resolve_ref`; no body in the 180-entry union uses such a ref (proved before repairing) |
| 9 import guard (AC5) | engineered | engineered | met | `sem00f_import_violations` + 9 forms |
| 10 helper differential (AC5) | engineered | engineered | met | two differential tests; mutants killed |
| 11 lock (AC4) | engineered | engineered | met | `registry.j0_registry`/`_J0_LOCK`/`_reset_for_tests`; subprocess test |
| 12 immutability (AC5) | engineered | engineered | met | two tests; ADR-022 §12 |
| 13 ADR (AC6) | engineered | engineered | met | `docs/adr/ADR-022-…md`; README regenerated by `adr-index.sh` |
| 14 dated notes (AC6) | engineered | engineered | met | `runs/FUND02.md`, `runs/DATA00J0.md` appended notes |
| 15 consumer re-check (AC7) | fixture-verified | fixture-verified | met | importer list below; `make test` 1360 passed incl. PG; no consumer code changed |
| AC6 protected paths | engineered | engineered | met | `git diff --stat a729254b` touches nothing under `docs/design/`, `docs/2_canonical_design_spec_*`, `docs/build/planning/v09/packets/` or `engine/semantics/sem00f/`; no pinned digest changed |
| AC-DISABLED | fixture-verified | fixture-verified | met | library and test code only; `test_the_package_is_library_only`, J0 library test pass; no entry point added |
| AC-LAYERS | agentic | fixture-verified | met | records state fixture-verified only; D-FUND02-2 and D-DATA00J0-1 stay OPEN |
| Out of scope (FUND04, DATA00F0, SEM00F code, durable registry, canonical bytes) | — | — | met | not touched (diff) |
| Cross-cutting invariants 1/8/9 | — | — | met | one codec (fund02), one registry (data00j0); identity/hash subject exact; earlier-owner interfaces used as landed |
| Operating clauses (clock, CI, status, tests, history, deferrals, harness) | — | — | met | dates from `date -u`; CI read in header; layers stated; no living-record pins; protected records appended only; harness in header |
| Deviation: two FUND02 assertions changed | — | — | MET-DIFFERENTLY (ADR-022) | `test_cjson.py` lines asserting a 4102/5008-character canonical token now assert parse succeeds and encode refuses; flagged to the coordinator |

## Independent review

The Devin CLI harness available to this worker exposes no tool to spawn a nested fresh-context subagent, so the in-ticket independent review could not run. Per the brief, the on-disk discipline was followed instead: Pass 1 (`ruff check`, `ruff format --check`, `mypy` strict on a clean worktree copy; full `make test` with PG), and Pass 2 by re-reading every changed file from disk (`git diff`) and arguing each judgment from the code, plus 19 author mutation checks (all killed). **The coordinator must run the fresh-context independent review and its recheck.**

## Evidence log

- **Baseline** (`a729254b`): `make test` → 1299 passed in 208 s (PG 18.6 container).
- **Step 0 reproduction** (`/tmp/r01b/probe1.py`, `probe2.py` on the base): 71 digest-carrying C202 records, 66 journey, whole-body verify 0, logical-subject verify 66 with the 5 named not identities; audit token canonicalizes to a 4102-character token that does not re-parse (`reject_numeric_token_limit`); `encode` of a 600-deep value succeeds from 0 frames and fails from 450 frames, while `parse` accepts depth 5000; F2 relabelled with the F6 URI and `urn:attacker:anything:1.0.0` registers all 6 selections; `…/P01_contract.json#/$defs/VersionRef` resolves (the `#/design_schema/…` form is refused only as "names no registered schema"); `#/$defs/Digest/type` resolves to the string `'object'`; concurrent first access builds J0 8 times (subprocess test on the base). Five records: the four `/schema_instance_checks/{2,3,7,8}` instances carry the all-zero `synthetic_fixture` digest (2 and 3 are `expected_valid: true` placeholders, 7 and 8 designed negatives); `/x_review_correction_instances/6` carries a real 64-hex digest but is the designed negative R1-no-self-activation (`expected_valid: false`), so the contract's stop clause does not trigger.
- **Fail-before** (new test files copied into a detached worktree of the base, run with `PYTHONPATH=<copy>`; the two missing names `MAX_NESTING_DEPTH`/`NESTED_ROOT_URIS` shimmed in the copy only): 23 failed, 39 passed. Failing on the pre-repair code: all six AC1 tests except the D201 VersionRef one (verified whole-body before too); the audit-token, sweep and 4097 encode tests; the three bound+1 tests and the no-RecursionError test; both relabel probes, the undeclared nested root and the table test; both non-schema target tests; all four file-ref readings; the concurrency test (`builds: 8, objects: 8`) and the reset test. Passing before, as expected: the at-bound tests (the old recursion fits at depth 128), the guard tests (they test test code), the characterization tests (items 5, 10, 12) and the consumer/allowlist tests.
- **Guard fail-before** (`/tmp/r01b/guard_failbefore.py`, the base's `codec_violations` and J0 `"sem00f "` check): the old substring heuristic misses all 10 evading shapes; the old J0 check misses 6 of the 9 import forms (`import`, `from engine.semantics import sem00f`, `from …sem00f.source import`, `import_module`, relative `import_module`, `__import__`).
- **Mutation checks** (`/tmp/r01b/mutate.py`, a detached worktree with this change, `PYTHONPATH=<copy>`): 19 mutants, 19 killed — C201Ref max length, native type guard, J0 pointer leading-zero index / escape order / int-vs-bool, `body()` copy, `target()` copy, subject strip, envelope check, own-digest check, encode token bound, parse depth scan, encode depth check, both off-by-one depth mutants, nested-root identity, schema-target check, file-ref-into-nested-root check, J0 lock.
- **Consumer re-check** (`grep -rlE` over `engine` and `tests` at the base, excluding `fund02_1`): `engine.foundation.fund02` importers — SEM00F `journey.py` (`verify_fixture_identity`), `source.py`, `registry.py` (cjson, refs); FUND04 `evaluate.py`, `schemas.py` (cjson, NativeRef); DATA00J0 `pointer.py`, `registry.py`, `shape.py`, `sources.py` (cjson, refs); DATA00F0 `adapter.py`, `validator.py` (cjson incl. `MAX_NUMERIC_TOKEN` in `json_instance`, `fixture_python_json_ascii_sha256`); tests under fund02, fund04, sem00f, data00j0, data00f0. `engine.data.data00j0` importers — DATA00F0 `__init__`, `adapter`, `assignments`, `registry`, `selections`, `sources`, `validator`; tests under data00j0, data00f0. No other row is landed at the base (DATA00F1, ADMIN01A/B, FUND06, REPAIR01A not landed). `MAX_NUMERIC_TOKEN` stays 4096, so `json_instance` is unchanged at the bound (`test_validator.py` `1e4096` refusal passes). No consumer code changed.
- **Lint** (clean worktree copy, `ruff check .`, `ruff format --check .`, `mypy`): all clean. In the original checkout `make lint` reports errors only in the pre-existing untracked `0_chatgpt_initial_commercial_event_factory_research_bundle/` directory (not this change; left alone).
- **Full suite** (this checkout): `make test` → 1360 passed in 186 s (PG 18.6; 62 new, 1 tautological test removed).

## Evidence report

1. **PR:** https://github.com/SteveVitali/Enargeia/pull/19 (`stevenvitali/enargeia-v09-repair01b` → `main`; mergePolicy OPERATOR, not merged). Code head 63d5924; the closeout commit follows.
2. **AC table:** the gap table above. Every AC is met at its required layer (engineered or fixture-verified); no runtime, cross-runtime, source or human layer is claimed (D-FUND02-2, D-DATA00J0-1 stay OPEN).
3. **Gap-analysis summary:** the 4.1 re-read found two gaps after first implementation: (a) the "split prefix" evasion shapes were caught by the old heuristic's profile-id rule, so they did not demonstrate an evasion; they now include a real fund02 import, and the old heuristic misses all 10 shapes; (b) the relative `importlib.import_module(".sem00f", …)` form was not caught; the import guard now matches a trailing `.sem00f` module string. Test-arithmetic errors in the sweep and depth helpers were fixed before the first green run.
4. **Verification:** the evidence log above (baseline 1299 → 1360 passed with PG; lint clean on a clean copy; 23 fail-before; 19/19 mutants killed). No runtime surface: live verification n/a.
5. **Deviations:** two landed FUND02 assertions that asserted the E1-04-002 defect were changed to assert the repaired behaviour (ADR-022, flagged for coordinator confirmation). The in-ticket independent review could not run (no nested-subagent tool in this harness); the coordinator owes it.
6. **CI:** the `ci:` field in the header.

**Findings for the coordinator:**
- The test_cjson deviation above (stop-rule reading).
- The independent review and recheck are owed (harness limitation).
- `make lint` in the original checkout fails only on the pre-existing untracked `0_chatgpt_initial_commercial_event_factory_research_bundle/` directory (ruff E501); CI and clean copies are unaffected.
- Context (estimate, not tokenizer-measured): this worker's peak was roughly 150–170k tokens, above the 117.9k plan estimate and within the 2–3× calibration of landed runs.

## Review and corrections (2026-11-18T01:54:47Z)

- **Reviewer:** coordinator-run fresh-context independent review of PR #19 at `057154c`. Verdict **PASS-WITH-FIXES**: 0 blocker, 0 major, 3 minor, 4 nit. Reviewer model and effort unverified.
- **Repair worker:** devin-cli/claude-opus-5-5/subagent, a fresh-context repair worker (model and effort self-reported and unverified, F-025). Started 2026-11-18T01:33:18Z. Commits sit on top of `057154c`; no rebase, amend or force-push.
- **Deferrals read:** the full `docs/tickets/DEFERRALS.md` was read again. **Opened:** D-REPAIR01B-3 (kind D, REC.2). **Closed:** none.

| # | sev | finding (condensed) | disposition | tests |
|---|---|---|---|---|
| 1 | minor | The AST guard missed `%` over a tuple, `.join` over a name, keyword `.format`, `d = json.dumps`, `**{"sort_keys": True}` and `importlib.import_module("hashlib")` | FIXED in `tests/engine/foundation/fund02/test_ownership.py` (`_StringFolder._fold_percent`, `_sequences`, keyword `_fold_format`; new `_DigestScan`, which handles dumps/module aliases, `**` mappings and `import_module`/`__import__`); ADR-023 §1 | `test_review_corrections.py::test_the_guard_flags_the_shapes_the_review_found` (15 shapes), `test_the_folds_do_not_flag_ordinary_consumers` |
| 2 | minor | FUND04 `_canonical` → `cjson.encode` can now raise `CodecError` | RECORDED, FUND04 code unchanged. Over-long number reachable: a `PolicySource` epoch with 4097 significant digits makes `evaluate_use` raise `CodecError` `reject_numeric_token_limit`. Over-deep nesting not reachable: the sealed schemas' deepest value is UseEvaluation 4 and PolicyBinding 5; the encoder refuses depth 129 with `reject_nesting_depth`. ADR-023 §2; for the coordinator to route to REPAIR01A | `tests/engine/foundation/fund04/test_codec_bounds.py` (5) |
| 3 | nit | A `C202ArtifactRef` with a non-object `artifact` fell back to the whole body | FIXED in `engine/foundation/fund02/producers.py` `verify_fixture_identity`: refused with `BindingError` "/artifact is not an object"; ADR-023 §3 | `test_a_non_object_artifact_member_is_refused_not_hashed_whole` (None, `["id"]`, `"id"`, 1); `test_a_body_without_an_artifact_member_keeps_the_whole_body_subject` |
| 4 | nit | "the common cross-runtime default" for 128 | FIXED: the `cjson.py` comment now says "serde_json's default recursion limit"; ADR-023 §4 corrects ADR-022 §3 | — (comment) |
| 5 | nit | The sorted-dumps allowlist was per module | FIXED: `DUMPS_DIGEST_SITES` pins per-scope counts: amend01 `policy_digest` (1 hashlib, 1 sorted-dumps); fund01_2 `MIGRATION_LOCK_KEY` (1 hashlib), `InstallationEvidence.to_json` (1 sorted-dumps). ADR-023 §5 | `test_the_pinned_sites_are_exactly_the_current_ones`, `test_a_new_site_in_an_allowlisted_module_fails_the_guard` (4 additions × 2 modules), `test_a_second_site_inside_a_reviewed_function_fails_the_guard` |
| 6 | nit | D201 §4.2 bounds only parsing; the encode refusal and the 128 bound are implementation limits | RECORDED in ADR-023 §6; DEFERRALS **D-REPAIR01B-3** (kind D, REC.2, operator decision on an erratum or amendment) | — |
| 7 | minor | ADR-022 lines 47–48 and 108 overclaim ADR-007 §1 | CORRECTED in ADR-023 §7: "a heuristic AST test flags the listed shapes" | — |

**Fail-before.**
- The new fund02 test file was run in a detached worktree of `057154c` (`/tmp/r01b_rev/base`, `PYTHONPATH=<copy>`). Two absent names were shimmed in the copy only. Result: 29 failed, 2 passed:
  - all 15 shapes failed, so the `057154c` guard returned `[]` for each;
  - all 9 added-site tests failed;
  - all 4 non-object `artifact` tests failed, because the old fallback accepted the whole-body digest;
  - the pinned-sites test failed only because of the shim (a characterization test).
  - The 2 passing tests are the consumer and whole-body tests, which pass by design.
- The FUND04 test file was run in a detached worktree of the pre-REPAIR01B base `a729254b`, with `MAX_NESTING_DEPTH` shimmed. Result: 2 failed, 3 passed. Both the long-epoch and the depth-129 tests reported "DID NOT RAISE CodecError". That shows FUND04 sealed both records before REPAIR01B; this is the consumer impact.

**Mutation checks** (`/tmp/r01b_rev/mutate.py`, a detached worktree with this change, `PYTHONPATH=<copy>`): 11 mutants, 11 killed. Each removed one check:
- `%` right-side fold, join over a name, format keywords, format `**` dict;
- dumps alias, `**` sort_keys, import_module detection, site pin;
- non-object refusal, encode token bound, encode depth bound.

**Verification.**
- `make lint` in a clean worktree copy: ruff check passed, ruff format reported 134 files formatted, mypy found no issues in 62 files.
- `make test` in this checkout: **1396 passed** in 172 s with PostgreSQL 18.6 through Docker; the PG tests ran. That is 36 new tests (31 fund02, 5 fund04) over the 1360 before.
- The Docker Desktop daemon was down at the start (its GUI had been SIGKILLed at 01:27Z and the backend hung). The worker stopped the stale backend and restarted Docker Desktop locally; no container or volume was touched.

**Changed files.**
- Code: `engine/foundation/fund02/producers.py` and `cjson.py` (comment only).
- Tests: `tests/engine/foundation/fund02/test_ownership.py`, new `test_review_corrections.py`, new `tests/engine/foundation/fund04/test_codec_bounds.py`.
- Records: new ADR-023 and the regenerated `docs/adr/README.md`; DEFERRALS row D-REPAIR01B-3 appended; this section; `docs/build/pr/REPAIR01B.md`.
- Not changed: FUND04 code, canonical text, fixtures, pinned digests, LEDGER and BUILD_INDEX.

**For the coordinator.**
- Point REPAIR01A at ADR-023 §2: FUND04 can raise `CodecError` from `evaluate_use` for an over-long epoch.
- D-REPAIR01B-3 awaits the operator at REC.2.
- Record the repair in LEDGER.
