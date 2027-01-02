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

## 2026-12-29T11:54:59Z — note: the Started time (review MINOR-6)

The `Started:` line above is an approximation. The clock evidence: the dispatch commit 0f447303 is
2026-12-29T09:53:15Z, the worktree's `.venv` (made by the run's first step, `make setup`) was born at
2026-12-29T09:55:42Z (`stat -f %SB`), and the first commit, b9dcf493, is 2026-12-29T10:17:19Z. The run started at
2026-12-29T09:55:42Z, from the file system's birth time and not a `date -u` read; the line above is kept as written.

## 2026-12-29T11:54:59Z — note: AC2 reworded (review MINOR-5)

AC2 above ("all 11 O208 `phase_cases` pass through trusted phase selection and the guard") is wider than what the
first run's test did. Read it as follows:

- **The guard's own outcomes:** phase selection and trust, present-input integrity (`reject_phase_integrity`), the
  typed 503s and the routing of each phase.
- **The fixture seams' outcomes:**
  - the descriptive lock's inconclusive state comes from `FixtureRoleChain`;
  - `reject_complete_claim` comes from `IncompleteReadiness`;
  - in the first run, the two `denied` cases never reached `admit`.

Since repair round 1, the two `denied` cases run through `admit`: the fixture role chain refuses as the
operation owner's existing guard would, and the guard passes that refusal through.

## Repair round 1 (2026-12-29T11:54:59Z)

Branch `proof03a-fix1` from 7c96642b (fresh worker; brief briefs/proof03a-fix1.md). Inputs: the review report
(CHANGES REQUIRED: 1 MAJOR, 6 MINOR) and the audit report (4 MEDIUM, 6 LOW). Their probes were copied into tests;
nothing was run from those folders. Decision record: ADR-239.

| finding | fix | regression |
|---|---|---|
| review MAJOR-1 (omission demotes) | `admit` refuses a run or lock with a milestone task kind or a submitted role and no stored protocol (409 `milestone_protocol_required`); such a read names it | `test_omitting_the_stored_protocol_never_demotes_a_milestone_role` (sem_c07_4, sem_c06_4 run; sem_c07_6 lock; role kind and submitted role) |
| audit M1 (study head) | `_study_states` judges the cited version: superseded, expired, draft | P1, P8, and the reverse case in `test_milestone_current_state.py` |
| audit M2, review MINOR-2 | `_milestone_state` recomputes the pending list at each read and run; references and evidence asked again | P2, H2, the reference and evidence revocation tests |
| audit M3 | `criteria_unadopted` for a role with no threshold row | P3 |
| audit M4 | `CommandRegistry.read_invocation` mints the GET's read phase; `AuthoredReader` receives it; the milestone read goes through the guard | the HTTP read-phase test (`test_authored_read.py`) and the route reads |
| review MINOR-1 | (the M04 blocker) | `test_a_draft_role_study_keeps_a_named_draft_and_blocks_only_its_role` |
| review MINOR-3, audit LOW-5/F10 | one readiness owner (`Invocation.complete_readiness`); a superseded or unknown protocol is refused before it is asked | `test_the_one_readiness_owner_is_the_providers...`, `test_complete_claim_readiness.py` |
| review MINOR-4 | the whole O208 fixture protocol authored through the registry; 17, not 18 | `test_the_whole_o208_fixture_protocol_is_authored_through_the_registry`; D-SEM01B-8 note |
| review MINOR-5 | AC2 reworded (note above); `denied` cases go through `admit` | the phase-case test |
| audit LOW-6 | the library author refuses any other operation ID | `test_the_library_records_a_milestone_protocol_only_under_mp_author` |
| audit LOW-7 | not compared (vocabularies differ); dated note on D-PROOF03A-4 (b) | — |
| review MINOR-6, audit F8 | PHASE LOG kind `repair`, with `**Deferrals:**`; Started note above | validator |

**Changed assertions (intent kept; ADR-239 §4):**
- a proposed head's read omissions gain `role_chain_unavailable` before `MILESTONE_DUTIES`;
- `test_ordinary_operations_keep_only_their_own_gates` now passes a non-milestone task kind and no role. The old
  inputs (a milestone role with no protocol) are the MAJOR-1 defect.
- the phase tests mint reads with `read_invocation`.

**Evidence:**
- `make lint` exit 0, including the review checker's inventory, map and live (all PASS).
- Offline `-m "not pg"`, one process at a time with `pgrep -f pytest` first:
  - evaluation_design + workbench + architecture: 2316 passed (426 deselected);
  - the first combined run, which added the admission, discovery, native_contracts, semantic_proposals and
    native_acceptance areas: 1117 passed.
- No PostgreSQL test was run, because none was added or changed.
- **Fail-before** on a `git archive` of 7c96642b with the new tests:
  - every new or changed test fails, by an assertion or by the changed API;
  - with a shim for the API (`principal_id`), 9 of the 11 new library tests fail on behaviour. The two that pass
    pin existing behaviour: M04 and the whole fixture;
  - the phase-test file fails at collection (`ReadInvocation`). Inline on that copy, the old guard admitted all 6
    omission cases (none refused);
  - the route reads fail on omissions, and the read-phase test fails with `TypeError`.
- **Mutants**, on a `git archive` of cab6b66c with `engine.__file__` asserted inside the copy in a pytest session.
  The copy was removed afterwards. Results:
  - the reviewer's 31, re-expressed on the new code: 29 killed. M15 and M25 survive as equivalents, as in the
    review; M04 is now killed;
  - one or more removal mutants per fix: 15 of 16 killed. The survivor, F-MINOR3-own-seam, was ill-formed and
    equivalent: an absent owner still gives 503;
  - total 44 of 47.

## 2026-12-29T12:57:17Z — note: the changed assertions of repair round 1 (re-review MINOR-2)

ADR-239 §4 names one changed existing assertion; repair round 1 changed three, each keeping its intent (the list in
the round-1 section above is the complete one; ADR-240 §2 records the correction to ADR-239 §4):
- `test_a_protocol_is_authored_and_read_exactly`: a proposed head's read omissions gain `role_chain_unavailable`
  before `MILESTONE_DUTIES`, because the read now passes through the guard;
- `test_ordinary_operations_keep_only_their_own_gates`: now a non-milestone task kind and no role; the old inputs
  were the MAJOR-1 defect, which `test_omitting_the_stored_protocol_never_demotes_a_milestone_role` refuses;
- the phase tests in `test_milestone_phases.py` build their reads with `read_invocation` (`_read`), because the
  guard accepts a `read` only on a minted `ReadInvocation`.

## Repair round 2 (2026-12-29T12:57:17Z)

Branch `proof03a-fix2` from b0e0bdaa (fresh worker; brief briefs/proof03a-fix2.md). Input: the focused re-review
(READY WITH MINORS: 2 minors, 5 nits). Decision record: ADR-240. No existing assertion changed in this round.

| finding | disposition | regression |
|---|---|---|
| MINOR-1 (expiry instant, R04 survived) | tests only: equal instant is expired at authoring, read and run | `test_a_study_expiring_exactly_at_the_authoring_instant_is_expired`, `..._at_the_read_or_run_instant_is_expired` |
| MINOR-2, N3 (changed assertions) | dated note above; ADR-240 §2 | — |
| N1 (`ReadInvocation` unsealed) | not sealed; why in ADR-240 §5; D-PROOF03A-3 note | existing trusted-phase test |
| N2 (readiness read twice) | fixed: `submit` reads it once | `test_the_readiness_owner_is_read_once_so_a_swap_cannot_reach_the_handler` |
| N4 (`denied` as a seam outcome) | kept; why in ADR-240 §6 | — |
| N5 (409 before 403) | fixed: a tenantless grant on a bound or claimed record is 403 first | `test_a_tenantless_grant_is_refused_before_any_milestone_state_is_named` |

**Evidence:**
- `make lint` exit 0 (review checker inventory, map and live PASS).
- Offline `-m "not pg"` evaluation_design + workbench + architecture: 2321 passed, 426 deselected (`pgrep -f pytest`
  empty first; one process at a time).
- No PostgreSQL test was run; none was added or changed.
- **Fail-before** on a `git archive` of b0e0bdaa with the new tests (`engine.__file__` asserted inside the copy in
  the pytest session): unmutated, the N2 and N5 tests fail and the expiry tests pass (behaviour already right);
  with R04 applied both expiry tests fail; with the same mutation of `runnable_protocol` the read-or-run test fails.
- **Mutants** on that copy brought to this round's code: the re-reviewer's 22 (R01 and R11 re-expressed on the
  changed lines) all killed, and 3 own (the run-boundary R04, readiness read twice, no scope-before-state check)
  all killed: 25 of 25. The copy was removed afterwards.
