# ADR-010: FUND04 independent-review hardening (amends ADR-009)

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND04
- **Requirement ids:** REQ-POL-0001, REQ-POL-0003, REQ-POL-0004, REQ-POL-0009
- **Spec:** F1 §§3, 5 (evaluation order, lifecycle and exception authority); F6 §2 step 6 (gate recheck)

## Context

The independent security review of FUND04 (fresh context, Claude Opus 5.5, high effort) found
six major and ten minor/nit defects in the code ADR-009 describes. ADR-009 is immutable once
committed, so this record states the corrected decisions. Where they conflict, this ADR governs.

## Decision

1. **Lifecycle stage gates acts (it never grants).** FUND04 reads F1 §5 as follows. Document
   access needs `provenance_checked` or later. Other finite internal acts need `rights_reviewed`
   or later. Recurring or operational acts (`acquire_recurring`, serve/download/embed/resell,
   tenant import, external processing, notices, public release) and every sharing channel need
   `active`, which only the accountable operator reaches with a current effective decision.
   Quarantined, suspended and retired resources still deny everything. Before this fix, a
   `discovered` source could be served (finding 2). This reading joins D-FUND04-5.
2. **No self-admission, appointment-only writes.** An agent-role appointee, or any actor acting
   under a delegation, cannot record a decision or field policy on a resource it proposed
   (finding 1). ADR-009 §3 claimed this held, but only transitions enforced it. Field policies and
   exception closures need an appointment; a delegation does not suffice (finding 7). A decision's
   named accountable operator must be an appointed accountable operator, and an unknown reviewer is
   a material unknown that denies (finding 11).
3. **The gate reads current state itself.** `gate` takes the `PolicySource` and the OPS01
   `CurrentControl` witness, rechecks the witness and reads the epoch from the policy source. It
   no longer accepts a caller-supplied epoch (finding 4). `executable` is derived from the sealed
   record.
4. **Records are deeply read-only, and seals are bound to content.** Every parsed F1 record and
   every emitted record is a deep frozen copy (mappingproxy/tuple); `to_json()` returns a plain
   copy. A seal is a weak registry entry holding the canonical engine-cjson/1 bytes. An object is
   sealed only if it is the exact object produced, its record still has those bytes, and its typed
   fields agree with the record. A copy, a rewritten field or a forged instance is unsealed
   (findings 3 and 13).
5. **Every consulted boundary bounds validity.** This includes the contact dimension that admits
   an optional personal field (finding 5) and the request's own window. A request evaluated
   outside its window denies with `request_window` (finding 8).
6. **Explicit prohibitions bind on every dimension.** A `blocked_act` equal to the act denies,
   even on a dimension that is not mandatory for that act. Every listed condition must be
   satisfied with evidence, whatever the dimension's status (findings 6 and 9). An unknown
   *status* on an unrelated dimension still does not block.
7. **Exceptions and clocks.** A later exception version keeps the exact scope and must change
   state; it closes only through resolved/rejected/expired (finding 10). A resource's first
   transition cannot predate the recording of the resource (finding 12). A `-00:00` offset is
   rejected as not being an actual UTC time (finding 14).

## Consequences

- More acts deny until a resource is activated, so consumers must walk the lifecycle.
  Activation remains an accountable-operator act that needs a current effective decision.
- Gate callers pass the policy source and witness, not an epoch. With the shipped
  `UNAVAILABLE_UNTIL_OPS01` witness, every gate is a PolicyGateFailure.
- Request actors and registry writers are still caller-asserted strings. Binding them to
  authenticated FUND03 principals happens at the mount (D-FUND04-4).

## Alternatives considered

- *Refuse to delegate decision-recording roles to agents at all*: rejected. F1 explicitly allows
  "a source assessor agent acting within delegated ordinary research authority". The
  proposer rule blocks the self-admission that F1 forbids.
- *Ignore `blocked_act` on non-mandatory dimensions*: rejected. That was ADR-009's choice, but
  an explicit narrower prohibition is F1 order step 4, not an unknown unrelated dimension.

## Revisit trigger

The operator rules on D-FUND04-5, including the lifecycle-to-act reading. OPS01 replaces the
witness; OPS03 persists the registry; a mounted API binds actors to authenticated principals.
