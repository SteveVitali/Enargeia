# SEM04E — Shared current semantic eligibility validator

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T04:16:02Z (the work branch's creation in the reflog)
Closed: not closed. Paused by the coordinator at 2026-12-30T05:27:07Z for free disk; verification is incomplete

## Spec / Base / Branch / Config

Spec: docs/tickets/151_SEM04E__shared-current-semantic-eligibility-validator.md with its dispatch note,
plus briefs/sem04e.md and briefs/worker-common.md.
Base: bec7f4cd (the coordinator's dispatch on the EVAL02B head).
Branch: sem04e-work in /Users/stevenvitali/Enargeia-wt/sem04e (one run, one context compaction). The
coordinator opens the PR, which targets `stevenvitali/enargeia-v09-eval02b` while #95 is open.
Config: autonomous, no push and no PR; no model, provider, paid or network call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the SEM04E packet; the C202 contract and its populated journey;
the program, proposal, review, rule, task-configuration, evaluation, canonical-content and
canonical-commit libraries; ADR-138, ADR-179, ADR-259 and ADR-261; architecture.md and conventions.md.

## Deferrals read

The whole file, line by line, by a read-only helper before implementation; the worker then read the rows
it names. Opened D-SEM04E-1..5. Closed none and flipped none; notes on nine rows.

## Requirements

Contributor only; no sole requirement is stamped.

## Acceptance criteria

The verdicts below are provisional until "Still to verify" is done.

- **AC1 (fixture-verified): met** over the pinned journey and over the landed program, review, join,
  policy and evaluation registries. Activation, promotion, replay and authority owners do not exist yet,
  so their answers are fixture ports (D-SEM04E-1). In-process owners are judged again before the first
  write, not isolated (D-SEM04E-2).
- **AC2 (fixture-verified): met for this ticket's part.** Every call judges the whole chain again and
  nothing is stored. The kernel serves a completed effect's receipt without asking the handler, so the
  completed and recovered paths need DATA02D's own call (D-SEM04E-3). Body, reference and sidecar
  equality stays DATA02D's.
- **AC3 (fixture-verified): met.** The exact fixture is eligible only in the synthetic realm. All ten
  mutation guards refuse before any write. Unexecuted, descriptive or synthetic evidence never authorizes
  production. Staging, source, human and gate legs: met-engineered(D-SEM04E-5).
- **AC-AUTH (engineered): met.** ADR-265 §7 lists every member of every interpreted body with its rule or
  its owner.
- **Universal gate:** see the gap table.

## Evidence log

What ran, and on which commit. The production package has not changed since 6f55331d.

- Own suite, offline, on the package bytes of 6f55331d: 293 passed and 2 failed. Both failures were wrong
  expectations in tests added in that same edit. One was corrected and passed when run again. The other,
  `test_a_profile_whose_meaning_changed_is_superseded`, was corrected afterwards and has not run since.
- Guarded PostgreSQL, `test_eligibility_pg.py`: 11 passed on 8bb8be64, before the last package changes.
- Architecture suite: 354 passed and 1 failed (the codec guard, on a docstring), before 8e7960fd. That
  guard was fixed and passed when run again; the whole suite has not run since.
- Every step of `make lint` exited 0 on 5d90baf4. On 6f55331d only ruff and mypy ran, and they were clean.
- Validator on 5d90baf4: tree mode exit 0; range bec7f4cd..HEAD no violation.
- Fail-before on bec7f4cd: the package does not exist, so it shows absence only.
- Removal and boundary mutants, on `git archive` copies. The passes on earlier code covered
  all but the last few of 241 (eight never ran) and
  38 survived. Each got a test or its guard was dropped. The full pass on 6f55331d (236 mutants) stopped
  at the pause after 69, all killed.

## Still to verify

1. The own suite and `tests/architecture` on the final code.
2. Neighbours, offline: semantic_proposals, semantic_programs, evaluation_runs, task_configuration,
   canonical_content, canonical_commits, use_policy, execution, scheduling and the workbench.
3. `test_eligibility_pg.py` under the guarded runner.
4. The remaining 167 mutants and the unchanged control.
5. `make lint` and the validator in both modes on the final head.
6. The closing entry in the PHASE LOG and this ledger's `Closed:` line.

## Deviations and incidents

- **Gap found by a surviving mutant.** A native link may target a source resource version. The handler
  skipped that target without reading it. It is now refused `resource_target_unresolved` until an owner
  resolves it (D-SEM04E-4).
- Four guards that no input could reach were dropped instead of tested: the schema or the exact identity
  comparison already refuses the same input.
- The ticket's proposed paths (`engine/semantics/sem04e/`) are superseded by its dispatch note.

## Gap table

| gap | disposition |
|---|---|
| Owners behind activation, promotion, replay, authority and generation | D-SEM04E-1 |
| In-process owners between check and commit | D-SEM04E-2 |
| Completed, retried and recovered paths of the writer | D-SEM04E-3 (DATA02D) |
| Handler adapters and installation | D-SEM04E-4 |
| Operator readings; staging, source, human and gate legs | D-SEM04E-5 |
| Workbench panel or operation | none: the ticket adds no operation |
| Layout, naming and dependency rules (B45) | met; the layer row, module map and guide changed together |
| BUILD_INDEX row, CURRENT STATE, CI | the coordinator's, at PR and close |
| Clauses: clock, status, harness, history, deferrals, reporting | met |
| Clause: tests | open until "Still to verify" is done |
| Clauses: gates, production | no gate answered; no production mutation |
