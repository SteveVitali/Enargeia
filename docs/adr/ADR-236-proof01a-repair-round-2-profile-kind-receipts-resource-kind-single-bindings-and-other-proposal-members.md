# ADR-236: PROOF01A repair round 2: profile-kind receipts, the resource kind, single bindings and the other proposal members

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF01A (144), branch `proof01a-fix2` from 0a3d4e0d
- **Requirement ids:** REQ-NYCPERMIT-0001, -0003; REQ-P2-NYC-0002, -0003, -0005 (the per-ID table of
  repair round 1 in `docs/build/runs/PROOF01A.md` is unchanged)
- **Spec:** the PROOF01A packet (D203 `/x_profiles/0`-`4`, `/profile_cases`; prose §2); C202
  `AssertionProposalV2`; the focused re-review of PR #89 at 0a3d4e0d (READY WITH MINORS: MINOR-1..4,
  nits N3, N4 and the proposal members)
- **Amends:** ADR-235 §6 (receipts), §7 (the envelope) and §8 (occurrence identity), and ADR-234 §6
  (profile checks). Both stay as written; where they differ, this ADR wins.

## Context

The re-review found three residuals and three nits. A receipt of another version of the same
`SemanticMappingProfile`, or of any profile, passed as a guard receipt. `KeyQualification` accepted a
resource ref of any kind (an `OntologyType`) and a whitespace epoch. `profile_problems` accepted two
fields bound to one single-valued predicate, and a required predicate (`nyc:permit_bin`) left with no
field when `bin` was rebound to `nyc:permit_status`. The other `AssertionProposalV2` members of a
source-link proposal were checked by name only. Its MINOR-1 (audit F11, a NUL in an ONT-REG create
definition) predates PROOF01A, belongs to the FUND05 registry and is routed to the coordinator.

## Decision

1. **A profile never proves a guard.** `admission_outcome` refuses a receipt whose ref is of the
   profile's own kind, any version and any id (`receipt_is_a_profile`, after `receipt_is_the_profile`
   for the echoed ref). The packet pins no receipt kind per guard (D203 contracts, fixtures and prose
   name none; the execution journey's synthetic receipts name no guard), so every other kind is the
   owner's word: owners are trusted on it (D-PROOF01A-3 note).
2. **The qualified resource and epoch.** `KeyQualification.resource_ref` must be the cited form of
   an F1 `SourceResource` version: kind `F1.SourceResource`, schema
   `urn:enargeia:schema:F1:1.0.0#/$defs/SourceResource` (`RESOURCE_KIND`, `RESOURCE_SCHEMA`), the form
   the admission desk cites (`engine.admission.RESOURCE_KIND`/`RESOURCE_SCHEMA`; a test pins the two
   equal, so the layer gains no edge). Any other kind or schema is `qualification_resource_kind`. A
   whitespace-only epoch is `qualification_epoch_blank`.
3. **Single bindings and kept requirements.** `profile_problems(plan, rows, pointer, *, template)`
   takes the pinned plan of the same profile id (`template_profile_differs` otherwise). Two fields
   bound to one multiplicity-`one` predicate are `predicate_bound_twice` (at the later field). Every
   predicate a required field of the template binds must still be bound by a required field of the
   plan (`required_predicate_unbound:<predicate>`). `Workload.problems()` passes each pinned plan as
   its own template. The re-review's Q2 now reports both problems.
4. **The other proposal members.** When a source-link proposal carries `AssertionProposalV2` members
   besides `predicate`, `subject`, `value` and `object`, the proposal is validated by
   `engine.schemas.schema_validator()` against C202 `AssertionProposalV2`, and every issue inside one
   of those members is reported as `schema:<keyword>` at its instance path. Root `required` issues are
   not reported: the envelope is a partial proposal, and its four members are this owner's own checks.
5. **Nits recorded, not fixed.** A module id outside the NYC family may declare NYC type names (N3),
   and the family-check seam pins no owner for module ids, so a first registrant could take them (N4,
   loudly: `family_check_registered`). Both need an ownership authority over module ids and type names
   that no owner holds today; they are dated notes on D-PROOF01A-10.

## Consequences

- Every regression fails on 0a3d4e0d (16 of 16 on an archive copy given only the new names). Seven
  removal mutants, one per fix, are killed, and so are the re-reviewer's 21 and its 5 adapted ones.
- Changed existing test inputs (intent kept): the identity tests' `resource_ref` is now the cited F1
  form; `_codes` passes the pinned plan as the template. No pinned fixture, digest or oracle changed.
- Readings §§2-3 join D-PROOF01A-5.

## Alternatives considered

- Importing the resource kind from `engine.admission`: rejected; a layer edge for one constant. The
  pin test keeps the two equal.
- Treating every literal predicate of the occurrence type as required: rejected. BIS and PLUTO bind
  only some of them, so only the template's required fields state what a path needs.
- A per-guard receipt kind table: rejected. None is pinned, so it would be invented.

## Revisit trigger

A pinned receipt kind per guard; an ownership authority over module ids or type names; a connected
admission owner; or an operator reading of D-PROOF01A-5.
