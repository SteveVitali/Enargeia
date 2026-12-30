# ADR-257: A lock ends only on a declared answer, at an instant that can be true

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02C (149), repair round 2, branch `eval02c-fix2`
- **Requirement ids:** none (contributes to REQ-QUALITY-0001, D-EVAL01A-5)
- **Spec:** E201 SP-LOCK, SP-READ
- **Amends:** ADR-256 §5 (owner answers), §7 (what ends a lock), §9 (duties)

## Context

ADR-256 §7 records the first judgment that finds a lock fallen as its permanent end. The re-review
found that this could be untrue or wrong: a caller's clock behind the lock recorded an end before
`locked_at`, and an appointment answer outside the contract counted as a lapse. It also found that a
replacement lock stopped naming the duties the ended lock had named.

## Decision

### 1. An instant that cannot judge answers 503

`now` is the caller's word. A clock can step back, and a list takes its instant once and then judges
each row while a lock lands.

- A judgment at an instant before the lock's own refuses `instant_before_record` (503) before any
  owner is asked. It records nothing. A list names that row `reliance_unknown:<evaluation id>` and
  serves the rest.
- The reviewer's own authorship ends a lock only as of an instant at which at least one such act was
  already recorded. `EvaluationDesigns.frame_authorship` and `reviewed_authorship` give each author with
  the instant. An arm's owner names no instant, so its word counts as of the read. An earlier
  instant makes this one cause unknown; another known cause still ends the lock.
- A lock at an instant before anything recorded of its evaluation (the run's production, a former
  lock or its end) refuses with the same code and releases its key.

So `locked_at <= ended_at` always holds, and a replacement is never older than the end it follows.

503 was chosen over judging at the later of the two instants. That would answer for a time nobody
asked about, and a real withdrawal seen that way would still have no true time to record. A later read
succeeds. The cost: a server whose clock stays behind serves 503 for the locked evaluation until it
catches up.

An end already recorded is served whatever the reader's clock says, since it is a stored fact. An
invalidation keeps no such check: it only restricts, and a bad clock must not keep a bad result
relied on, so its recorded time can precede the lock's.

A clock far ahead cannot be told from a true one here. One such read ends a lock for good once the
appointment it asks about has an end date (D-EVAL02C-1).

### 2. Only a declared answer counts

`EvaluationDesigns.appointment` returns exactly `appointed` or `not_appointed` (`STANDINGS`). Any other
value or type is an unknown standing (503) for every caller: the lock, truth resolution, labels,
freezes and adjudications. The other answers the judgment reads are held to their contracts the same
way: evidence standings are exact strings, an artifact's currency an exact boolean, an arm an
`ArmBinding` whose `author_ids` is a non-empty frozenset of names, and a producer's report an
`Observation` or `None`. The milestone guard's own seams end no lock and are unchanged.

### 3. Duties outlive the lock that named them

Nothing in the packet says that a duty lapses when its lock ends, and the dispatch note keeps every
missing duty visible. No owner records a discharge yet. So a replaced lock's
`remaining_obligation_refs` stay owed: every read names them beside the new lock's, each once
(`owed_obligations`), and the replacement's history entry lists them as outstanding. The new
`ReviewInput` stays exactly as submitted. A former lock's `lock_pending` states are not carried,
because the milestone guard reports them afresh for each lock and each read.

## Consequences

- A lock that races another one with an older instant is now 503 instead of 409
  `evaluation_already_locked`; its retry gets the definite answer.
- A label, freeze or adjudication whose appointment owner answers outside its contract is 503; it was
  403.
- One existing test's hand-made adjudication record gained the `at` every recorded one has. No
  expectation changed.
- A duty is named until an obligation owner can record its discharge (D-EVAL02C-2).

## Alternatives considered

- *Judging at the later instant*: see §1.
- *Requiring the reviewer to cite the former duties again*: a refusal the packet does not define.

## Revisit trigger

A ratified reading of D-EVAL02C-1 that differs, an obligation owner that records discharges, or a
trusted time source for the durable store.
