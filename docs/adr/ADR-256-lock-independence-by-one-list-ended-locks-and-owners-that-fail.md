# ADR-256: Lock independence by one list, ended locks and owners that fail

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02C (149), repair round 1, branch `eval02c-fix1`
- **Requirement ids:** none (contributes to REQ-QUALITY-0001, D-EVAL01A-5)
- **Spec:** E201 SP-LOCK, SP-READ, `EvaluationProtocolLockRequest`; O207 with O208 MP-LOCK, `MilestoneLockRequest`, `x-milestone-study-roles`
- **Amends:** ADR-254 §4 (independence), §7 (reads); ADR-255 (a raising stored subject)

## Context

The review (1 MAJOR, 7 MINOR) and the audit (1 HIGH, 4 MEDIUM, 8 LOW) of the first run found that the
author of a policy, rubric or frame a readout rests on could lock it, that a business-role lock was
refused, that reads disagreed about a superseded milestone protocol, and that an owner which raised
left a lock's outcome unknown.

## Decision

### 1. Independence

`_frame_inputs` in the design registry is the one list of what a frozen frame rests on: its manifest,
strata, split, inclusion and exclusion rules, the rubric, the metric policy and the three policies that
one cites. The freezer check and the new `EvaluationDesigns.frame_authors` both use it. A reviewer is
barred for being the author of any version of those inputs or of the frame (its draft author and its
freezer), or the actor of any freeze decision, besides what ADR-254 §4 already bars. The packet says
only "independent" for the frame's inputs, so the stricter side is taken and recorded in D-EVAL02C-1.
The check runs at the lock and on every read. An input with no record, or an arm whose owner names no
author, is unknown authorship: 503, for the evaluator's admission too.

### 2. Study roles

The roles are `engine.evaluation_design.MILESTONE_ROLES` (O207 with O208: `draft`, `resolution`,
`business`), read by the charter and run decoder and the lock decoder. The bare O207 enum lists two;
O208 adds the third.

### 3. Milestone protocol and aggregate readout

A superseded milestone protocol is `invalidated:milestone_protocol_superseded` in the reliance every
read shares (evaluation, readout alias, lists), and is the reason the lock action shows.
A lock binds the exact aggregate readout version it cites. `LockEvidence.resolves` now answers
`current`, `superseded` or `absent`. A newer aggregate alone is named
(`lock_milestone_readout_superseded`) and ends nothing; a withdrawn one ends the lock. A new lock
must cite the current version (409 `<role>_superseded`). The packet does not settle this reading.

### 4. Never a pass

Every lock names `locked_without_pass:<stored eligibility>`, `eligible_scoped` included.

### 5. Owners that raise, and exact references

`records.answered` turns an exception from an artifact, observation, lock-evidence or budget-state
question into that owner's unknown authority (503). `EvaluationDesigns.appointment` does the same for
the appointment owner, and the route owner for the milestone guard. A raising stored-subject lookup is
503 `current_authority_unknown`. An untyped failure of a lock or invalidation that recorded nothing is
503 and releases its key; after a record exists it stays `outcome_unknown`. The four typed references
of the lock requests are held to their contract's constant `schema_uri` and `kind` (400).

### 6. What a lock checks of the numbers, and what it trusts

Checked against the stored rows: the row set (all frozen rows, or exactly the released ones for
`material_error_is_one`), the unknown rows for `correct_is_one` and `material_error_is_one`, the count
of distinct dependence groups, the denominator over the frozen weights, whether an estimate must
exist, that the identification bounds are ordered and equal a point estimate, and that a plan without
bounds has none. Trusted from the metric owner: the weighted numerator, the value of the estimate and
its bounds, the value of a confidence bound, the unknown rows of `useful_is_one`, and the power and
sampling reasons. The digest protects them only from later change. A durable store owes the
recomputation (D-EVAL02A-1).

### 7. What ends a lock

The first judgment that finds the reviewer no longer independent or appointed, the impact no longer
current or the aggregate withdrawn records the end on the lock (`ended`, `ended_at`, a `lock_ended:`
history event and a new ETag). It never stands again. An unknown answer ends nothing, and does not hide
a known fall. A lapse that healed before anyone asked was not observed and is not recorded. After the
end, any independent appointed reviewer can lock the latest readout version; the ended lock stays in
`former_locks`. A charter revised after the lock is named (`charter_superseded`) and ends nothing: the
packet's "revision ... never changes old locked output". A new lock on that run is still refused.

### 8. One row, one run

A list names a row whose reliance cannot be judged (`reliance_unknown:<evaluation id>`) and serves the
rest. A lock or invalidation no longer settles the tenant's other runs first.

### 9. Reasons and duties

The command's reason is recorded on the lock as on the invalidation, and both are served as omissions
(`lock_reason:`, `invalidation_reason:`), since E201 history has no reason member. Every omission fits
256 characters; a longer one ends with a digest of the whole. An owed duty is
`remaining_obligation:<kind>:<id>@<version>#<digest of the complete ref>`.

### 10. One state per answer

`EvaluationRuns.judged` serves the record, readout, reasons and lock blocker from one stored state and
judges again if it changed meanwhile (503 after four tries). A lock or invalidation records only onto
the state it judged, else 409 `evaluation_changed`.

## Consequences

- API: `lock_readout(reason=)` is required; `LockEvidence` answers a standing, not a boolean.
- A read can record a lock's end, as a read already records a run's settlement.
- One person holding two principals is not detected (D-EVAL02C-1). The oracle's and the artifact
  manifest's authors have no owner to ask (D-EVAL02C-2).
- Existing assertions changed, intent kept: `business` was pinned as an invalid role and is now valid
  (`final` takes its place); the unknown-appointment read is asserted before the lapse, because an
  ended lock no longer asks; `remaining_obligation:` assertions match the longer name; milestone refs in
  route tests carry the O207 schema URI.

## Alternatives considered

- *Judging a lapsed lock afresh on each read*: a reappointment would revive it silently.
- *Ending the lock on any newer aggregate*: the aggregate names the lock, so each lock would end another.

## Revisit trigger

A ratified reading of D-EVAL02C-1 that differs, PROOF03B's aggregate owner, or a durable store.
