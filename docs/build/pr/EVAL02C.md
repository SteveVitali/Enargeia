PR-Identity: EVAL02C

# EVAL02C — Independent readout lock, invalidation and current study eligibility

This PR implements chain row 149. An independent, appointed reviewer can lock one exact study readout
(`sem_c07_6`), and an operator can end reliance on one (`sem_c07_7`). A lock never computes a metric
and is never a pass. The decisions are ADR-254, ADR-255 and ADR-256. The PR targets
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

## Repair round 1 (ADR-256)

Fixes the review's 1 MAJOR and 7 MINOR and the audit's 1 HIGH, 4 MEDIUM and 8 LOW.

- **Independence:** the author of anything the frozen frame rests on, its freezer and anyone who decided
  a freeze can no longer lock. The freezer check and the lock share one list. Unknown authorship is 503.
- **Roles:** a `business` milestone lock was wrongly refused; roles now come from the contract's owner.
- **Reads agree:** a superseded milestone protocol is named by every read. A newer aggregate readout is
  named but does not end a lock.
- **Ended locks:** a lock first seen fallen is recorded as ended, never revives, and can be replaced.
- **Failing owners:** a raising owner is a typed 503, and the command's key works again.
- **Consistency:** each answer comes from one stored state; an act never overwrites one that landed
  meanwhile (409 `evaluation_changed`).
- **Served text:** both reasons and every owed duty are named within the wire's 256 characters.

## Behaviour to check in review

- A read can record a lock's end (`lock_ended:` in history).
- The lock checks a metric's rows and weights but trusts its numerator and values (ADR-256 §6).

- An eligible readout whose promotion predicate has no expiry is now served `inconclusive`.
- `sem_c07_7` accepts an exhausted budget root; `sem_c07_6` does not.
- The readings the packet does not settle are listed in D-EVAL02C-1 for the operator.

## Acceptance layers

- AC1 engineered: met over direct HTTP (UI met-engineered(D-EVAL02C-3), F-054).
- AC2 fixture-verified: met on synthetic fixtures; the milestone branch uses a stand-in role chain.
- AC3 staging-verified: met-engineered(D-EVAL02C-3).
- Human and gate legs: met-engineered(D-EVAL02C-4).

## Evidence

- `make lint` exit 0. Offline after round 1: 2692 passed (evaluation, whole workbench, architecture).
- PostgreSQL kernel bridge test: 5 passed in the first run; **not rerun in round 1** (host hold), so CI
  is its check. This PR adds no PostgreSQL test.
- Fail-before for round 1 on dc008925: 94 failed; about 15 of them only show a missing name.
- Removal mutants: 92 in the first run and 88 in round 1 (the reviewer's 18 included), all killed.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-EVAL02C-1..4; round 1 adds readings to D-EVAL02C-1 and notes to -2. Notes on D-EVAL01B-4, D-EVAL01A-5, D-PROOF03A-3, D-EVAL02A-1, D-EVAL02A-7,
D-EVAL01A-2, D-OPS03-3 and D-SEM01A-9. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
