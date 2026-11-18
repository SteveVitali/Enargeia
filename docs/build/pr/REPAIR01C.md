# REPAIR01C — DATA00F0 validator and adapter boundary repairs (E1)

Implements `docs/tickets/113b_REPAIR01C__data00f0-validator-and-adapter-boundary-repairs.md` (chain row 113b; the current text is the 2026-11-18 Phase-4 revision). Stacked on `stevenvitali/enargeia-v09-repair01b`. mergePolicy OPERATOR: do not merge automatically.

## Summary

The composed fixture-schema validator and the C202 adapter now report their boundary inputs. Before this change they crashed, hung or silently kept one of two records:
- lone surrogates, cycles and over-deep values are refused as non-JSON;
- `f0_registry()`/`f0_validator()` are built once under a lock;
- repeated, unassigned and member-reordered records are reported;
- every listed problem-reporting branch has a test that kills its mutant.

Canonical bytes, the companions, every registered body, `C202_ASSIGNMENTS` and every pinned row digest are unchanged.

## What changed

- `engine/data/data00f0/validator.py`: one iterative structural walk serves `instance_problems` and `json_instance`. It refuses surrogate code points in values and member names, cycles (by on-path identity) and nesting deeper than `cjson.MAX_NESTING_DEPTH`, before any keyword. `f0_validator()` is built under a lock, with module-private `_reset_for_tests()`.
- `engine/data/data00f0/registry.py`: `f0_registry()` is built under a lock (the `j0_registry()` pattern), with `_reset_for_tests()`.
- `engine/data/data00f0/member_order.py` (new): `C202_MEMBER_ORDER` maps each case selector to a SHA-256 over the line-feed-joined member pointers of the row, in document order, from the committed bytes. It uses no serializer and is a separate mapping.
- `engine/data/data00f0/adapter.py`: reports a repeated artifact record pointer, an artifact record no pinned assignment names, and a pinned original row whose members are in another order.
- `tests/engine/data/data00f0/test_e1_repairs.py` (new, 28 tests).
- Records:
  - ADR-026 and the regenerated ADR index;
  - `AGENTS.md` (DATA00F0 paragraph: "only fixture-schema validator"; FUND04's closed validator named);
  - dated note in `docs/build/runs/DATA00F0.md` (code heads; mutation claim);
  - D-DATA00J0-2 re-verified and flipped to DONE.

## Design decisions (ADR-026)

- **Non-JSON input is refused first.** Lone surrogates, cycles and nesting beyond 128 containers raise `InstanceError` before any keyword runs, so the instance contract of ADR-019 holds. This was preferred to catching engine exceptions.
- **The order pin covers the whole case row.** It covers the metadata members and the whole body, so it includes the body sequence. It applies only to the pinned original value; any other value is already reported.
- **Repeated record pointers are reported.** A repeated pointer fails the report, though the first record is still evaluated.

## Verification

- `make test`: 1519 passed (PostgreSQL 18.6 via Docker, none skipped).
- `make lint`: clean in a clean detached worktree.
- Fail-before: 17 regression tests fail or hang (under timeout guards) on the pre-repair tree. The 7 characterization tests pass there.
- Mutation pass: 50 mutants (42 listed branches plus 8 further checks). All are killed and there are no equivalents. The four first-pass survivors got killing tests.
- Differential: 1266 instances over the six shared F2 definitions. FUND04 is never more permissive. Its 62 extra rejections are all `format: date-time`.
- Validator: tree and history checks, 0 violations.
- Hosted CI: `ci: pass #21@99e5871 (check 44233063130) · stack: #20 pass` (code head; the closeout commit is re-read after push).
- Independent review: not run in-ticket. Devin CLI cannot spawn a nested subagent (F-027), so the coordinator runs it after close. The self-review followed the on-disk fallback discipline.

## Requirement IDs

None owned or re-bound. DATA00F0 owns none either.

## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 surrogates and cycles are reported via `validate` and `run_c202_adapter` | engineered + fixture → same | met | `test_a_lone_surrogate_*` (3), `test_the_adapter_reports_a_surrogate_forged_body`, `test_a_cyclic_instance_is_reported_and_terminates[0-2]`, `test_json_instance_refuses_cycles_*`, `test_the_adapter_reports_a_cyclic_forged_body` |
| AC2 single construction | engineered → engineered | met | `test_f0_registry_and_validator_are_built_once_on_concurrent_first_access` (subprocess, 8 threads), `test_reset_for_tests_forgets_only_the_cached_objects` |
| AC3 forgeries reported; 83 originals unchanged | engineered + fixture → same | met | `test_a_repeated_artifact_record_pointer_is_reported`, `test_an_unassigned_artifact_record_is_reported`, `test_a_member_reordered_{body,row}_is_reported`, `test_a_nested_member_reorder_of_an_artifact_is_reported`, `test_the_order_pins_are_the_committed_document_order` |
| AC4 5(a)–(c) and mutation | engineered → engineered | met | `test_meta_schema_problems_names_a_meta_invalid_body`, `test_the_construction_walker_finds_nested_keywords`, `test_seam_view_neg_fails_at_its_exact_keyword`; mutation table in `runs/REPAIR01C.md` |
| AC5 statements and differential | engineered → engineered | met | AGENTS.md; `test_fund04_is_never_more_permissive_than_f0_validator` |
| AC6 records; no forbidden paths touched | engineered → engineered | met | ADR-026, DATA00F0 note; diff touches no `docs/design/`, canonical, packets, `sem00f`, `engine/foundation` |
| AC7 consumers and full suite | fixture → fixture | met | importer list in run ledger; `make test` 1519 passed |
| AC-DISABLED | fixture → fixture | met | library and test entrypoints only |
| AC-LAYERS | agentic | met | structural and fixture only; D-SEM00F-2 unchanged |

Changed existing assertions: none. Consumer changes: none. Deferrals: D-DATA00J0-2 flipped to DONE; none opened. Everything is structural only: no runtime eligibility, source truth or authorization.

## Review and corrections (2026-11-18)

**Verdict:** independent review of `6abd64c8` — **PASS-WITH-FIXES**: 0 blocker, 0 major, 4 minor, 4 nit (reviewer model and effort unverified). Findings 1–7 are this ticket's and are applied in `132be00a` (ADR-027, amends ADR-026); finding 8 (the `docs/build/LEDGER.md` edit) is the coordinator's and is not touched here. Repair worker: devin-cli/claude-opus-5-5/subagent (model self-reported as a Claude Opus model, effort not observable: both unverified, F-025). Dates from `date -u`.

| # | sev | finding | disposition | tests | fail-before on `6abd64c8` |
|---|---|---|---|---|---|
| 1 | minor | `f0_registry` lock had no decisive test (L1/L2 survived: every thread called `f0_validator()` first) | fixed: the concurrency subprocess runs `validator-first`, `registry-first` and `mixed` scenarios, each asserting 1 registry build and one object | `test_f0_registry_and_validator_are_built_once_on_concurrent_first_access[validator-first, registry-first, mixed]` | pass (the lock is correct at `6abd64c8`); decisiveness shown by mutation: L1 and L2 each give 8 registry builds `registry-first` and 5 `mixed` |
| 2 | minor | a `str` subclass overriding `encode` hid a lone surrogate (`validate` raised `UnicodeEncodeError`; `json_instance` returned the subclass) | fixed: strings must be exactly `str` (refused as `<type> is not a plain JSON value`); `_has_surrogate` uses `str.encode(text, "utf-8")` | `test_a_str_subclass_is_not_a_plain_json_value` | `UnicodeEncodeError` from the ECMA `pattern` |
| 3 | minor | shared containers expanded exponentially in `json_instance` and the engine (22 levels 1.78 s; 40 never) | fixed: a container object reached twice is refused as `container already reached by another path (shared)`; the walk visits each container once. Pre-check: no production caller shares (the adapter validates SEM00F `deepcopy`s of parsed values); with the change applied, the data and foundation suites gave 1382 passed and 2 failed, the two deliberate shared-container tests listed below | `test_a_shared_container_value_is_refused_quickly` (fresh interpreter, killed after 5 s: the engine's repr runs in C where no signal fires), `test_shared_containers_are_refused_by_the_walk` | `validate`: killed at the 5 s budget (hang); `json_instance` 18/20/22 levels 0.11/0.42/1.78 s (exponential); walk returned `[]` |
| 4 | minor | mutant V6 (already-walked skip removed) survived | fixed with item 3: the skip is now the shared refusal; a 120-level shared value is refused within a 2 s guard | `test_instance_problems_walks_each_container_once` | the walk returned `[]` (accepted) |
| 5 | nit | `json_instance` re-iterated a `dict` subclass to convert (`RecursionError` when the second `items()` cycles) | fixed: containers must be exactly `dict`/`list`, in `json_instance` too; the conversion uses `dict.items(value)` | `test_dict_and_list_subclasses_are_not_plain_json_values` | `RecursionError` |
| 6 | nit | "FUND04 never more permissive" stated without its corpus | fixed: `AGENTS.md` DATA00F0 sentence (that sentence only) and ADR-027 §4 now say "on the named corpus (FUND04 World bindings/evaluations and their mutants)" | — | — |
| 7 | nit | mutation record lacked L1, L2, V6; "50/50 killed" | fixed: rows and corrected total below | — | — |
| 8 | nit | ledger edit | coordinator's; not touched | — | — |

**Fail-before** (the new test file on a detached `6abd64c8` worktree, `PYTHONPATH=<copy>`; new and changed tests only): **7 failed, 3 passed**. The 3 passes are the three concurrency scenarios (characterization of a correct lock, decided by L1/L2 below).

**Changed existing tests (flagged; ADR-027 Consequences).** Two REPAIR01C tests asserted ADR-026's shared-container acceptance on purpose (not incidental sharing), so their assertions changed and no value was deep-copied to hide sharing:
- `test_over_deep_and_shared_instances`: the shared value is now refused (two named problems; `json_instance` raises); its tree form (deep copies) still validates and converts.
- `test_a_shared_container_is_rechecked_where_it_sits_deeper` → renamed `test_a_container_reached_shallow_and_again_deep_is_refused_as_shared`: refused as shared where it recurs; its tree form is still held to the nesting bound with the same problem as before.
No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed. No consumer changed. `jsonschema` is still called only in `validator.py`.

**Mutation record, additions** (detached copy at the corrected tree, `PYTHONPATH=<copy>`, data00f0 + data00j0 tests; the one `test_catalog_pg` error in the copy is environmental — the runner's stripped env has no PG — and occurs on the unmutated copy too):
| id | mutant | outcome | killing test |
|---|---|---|---|
| L1 | `f0_registry()` lock removed | killed | `..._concurrent_first_access[registry-first]` (8 builds), `[mixed]` (5 builds) |
| L2 | `f0_registry()` inner re-check removed | killed | `..._concurrent_first_access[registry-first]` (8 builds), `[mixed]` (5 builds) |
| V6 (review numbering; not the table's V06) | the already-walked skip removed — on the corrected tree, the whole shared-refusal branch | killed | `test_instance_problems_walks_each_container_once` (TimeoutError at 2 s), `test_a_shared_container_value_is_refused_quickly` (5 s budget), and the shared-value assertion tests |
| N1 | shared problem not reported (skip kept) | killed | the shared-value assertion tests (5) |
| N2 | `type(node) is str` → `isinstance` | killed | `test_a_str_subclass_is_not_a_plain_json_value` |
| N3 | exact `dict`/`list` → `isinstance` | killed | `test_dict_and_list_subclasses_are_not_plain_json_values` |
| N4 | `str.encode(text, …)` → `text.encode(…)` | **equivalent** (survives: the exact-`str` check already excludes an override; defence in depth) | — |
| N5 | `walked.add` removed | killed | the shared-value tests (5) |
V05–V07 (value surrogate, member-name surrogate, nesting bound) re-run on the corrected walk: all killed. **Corrected total:** the first pass's "50/50 killed, 0 equivalents" covered 50 mutants and did not include L1, L2 or V6; L1/L2 would have survived that suite and V6 did (review). After the corrections: 58 mutants (the 50, plus L1, L2, V6, N1–N5), **57 killed, 1 equivalent (N4), 0 survivors**. The A/R/C rows target unchanged code and were not re-run.

**Verification** (on `132be00a`): data00f0 suite 169 tests (was 162: +2 concurrency scenarios, +5 tests); `make test` 1526 passed in 173.96s (PostgreSQL via Docker, none skipped); `make lint` clean in a clean detached worktree (ruff, format 139 files, mypy 63 files); `check-build-memory.sh .` 0 violations; `--range 57d9f777..HEAD` 0 violations (at `132be00a`; re-run after the records commit, see the PR body). CI: read by `ci-boundary.sh --pr 21 --stack` after push (PR body).

**Records:** ADR-027 (new; ADR-026 untouched) and the regenerated index; `AGENTS.md` one sentence. `LEDGER.md`, `BUILD_INDEX.md`, `DEFERRALS.md` and the contract are not edited (no deferral opened or closed). Not re-stated in `AGENTS.md`: its plain-JSON clause ("a lone surrogate …, a cycle or nesting deeper than 128 containers is refused as non-JSON, ADR-026") does not yet list the shared-container and subclass refusals; the edit scope here was the FUND04 sentence only, so the coordinator may extend it.

## Second audit and corrections (2026-11-18)

**Verdict:** second independent audit of `ce8082ba` — **PASS-WITH-FIXES**: 0 blocker, 2 major, 3 minor, 2 nit (auditor model and effort unverified). All seven findings are applied in `1f56658b` and `28e533fe` (ADR-028, amends ADR-026 and ADR-027; ADR-026/027 untouched). Operator decision B32 ("Memoize $ref in-ticket (Recommended)") governs finding 2. `docs/build/LEDGER.md` is the coordinator's and is not touched. Repair worker: devin-cli/claude-opus-5-5/subagent (model self-reported as a Claude Opus model, effort not observable: both unverified, F-025). Dates from `date -u`.

| # | sev | finding | disposition | tests (`test_repair01c_second_audit.py` unless named) | fail-before on `ce8082ba` |
|---|---|---|---|---|---|
| 1 | major | a `dict` subclass row passed the adapter (digest/order read `items()`, the validator `["instance"]`); `parsed.exact` never checked | fixed: `instance_problems` on the whole row first (one `body` problem, nothing else read), then `dict.__contains__`/`__getitem__`/`items`; artifact record bodies checked the same way; a case group must be exactly a `list`; the caller's exact row must pass `json_instance` and match the pinned original row digest and `C202_MEMBER_ORDER` (`record` problem), with no file read | `test_a_subclass_row_forgery_is_reported[/schema_instance_checks/0, /5]`, `test_a_forged_exact_parse_is_reported`, `test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers`, `test_a_subclass_artifact_record_body_is_reported`, `test_a_list_subclass_case_group_is_not_a_list` | all fail: `report.passed` was `True` for both forgeries; no `record` problem; record and group subclasses accepted |
| 2 | major | exponential validation under recursive `IRExpression` (B32: memoize `$ref`) | fixed in `validator.py` only: per-call `ContextVar` memo of each `$ref` keyed by (node id, target id, base URI, dynamic scope) with identity guards, fresh copies of the pristine top-level errors per hit; `ValidationIssue.alternatives` converted lazily (absolute paths from the parent issue), equality/hash/repr by value; no work bound | differential: `test_memoized_results_equal_unmemoized_for_the_c202_cases_and_their_mutants`, `..._for_every_registered_schema`, `..._for_the_fund04_corpus`, `..._for_invalid_ir_chains[1–5]`, `..._for_valid_and_mixed_ir_chains`; (b) `test_a_deep_invalid_ir_chain_completes_quickly[8, 128]`; (c) `test_a_valid_128_level_ir_chain_stays_fast`; `test_the_memo_is_per_call_and_issues_are_immutable_values` | (b) `TimeoutError` at 5 s for 8 and 128 levels; differential tests error (no `_unmemoized_result` hook); (c) passes (characterization) |
| 3 | minor | a shared-container row hung `run_c202_adapter` (hashed before refused) | fixed by finding 1's row check | `test_a_shared_container_row_is_refused_quickly_through_the_adapter` (subprocess, 5 s budget) | `TimeoutExpired` (killed at 5 s) |
| 4 | minor | `validate(10**5000)` `ValueError`; adapter `ValueError` from DATA00J0's repr; `json_instance(JsonNumber(False,"1",-10**30))` `CodecError`; a key whose `repr` raises made the walk raise | fixed: plain `int`s beyond `sys.get_int_max_str_digits()` (4300) refused by `bit_length` + one comparison, never `str` (not 4000: the stdlib parser accepts up to 4300 digits, so 4000 would newly refuse parsed instances — the stop rule); exponents outside ±4096 and `CodecError` → `InstanceError`; an integral conversion beyond the limit refused; member names named by `type(key).__name__` | `test_an_over_long_integer_is_a_non_json_instance`, `test_an_over_long_integer_body_is_reported_by_the_adapter`, `test_json_instance_refuses_out_of_range_exponents_with_instance_error`, `test_json_instance_refuses_an_integer_beyond_a_lowered_limit`, `test_a_member_name_whose_repr_raises_is_reported` | `ValueError` (4300-digit limit) ×2; `CodecError`; no `InstanceError` under a lowered limit; `RuntimeError: no repr` |
| 5 | minor | FUND04 accepts non-JSON values f0 refuses (route only) | recorded, FUND04 unchanged; routed to REPAIR01A via the coordinator: on 1,487 non-JSON mutants (lone surrogate, appended lone surrogate, lone-surrogate member name, trailing LF, `1.0`, `-0.0`, `2**70`, NaN, float of an int) FUND04 accepts while f0 refuses exactly 117 lone-surrogate and 117 appended-lone-surrogate string values, never a JSON-valid instance | `test_fund04_accepts_only_non_json_mutants_f0_refuses` (`FUND04_ONLY_ACCEPTS`) | passes (characterization of unchanged FUND04) |
| 6 | nit | records | `AGENTS.md` DATA00F0 paragraph only: plain-JSON clause names shared-container, exact-type/subclass and large-int refusals, the memoized `$ref`/lazy alternatives and the adapter's row and exact checks; FUND04 sentence qualified. ADR-028 corrects ADR-026 §1 ("terminates on any input", "raises only `InstanceError`") and ADR-027 §1/§2/§4 | — | — |
| 7 | nit | survivors V9, M4 | killing tests added | `test_int_and_json_number_subclasses_are_not_plain_json_values`, `test_member_pointers_refuses_a_cyclic_value[_cyclic_list, _cyclic_dict]` | V9 part passes (already refused); the `JsonNumber`-subclass part fails (accepted); M4 passes (characterization, decided by mutant M4) |

**Fail-before** (the new file plus the changed `test_adapter.py`/`test_e1_repairs.py` on a detached `ce8082ba` worktree, `PYTHONPATH=<copy>`): new file **25 failed, 4 passed** (passes: `test_a_valid_128_level_ir_chain_stays_fast`, `test_fund04_accepts_only_non_json_mutants_f0_refuses`, `test_member_pointers_refuses_a_cyclic_value[both]` — characterization/decisiveness); the 5 changed existing tests also fail there.

**Memoization differential:** memoized vs `_unmemoized_result` (memo off, pre-memo eager parent-chain conversion), compared as whole issue tuples (validity and every issue, nested alternatives, field for field, in order): 83 C202 bodies + 24 sampled mutants each (2,075); 180 entries × 17 generic instances (3,060); FUND04 World corpus + ≤40 mutants per record (354); 6 recursive IRExpression shapes; valid chains 1–6, 32, 128 levels; invalid chains 1–5 levels (5 levels: 162,860 issues). Run once outside the suite: 6 levels, 1,140,067 issues, **equal** (memo 0.002 s; unmemoized + eager 20.8 s; compare 4.8 s; 4 GB). All identical; no exact-reproduction stop arose. Registry re-check: 180 entries, `meta_schema_problems()=[]`, `ref_agreement_problems()=[]`.

**Timing, `validate_entry` only (invalid / valid chain; levels as the auditor counts them):**
| levels | `ce8082ba` | now |
|---|---|---|
| 1 | 0.0005 / 0.0001 s | 0.0004 / 0.0001 s |
| 2 | 0.0031 / 0.0002 s | 0.0005 / 0.0002 s |
| 3 | 0.027 / 0.0005 s | 0.0009 / 0.0003 s |
| 4 | 0.235 / 0.002 s | 0.0009 / 0.0004 s |
| 5 | 2.37 / 0.013 s | 0.0013 / 0.0005 s |
| 6 | 19.8 / 0.11 s | 0.0014 / 0.0006 s |
| 7 | >60 s (timeout) / 0.0009 s | 0.0017 / 0.0007 s |
| 8 | >60 s (timeout) / 0.0011 s | 0.0019 / 0.0008 s |
| 128 | >60 s (timeout) / 0.016 s | 0.037 / 0.015 s |

**Mutation record** (detached copy at `1f56658b`, `PYTHONPATH=<copy>`, whole data00f0 suite with `-x`; the killing test is the first failure):
| id | mutant | outcome | killing test |
|---|---|---|---|
| C1 | memo disabled (cache off) | killed | `test_a_deep_invalid_ir_chain_completes_quickly[8]` (5 s guard) |
| C2 | key without the target, and the target-identity guard removed | killed | `test_adapter.py::test_all_83_cases_reach_their_expected_outcome` (and the registered-schema differential) |
| C2b | key without the target, guard kept | **equivalent** (the guard re-evaluates on a target mismatch, so results are unchanged; only reuse is lost) | — |
| C3 | cached errors returned uncopied (and stored uncopied) | killed | `test_memoized_results_equal_unmemoized_for_the_c202_cases_and_their_mutants` |
| C4 | `_fresh` shares the path deques | killed | same differential |
| C5 | memo not reset after the call | killed | `test_the_memo_is_per_call_and_issues_are_immutable_values` |
| C6 | key without the instance id, guard kept | **equivalent** (the instance-identity guard re-evaluates on a mismatch; within a chain the latest entry per target is the next one asked for) | — |
| L1 | lazy alternatives lose the parent's path prefix | killed | the C202 differential |
| L2 | `ValidationIssue` equality ignores alternatives | killed | `test_the_memo_is_per_call_and_issues_are_immutable_values` |
| W1 | walk over-long-int check removed | killed | `test_an_over_long_integer_is_a_non_json_instance` |
| W2 | digit bound `>=` → `>` | killed | same (4301-digit boundary) |
| W3 | negative exponent bound removed | killed | `test_json_instance_refuses_out_of_range_exponents_with_instance_error` |
| W4 | `CodecError` → `InstanceError` mapping removed | **equivalent** (unreachable: inside ±4096 `as_decimal` cannot fail; defence in depth) | — |
| W5 | `JsonNumber` exact type → `isinstance` | killed | `test_int_and_json_number_subclasses_are_not_plain_json_values` |
| W6 | member name `repr` restored | killed | `test_a_member_name_whose_repr_raises_is_reported` |
| W7 (V9) | `type(node) is int` → `isinstance` | killed | `test_int_and_json_number_subclasses_are_not_plain_json_values` |
| W8 | conversion digit check removed | killed | `test_json_instance_refuses_an_integer_beyond_a_lowered_limit` |
| A1 | row structure check removed | killed | `test_adapter.py::test_an_unencodable_body_is_reported_not_raised` (and the subclass forgeries) |
| A2 | exact digest/order problem removed | killed | `test_adapter.py::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass` |
| A3 | exact-row subclass accepted | killed | `test_a_forged_exact_parse_is_reported` |
| A4 | record body structure check removed | killed | `test_a_subclass_artifact_record_body_is_reported` |
| A5 | group exact `list` → `isinstance` | killed | `test_a_list_subclass_case_group_is_not_a_list` |
| A6 | exact order pin removed | killed | `test_e1_repairs.py::test_a_member_reordered_body_is_reported` |
| A7 | exact digest compared with the caller's assignment | **survived first pass** → killed by the added `test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers` (re-run killed) | that test |
| M4 | `member_pointers` list depth guard removed | killed | `test_member_pointers_refuses_a_cyclic_value[_cyclic_list]` |
Totals: 25 mutants, 22 killed (A7 after its killing test), 3 equivalent (C2b, C6, W4), 0 survivors.

**Changed existing tests (flagged; ADR-028 Consequences):** `test_adapter.py::test_an_unencodable_body_is_reported_not_raised` (the NaN row is refused whole: one problem naming the NaN), `::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass` (the forged exact parse adds a per-case `record` problem), `test_e1_repairs.py::test_a_member_reordered_body_is_reported`, `::test_a_member_reordered_row_is_reported`, `::test_a_nested_member_reorder_of_an_artifact_is_reported` (each consistent forgery rewrote the exact parse, now reported before the unchanged order problem). Intent kept; no fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed. `ValidationIssue` is now a hand-written immutable slotted class (value equality/hash/repr unchanged; `from_error` signature unchanged). `jsonschema` is still called only in `validator.py`; no second validator. No consumer outside DATA00F0's tests.

**Verification** (on `28e533fe`): data00f0 suite 198 tests (was 169; +29); `make test` **1555 passed** in 191.94 s (PostgreSQL via Docker, none skipped); `make lint` clean in a clean detached worktree (ruff, format 140 files, mypy 63 files); `check-build-memory.sh .` and `--range 57d9f777..HEAD`: see the PR body (run on the records commit). CI: `ci-boundary.sh --pr 21 --stack` after push (PR body).

**Records:** ADR-028 (new) and the regenerated index; `AGENTS.md` DATA00F0 paragraph. `LEDGER.md`, `BUILD_INDEX.md`, `DEFERRALS.md` and the contract are not edited. Routed: finding 5's FUND04 side (lone surrogates) to REPAIR01A via the coordinator.

## Recheck and corrections (2026-11-18)

**Verdict:** the recheck of `1145c35c` returned **PASS-WITH-FIXES** (reviewer model and effort unverified).
- **Closed:** second-audit findings 2–7.
- **Partly closed:** finding 1.
- **New findings:** 1 major (N1), 3 minor (N2, N3, N4), 1 nit group (N5).

All new findings are applied in `0ee646c8` (ADR-029, which amends ADR-028; ADR-026/027/028 are untouched).
- `docs/build/LEDGER.md`, `BUILD_INDEX.md`, `DEFERRALS.md` and the contract are not edited.
- Repair worker: devin-cli/claude-opus-5-5/subagent. It reports itself as a Claude Opus model; the effort is not observable, so both are unverified.
- Dates are from `date -u` (2026-11-18T06:51:43Z).

| # | sev | finding | disposition | tests (`test_repair01c_recheck.py`) | fail-before on `1145c35c` |
|---|---|---|---|---|---|
| N1 | major | Caller code (`record.schema`, `record.body()`) ran between the row checks and the validation of the same mutable body. A `body()` that rewrote its row in place passed with no problem (all 66 artifact cases). | Fixed (finding 1 now closed):<br>• `_evaluate` deep-copies the row as soon as `instance_problems` accepts it, and the exact row as soon as `json_instance` accepts it.<br>• Every digest, order, value and metadata check, and the validation, read only these copies.<br>• `record.schema` and `record.body()` are each read once; the schema fields must be exact `str` (`_exact_strs`).<br>• After the record code runs, the caller's row and exact row are re-read with `_same_tree` (exact types, foreign keys never compared). A change is reported as `body: row changed while the case was evaluated` or `record: exact parse row changed while the case was evaluated`.<br>• `run_c202_adapter` reads the table, `fixture.registry`, each record's `origin`/`pointer` and each declared source once each, as exact `str`. | `test_a_hook_that_rewrites_its_row_in_place_is_reported[body, schema]`, `test_a_hook_that_rewrites_the_exact_parse_row_is_reported`, `test_a_row_rewritten_into_a_non_plain_value_is_reported[_as_subclass, _rekeyed]`, `test_record_handles_are_read_with_exact_strings` | All fail:<br>• hooks: `report.passed` was `True`;<br>• exact hook: `body` `record …` value differences instead of the change itself;<br>• rewritten rows: no problem;<br>• handles: always-equal fields accepted. |
| N2 | minor | A subclassed assignment (`__eq__` always True, another `schema_def`, flipped expectation) passed the pinned-83 check. | Fixed:<br>• `_resolved` reads the fields through the base slot descriptors and the metadata mapping once. It requires exact types and plain-JSON metadata.<br>• It returns the pinned original when the value, compared with types (`repr` key), is equal; otherwise it returns a private copy.<br>• A subclass gets the per-case `coverage` problem `assignment is not exactly a FixtureSchemaAssignment`.<br>• Coverage uses identity with the resolved assignment. `passed` requires 83 exact `CaseOutcome`s, each resolving to its pinned original.<br>• **Deviation:** a non-pinned exact copy is still evaluated with its own schema and expectation, not the pinned one. Every field is held to the pins by the case checks, and using the pinned values would have changed 3 existing assertions (ADR-029 §2). | `test_a_subclassed_assignment_cannot_vouch_for_its_case`, `test_a_subclassed_assignment_with_pinned_values_still_fails`, `test_an_assignment_that_is_not_plain_is_reported_and_not_evaluated[4]`, `test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one`, `test_a_report_of_foreign_case_outcomes_does_not_pass` | All fail: `passed` was `True`, and foreign assignments were evaluated through their own fields. |
| N3 | minor | `ValidationIssue` lost copy, deepcopy, pickle and `__match_args__`. | Fixed: `__reduce__` returns all fields with `alternatives` converted; `__match_args__` restored in the dataclass field order. | `test_validation_issues_copy_deepcopy_and_pickle_to_equal_values`, `test_validation_issues_match_positionally_in_dataclass_field_order` | `AttributeError` (immutable `_alternatives`); `AttributeError` (no `__match_args__`) |
| N4 | nit | `$schema` in a body switches `evolve` to the stock class, which drops the ECMA pattern hook and the memo. | Fixed: bodies are `$defs` entries under the projection's own 2020-12 root, so `_dialect_problems` refuses any object in any body that holds `$schema` (any object, because a `$ref` can reach any node). The 180 entries hold none. | `test_a_registered_body_holding_schema_is_refused_at_construction[3]` (direct registry, J0 shape check patched out), `test_schema_in_a_body_would_drop_the_ecma_pattern`, `test_no_registered_body_holds_schema` | `DID NOT RAISE` ×3. The "why" test errors with `AttributeError` (no `_dialect_problems` hook). The 180-entry check passes (characterization). |
| N5a | nit | A metaclass `__name__` that raises made `instance_problems` raise. | Fixed: `_type_name` reads the name through `type.__dict__["__name__"]`, with a fixed fallback. | `test_a_type_whose_name_raises_is_reported` | `RuntimeError: no name` |
| N5b | nit | The `_converted` comment and ADR-028 §3 said no exact int within the limit exists at exponents 4096–4299. | Comment corrected; ADR-029 corrects ADR-028 §3. Behaviour unchanged: `1e4200` is still refused. | — | — |
| N5c | nit | No tests killed K1, K2 or T1. | Decisiveness tests added: the validator's `_Engine` over a synthetic `referencing` registry (J0 refuses `$id`/`$dynamic*`), memo on vs off; and validate → change in place → validate. | `test_the_memo_key_holds_the_dynamic_scope_and_the_base_uri[dynamic scope, two retrieval URIs, two $id bases]`, `test_a_second_validation_sees_an_in_place_change` | Pass (decisiveness; proven by K1/K2/T1 below) |

**Fail-before:** the new file was run on a detached `1145c35c` worktree with `PYTHONPATH=<copy>`: **21 failed, 5 passed**. The 5 passes are the three memo-key cases, T1 and the 180-entry `$schema` characterization.

**Mutation record:** run on a detached copy of the fixed code with `PYTHONPATH=<copy>`, the whole data00f0 suite, `-x`; the killing test is the first failure. A11–A13 and A17 were re-run after the final test tweak (the `_AlwaysEqual` hash).
| id | mutant | outcome | killing test |
|---|---|---|---|
| A1 | row not copied (`own_row = row`) | killed | `test_a_hook_that_rewrites_its_row_in_place_is_reported[body]` |
| A2 | row re-check removed | killed | same |
| A3 | exact-row re-check removed | killed | `test_a_hook_that_rewrites_the_exact_parse_row_is_reported` |
| A4 | exact row not copied | killed | same |
| A5 | subclass problem dropped | killed | `test_a_subclassed_assignment_cannot_vouch_for_its_case` |
| A6 | metadata read through `metadata()` instead of the slot | killed | same |
| A7 | `_is_pinned` → `==` | killed | `test_a_subclassed_assignment_with_pinned_values_still_fails` |
| A8 | `_is_pinned` compares the resolved copy with `==` | killed | `test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one` |
| A9 | metadata key without types (`tuple(items)`) | killed | same |
| A10 | `type(o) is CaseOutcome` removed | killed | `test_a_report_of_foreign_case_outcomes_does_not_pass` |
| A11 | `_exact_strs` type check removed | killed | `test_record_handles_are_read_with_exact_strings` |
| A12 | record pointer type check removed | killed | same |
| A13 | record origin type check removed | killed | same |
| A14 | selector/digest type check removed | killed | `…_not_evaluated[str-subclass-selector]` |
| A15 | metadata plain check removed | killed | `…_not_evaluated[nan-metadata]` |
| A16 | non-subclass early return removed | killed | `…_not_evaluated[not-an-assignment]` |
| A17 | `_same_tree` foreign-key check removed | killed | `test_a_row_rewritten_into_a_non_plain_value_is_reported[_rekeyed]` |
| V1 | `__reduce__` removed | killed | `test_validation_issues_copy_deepcopy_and_pickle_to_equal_values` |
| V2 | `__reduce__` passes the unforced `_alternatives` | killed | same |
| V3 | `__match_args__` reordered | killed | `test_validation_issues_match_positionally_in_dataclass_field_order` |
| V4 | `_dialect_problems` not called | killed | `test_a_registered_body_holding_schema_is_refused_at_construction[body0]` |
| V5 | `$schema` checked in schema positions only (`_subschemas`) | killed | `…[body2]` (`const`) |
| V6/V7 | value / key type name through `type(x).__name__` | killed | `test_a_type_whose_name_raises_is_reported` |
| K1 | memo key without the dynamic scope | killed | `test_the_memo_key_holds_the_dynamic_scope_and_the_base_uri[dynamic scope]` |
| K2 | memo key without the base URI | killed | `…[two retrieval URIs]` (also `[two $id bases]`) |
| T1 | one process-global memo | killed | `test_a_second_validation_sees_an_in_place_change` |

**Totals:** 27 mutants, 27 killed, 0 equivalent, 0 survivors.
- An earlier pass of the same mutants also tried the redundant post-check guards (`instance_problems`/`json_instance` before `_same_tree`), the uncopied record body and the outcome's named assignment. All were equivalent, so that code was removed rather than kept.

**Existing tests:** none changed. No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed.
- `jsonschema` is still called only in `validator.py`; there is one validator.
- No consumer outside DATA00F0's tests exists or changed.
- No result changes for a parser-produced instance or for the committed cases: 83/83 pass, the memo differentials pass, and `f0_validator()` holds 180 entries with `meta_schema_problems() == []` and `ref_agreement_problems() == []`.

**Verification** (on `0ee646c8`):
- **data00f0 suite:** 224 tests (was 198; +26).
- **`make test`:** **1581 passed** in 205.65 s. PostgreSQL ran via Docker, nothing was skipped.
- **`make lint`:** clean in a clean detached worktree (ruff; format 141 files; mypy 63 files).
  - Incident: that worktree's `uv run` repointed the shared editable `.venv` install to the temporary worktree. It was restored at once with `uv run --frozen` in the checkout, which now resolves `engine` to `/Users/stevenvitali/Enargeia`.
- **`check-build-memory.sh`:** `.` and `--range 57d9f777..HEAD` were run on the records commit (see the PR body).
- **CI:** `ci-boundary.sh --pr 21 --stack` after the push (see the PR body).

**Records:** ADR-029 (new) and the regenerated index; the `AGENTS.md` DATA00F0 paragraph (adapter clause only).
**Residual, stated not fixed:** the adapter trusts its `validator` argument (default `f0_validator()`).

## Final recheck and corrections (2026-11-18)

**Verdict:** the final recheck of `36356646` returned **PASS-WITH-FIXES**: 0 blocker, 0 major, 1 low, 1 minor, 4 nits, plus one optional hardening and one records correction. The reviewer's model and effort are unverified.

All findings are applied in `acad488a` (ADR-030, which amends ADR-029; ADR-026..029 are untouched).
- `docs/build/LEDGER.md`, `BUILD_INDEX.md`, `DEFERRALS.md` and the contract are not edited.
- Repair worker: devin-cli/claude-opus-5-5/subagent. It reports itself as a Claude Opus model; the effort is not observable, so both are unverified.
- Dates are from `date -u` (2026-11-18T07:36:17Z).

| # | sev | finding | disposition | tests (`test_repair01c_final_recheck.py`) | fail-before on `36356646` |
|---|---|---|---|---|---|
| 1 | recommended | `validator or f0_validator()` trusted the caller's validator: a `SchemaValidator` subclass substituting the 66 bodies made `passed` True with 0 problems. | Fixed:<br>• `if validator is None` default.<br>• `_evaluate` records `validator is f0_validator()` as `CaseOutcome.f0_validated` (default `False`).<br>• `CaseOutcome.passed` requires it, so `AdapterReport.passed` does too.<br>• New `AdapterReport.f0_validated`: there are outcomes and every one is set.<br>• Problems unchanged: `test_adapter.py::test_a_schema_missing_from_the_registry_is_reported` (problems only) is unchanged.<br>• The flag is per outcome, so `AdapterReport(report.outcomes, ())` still passes (`test_a_report_built_from_other_assignments_does_not_pass`, unchanged). | `test_a_caller_supplied_validator_never_passes[subclass, fresh-non-default, falsy-subclass]`, `test_the_default_validator_is_recorded` | All fail:<br>• the three caller validators: `report.passed` was `True` (the falsy one was replaced by `f0_validator()`);<br>• the record: `AttributeError` (no `f0_validated`). |
| 2 | low | `CaseOutcome.assignment` held the caller's object. A plain assignment whose mapping was pinned when read whole but showed another `schema_def` field by field passed, and displayed a schema that was not evaluated. `outcome()` looked up through caller values. | Fixed:<br>• `done()` stores the resolved assignment (pinned original or private copy). It stores the caller's object only when `_resolved` cannot resolve it, and then a `coverage` problem is always present.<br>• `outcome(case_id)` maps a pinned id to its pinned selector and matches exact `FixtureSchemaAssignment`s by the base-slot selector (exact `str`). An unpinned id raises `KeyError`. | `test_an_outcome_names_the_assignment_that_was_evaluated`, `test_an_unresolvable_assignment_is_named_only_with_a_problem` | Both fail:<br>• outcome held the caller's object (`is PINNED` false);<br>• `outcome()` found the unresolvable object (`DID NOT RAISE KeyError`). |
| 3 | minor (M24) | No test killed removing the private metadata copy in `_resolved`. | Tests added for both forms of the mutant: a read-varying mapping at the `evaluate_case` level, and a nested value changed after the case. | `test_a_read_varying_mapping_is_evaluated_as_first_read`, `test_the_resolved_copy_shares_no_nested_value` | Both fail, on the finding-2 assertion: the outcome held the caller's object (its later reads, its shared nested list). |
| 4 | nit (M5) | No test showed that the key-order sensitivity of `_metadata_key` decides. | Test added: reordered metadata is a private copy, never the pin. | `test_reordered_metadata_does_not_resolve_to_the_pin` | Passes (decisiveness; proven by M5). |
| 5 | nit (M15) | No test of `passed` on a short, hand-built report. | Test added. It did not raise before: the length check short-circuits before `zip(strict=True)`. No fix needed. | `test_a_short_report_does_not_pass_and_does_not_raise[cut0..2]`, `test_a_long_report_does_not_pass_and_does_not_raise` | Pass (decisiveness; proven by M15). |
| 6 | nit (M19/M20/M26) | No test killed the re-read of a record's pointer, `fixture.registry` or a record's body. | Read-count and effect tests added (counting record wrappers; a body and a registry that change on a second read). | `test_each_record_handle_is_read_once`, `test_a_body_shown_differently_on_a_second_read_is_not_read_again`, `test_the_registry_is_read_once` | Pass (decisiveness; proven by M19/M20/M26). |
| 7 | optional | Window between `instance_problems(row)` and `copy.deepcopy(row)`. | Applied: the private copy is checked again. A refused copy is `body: row is not a plain JSON value: ...` and nothing else is read. | `test_a_row_changed_between_the_check_and_the_copy_is_reported` (the copy is simulated to hold a set) | Fails: the unchecked copy reached the later checks (`body … not a plain JSON instance`). |
| 8 | records | ADR-029's "A report holding a foreign object fails `passed`" was imprecise. The `check-build-memory` results were deferred to the PR body. | Corrected in ADR-030 Decision 6. The results are stated below. | — | — |

**Fail-before:** the new file was run on a detached `36356646` worktree with `PYTHONPATH=<copy>`: **9 failed, 8 passed**. The 8 passes are the decisiveness tests for M5, M15 (four cases), M19/M26, M26's effect and M20.

**Mutation record:** run on a detached copy of the fixed code with `PYTHONPATH=<copy>`, the whole data00f0 suite, `-x`. The killing test is the first failure; M5 and M26 were also run against the new file alone.

| id | mutant | outcome | killing test |
|---|---|---|---|
| V-or | `validator or f0_validator()` restored | killed | `test_a_caller_supplied_validator_never_passes[falsy-subclass]` |
| V-always | `f0_validated = True` | killed | `…[subclass]` |
| V-passed | `CaseOutcome.passed` without `f0_validated` | killed | `…[subclass]` |
| E-empty | `AdapterReport.f0_validated` without `bool(outcomes)` | killed | `test_a_short_report_does_not_pass_and_does_not_raise[cut2]` |
| O-named | outcome names the caller's object | killed | `test_an_outcome_names_the_assignment_that_was_evaluated` |
| O-lookup | `outcome()` through `assignment.case_id` | killed | `test_an_unresolvable_assignment_is_named_only_with_a_problem` |
| M5 | `_metadata_key` sorted (order-insensitive) | killed | `test_a_read_varying_mapping_is_evaluated_as_first_read` (also `test_reordered_metadata_does_not_resolve_to_the_pin`) |
| M15 | length check removed from `passed` | killed | `test_a_short_report_does_not_pass_and_does_not_raise[cut0]` (`ValueError` from `zip`) |
| M19 | record map re-reads `record.pointer` | killed | `test_each_record_handle_is_read_once` |
| M20 | `fixture.registry` re-read for `schema_assignments()` | killed | `test_the_registry_is_read_once` |
| M24a | `MappingProxyType(metadata)` (no deep copy) | killed | `test_the_resolved_copy_shares_no_nested_value` |
| M24b | the copy holds the caller's mapping | killed | `test_a_read_varying_mapping_is_evaluated_as_first_read` |
| M26 | comparison re-calls `record.body()` | killed | `test_each_record_handle_is_read_once` (also `test_a_body_shown_differently_on_a_second_read_is_not_read_again`) |
| R7 | re-check of the row copy removed | killed | `test_a_row_changed_between_the_check_and_the_copy_is_reported` |

**Totals:** 14 mutants, 14 killed, 0 survivors.
- Some mutants are equivalent for `passed` alone, and each is killed by a test of the property it removes (ADR-030 Consequences):
  - M5: the metadata check compares member order too.
  - M24a: every pinned metadata value is an exact scalar, so a nested value fails the metadata check anyway.
  - M19/M20/M26 with honest handles; with varying handles, M20 and M26 also change `passed`.

**Existing tests:** one assertion changed, with its intent kept (ADR-030 Consequences). In `test_adapter.py::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass`, the "every other case passes" filter `o.assignment is not recomputed` is now `o.assignment.case_selector != pinned.case_selector`, because an outcome now names the resolved private copy.
- No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or `C202_MEMBER_ORDER` changed.
- `jsonschema` is still called only in `validator.py`; there is one validator.
- No consumer outside DATA00F0's tests exists or changed. The committed cases still give 83/83 with the default validator.

**Verification** (on `acad488a`):
- **data00f0 suite:** 241 tests (was 224; +17).
- **`make test`:** **1598 passed** in 201.50 s. PostgreSQL ran via Docker, nothing was skipped.
- **`make lint`:** clean in a clean detached worktree with its own `UV_PROJECT_ENVIRONMENT` (ruff; format 142 files; mypy 63 files).
  - Afterwards `uv run --frozen python -c "import engine;print(engine.__file__)"`, run in the checkout, printed `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- **`check-build-memory.sh`:** `.` and `--range 57d9f777..HEAD`, run on the records commit: 0 violations each.
- **CI:** `ci-boundary.sh --pr 21 --stack` is run after the push. Its result is appended to the PR body.

**Records:** ADR-030 (new) and the regenerated index; the `AGENTS.md` DATA00F0 paragraph (adapter clause only).
**Residual:** none from this recheck. The adapter's ADR-029 residual (it trusted its `validator` argument) is closed by finding 1.
