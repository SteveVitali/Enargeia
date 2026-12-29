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
