# ADR-288: What accepted assertions say together is judged at a cut, and no count or arrival decides

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01C
- **Requirement ids:** REQ-P2-EPI-0002, REQ-P2-RES-0007, REQ-P2-RES-0012
- **Spec:** canonical §12.1, §12.5; 09 (`docs/design/engine-phase2/09_resolution_maintenance.md`) §3, §4.3; D202 scenarios
  R01, R13, R17

## Context

Assertions are accepted one by one (ADR-285). Nothing said what several of them about one subject and predicate mean
together. The design names five outcomes and a default policy. No contract (C202, D202, E201) has a member for either, and the
predicate registry states no policy.

## Decision

`engine.reconciliation` is the one owner. `judge` is a pure function of the accepted assertions of one question, the
registered facts of its predicate, a policy and the known dependence. Nothing stores its answer.

### 1. The question

One subject, one exact predicate version and one exact valid extent, each as the assertions state it. No rule can tell
whether two extents overlap (D-RES01B-4), so an assertion over another extent is never counted. Where it could contradict the
answer, the answer is `unknown`. An assertion under another predicate version changes nothing and is said.

### 2. The states, in this order

| state | when |
|---|---|
| `conflict` | the predicate takes one value and two different ones are asserted, or one value is asserted and denied, for a time that is known |
| `unavailable` | an assertion that counts is missing. A conflict among the others stays: more evidence cannot take it away |
| `unknown` | something that matters is undecided, or nobody asserts a value |
| `supported_set`, `supported_single` | otherwise, by the registered multiplicity |

Different values for an unknown time are `unknown` (`valid_time_unknown`), not a conflict: they may hold one after the other.
A change window says that something changed inside it, so it does not count as a known time. `supported` means that a source
states it. It never means that it is true. The result has no member for a winner, a weight or an identity, and the number of
supporting assertions, their order and their arrival change nothing.

### 3. Which values compare

The one exact comparison is `engine.interpreter.compare`. This package only decides what it may be asked. Another unit, currency
or quantity scope, another mapping of a native value, another entity anchor, another revision of a concept, an unparsed quantity
and two unknown times are `undecided`. At most 128 different values are compared; more is said, `too_many_values`.

### 4. Dependence

Two assertions are one group when they cite one capture, or when an owner assigned an evidenced `copy_of` or `derived_from` by the
cut, for the members they were read from. Assignments are followed through records nobody asserted. No landed owner records
one, so `DependenceOwner` is a port that is not connected (D-RES01C-2). Two groups are never called independent
(`independence_unknown`), and without an owner the answer says that nobody assessed the rest. A publisher or a hostname is
never looked at.

### 5. Policy

`preserve_assertions` is the default: every value is kept. `authoritative_scoped` needs a policy that names the predicate, the
kind of subject, the exact extent, the sources and the evidence. Then those sources answer, and what others say stays as
`dissent`. No landed owner states one, so `PolicyOwner` is a port that is not connected (D-RES01C-2). A connected owner that
raises, answers nothing or names another strategy leaves the policy unknown, and then so is the answer. Voting and weighting are not
delivered.

### 6. The seven questions of 09 §3 stay apart

| question | here |
|---|---|
| one source record or two | never asked: the landed native owner registers occurrences |
| a revision of a record's content | never merged: another observation, with its own capture |
| the same evidence twice | §4, and an observation supports an assertion once (ADR-289 §3) |
| dependence of sources | §4 |
| one entity or two | never decided: an identity or candidate predicate is `identity_not_decided_here`, two anchors are `undecided` |
| one event or two | never decided (F5) |
| one value or two | §2, §3 |

### 7. Members of an accepted assertion

| member | where |
|---|---|
| subject, predicate, valid_extent | §1 |
| value, object, mapping_ref | §3 |
| polarity, operation, conflict_group, anomaly_codes, contrary | §2: an unknown polarity, a retraction, a stated conflict and contrary evidence leave the answer unknown; an anomaly is said |
| support | §4. One that was corrected since leaves the answer unknown, at every cut: an observation has no knowledge sequence |
| current_policy_binding | who may be told: ADR-290 |
| cause | carried in the body, decides nothing: a corrected reading (R13) stands beside the first until that one is closed |
| replaces | the act refuses it (D-DATA02D-3); a closed assertion does not count |
| origin, produced_at, observation_clocks | not used: neither the kind of origin nor a clock ranks a value |
| effect_id, program, rule, activation, extraction, model and join references, native_preservation_refs, output_grain, inherited_valid_extent | the act and the handler judged them when they were accepted (ADR-285 §4) |

## Consequences

- A source that copies another adds a reference and no weight.
- Until a time grammar lands, two values over an undated extent never become a conflict.
- An aggregate over a join has no contract in this ticket's packet. It stays refused `aggregate_unavailable` (D-RES01B-7).

## Alternatives considered

- **Count supporting groups, or prefer the latest.** Rejected: R17 and 09 §4.3 forbid both.
- **Call an undated difference a conflict.** Rejected: it says more than the source does.
- **Store the judgement.** Rejected: no contract holds it, and a stored one would outlive the uses it rests on.

## Revisit trigger

An owner of dependence or of a scoped authority; a grammar for valid extents; a contract with members for a judgement.
