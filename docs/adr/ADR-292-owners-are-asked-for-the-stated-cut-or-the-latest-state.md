# ADR-292: The owners of policy and dependence are asked for the stated cut or the latest state

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01C (156), repair round 2, branch `res01c-fix2` from d9e15eaf
- **Amends:** ADR-291 §1, §2, §3 and its Consequences, ADR-289 and ADR-290 where they describe the two ports. Where they differ, this one is right.
- **Requirement ids:** REQ-P2-EPI-0002, REQ-P2-RES-0007, REQ-P2-RES-0012
- **Spec:** the focused re-review of d9e15eaf (ready with 4 minor points and 4 nits)

## Context

ADR-291 §1 says that a withheld record that cannot change the answer leaves no trace. The re-review showed one that did. Without a stated cut, a read
made a cut of the last commit in each scope of all rows, withheld ones included, and asked the owners of policy and dependence by it. Both count only what was
recorded in a scope that the cut names. A policy recorded at B:1 was therefore unknown until a withheld, closed assertion appeared in B, and then
it was known: the withheld record made the answer surer. For the same reason a policy recorded in a scope of its own was never found by a route.

## Decision

### 1. What the owners are asked

- `PolicyOwner.policy` and `DependenceOwner.assignments` take `Cut | None`. `None` means the latest state: everything that the snapshot of the
  connection holds is known, in whatever scope it was recorded.
- A read without a stated cut passes `None`, and a stated cut is passed on as it is. No cut is ever made of rows for an owner.
- With a stated cut the rule of ADR-291 §3 stays: what was recorded in a scope that the cut does not name does not count (`policy_unknown`, `dependence_not_assessed`).
- The cut made of all rows remains inside the read. It decides which assertions are closed and which attachments count. It never reaches a reply: `base_vector` is made
  of told commits alone.

### 2. "No trace" holds below the bound (corrects ADR-291 §1)

A pass reads the first 1,000 attachments of a question, and 1,000 assertions of its subject and predicate, withheld ones among them.

- Withheld attachments use up that bound. Beyond it a told attachment is left out, and only the constant word `first_1000_support_attachments` says so.
- More than 1,000 assertions of one subject and predicate, closed or not, make the answer `unavailable`, or 503 when no told one was read.

So a withheld record that cannot change the answer leaves no trace only while its question stays below the bound. This is recorded and not redesigned: the
pinned schema has no index to read by (D-RES01C-3).

### 3. A list and a closed assertion that nobody can judge

`read` gives no account to a closed assertion beside a told one. A list did: it became `current_use_unknown`. It now follows `read`. A closed assertion that nobody
can judge makes the list unknown only when its question has no told assertion.

### 4. Smaller corrections

- `base_vector` names the last told commit about the **subject and predicate version** of the question, over whatever extent, and not only about the question itself (ADR-291 §2).
- A stated cut is judged before the question is looked up, over all tenants' commits. It therefore tells whether a scope has reached a sequence, another tenant's scope too.
  No route takes a cut. One that does must first close this, and must answer a bad cut with a 4xx: `owner._STATUS` has no `invalid`, so today it would be 503 (D-RES01C-1).
- **What `tests/support/first_change.py` runs** (ADR-291, Consequences, says "the kernel's own checks before its first write"; that is too much). It runs the check of the
  proposal's read bindings, the knowledge vector, the prefixes, the references, the manifest, the allocation, the dispatched validator with the real handlers, and the fingerprint. The
  frontiers are the kernel's own `member_frontier`. It does **not** run the locks, the participants (jobs, leases, fences and their own bindings), the budget root, the
  check that the group is free, the effect lookup or the phase guard. Its head row is a fixed answer, so the head check shows nothing.
- `meaning_not_restated` is now judged there, with the other answers of an owner of restatements. In round 1 only the handler's own test judged it.

## Consequences

- The re-review's three failing probes pass. They are tests now, in the library and over HTTP, where every byte of the four replies stays the same, the ETag included.
- Both ports are still unconnected in the shipped runtime (D-RES01C-2), so no served answer changes today. An owner that connects must answer `None` from the snapshot it is
  given and never from a later state.
- The nine guards that the re-review removed without a failing test each have one. `corrected` and `coherent` of the store are tested over stubs of the two landed readers.
  One new database case reads corrected evidence through the store; it has not run yet.

## Alternatives considered

- **Give the owners a cut of the told scopes.** Rejected: a policy recorded in a scope of its own would still never be found, and the answer would hang on where the told assertions lie.
- **Read past the bound until 1,000 told attachments are found.** Rejected for now: the work would grow with what is withheld, and so would the time a reader can measure.

## Revisit trigger

The first owner of either port; a route that takes a cut; an index over accepted assertions (D-RES01C-3).
