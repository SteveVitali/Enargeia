# PROOF03A — Milestone protocol authoring and role-bound prospective guards

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin per briefs/durable-tools, ADR-173)
Started: 2026-12-29T09:55:00Z (approximate: after the 09:52:39Z dispatch; the first clock read was lost to a context compaction)
Closed: 2026-12-29T10:31:52Z

## Spec / Base / Branch / Config

Spec: docs/tickets/145_PROOF03A__milestone-protocol-authoring-and-role-bound-prospective-guards.md (incl. the
2026-12-29T09:52:39Z coordinator dispatch note) and briefs/proof03a.md.
Base: 0f447303 (the coordinator's PROOF03A dispatch on the PROOF01A tip).
Branch: proof03a-work (worktree /Users/stevenvitali/Enargeia-wt/proof03a); PR: opened by the coordinator.
Config: full implement-spec, autonomous, without push or PR. Offline only; no production mutation, network,
source contact, held data, model call or grant.

## Inputs read

AGENTS.md (through the PROOF01A repair round 1 note), SETUP.md, worker-context.md, the MANIFEST rules and row 145,
the ticket and its dispatch note, and the whole PROOF03A packet. `normative.json` was decoded root by root: the 26
roots cover the effective O207 MilestoneProtocolV1 with its closure, O208 BusinessProtocol,
`x-milestone-study-roles`, `x-milestone-storage`, the authoring and document branches, the MP-* and BR-PROOF guards,
the fixture protocol and the 11 `phase_cases`. Also read prose.md, landing-boundary.md and requirements(-owner).json,
which are empty.

Code read: the EVAL01A/EVAL01B registry, decoders and owner; ADMIN01B's dispatcher phase selection, `Invocation`,
`with_kind` and the authoring service; the capability catalog overlays; the schema registry.

## Deferrals read

DEFERRALS was read in full: all 1818 lines, lines 1-1704 by three read-only subagents in parallel and the rest
directly. No row names PROOF03A. The rows of this ticket's owners were read again (see the DEFERRALS section).

## Requirements

None. The ticket is "Contributor only; no additional sole requirement ownership", and the packet's
`requirements.json` and `requirements-owner.json` are empty. No requirement ID is stamped as delivered, and none is
owed under an ID by this ticket.

## Acceptance criteria

- **AC1 (engineered): met-engineered(D-PROOF03A-1).** The library and direct HTTP are delivered:
  - typed interface: `decode_milestone_protocol`, `EvaluationDesigns.author`/`milestone_protocol`/
    `milestone_pending`/`milestone_inputs`, `MilestonePhases.admit`;
  - sole writer: the one evaluation design registry, through the generic authoring create, only under the trusted
    `author` phase;
  - source, field, purpose and current authority: the evaluation design purpose, outside references through the
    `CitedReferences` seam and readable lineage evidence;
  - version, head and failure: compare-and-set at the head, `superseded`, typed 404/409/422/503;
  - honest disabled states: every dependent branch is a typed 503, and the read shows `unsupported` next actions.

  No panel is mounted (F-054), so the co-delivered UI is D-PROOF03A-1.
- **AC2 (fixture-verified): MET** at this ticket's bounded landing contribution:
  - all 11 O208 `phase_cases` pass through trusted phase selection and the guard;
  - MP-AUTHOR positives and negatives pass through the registry and the mounted routes;
  - the author→read roundtrip passes;
  - 11/11 removal mutants are killed.

  The later oracles (RES05, RES06, PROOF03B, PROOF03D, PROOF04) stay owed (D-PROOF03A-3 (e)).
- **AC3 (staging-verified): NOT MET**, so met-engineered(D-PROOF03A-1).
- **AC4 (human, admitted sources, complete readiness):** open, so met-engineered(D-PROOF03A-2).
- **AC5 (universal gate):** see the gap table.

## Plan

1. A closed decoder (`milestone_documents`).
2. Body rules and the role table (`milestone_rules`).
3. Registry author, resolver, pending list and role inputs.
4. A `CitedReferences` seam.
5. Install the owner kind under the trusted author phase, with the read's pending items, duties and next-owner
   actions.
6. The BR-PROOF guard (`milestone_phases`), with `proof_phases` made public.
7. Tests by behaviour, then ADR-238.

## Test matrix

| behaviour | test |
|---|---|
| decoder agrees with the effective-schema oracle (fixture and world bodies; 15 mutants); date-time strictness | tests/engine/evaluation_design/test_milestone_protocol.py |
| O207 ref, engine-cjson digest, exact body, exact resolver; compare-and-set | same |
| wrong role study, frame, policy, rubric, business split/manifest, unresolved and unfrozen refs | same |
| threshold value, unit, direction and absent entry; other-role policy; duplicate family; reused entry | same |
| identity populations; lineage evidence readable/unknown; outside reference refused/unknown/confirmed | same |
| undecided threshold and unchecked references keep a named draft | same |
| role inputs from the stored task kind; submitted role never chooses; role-specific blocking; superseded, absent, other tenant; study expiry | same |
| the 11 O208 phase cases; phase coverage; fail-closed 503s; complete claim; untrusted phase; ordinary paths; tenantless 403 | tests/engine/workbench/evaluation_design/test_milestone_phases.py |
| HTTP author→read (body under the 16,384-byte bound, oracle-valid, digest, duties, next owners); draft and superseded reads; 422s at the body pointer; only the `author` phase records | tests/engine/workbench/evaluation_design/test_milestone_protocol_routes.py |

## Progress

- b9dcf493: the library and guard (a coherent point).
- 60444834: the route tests and the phase-case oracle.
- d06e18f9: the next-owner actions on the read.
- Then the mutants, ADR-238, DEFERRALS, the AGENTS and architecture notes and this closeout.

## Evidence log

- `make setup` exit 0; `engine.__file__` is the worktree.
- `make lint` exit 0 (ruff, format, mypy strict incl. tests/support, wire check, tsc/eslint/prettier, review checker
  inventory/map/live PASS).
- Offline `-m "not pg"` (one process, with `pgrep -f pytest` first):
  - new suites: 36 + 17 + 4 passed;
  - neighbours: evaluation_design + workbench/evaluation_design + workbench/commands 627 passed;
    tests/engine/workbench 1537 passed (426 deselected); architecture + evaluation_design 761 passed;
  - final combined run (evaluation_design, workbench, architecture, use_policy, execution, scheduling): 2908 passed, 971 deselected.
- No PostgreSQL test was added or run (everything is in process), so no guarded run was needed.
- Fail-before: the new tests on a `git archive` of 0f447303 fail at collection (`MILESTONE_KIND` is absent from
  `engine.evaluation_design`).
- Removal mutants: one `git archive` copy of 60444834 under the session scratchpad, `.venv` symlinked,
  `engine.__file__` asserted inside the copy, the unmutated copy 56 passed, the copy then removed. **11/11 killed:**

  | mutant | failed |
  |---|---|
  | threshold binding | 5 |
  | role equality | 2 |
  | frozen policy | 1 |
  | study frame | 3 |
  | pending refs | 3 |
  | role block | 3 |
  | owner phase | 1 |
  | guard phase | 1 |
  | role chain | 1 |
  | readiness | 1 |
  | body rules | 3 |

  The read's next-owner actions, added after this run, are pinned by the route test's exact assertion.

## Fixes and changes outside the new modules

- `engine/workbench/commands/dispatcher.py`: `_phases` is renamed `proof_phases` and exported (same table, same
  caller).
- `engine/evaluation_design/records.py`: the `CitedReferences` seam.
- `engine/evaluation_design/registry.py`: the optional `references` argument.
- `engine/workbench/evaluation_design/projection.py`: `milestone_actions`.
- `tests/engine/evaluation_design/support.py`: the milestone oracle.
- `tests/engine/workbench/evaluation_design/support.py`: the HTTP builders.
- No existing assertion, fixture, digest or pinned byte changed. The new modules sit inside existing packages, so the
  dependency-rules table and module map are unchanged (review checker `live` PASS).

## Gap table

| gap | disposition |
|---|---|
| Mounted panel (F-054) and AC3 staging | D-PROOF03A-1 |
| Admitted-source, adoption, human and complete-readiness legs | D-PROOF03A-2 |
| Consumers, the RoleChain/CompleteReadiness/CitedReferences seams, later oracles | D-PROOF03A-3 |
| Owner readings | D-PROOF03A-4 (ADR-238) |
| Durable D201 milestone store | D-PROOF03A-5 (with D-EVAL01A-1, D-ADMIN01B-4) |
| Fixture body over HTTP (about 20 KB) | D-SEM01B-8 (note); trimmed body over HTTP |
| Runtime grant | none (F-018; D-OPS02-1 note) |
| Dates from the clock | every date from `date -u` |
| PR checks | ci: pending (coordinator records at push) |
| AC layers | stated above |
| Living-record pins | none added |
| Protected records | DEFERRALS, PHASE LOG and the ADR set appended only |
| Gate words | none quoted or answered |
| BUILD_INDEX row 145 | added once the PR exists (BM-INDEX-01, PROOF01A precedent) |
| LEDGER CURRENT STATE | not edited (task instruction); PHASE LOG entry only, kind `PROOF03A first run` as PROOF01A and EVAL01B (`done` needs the BUILD_INDEX row, which waits for the PR) |

## Evidence report

A milestone protocol is recorded only when its role chains, thresholds and evidence bind exactly.
Every undecided value stays a named draft. Every dependent milestone branch fails closed until its owner exists.
Synthetic fixture success supplies no source, runtime, human or production evidence.
