# ADR-291: What cannot change an answer leaves no trace, and what was not read is never dissent

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01C (156), repair round 1, branch `res01c-fix1` from 4e236079
- **Amends:** ADR-288 §2 to §5 and its Consequences, ADR-289 §1, §3 and §5, ADR-290 §3 to §6. Where they differ, this one is right.
- **Requirement ids:** REQ-P2-EPI-0002, REQ-P2-RES-0007, REQ-P2-RES-0012
- **Spec:** the independent review (1 major, 11 minor) and the adversarial audit (1 high, 6 medium, 7 low) of 4e236079. "09" is
  `docs/design/engine-phase2/09_resolution_maintenance.md`; "canonical" is `docs/2_canonical_design_spec_v0.9.1.md`; D201, D202, C202
  and E201 are the contracts of those names.

## Context

An answer could look surer than it is in four ways: an assertion of the authority that nobody could read was told as dissent; a cut
that left a scope out dropped that scope's assertions; a year counted as one moment; and a moved attachment row was not missed.
The reads also told of withheld records that change no answer, against a rule of the design that no record of this ticket quoted.

## Decision

### 1. What is not told (replaces the table of ADR-290 §3)

Two sentences of the design pull in different directions. Canonical §8: "every partial/budget-truncated/unavailable result exposes its limitation;
restricted results must not leak existence/count through history, aggregates, degree or cache". 09 §9: "inaccessible
identifiers use safe errors without existence disclosure". There are therefore two cases, and no third.

| what is missing | what is said |
|---|---|
| it **could change the answer**: an assertion that counts, over whatever extent | `unavailable`, `evidence_unavailable`, `partial`, in the history too. One word for withheld, not judged, not readable, over the bound, and outside the stated cut (§3) |
| it **cannot**: a closed assertion, an attachment, their commits, another predicate version | nothing varies: no reason, availability, omission, history entry, count, cut or ETag |

- Every answer, list and history says two constant words, whatever it holds: `only_what_this_reader_may_be_told` and
  `first_1000_support_attachments`. A page with no other word is `complete_in_frame`.
- A told attachment whose stored rows contradict each other is no secret. The answer keeps its state and says
  `evidence_unavailable`. One that may not be told is silent in that case too.
- A question's uses are judged before its predicate or subject is looked up. One that nobody may be told of is 404 in every case.

### 2. `base_vector` and the ETag

- `base_vector` was the last commit of each scope, so it counted withheld commits and other tenants'. It is now the **last told commit**
  about the question in each scope of a told assertion, or the caller's own numbers when the caller stated a cut. The contract allows
  it: each number is an actual commit (D201), and E201 says nothing else of the member. It is **no frontier of a read and often no whole cut**: a
  change that committed in two scopes may be named in one of them only, and a read at such a vector is refused. To complete it would name
  scopes that the reader was told nothing of. Reading at it can also leave out an authority or an assignment recorded later. D-RES01C-1 asks for a member that says what was read.
- The ETag needs no new member. It covers the lifecycle and the whole document, and with §1 the availability and the omissions follow from the
  reasons in it. `observed_at` and `policy_epoch` stay out: they say when it was asked and under which grant.

### 3. A stated cut that leaves a scope out

The landed vector validation (`validate_vector`, canonical §11.4) judges a stated cut first, before the question is looked up. A cut
with a future commit, or one that takes one scope of an atomic group without the other, is no cut: `inconsistent_knowledge_vector`. One whose commit no longer has its
requirements is `knowledge_vector_unavailable`; it was called inconsistent before. The rules below are for a whole cut that does not name a scope, which is possible only where
nothing in it requires that scope.

An assertion in a scope that the cut does not name may have been known by then or not. It counts as missing. A question that has
assertions only in such scopes is unknown (503), not absent, unless none of them may be told of. Another predicate version there
is not said.

An assignment recorded in a scope that the cut does not name does not count, and the answer then says `dependence_not_assessed`. A
policy recorded in one is `policy_unknown`, as before.

### 4. One time

Two values conflict only when they are known to hold at one time. That is so at a moment and in a state's period whose two ends are known and apart. The reading
of precision is the interpreter's own (`logic._temporal_order`: "a coarser date is an interval, not a point of the finer precision"), which it
now exports as `is_moment`. No second one is made.

| extent | two different values in it |
|---|---|
| a point that is an instant; a `state_interval` with two known ends, the lower before the upper, or with an unbounded end | conflict |
| a point that is a date, month, year or local time; an interval whose ends are one coarse date or cannot be ordered; an end that is unknown; a change window; an unknown extent | `unknown`, `valid_time_unknown` |

An interval known at one end counted as a known time before. It no longer does.

**What R17 rests on.** The scenario states no time, no multiplicity and no evidence of the copy. The test supplies a known year with both ends, a
one-valued predicate and an evidenced assignment. Without the time the same three assertions are `unknown`. The landed kernel
emits only unknown extents (D-RES01B-4), so no assertion it emits today can reach `values_differ` or `value_denied`.

### 5. An authority, and what others say

- An assertion whose sources could not be read may be the authority's own. It is neither the authority's word nor dissent: the
  answer is `unavailable`. A conflict among what was read stays one.
- Everything another source says is in `dissent`, with `dissent_kept`: another value, the same value, a denial, an unknown polarity, a
  retraction and a cell without a value. `Alternative` has a third member, `undecided`, for what neither asserts nor denies.
- `judge` refuses a strategy that nobody delivers (`reconciliation_policy_unsupported`). It took one for the default.

### 6. Codes

Two codes are `different` only when the meaning of both is documented, in one namespace, under one mapping. Otherwise they are
`undecided`. The same code is the same value whatever its meaning. The landed codebooks emit only `unresolved` codes.

### 7. Attachments

- **One capture is one observation of support.** `capture_of` is the one reading, for the groups and for the handler. An
  observation of a capture that the assertion or an attachment to it cites is refused `observation_already_cited`, whatever its name.
- An attachment to an assertion whose own observation was corrected is refused `assertion_evidence_corrected`.
- **What an attachment cites counts for dependence.** Its captures join the groups, read from the same members as the assertion's
  own evidence, and the owner of dependence is asked about them. They never change the state. What cannot be read leaves
  `dependence_not_assessed`. Attached observations have a bound of their own, so they never take the place of an assertion's evidence.
- One whose observation was corrected since stays in the history. It is no longer among the attachments, joins no group, and the
  answer says `support_corrected`.
- **Support is read from the accepted artifacts**, not from the rows. An attachment is found when its body or its row names the exact
  version of the assertion. One whose rows are missing, moved or changed is told apart as `Unread`, with the code of the refusal: a value and
  not an exception, because the reader may be told of only some (§1). Not seen: one whose body and row were both replaced by another's, or
  whose accepted artifact is gone.

### 8. The act

- A replay reads the content like the first sending. Content without an owner of its rows is refused both times.
- An owner of rows must answer with one reference for each item, or the change is refused `content_activations_malformed`.

### 9. What the removal mutants cover (corrects ADR-290 §6, "every guard has a test")

`docs/build/reports/RES01C-proof/mutants.py` is a list that this ticket's author wrote. It holds the guards named in ADR-288 to ADR-291, those that this
round added, and every survivor of the two reports. It is no proof that each condition in the code has a test. Two survivors turned `unknown`
into `supported_single`: a denial that nobody can compare, and another value over another extent when the multiplicity is not registered.

## Consequences

- What the first run's tests expected and this decision changed: the cut `{"A": 9}` is `{"A": 2}`; `whole` stays true with a missing attachment or
  a missing closed assertion, and is false when what is missing lies over another extent; `{"B": 0}` for a question of scope A is unknown, not
  absent; the two constant words are in every answer; an unread source is no dissent.
- The test extents are real D201 values. They were bare texts, which is why §4 was not noticed.
- The first hosted run (CI 52977010618, on 4e236079) showed that the tests' later changes stated a torn vector, and the kernel refused them. The helper now
  names the whole cut and reads the other scope. `tests/support/first_change.py` runs the kernel's own checks before its first write without a
  database, over frontiers that the kernel computes. The kernel is unchanged.
- The scan for the act's importers uses the shared import helper and sees `from engine import semantic_acceptance`.
- A reader who sees `unavailable` still learns that something that counts is missing (D-RES01C-5, for the operator).

## Alternatives considered

- **Say `evidence_unavailable` constantly.** Rejected: then nobody could tell an answer that waits for something from one that does not.
- **Read the scopes that a cut leaves out at their latest commit.** Rejected: that is another cut than the one asked for.
- **Read a year as a moment, because the source gives one value for it.** Rejected: a permit may be issued and closed in one year.
- **Raise when one attachment cannot be read.** Rejected: the refusal would tell of one that is withheld.

## Revisit trigger

The operator's answer to D-RES01C-5; members for a judgement or its cut in E201; a producer that emits a known extent.
