PR-Identity: SEM03B

# SEM03B — Bounded broker execution and trusted draft production

This PR implements docs/tickets/146_SEM03B__bounded-broker-execution-and-trusted-draft-production.md (chain row
146), including the 2026-12-29T11:58:36Z dispatch note. The decision records are ADR-242 and, for repair round 1,
ADR-243 (which wins where they differ).

## Requirements

- **REQ-P2-SEM-0007:**
  - Delivered (fixture-verified): explicit versioned program routing. A task runs one exact allowed program, with
    no substitution or fallback. A receipt requiring revalidation stops the attempt. Retries are bounded children
    of one root. (Corrected in repair round 1: challenger programs are not implemented.)
  - Owed: challenger programs and evaluation against independent truth (D-SEM03B-6, the evaluator and PROOF04).
- **REQ-JOB-0002** (contribution; OPS04 owns it):
  - Delivered (fixture-verified): task-scoped assistance under evidence, tool, budget and abstention limits, with
    no self-admission and no canonical write.
  - Owed: the release chain (D-SEM03B-4, D-SEM03B-6).

## Acceptance layers

- **AC1, AC2 and AC3 are fixture-verified.** Library tests, route tests and a guarded PostgreSQL bridge test cover
  them, and 7/7 removal mutants are killed.
- **AC-UI is met-engineered(D-SEM03B-2).** The direct HTTP leg is proved. No panel is mounted (F-054) and staging is
  not authorized.
- **AC-AUTH is engineered.**

There is no model, provider, paid or network call: the gateway, procedures and tools are seams that only test doubles
answer. Nothing is defaulted: budgets come only from the recorded root, and an unknown outcome is held. No runtime
grant ships (F-018).

## What changes

- `engine.semantic_tasks` (new layer):
  - `SemanticTasks`: admission before input, cancel, retry, attempts and reads;
  - `Broker`: the metered method run with receipts;
  - the closed decoders;
  - `IntakePackets`;
  - `KernelTasks` and `SemanticTaskHandler`, which put each attempt on the one kernel as a child of the task's root;
  - the trusted `DraftProductionV1`.
- `engine.workbench.semantic_tasks`:
  - owns `sem_c06_1/2/3/4/6` and `sem_c13_1/2/3/5/6/7` on the shared protocol;
  - calls `MilestonePhases.admit` on `sem_c06_4` and `sem_c06_2`;
  - cancel accepts the task's own exhausted root;
  - `Runtime.semantic_tasks` is `None`, so every route is a typed 503.
- Guard tables: the dependency rules, module map, architecture map and disabled-kernel importer table.

## Changed assertions

`tests/engine/execution/test_disabled_kernel.py` now lists the new kernel bridge by file and asserts
`Runtime.semantic_tasks` is `None`. The intent is unchanged (ADR-242).

## Repair round 1 (ADR-243)

Fixes review MAJOR-1/-2 and MINOR-1..11 and audit HIGH-1, M2..M8 and LOW-1..4:

- an answered call of unknown charge holds its whole bound, so the next paid call must fit the cash left (cash
  5/bound 5 and 100/60 pinned); an unknown spend is `reconciliation_hold` in the task store, as on the kernel job,
  with no result or draft (also pinned on PostgreSQL);
- support, contrary and namespace evidence resolve against the exact packet and the accepted receipt, the
  `evidence_class` is derived, unresolved evidence keeps `needs_evidence`; drafts outside the task scope or
  claiming a review or activation are refused; the owner sets the trace and author;
- every answered call is recorded before accounting; gateway, receipt, procedure and tool exceptions end the
  attempt recorded (unknown or failed), never `running`;
- `submit_proposal` is refused at invoke; a `fixed_model` gets no tools; the milestone guard judges the scope's
  `task_kind` too;
- cancel and the deadline (with the profile's wall time) are checked before every call; states are exact G4
  states; retries append their result and draft;
- the root and the authority ref are judged before the packet read; the lease key is scoped by root; a lost
  admission is reconcilable; negative tokens and bounds are refused.

Changed existing assertions are listed in ADR-243 (intent kept): `failed` → `retry_wait`, tool-choosing tests on
`adaptive_proposal`, `envelope(world, ...)`, scoped profile fixtures, the lease key value, the `FAILED` export,
and the typed-503 and permission route tests.

## Repair round 2 (ADR-244)

Fixes the focused re-review's MAJOR-A, MAJOR-B and minors 1-5:

- the task store follows the kernel job: the broker renews the claim through the worker's own heartbeat before
  every step, and a refused renewal (expired or reclaimed claim, cancelled root scope) stops the attempt as
  unknown; a known result and its trusted draft are recorded only once the kernel's `finish` committed the job,
  and any other kernel outcome leaves the task in the kernel's state with no result or draft (pinned on
  PostgreSQL: a long attempt heartbeats and succeeds, a step past the lease and a root cancel mid-attempt are held
  by both, a cancel before `finish` records nothing);
- every `EvidenceRef` of a draft is resolved, including profile claims' and mapping edges' `support`/`contrary`,
  with the class derived; a claim's or edge's scope must lie within the task's; the fixtures cite only packet
  evidence;
- each cited item matches one packet evidence item as a whole (capture, its own representation, a locator of its
  role, schema version, SHA-256 digest, the receipt in every member); a packet `contrary` item is never support;
- a recheck failure is a recorded `failed_transient` (retry and cancel follow G4); a lost admission offers
  `sem_c13_5`; the PostgreSQL fixture routes by payload prefix and keeps its root healthy; a raising pricing seam
  is held, conservatively (ADR-244 §7).

Changed existing assertions are listed in ADR-244 (intent kept): the profile and trace tests use the corrected
fixtures, the default envelope's edges cite packet evidence, the handler fake takes `heartbeat`, the PG root kind
and worker routing.

## Repair round 3 (ADR-245)

Fixes the second re-review's three MINORs and two nits:

- the task store follows the kernel before a claim too: an admitted attempt whose job the kernel cancelled (a
  root cancelled before any claim) or dead-lettered is a known no-effect and the task shows that state, on read
  and on list; any other final state of a job the store never ran holds it (pinned on PostgreSQL, probe P3);
- a `retry_wait` task whose budget root admits no new attempt (cancelled scope, final root job, absent root)
  shows `sem_c13_5` blocked with the kernel's reason (pinned on PostgreSQL, probe P4); cancel stays available;
- a locator the packet lists as `contrary` is never support, and the reverse, even when `locator_ids` lists it
  too (probe Q1, with `locator_ids` filled);
- nested claim and edge `contrary` and `support` are pinned to their own roles (kills mutant N8);
- the kernel is asked outside the store lock, and a late answer is applied only if its attempt is unchanged;
- the PostgreSQL heartbeat test has 1.2 s of slack per renewal (2 s lease, 0.8 s steps).

Changed existing assertions are listed in ADR-245 (intent kept): the heartbeat test's lease and steps, and
`FixtureJobs` answering `ready` for a job no worker claimed.

## Deferrals

- Opened: D-SEM03B-1 to D-SEM03B-6.
- Notes added: D-SEM03A-6 (ready to flip to PARTIAL as-of this PR), D-PROOF03A-3, D-SEM03A-4, D-SEM03A-1,
  D-FUND06-1, D-FUND06-5, D-OPS02-13, D-ADMIN01B-4, D-OPS02-1 and D-SEM03A-3.
- Closed: none.
- Repair round 1: opened D-SEM03B-7 (evidence the packet cannot resolve), D-SEM03B-8 (fixed-model evidence
  assembly), D-SEM03B-9 (the SEM-C13 `{id}` reading); notes on D-SEM03B-6 (challengers), D-SEM03A-6 (ready for
  PARTIAL now that MAJOR-1 is fixed), D-SEM03B-1, D-SEM03B-3 and D-OPS02-13.
- Repair round 2: no row opened or closed; notes on D-OPS02-13 (corrects the round-1 note), D-SEM03B-7 (nested
  evidence and whole-item matching delivered; locator-to-capture binding still owed) and D-SEM03B-1.
- Repair round 3: no row opened or closed; notes on D-OPS02-13 (narrows the round-2 note) and D-SEM03B-7
  (the opposed list wins over `locator_ids`).

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
