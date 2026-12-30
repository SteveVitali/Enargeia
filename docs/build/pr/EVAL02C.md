PR-Identity: EVAL02C

# EVAL02C — Independent readout lock, invalidation and current study eligibility

This PR implements chain row 149. An independent, appointed reviewer can lock one exact study readout
(`sem_c07_6`), and an operator can end reliance on one (`sem_c07_7`). A lock never computes a metric
and is never a pass. The decisions are ADR-254 and ADR-255. The PR targets
`stevenvitali/enargeia-v09-eval03` while #93 is open.

## Requirements

Contributor only; no requirement ID is stamped as solely owned. It contributes to REQ-QUALITY-0001
(D-EVAL01A-5, still PARTIAL).

## What changes

- `engine/evaluation_runs/`: new `locking` (the lock's rules) and `states` (the recorded states, moved
  from `registry`); `EvaluationRuns.lock_readout`, `invalidate` and `lock_blocker`; the `LockEvidence`
  seam for items other owners hold.
- Every read now also judges a recorded invalidation, the lock reviewer's independence and appointment,
  the cited impact and milestone readout, revised threshold predicates and the promotion expiry.
- `EvaluationRunsOwner` installs both commands. The stored charter selects which lock request is
  required. State, ETag, actions, omissions and history show each act.
- **Shared code:** `CommandRegistry.with_handler(stored_subject=)` gives the existing independent-actor
  check a stored author. Before this, `sem_c07_6` was always 403 through command submission.

## Behaviour to check in review

- An eligible readout whose promotion predicate has no expiry is now served `inconclusive`.
- `sem_c07_7` accepts an exhausted budget root; `sem_c07_6` does not.
- The readings the packet does not settle are listed in D-EVAL02C-1 for the operator.

## Acceptance layers

- AC1 engineered: met over direct HTTP (UI met-engineered(D-EVAL02C-3), F-054).
- AC2 fixture-verified: met on synthetic fixtures; the milestone branch uses a stand-in role chain.
- AC3 staging-verified: met-engineered(D-EVAL02C-3).
- Human and gate legs: met-engineered(D-EVAL02C-4).

## Evidence

- `make lint` exit 0. Offline: 186 passed (own suites), 3169 passed (with the neighbouring suites).
- Guarded PostgreSQL kernel bridge test: 5 passed. This PR adds no PostgreSQL test.
- Fail-before: on the base the new tests stop at import, which shows absence only.
- 92 distinct removal mutants, all killed; four needed added tests.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-EVAL02C-1..4. Notes on D-EVAL01B-4, D-EVAL01A-5, D-PROOF03A-3, D-EVAL02A-1, D-EVAL02A-7,
D-EVAL01A-2, D-OPS03-3 and D-SEM01A-9. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
