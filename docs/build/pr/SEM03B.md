PR-Identity: SEM03B

# SEM03B — Bounded broker execution and trusted draft production

This PR implements docs/tickets/146_SEM03B__bounded-broker-execution-and-trusted-draft-production.md (chain row
146), including the 2026-12-29T11:58:36Z dispatch note. The decision record is ADR-242.

## Requirements

- **REQ-P2-SEM-0007:**
  - Delivered (fixture-verified): explicit versioned program routing. A task runs one exact allowed program, with
    no substitution or fallback. A receipt requiring revalidation stops the attempt. Challengers and retries are
    bounded children of one root.
  - Owed: evaluation against independent truth (D-SEM03B-6, the evaluator and PROOF04).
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

## Deferrals

- Opened: D-SEM03B-1 to D-SEM03B-6.
- Notes added: D-SEM03A-6 (ready to flip to PARTIAL as-of this PR), D-PROOF03A-3, D-SEM03A-4, D-SEM03A-1,
  D-FUND06-1, D-FUND06-5, D-OPS02-13, D-ADMIN01B-4, D-OPS02-1 and D-SEM03A-3.
- Closed: none.

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
