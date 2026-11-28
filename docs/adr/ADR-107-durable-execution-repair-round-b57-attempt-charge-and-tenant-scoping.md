# ADR-107: Durable-execution repair round: the B57 G4 amendment, the attempt charge, holds and tenant scoping

- **Status:** Accepted
- **Date:** 2026-11-28
- **Ticket:** FUND06 (repair round)
- **Requirement ids:** none owned (contributor only)
- **Supersedes in part:** ADR-106 §1 (adds a reason), §6(a) (one transition dropped, the table's provenance), §7 (seam signature), §8 (identifier namespacing). ADR-106 is otherwise unchanged and stays as written.
- **Spec:** docs/tickets/117_FUND06__durable-execution-and-root-budget-kernel.md; G4 production jobs sections 3-4 (packet prose.md) and `docs/design/G4_artifacts/P01_contract.json`; LEDGER GATE DECISIONS B57

## Context

The coordinator's contract review and adversarial audit of FUND06 at 02c81311 found five majors
(an attempt charge could be refunded, so a root attempt limit of 1 survived 20 cycles; a completed
effect labelled `unknown_effect` reached a reconciliation hold after its reservation was settled,
leaving it unresolvable; promotion cleared the admitted `not_before`; a zero-charge reconciliation
lookup was unbounded, G4-JOB-27; and the three transitions ADR-106 §6(a) added were a spec change)
plus minors and nits. The operator decided B57: approve (a) `reconciliation_hold → dead_letter`
and (b) `reconciliation_hold → cancelled` as a G4 amendment; drop (c) `cancel_requested →
succeeded`. The state is the packet's `reconciliation_hold` (ADR-106 §6 also called it
"held_for_reconciliation").

## Decision

1. **Transition table (B57).** `TRANSITIONS = SECTION_3_TRANSITIONS | B57_AMENDMENT`: the G4
   section 3 table plus exactly (a) and (b). There is no `cancel_requested → succeeded`. A stopped
   attempt that reports a completed effect goes `cancel_requested → reconciliation_hold` with its
   whole reservation kept unknown, and only `reconcile(finding="completed")`, which needs current
   control, moves it to `succeeded`; under `CONTROL_UNAVAILABLE` there is no success path. The
   vocabulary says the table is the contract value plus the B57 amendment.
2. **Attempts are charged at dispatch.** Settling a reservation always spends its reserved
   attempts, whatever usage the outcome reports (the other dimensions spend the reported actual,
   never more than reserved). `claim` reserves exactly one attempt. No settle refunds an attempt.
3. **Contradictory outcomes are refused, and holds keep their reservation unknown.** A completed
   effect (`committed`, `observed_complete`) never carries a failure class, and `unknown_effect`
   belongs only to `handoff_unknown`; `decide` checks this first. `finish` decides before it
   settles and settles as `handoff_unknown` whenever the decision is a hold, so every held
   attempt's reservation is in `unknown_reservations` (`reconcile` checks it, else
   `reservation_missing`).
4. **Due times survive transitions.** `_set_state` keeps the stored `next_attempt_at` unless a
   new one is given, so `waiting → ready` keeps the admitted `not_before` and a retry keeps its
   jittered due time.
5. **Lookups are finite.** Each reconciliation lookup charges at least one `requests` unit;
   `Usage.of()` is refused. Lookup identifiers are not deduplicated: a repeated `lookup_id` is a
   new lookup and is charged again (a reserve-and-settle charge leaves no outstanding id to
   collide with). Attempt identifiers stay never-reused (their claim document).
6. **Root ledger admission is one rule.** `RootLedger` gains `opened_at` (the root's admission,
   the `G4.Limits` document's database `created_at`). A reservation is admitted only before
   `expires_at`, before `opened_at + wall_seconds` (clamped to `expires_at`), while fewer than
   100 reservations are outstanding (unknown ⊆ outstanding, so `unknown_reservations` never
   exceeds G4's `maxItems` 100) and within every dimension and cash. `state()` answers
   `admitted` exactly when the minimum next reservation (one attempt) would be admitted now,
   with unresolved reservations still counted.
7. **Budget-root seam.** `root_budget_state(conn, ledger_id, context)` returns
   `admitted`/`exhausted`/`absent`, or `None` when current control is unavailable: the same shape
   as ADMIN01B's `CommandProvider.budget_root` (`None` → 503). It reads the ledger without a row
   lock. The tenant comes from the context (supersedes ADR-106 §7's separate argument).
8. **Who acts.** `CurrentContext` carries `tenant_id` (1-256 characters) and asks the witness
   about it. Every operation, restrictive ones included (`cancel`, `complete_cancellation`,
   `reclaim` now take the context), reads jobs only of the context's scope and tenant; another
   tenant's job, cancellation scope, parent or root gets the same answer as a missing one
   (`job_missing`, `cancellation_missing`, `child_mismatch`, `absent`). The same-key lookup and
   the dependency existence check are scoped by scope and tenant. A root opens a new
   cancellation scope (`cancellation_exists` otherwise); a child's parent is checked by scope and
   tenant before any lock or insert. Which principals may call the restrictive operations is the
   operational owner's (D-FUND06-1 note).
9. **Identifiers.** Derived references are `scoped_ref(kind, *parts)` = `<kind>:` + SHA-256 of
   the canonical JSON array of the parts: injective (distinct tuples, such as `a:b`+`c` and
   `a`+`b:c`, never share one) and 72 characters, inside G4's 256-character reference fields.
   Attempt reservations are `scoped_ref("attempt", job, attempt)`, attempt documents
   `<that>#claim|outcome|reclaimed`, child charges `scoped_ref("child", job)`, lookups
   `scoped_ref("lookup", job, lookup)` (supersedes ADR-106 §8's `<job>/<attempt>` and
   `attempt:<job>:<attempt>#…`). Caller identifiers (`attempt_id`, `lookup_id`, `authority_ref`,
   cancellation scope and ledger ids, `result_ref`) are 1-256 characters (`invalid_identifier`),
   and `AttemptOutcome` holds only G4 Attempt enum values.
10. **G4 documents are not schema-validated before insert.** The G4 design schema is not in the
    one schema registry (`engine.schemas`, whose inventory and pins belong to its own rows), and
    a second validator is forbidden. The kernel builds every document from validated typed
    values and bounds; registering G4 and validating before insert is D-FUND06-8.
11. **Failure classes.** `access` suspends (G4 section 3 "current policy/access denial"), as
    `policy` does; `payload` stays quarantined with the representation, semantic and
    completeness classes. A Retry-After that is not a finite non-negative number is refused
    (`invalid_outcome`); one past the deadline, of any size, is a dead letter (no
    `OverflowError`); the jitter draw is clamped into `[0, high]` (NaN waits `high`).
12. **Connection alias.** `transactions.Connection` stays a local name for the psycopg type
    (ADR-106 §1): the execution layer may not import the database layer, and the database
    package root exports no alias; a shared alias would need a new public name in a lower layer
    for one type annotation.
13. **Proposed limits.** `PROPOSED_LIMITS` carries every G4 `/proposed_limits` entry (the agent
    limits, `production_model_calls` and the `cash_cap` rule) except the status note.

### Changed assertions (intent kept)

- `test_each_failure_class_has_its_contract_outcome`: `access` → `suspended` (was
  `quarantined`); the `unknown-class` case is `handoff_unknown` + `unknown_effect` (the old
  `known_no_effect` + `unknown_effect` is now refused, `test_unknown_effect_belongs_only_to_an_unknown_handoff`).
- `test_a_stopped_attempt_that_completed_is_a_success` is replaced by
  `test_a_stopped_attempt_that_completed_succeeds_only_through_an_authorized_lookup` (B57).
- `test_no_unavailable_context_admits_or_claims`: the budget-root answer under an unavailable
  context is `None`, not a raised refusal.
- `test_tenantless_and_cross_tenant_admission_is_refused`: the other-tenant child is admitted
  with a `t2` context (the refusal is still `child_mismatch`).
- Reservation and document identifiers in the database tests are `scoped_ref` values.

## Consequences

- The kernel's attempt limit holds against zero-usage reports; holds are always resolvable;
  no transition makes a job due early; lookups are finite; the budget-root answer matches the
  command seam.
- Residuals, recorded for the operational owner: job, ledger and cancellation-scope ids are
  global primary keys, so inserting a colliding id is refused (an existence signal); OPS02 mints
  them opaque. Lease keys and effect keys of tenant jobs should be tenant-qualified by their
  deriver (a shared `(scope, lease_key)` is one exclusion domain; G2 `staging_bundle` is unique
  by `(scope_id, effect_key)`).
- The PostgreSQL legs of these repairs were written and are run by hosted CI; local Docker was
  unresponsive (F-045).

## Alternatives considered

- **Refuse a settle whose reported attempts differ from the reservation:** rejected; the
  attempt is not the worker's to report, and refusing would lose an observed failure.
- **Register G4 in `engine.schemas` here:** rejected; it changes the pinned 180-entry inventory
  and selection tables owned by their own rows and ADRs (D-FUND06-8).
- **A length-prefixed or escaped join for references:** rejected; `job_id` and `attempt_id` are
  each up to 256 characters, so any reversible join can exceed G4's 256-character reference.

## Revisit trigger

The G4 schema is registered (D-FUND06-8), OPS02 mounts the kernel (D-FUND06-1), or the operator
amends the G4 tables again.
