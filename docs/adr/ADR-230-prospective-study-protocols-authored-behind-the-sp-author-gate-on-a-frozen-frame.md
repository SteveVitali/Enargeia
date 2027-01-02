# ADR-230: Prospective study protocols authored behind the SP-AUTHOR gate on a frozen frame

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01B (143), branch `eval01b-work` from 7d7a620b (the EVAL01A tip plus the dispatch note)
- **Requirement ids:** none (contributor only; the ticket owns no requirement id)
- **Spec:** the EVAL01B packet (deliverables 1 and 2); E201 `StudyProtocolV1` and its
  `x-study-protocol` / `x-study-enforcement` (SP-AUTHOR); `E201-study-fixtures.json` (two studies,
  four roles, relational negative cases); ADR-225..227 (the evaluation design owner it extends)
- **Extends:** ADR-225 §1 (the one evaluation design registry) and §9 (direct HTTP)

## Context

EVAL01B adds the prospective study protocol: exact analytic roles independent of the physical
split, probability, census and purposive weights, dependence and exposure cutoffs, and the
inference, power, multiplicity and stopping methods. It must configure no budget or threshold by
default: a null stays a draft and disables the dependent act. E201 makes `StudyProtocolV1` a closed
authoring kind on the generic `e201_authoring_create` / `e201_authoring_read`, and SP-AUTHOR (422)
names five rules: `closed_schema`, `weight_design_consistency`, `unique_complete_opportunity_rows`,
`role_partition_group_consistency` and `typed_estimand_interval_alpha_stopping_power_consistency`.
SP-RUN, SP-LOCK, SP-CLAIM and SP-READ belong to the run, lock, claim and readout owners (EVAL02A,
EVAL02C). The paths correction says to extend `engine.evaluation_design` and its workbench owner,
never a second registry.

## Decision

1. **One registry, one more kind.** `StudyProtocolV1` (`PROTOCOL_KIND`) is recorded by
   `EvaluationDesigns.author` (same `expected_previous` CAS, digests, history and tenancy as the
   six authored kinds). It goes through its own path, `_author_protocol`. The closed decoder
   `study_documents.decode_study_protocol` keeps every number exact (`Decimal`/`int`, never a
   float) and asserts `format: date-time` (an RFC 3339 instant with an offset), which the validator
   only annotates. The workbench owner installs it with `with_kind` beside the six kinds
   (`OWNED_AUTHORING_KINDS`). The permissions already exist (`engine.evaluation.create` / `.read`).
2. **Body rules (`study_methods.method_problems`).** These are pure and run before the lock. The
   first violation is refused 422 at its pointer. All comparisons are exact (`Fraction`).
   - Designs: a census uses complete enumeration and unit weights and never claims a sampled
     population. A probability sample uses an independent-Bernoulli or stratified-cluster
     selection with inverse-probability weights. A purposive challenge is its own design and its
     only role, and is descriptive only.
   - Rows: unique IDs, a known design, a role in that design. Census rows have pi = 1. A sampled row
     has weight × pi exactly 1. A challenge row has neither pi nor weight.
   - Groups: no protected group (dependence, copy, entity, revision or correction) spans two roles
     or two physical partitions.
   - Estimands: each names the protocol's frame, its design, a role in it and a design-matched
     estimator. It reads exactly its role's rows in its design, so a challenge row never enters an
     untouched estimate. Every estimand has an interval plan.
   - Intervals: the variance basis matches the method. Descriptive plans and finite-census bounds
     carry no confidence, alpha or tail. Inferential alpha is exactly 1 − confidence. An exact
     binomial interval needs binary outcomes, an independent-Bernoulli sample, a ratio estimator,
     equal weights and cited independence evidence. A grouped bootstrap needs a probability design.
   - Multiplicity: under fixed Bonferroni every inferential estimand has exactly one allocation per
     final-inference look. A harm-only look spends no alpha. Each share is at most family/count,
     the sum at most the family alpha, and the plan's alpha equals its allocation. Under no
     inferential claim there are no allocations, no family alpha and no inferential plan.
   - Stopping: each look has its mode's basis, the looks strictly increase and stay within the
     planned units or end time and after the freeze, and a cash cap needs a currency.
   - Power: an exact-binomial plan's estimand meets the binomial assumptions. Its alpha is the
     allocated alpha and its difference is |alternative − null|. n is at most the estimand's
     distinct dependence groups and the planned units. The region is the contiguous tail in the
     alternative's direction. Both sums are recomputed exactly (`tail_probability`): type I ≤ alpha,
     power ≥ target, and each declared achieved value agrees with the recomputed one to half a unit
     in its last written digit. A binary float counts by its shortest form. Plans past
     `EXACT_POWER_BITS` (n·log2 denominator > 2²²) are refused as a work bound, not a method limit.
   - Time and candidates: candidate selection is not after the freeze. A first outcome exposure
     comes after the freeze and the selection. Expiry is after the freeze. A retrospective
     protocol makes no inferential claim. Candidate refs are exact and named once.
   - The freeze is not after the server's now (`frozen_at_in_future`).
3. **The frame join (`study_frame.frame_problems`).** This runs under the lock, after the exact
   frozen frame resolves. An unknown or inexact frame ref is the safe 404 `frame_unresolved`, and a
   draft frame is `frame_not_frozen`. The protocol names the frame's own manifest, split policy,
   frozen rubric and exclusion rule set. Its rows are exactly the frozen frame's opportunities,
   included and excluded alike. Each row's partition and dependence group are its split
   assignment's partition and group key. Its stratum is a frame strata cell that the manifest
   opportunity matches. The fixture's frame, split and manifest refs are design stand-ins. Tests
   rebind them to a real frozen frame built from the fixture's own opportunities, split assignments
   and one stratum `S`, and keep the candidate arm refs as cited (not resolved: SP-RUN's).
4. **Drafts, never defaults (deliverable 2).** `protocol_blockers` names each `undefined:` stopping
   cap, count or end and each bootstrap seed or resample count. It also names an untouched row that
   is exposed or carries exposure evidence (`untouched_exposed`) or has unknown exposure
   (`untouched_exposure_unknown`); the row is never relabeled. A protocol with a blocker is
   recorded as a `draft` (else `proposed`) and its read names the blockers as omissions.
   `EvaluationDesigns.runnable_protocol(realm, ref, tenant_id=)` is the protocol's own part of
   SP-RUN for EVAL02A: an inexact ref is absent (404), and a blocker is a conflict (409)
   `protocol_blocked:<reason>` at its pointer. `study_protocol` resolves an exact version for the
   lock and readout owners. Neither changes anything.
5. **Evidence is never dropped.** Every evidence item the protocol cites (opportunity evidence,
   exposure provenance, interval independence evidence, power development and independence
   evidence) must be readable by its author. Otherwise the save is 422 `evidence_inaccessible`, and
   an unknown answer is 503. The authoring read keeps every ref in the body and names each item the
   reader cannot read now (`evidence_inaccessible:<pointer>`, `evidence_access_unknown:<pointer>`).
6. **Readings (provisional, D-EVAL01B-3).**
   - (a) `owner_id` is a declared label, not an identity. Independence is the security authority's,
     and author IDs are pseudonymized on read.
   - (b) A decode failure is 422, as SP-AUTHOR lists `closed_schema` (the generic errors table's
     "shape 400" is read as the transport's malformed body).
   - (c) The exact-binomial reading of 2(4): a one-sided single-rate test of unweighted independent
     binary units, and "independent units" counted as distinct dependence groups.
   - (d) Declared achieved power and type I error agree at their written precision.
   - (e) Stale `expected_previous` is 409, as for the six kinds (ADR-225). The If-Match admission
     stays the shared 412.
7. **No inference, no panel, no grant.** No readout or interval is computed here (EVAL02A's). No
   mounted panel: the bundle has about 6 bytes left (F-054), so AC1's UI and AC3 are D-EVAL01B-1.
   No durable store (D-EVAL01A-1, extended) and no grant (F-018).

## Consequences

- The fixture's two studies are recorded exactly through the library, with exact decimals and
  round-trip digests. The shared transport refuses its non-binary decimals (0.1, 0.05, 0.95:
  D-SEM03A-5), so over HTTP the same protocol travels with binary-exact numbers (0.125, 0.25, 0.75).
  A library-recorded 0.1 is read as the shared 503 `dependency_unavailable` (guard
  `exact_number_unservable`), never as a different float.
- EVAL02A consumes `runnable_protocol` / `study_protocol`. It never re-implements the body rules,
  and it owns the rest of SP-RUN (charter, run and candidate equality, current exposure and cutoffs,
  budget and admission).
- Ten seeded mutants (each decisive rule removed) are killed by the new tests (run ledger).

## Alternatives considered

- **A separate study registry or package.** Refused by the paths correction and ADR-225 §1 (one
  registry per design record family).
- **Defaulting a missing cap, seed or count** (for example the fixture's 1000 resamples). Refused
  by deliverable 2: a null is a draft.
- **Floating-point power checks with a tolerance.** Refused: an exact recomputation is possible,
  and a tolerance would be an invented threshold.

## Revisit trigger

- The operator rules on any reading in §6 (D-EVAL01B-3).
- EVAL02A lands SP-RUN and needs more of the protocol's state than `runnable_protocol` gives.
- The shared transport carries exact decimals (D-SEM03A-5 closed).
- A durable evaluation design store lands (D-EVAL01A-1).
