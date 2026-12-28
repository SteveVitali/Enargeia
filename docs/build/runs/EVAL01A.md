# EVAL01A — Frozen frames, independent labels and exact rubric/policy authoring

Spec: docs/tickets/142_EVAL01A__frozen-frames-independent-labels-and-exact-rubric-policy-authoring.md (incl. the 2026-12-28T22:22:37Z coordinator dispatch note)
Base: 2803da91 (the coordinator's EVAL01A dispatch on the OPS04 tip 4cb858d7)
Branch: eval01a-work (worktree /Users/stevenvitali/Enargeia-wt/eval01a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No model is called.
Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-28T22:30:53Z
Closed: 2026-12-28T23:03:44Z

## Inputs read

AGENTS.md (through the OPS04 repair round 1 note), docs/build/planning/v09/SETUP.md, worker-context.md, the
MANIFEST global rules and rows 142/143, the ticket contract and its 2026-12-28T22:22:37Z dispatch note, the
complete EVAL01A packet (normative.json decoded by its own rule, prose.md, requirements.json,
requirements-owner.json; provenance.json as metadata), the LEDGER head, OPEN FINDINGS and last PHASE LOG
entries, the precedent owners (SEM03A `engine.workbench.task_configuration`, DISC03A
`engine.workbench.native_contracts`), `engine.workbench.commands` (dispatcher, submission, service, wire),
`engine.workbench.registration.require_operation`, `engine.security.permissions` (authoring table).

## Deferrals read

DEFERRALS.md header and rules, and every row naming EVAL01A, EVAL01, evaluation, rubric or REQ-QUALITY
(grep; none names EVAL01A). D-OPS03-3 (P11 evaluation artefacts) gets a note; D-SEM03A-5 (non-binary
decimals at the transport) applies unchanged. Rule slip, recorded: the 641 KB file was read by header and
search, not line by line.

## Requirements

REQ-QUALITY-0001 (sole owner EVAL01A): met-engineered / fixture-verified at the library and direct-HTTP
layers; staging, live and human layers open (D-EVAL01A-3, D-EVAL01A-4).

## Acceptance criteria

- AC1 (engineered): MET at the library and direct HTTP. The fifteen owned operations have one owner
  (`EvaluationDesignOwner`, seven `with_handler` handlers, six `with_kind` authored kinds, eight reads), the
  typed refusals, purpose, tenant, head and current-authority checks; honest disabled state: every route is a
  typed 503 in the shipped runtime. Co-delivered UI: not mounted (F-054) → D-EVAL01A-3.
- AC2 (fixture-verified): MET. Positive and adverse oracles run through the implemented entry points
  (library and mounted HTTP); 19 removal mutants of decisive guards are all killed.
- AC3 (staging-verified): NOT MET → met-engineered(D-EVAL01A-3).
- AC4 (human/keyboard/assistive, admitted sources): open → met-engineered(D-EVAL01A-4).
- AC5 (universal gate): see the gap table.

## Plan

`engine/evaluation_design/` (vocabulary, documents, records, freezing, registry) and
`engine/workbench/evaluation_design/` (owner, projection), view, routes, runtime wiring and the architecture
tables; tests by behaviour; ADR-225.

## Commands and results

- `make setup` exit 0; `engine.__file__` = the worktree.
- `make lint` exit 0 (ruff, format, mypy 527 files, wire check, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- Offline `pytest -m "not pg"` tests/engine/evaluation_design + tests/engine/workbench/evaluation_design:
  110 passed. Neighbours tests/engine/workbench tests/engine/evaluation_design tests/architecture
  tests/harness `-m "not pg" -x`: exit 0 (1 skip: Linux-only harness check).
- No PostgreSQL test was added or run (the store is in process, D-EVAL01A-1); no guarded run was needed.
- Fail-before: the new tests on a git archive of 2803da91 fail at collection
  (`ModuleNotFoundError: engine.evaluation_design`).

## Mutants (isolated git archive copy under the session scratchpad, `.venv` symlinked, engine.__file__ inside the copy; removed after)

Killed 19/19: independent freezer, appointment required, unaccounted opportunities, dependence overlap,
undefined threshold, independent adjudicator, evidence accessible, never supersede another, authored CAS,
owner purpose, disagreement required, model proxy not independent, contamination derived, omitted in
denominator, evidence named in workload, inputs still current, frozen once, excluded opportunity (survived
first; a test was added, then killed).

## Fixes and changes outside the new packages

`engine/workbench/routes.py` (`EVALUATION_DESIGN_ROUTES`), `runtime.py` (purpose, field, `installed`),
`views/dispatch.py`; `tests/architecture/test_dependency_rules.py`, `docs/engineering/review/module-map.json`,
`docs/engineering/architecture.md` (new layer `evaluation_design -> codec`, edge `workbench ->
evaluation_design`). No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-EVAL01A-1 |
| Actual appointments (H103) and evidence access seams | D-EVAL01A-2 |
| Mounted panel (F-054) and AC3 staging | D-EVAL01A-3 (with D-ADMIN01A2-2) |
| Human, keyboard, assistive, admitted-source legs | D-EVAL01A-4 |
| Readings (workloads as frame StatusDocuments; bare frame/label reads; Problem has no guard) | ADR-225 §9, for the operator |
| Non-binary decimals at the transport (e.g. 0.95) | D-SEM03A-5 (unchanged) |
| P11 evaluation-artefact layer adapter | D-OPS03-3 (note) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 142 | added once the PR exists (BM-INDEX-01; the validator refuses a row without a real PR) |

