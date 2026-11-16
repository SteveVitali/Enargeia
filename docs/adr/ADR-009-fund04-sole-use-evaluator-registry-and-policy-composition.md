# ADR-009: FUND04 sole UseEvaluation evaluator, versioned policy registry and all-input composition

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND04
- **Requirement ids:** REQ-POL-0001, REQ-POL-0003, REQ-POL-0004, REQ-POL-0009
- **Spec:** F1 §§2-8 and P01 contract (type system, semantic invariants, unresolved uses, use
  decisions); F6 §§2-3 and P01 contract (operation bridge, semantic invariants); F2
  `PolicyBinding`; F3 `PolicyGateFailure` (packet `docs/build/planning/v09/packets/FUND04/`)

## Context

FUND04 is the sole F1 actor/resource/field/act/purpose/channel UseEvaluation evaluator and the
F6 all-input policy composition. Consumers (DISC01, DISC03, SEM04, RES04, DATA05, OPS01, OPS03,
ADMIN01) must reuse it. The canonical sources fix the record schemas, the evaluation order and
the invariants, but leave several executable readings open: which of the 13 permission
dimensions each act needs, how U01-U06 guard acts, how restricted purposes are recognized, who
may perform each lifecycle transition, and how delegation is represented (F1 has no delegation
record). There is no JSON Schema dependency in the build, no registered digest profile for F1
evaluation evidence, and no writer path for tenantless rows (D-FUND03-4).

## Decision

1. **Exact schemas, closed validator.** `engine/foundation/fund04/schemas.json` is a lossless
   extraction of the named selectors of the F1/F2/F3/F6 P01 contracts; each source file's
   SHA-256 equals the J1 `schema_catalog` digest for its owner, and a test re-extracts every
   selector. `schemas.py` implements exactly the keywords those schemas use and refuses any
   other keyword. Every record FUND04 emits (UseEvaluation, PolicyBinding, PolicyGateFailure,
   F6 ArtifactRef) is validated against its exact definition; every F1 record it accepts is
   validated before the F1 semantic invariants are checked.
2. **Declared readings (catalog).** `ACT_DIMENSIONS` names the mandatory dimensions per act;
   any non-value dependency role adds `derivative_events_aggregates`; personal data or a
   restricted purpose class adds `contact_personal`. Only mandatory dimensions are consulted
   (an unknown unrelated dimension does not block); a mandatory `withheld`/`unknown`/
   `not_applicable` denies; `conditional` needs every condition satisfied *with evidence*.
   `UNRESOLVED_USES` copies U01-U06 exactly and adds the guarded acts/channels read from each
   "before" clause; a decision that lists a U-id cannot permit a guarded act. Purpose classes
   (`general`, `contact_enrichment`, `eligibility`, `campaign`) are recorded with each decision
   and must equal the request's; a restricted class is never covered by a general decision.
   M01-M16 are kept as documentary history and never consulted.
3. **Lifecycle and delegation authority.** Roles are supplied appointments, never inferred
   (the default registry records nothing). Forward transitions follow F1 §5 with exact roles;
   qualification needs a distinct appointed independent reviewer; activation needs a current
   effective decision naming the resource; any worker may quarantine; suspension needs an
   operator or policy evaluator; retirement is final for the version; resume goes only to a
   supported prior stage. Delegation is a FUND04 internal versioned record (not an F1 type):
   prospective, finite, with rationale; `accountable_operator` and `independent_reviewer` are
   not delegable; a delegate cannot re-delegate; delegated decision recording is limited to the
   delegated acts/purposes and internal channels; an agent cannot promote a source it proposed.
4. **Append-only registry.** Every record version is immutable; a new decision version must
   supersede the current one; decisions are prospective (`valid_from >=` recording time,
   `assessed_at <=` it); expiry never renews, deletes or creates a record; every write advances
   the policy epoch. Holds restrict immediately; a protected hold cannot be released by policy
   authority. The registry is in-process (fixture-level authority) — durable persistence is
   D-FUND04-2.
5. **Absent authority is the exact F3 failure.** Evaluation returns `PolicyGateFailure` (all
   payload/count/snapshot/binding fields null, `execution_eligible=false`) when the OPS01
   witness is unavailable (`current_epoch_unavailable`; the shipped FUND03 witness always is),
   the policy source is unreadable (`policy_service_unavailable`) or there is no lineage to
   evaluate (`evaluation_unavailable`). At a gate, a missing, unsealed, stale-epoch, expired or
   other-act evaluation is `evaluation_unavailable`; an unknown current epoch is
   `current_epoch_unavailable`. A real `deny`/`needs_review` binds (recordable) but never
   executes; its `valid_until` equals `evaluated_at` (it is not a cached grant).
6. **All-input composition.** Every contributing input (all F6 dependency roles) is checked
   against its own exact-tuple decisions, lifecycle, holds, field policies and exceptions;
   inputs outside the lineage are never consulted. Any deny denies; otherwise a conflict between
   exactly matching current decisions, an open exception or incomplete lineage needs review;
   only then permit. A value-only input's optional field may be omitted (unlisted, excluded,
   internal-only, personal without contact permission, other tenant, excluded purpose); a
   required field or any non-value influence that is restricted denies. Notices of every
   permitted contributing field combine; validity is the earliest decision, dimension,
   delegation or entitlement boundary.
7. **Upstream-bounded entitlements.** A customer entitlement must be supported, tuple by tuple
   and in time, by a current permitting decision; the registry refuses any excess, and the
   evaluator requires both a current entitlement and a permitting decision for customer channels.
8. **No invented digest.** `PolicyBinding.evaluation_evidence_sha256` is `null`: no registered
   digest profile covers F1 evaluation evidence. The evidence locator is caller-supplied.

## Consequences

- One evaluator, one registry; consumers adapt through `gate` and `release_policy` (FUND03
  `ReleaseRequest.current_policy`). Nothing permits in production until OPS01 ships a witness.
- The declared readings in (2) and (3) are FUND04's, not canonical text; D-FUND04-5 asks the
  operator to confirm or amend them before the first operational mount.
- Conflict detection is conservative: an expired or overdue decision that matches the same
  tuple as a current permitting one still makes the result `needs_review` until a superseding
  record resolves it.
- Durable storage, composed handlers, staging/live/human layers and customer delivery legs are
  deferred (D-FUND04-1..4).

## Alternatives considered

- *Add a JSON Schema library*: a new dependency for a fixed, small keyword set; a library that
  silently ignores unsupported keywords would weaken exactness. Rejected.
- *Purpose class inferred from the purpose string*: unreliable and evadable; recording the class
  with the decision makes the separate policy explicit. Rejected.
- *Require every one of the 13 dimensions to be allowed*: contradicts "unknown unrelated
  dimensions do not block independently allowed acts". Rejected.
- *Persist into `g2_contract.validated_record` now*: tenantless policy rows have no writer path
  (D-FUND03-4) and the persisting owner is OPS03. Rejected for this ticket.

## Revisit trigger

OPS01 ships the current-control witness; OPS03 persists policy/retention records; the operator
rules on D-FUND04-5 or D-FUND03-4; a canonical amendment publishes an act-to-dimension mapping,
a delegation record or a digest profile for evaluation evidence.
