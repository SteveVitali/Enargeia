# EVAL01B — Prospective study protocol and statistical design authoring

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin per briefs/durable-tools, ADR-173)
Started: 2026-12-29T03:10:00Z (first clock read of the run, minute precision)
Closed: 2026-12-29T03:42:15Z

## Spec / Base / Branch / Config

Spec: docs/tickets/143_EVAL01B__prospective-study-protocol-and-statistical-design-authoring.md (incl. the
2026-12-29T03:09:24Z coordinator dispatch note) and the paths correction in briefs/eval01b.md.
Base: 7d7a620b (the coordinator's EVAL01B dispatch on the EVAL01A tip 0c649e2f).
Branch: eval01b-work (worktree /Users/stevenvitali/Enargeia-wt/eval01b); PR: opened by the coordinator, target
`stevenvitali/enargeia-v09-eval01a`.
Config: full implement-spec, autonomous, without push or PR. Live stage offline-only; production mutations none.
No model is called.

## Inputs read

AGENTS.md (through the EVAL01A repair round 2 note), SETUP.md, worker-context.md, the MANIFEST rules and
rows 143/144, the ticket contract and its dispatch note, the complete EVAL01B packet (normative.json decoded
by its own rule, prose.md, requirements.json, requirements-owner.json: contributor only), E201
`StudyProtocolV1` with `x-study-protocol`/`x-study-enforcement`, `E201-study-fixtures.json`, the EVAL01A
owner (`engine.evaluation_design`, `engine.workbench.evaluation_design`) and the shared command
transport (`wire.read_body`, `resources.servable`, `schemas.json_instance`).

## Deferrals read

The DEFERRALS header and rules, D-EVAL01A-1…6 (all name EVAL01B consumers), D-SEM01B-8, D-SEM03A-5 and
D-OPS03-3 (the one row naming EVAL01), all found by search. Rule slip, recorded: the 657 KB file was read
by header and search, not line by line.

## Requirements

None owned (contributor only). No requirement ID is stamped.

## Acceptance criteria

- AC1 (engineered): MET at the library and direct HTTP. The one owner `EvaluationDesignOwner` installs
  `StudyProtocolV1` with `with_kind` on the shared authoring create and read. The registry is the sole
  writer (`EvaluationDesigns.author`, CAS on `expected_previous`). Source, field, purpose and tenant are
  checked by the shared protocol and the owner's purpose and tenant checks. Unknown evidence authority is
  503. The kind keeps the honest disabled state: in the shipped runtime every route is a typed 503
  (unchanged). Co-delivered UI: not mounted (F-054), so D-EVAL01B-1.
- AC2 (fixture-verified): MET. Both fixture studies are recorded exactly. The relational negative cases are
  covered (wrong-weight 422, cross-role-group 422, exposed-untouched draft then 409 at `runnable_protocol`),
  and so are the three schema counterexamples and 27 decoder mutations agreeing with the one validator.
  The route tests run over HTTP. 10/10 removal mutants of decisive guards are killed.
- AC3 (staging-verified): NOT MET, so met-engineered(D-EVAL01B-1).
- AC4 (human, keyboard, assistive, admitted sources): open, so met-engineered(D-EVAL01B-2).
- AC5 (universal gate): see the gap table.

## Plan

Extend `engine/evaluation_design/`: vocabulary, `study_documents`, `study_methods`, `study_frame`, and the
registry's `_author_protocol`, `runnable_protocol` and `study_protocol`. Install the kind in
`engine/workbench/evaluation_design/` (owner, projection). Tests by behaviour; ADR-230.

## Test matrix

| behaviour | test |
|---|---|
| closed decoder, exact numbers, date-time, oracle agreement | tests/engine/evaluation_design/test_study_protocol_decoder.py |
| two-study fixture roundtrip; exact ref resolution | test_study_protocol_authoring.py (fixture studies) |
| pi reciprocal, census/purposive weights, roles, challenge exclusion | `test_weights_designs_and_roles_agree` and others |
| wrong strata, split, group, partition, rows, rubric, exclusion rule | `test_rows_are_exactly_the_frozen_frame_and_its_split` and others |
| protected groups across roles | `test_a_group_crossing_roles_is_refused`, `test_every_protected_group_...` |
| exposed or unknown untouched, null caps and seeds: draft, then 409 | `test_an_exposed_untouched_row_...`, `test_an_undecided_...` |
| binomial assumptions, rejection-sum recomputation, tail sum | `test_a_power_plan_that_does_not_recompute_is_refused`, `test_tail_probability_...` |
| alpha/confidence/look agreement, Bonferroni | `test_each_inferential_alpha_...`, `test_looks_stopping_...` |
| evidence never dropped (author 422/503, reader omissions) | `test_cited_evidence_...`, route `test_evidence_the_reader_...` |
| CAS, tenancy | `test_a_revision_names_the_current_head`, route `test_frame_revision_and_tenancy` |
| HTTP field roundtrip, refusal pointers, transport exact-decimal limits | tests/engine/workbench/evaluation_design/test_study_protocol_routes.py |

## Progress

- 2026-12-29T03:34:06Z: code and tests committed at 4ab8bf4e (coherent point).
- Then the mutants, ADR-230, DEFERRALS, AGENTS and architecture notes and this closeout.

## Evidence log

- `make setup` exit 0; `engine.__file__` = the worktree.
- `make lint` exit 0 (ruff, format, mypy, wire check, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- Offline `-m "not pg"` (one process; `pgrep -f pytest` before each run): the new suites 127 passed. The
  neighbours tests/engine/evaluation_design, tests/engine/workbench/evaluation_design, tests/architecture
  and tests/engine/security: 1136 passed, 289 deselected, before the seventh route test. The final rerun is
  in the PHASE LOG entry.
- No PostgreSQL test was added or run (the registry is in process, D-EVAL01A-1), so no guarded run was
  needed.
- Fail-before: the new tests on a `git archive` of 7d7a620b fail at collection (`ImportError: cannot
  import name 'PROTOCOL_KIND'`).
- Removal mutants (a `git archive` copy of 4ab8bf4e under the session scratchpad, `.venv` symlinked,
  `engine.__file__` asserted inside the copy, one pytest at a time, the copy removed after): **10/10
  killed**. The mutants: weight reciprocal (3 failed), protected groups (5), frame join (8), draft
  blockers (9), power recompute (2), alpha complement (1), Bonferroni allocation (1), reader evidence
  omissions (1), author evidence check (2) and date-time format (3).

## Fixes and changes outside the new modules

`engine/evaluation_design/{__init__,registry,vocabulary}.py`,
`engine/workbench/evaluation_design/{owner,projection}.py`, `tests/support/evaluation_design.py` (the
grant includes the protocol permissions, plus the study builders),
`tests/engine/evaluation_design/{support,conftest}.py` (the oracle root `StudyProtocolV1`, fixture
`study_refs`) and `tests/engine/workbench/evaluation_design/support.py` (`design(**overrides)`,
`study()`). No existing assertion, fixture or digest changed. Architecture tables unchanged (no new layer
or edge).

## Gap table

| gap | disposition |
|---|---|
| Mounted panel (F-054) and AC3 staging | D-EVAL01B-1 (with D-ADMIN01A2-2, D-EVAL01A-3) |
| Human, keyboard, assistive and admitted-source legs | D-EVAL01B-2 |
| Readings (owner_id label, 422 shape, binomial reading, precision agreement, 409 CAS) | D-EVAL01B-3 (ADR-230 §6) |
| SP-RUN/SP-LOCK/SP-READ/SP-CLAIM consumers | D-EVAL01B-4 (EVAL02A, EVAL02C) |
| Durable store; production seams | D-EVAL01A-1, D-EVAL01A-2 (notes) |
| Fixture decimals over HTTP (0.1, 0.05, 0.95) | D-SEM03A-5 (note; HTTP tests use binary-exact numbers) |
| Protocols near the schema bounds over HTTP | D-SEM01B-8 (note) |
| P11 layer adapter | D-OPS03-3 (note) |
| Integration "real shared handler + storage/current-control + job/effect root" | handler real; storage in process (D-EVAL01A-1); no job or effect in authoring |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 143 | added once the PR exists (BM-INDEX-01; the validator refuses a row without a real PR) |
| LEDGER CURRENT STATE | not edited (task instruction); PHASE LOG done entry only |

## Evidence report

All the SP-AUTHOR rules the ticket owns are enforced in the library and reached over HTTP. Nothing
defaults: a null cap, count, seed or exposure keeps a draft, and its run is refused by the consumer check.
The fixture's own exact decimals are recorded through the library only. That limit is the shared
transport's (D-SEM03A-5), not this owner's.

## Repair round 1 (2026-12-29, ADR-231)

Correction (2026-12-29, review MINOR-7): line 39 of this ledger at da166e88 ("AC1 (engineered): MET at the
library and direct HTTP") is corrected to **AC1: met-engineered(D-EVAL01B-1)**. It is met at the library and
direct HTTP, and the co-delivered UI is D-EVAL01B-1. The line is kept as written (append-only, BM-HIST-01).

Harness: claude-code/claude-opus-5-5/subagent. Branch `eval01b-fix1` from da166e88 (worktree
/Users/stevenvitali/Enargeia-wt/eval01b). Inputs: briefs/eval01b-fix1.md, the review report (READY WITH
MINORS, MINOR-1..7, mutants M3–M25) and the audit report (M1–M6, L1–L5, its probes and mutants), ADR-230,
this ledger, the packet's `x-study-protocol` guard_order and prose 11 §3, the DEFERRALS rows named in the
new section.

| finding | fix | regression |
|---|---|---|
| M1 expiry, supersession | `runnable_protocol(now)`: 409 `protocol_superseded`, `protocol_expired` | `test_study_protocol_reliance_and_frame_join.py` |
| M2 + MINOR-2 excluded rows | rows are included opportunities only (`opportunity_excluded_by_frame`); n = 3 attack pinned | same file |
| M3 + MINOR-1 unjoinable frames | excluded unassigned joinable; unstratified `frame_opportunity_unstratified` | same file |
| M4 descriptive scope | `inference_on_descriptive_scope` on bootstrap, binomial and power | `test_study_protocol_inference_consistency.py` |
| M5 + MINOR-3 tail, final look | `binomial_tail_not_one_sided`, `binomial_tail_not_power_direction`, `final_look_before_power_n` | same file |
| M6 evidence and design evidence | `REF_FIELDS` (schema-walk test); joint manifest cited; seed and joint-manifest blockers | `test_study_protocol_evidence_and_time.py`, route tests |
| L1 cutoffs, freeze time | cutoff rules; `frozen_before_frame` | evidence/time and reliance files |
| L3 precision | written precision exact (`1.000000` vs 0.969 refused) | inference file |
| L4 time, codec | exact `parse_instant`; `number_not_kept`; sub-µs selection refused | evidence/time file |
| L5 work | 2^17 bits total per body, checked first | inference file |
| MINOR-4 | (v) enforced (`grouping_dimension_not_carried`); (i)–(iv) recorded in D-EVAL01B-3 | inference file |
| MINOR-5 | tolerance stated in D-EVAL01B-3; target on recomputed power pinned | inference file |
| MINOR-6 / mutants | pins for M3, M8, M12, M16, M18, M19, M23, M24, M25, `descriptive_has_tail`, `_retrospective` | all three files and routes |
| MINOR-7 | AC1 correction note above; repair PHASE LOG entry | this ledger, LEDGER |

Evidence:
- `make lint` exit 0.
- Offline (`-m "not pg"`, `pgrep -f pytest` before each run, one process): tests/engine/evaluation_design,
  tests/engine/workbench/evaluation_design and tests/architecture, 739 passed at 79edec56 (the final rerun is
  in the PHASE LOG entry). No PostgreSQL test was added or run.
- Fail-before (a `git archive` of da166e88, the new tests and support copied in; `engine.__file__` inside the
  copy; REF_FIELDS import tolerated in the copy only): 40 failed, 28 passed. The 28 are controls (kept cases),
  pins of guards that already held (they kill the review's mutants below) and the unchanged route tests. The
  M1 tests and `_blocked` pins fail on the old signature (no `now`), the rest on the missing rule.
- Mutants (one `git archive` copy of 79edec56, `.venv` symlinked, `engine.__file__` asserted inside it, one
  pytest at a time, six study-protocol test files; script and output in the session scratchpad
  eval01b-fix1/): the review's 25 re-pointed at the repaired code **25/25 killed**; the audit's 15
  **14/15 killed** (`family_sum` survives: equivalent, as the audit itself says); 29 new-check removals
  **29/29 killed**. In all, 68 of 69, the one survivor equivalent. Both copies were removed (B76).

Deviations: an excluded opportunity is no longer a protocol row (ADR-230 §3 said "included and excluded
alike"); `EXACT_POWER_BITS` is now a per-body total of 2^17 (was 2^22 per plan); `_retrospective`'s
unreachable power loop is removed. No fixture, digest or expected value changed; the library world freezes
the study frame at 2026-01-01 and route worlds retime bodies (ADR-231 Consequences).

## Repair round 2 (2026-12-29, ADR-232)

Harness: claude-code/claude-opus-5-5/subagent. Branch `eval01b-fix2` from 57617184 (worktree
/Users/stevenvitali/Enargeia-wt/eval01b). Inputs: briefs/eval01b-fix2.md, the focused re-review report (READY
WITH MINORS, MINOR-1..4, its mutants and probes), ADR-230, ADR-231, this ledger's repair-round-1 section, the
packet's guard_order and prose 11 §3, and the DEFERRALS rows named in the new section.

| finding | fix | regression |
|---|---|---|
| MINOR-1 exponent-form decimals | decoder scale bound: last digit ≥ 10^-1074, first ≤ 10^308 (every finite binary64), 422 `number_exponent_out_of_range`, before any fraction; ADR-231 §6 "judged first" corrected | `test_study_protocol_evidence_and_time.py` (time-limited 0.1 s) |
| MINOR-2 reading (n), `tail` | `tail` names the reported bound; a lower region takes `upper` (the error-rate headline case), an upper region `lower` | `test_study_protocol_inference_consistency.py` |
| MINOR-3 reading (f) | the guard_order sentence named; the middle option weighed and not adopted (ADR-232 §3) | records only; the n = 3 attack pin is unchanged |
| MINOR-4 unpinned promises | pins: an excluded unstratified opportunity keeps the frame joinable; expiry and supersession before any blocker; the work-bound pointer names the crossing plan | `test_study_protocol_reliance_and_frame_join.py`, inference file |

Evidence:
- `make lint` exit 0.
- Offline (`-m "not pg"`, `pgrep -f pytest` before each run, one process): tests/engine/evaluation_design,
  tests/engine/workbench/evaluation_design and tests/architecture, 771 passed (739 + 32 new). No PostgreSQL
  test was added or run.
- Fail-before (a `git archive` of 57617184, the new tests and support copied in, `engine.__file__` inside the
  copy): 27 regressions fail (25 by assertion; the two `1E-999999999` cases for a rate and for `pi` were still
  running after 30 s and were killed by their own PID). 8 pass: four binary64 boundary cases that are kept,
  the `two_sided` case, and the three MINOR-4 pins (behaviour that already held; they kill mutants C and F).
- Mutants (the same copy brought to the fix, `.venv` symlinked, `engine.__file__` asserted inside it, one
  pytest at a time, the six study-protocol test files, 300 s cap): the re-reviewer's 12 **11/12 killed** (C, F
  and J now killed; D, the tail check across every estimand, survives: over-strict, a nit); removal mutants
  **4/4 killed** (scale bound removed, largest-place clause removed, finest place off by one, the round-1 tail
  pairing restored). In all 15 of 16. The copy was removed (B76).

Deviations: the round-1 tail pairing is reversed. `binomial_protocol`'s interval `tail` changed from `upper` to
`lower`, and two inference tests changed their refused or accepted tail with the same intent (ADR-232 §2
lists them). A positional decimal with more than 1,074 places is now refused. No digest or packet fixture
changed.
