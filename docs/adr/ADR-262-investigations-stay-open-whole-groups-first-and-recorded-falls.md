# ADR-262: Investigations stay open, whole groups first, and a proposal's fall is recorded

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150), repair round 2, branch `eval02b-fix2`
- **Requirement ids:** none solely owned; contributes to REQ-P2-EVAL-0002, REQ-P2-EVAL-0004, REQ-P2-REFINE-0002, REQ-P2-EPI-0006
- **Spec:** E201 `EvaluationComparison`, `ReviewInput`, `StrataPolicy`, `MinimumSamplePolicy`, SP-AUTHOR, SP-CLAIM; 11 §3-§4; 17 §5; G4 §8
- **Amends:** ADR-261 §1 (groups), §4 (investigations), §6 (standing), §7 (the state recorded); ADR-230 (the frame half of SP-AUTHOR)

## Context

The re-review of round 1 found two MAJOR defects. After a lock, an invalidation or a revised record, an
investigation could take no further version, so contrary evidence was shut out. And two rows linked only
through an exposed row, or through a row in another stratum, still counted as two independent groups. It
also found six MINOR ones. Neither MAJOR is reachable as shipped.

## Decision

### 1. What an investigation holds stays; only what a version adds is resolved

A reference the head holds, at that exact version, was resolved when it was recorded. It is kept as it is
and its owner is not asked again. Evidence for and against is one pool, so a held finding is not new as a
contrary one. Every other reference must be its owner's current record. An earlier version of an arm's own
readout is 409 `basis_superseded` when it is new.

A version that only adds evidence judges nothing else. A version that decides is judged as things stand: the
arms, the rejected arm's own latest evidence, the next study, the adopted proposal. A held acceptance record
revised since does not block a decision; the read names it.

The read names each held reference that is no longer current:
`investigation_not_current:<investigation>:<member>:<superseded|absent|unknown>:<kind>:<id>@<version>`.

### 2. Groups are joined over the whole frame before anything is counted

`dependence_groups` joins every opportunity of the frame that shares the split's group key or a value of a
grouping dimension, directly or through others, whatever its role, exposure, stratum or disposition. A group
is untouched only when each of its study rows is `untouched_representative` and unexposed. A stratum counts
the untouched groups with a row in it. An opportunity the frame excluded has no study row: it links, but
neither spoils a group nor counts as evidence.

### 3. The other counts of independent groups

| count | same fault | what was done |
|---|---|---|
| a power plan's `n` (SP-AUTHOR) | yes: it counted split group keys | fixed in `study_frame` with the same grouping; same 422 `power_n_exceeds_independent_groups`; no recorded bytes change |
| `independent_group_count` of a study readout, its `minimum_independent_groups` check and its exact-binomial bound (EVAL02A `compute_metric`) | yes | **not fixed**: a fix changes the bytes a readout records (D-EVAL02B-6) |
| the lock's recount of that member (EVAL02C) | yes, by the same rule | not fixed: it must change with the readout (D-EVAL02B-6) |
| a frozen stratum's `count` and `state` | no: they count rows and say so (ADR-261 §1) | unchanged |

Example of what stays open: u1 and u2 share a source, the power plan claims one unit and the stratum needs
one. The readout still counts two groups and states a lower bound of 0.5. One unit gives 0.25. In the fixture
world an approval can rest on it.

### 4. A fall is recorded, and a new proposal is needed

This follows a lock's end (ADR-256 §7, ADR-257).

- The first judgement that finds a proposal `unsupported`, or its reviewer or a citation refused, records
  that code and its instant beside the review (`fallen`, `fallen_at`). It never stands again. The review
  itself does not change.
- An answer nobody had is no fall: an owner that fails, or no cost owner connected, is `unknown`.
- A judgement or a comparison dated before the proposal is `unknown`, and so is one dated before
  everything the reviewer authored. A recorded fall is served whatever the clock says, and
  the list names it even when nobody can judge the comparison.
- `superseded` needs no record, because evidence and locks never go back.
- After a fall the same reviewer may propose again on the same evidence. `propose` first judges their
  earlier proposal, so a fall nobody read is seen. A lapse that healed before anyone asked is not recorded.

### 5. A stated search is only continued

`contrary_search` must start with the head's exact text, then white space, then more. Anything else is 422
`contrary_search_overwritten`.

### 6. The write and the command

- Inside the write, with both registries held, a deciding version whose next study some run of the tenant
  binds is 409 `study_not_prospective`.
- A NUL or a lone surrogate in an investigation text or a proposal reason is 422.
- A command ID is taken together with the record. A failure before that, typed or not, burns none.
- **Limit kept:** `EvaluationDesigns.revision` counts every design write of the tenant, not only what a
  judgement read. An unrelated write during an act makes it 409 `evaluation_changed`, and one during each of
  a read's four tries makes the read 503. It fails safe. A durable store should compare the versions read
  (D-EVAL02B-1).

### 7. A minimum of zero

The packet's schemas allow a `minimum_count` of 0, so authoring keeps accepting it. A claim still needs at
least one untouched group in every required stratum, and the omission names the number needed.

## Consequences

- A read or an act can record that an earlier proposal fell, as a read can record a lock's end.
- A study protocol whose power `n` counted linked rows apart is now refused when it is authored. Protocols
  already recorded are not judged again.
- One assertion helper changed: `_count` in `test_independent_groups.py` uses the new grouping. Its tests
  keep their expected numbers.

## Alternatives considered

- *Letting an exposed row leave its group untouched*: the linked rows were looked at through it.
- *Refusing every protocol whose split keys are finer than its real groups*: descriptive studies are sound.
- *Judging a healed proposal afresh*: it would stand again silently, unlike a lock.
- *Refusing a minimum of zero when authored*: the packet allows it.

## Revisit trigger

The readout owner's decision on D-EVAL02B-6, a durable store, or an operator answer to D-EVAL02B-2 that
differs.
