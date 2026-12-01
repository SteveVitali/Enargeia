# ADR-111: OPS01 flagged test changes and review hardening of the current-control controller

- **Status:** Accepted
- **Date:** 2026-11-29
- **Ticket:** OPS01 (118)
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only)
- **Amends:** ADR-110 (adds to §§2, 6, 7 and 8; otherwise unchanged)

## Context

A fresh-context review of the ADR-110 change found nine issues. The full suite also showed two more
consumers of the changed `gate` signature and of the dumps-allowlist pin. ADR-110 is frozen once
committed, so this record carries the follow-up.

## Decision

1. **Existing assertions changed, intent kept (flagged):** `tests/engine/use_policy/test_gate.py::_gate`
    and `tests/engine/schemas/support.py` pass the evaluated audience to `gate`;
    `tests/engine/codec/test_digest_allowlist.py` pins six reviewed modules (adds
    `engine/current_control/request.py`); `tests/engine/execution/test_disabled_kernel.py` permits
    exactly one importer of `engine.execution`, the disabled controller, and refuses any production
    importer of the controller.
2. **Review hardening.** A fenced intent never counts as settled (lost context ⇒ reset-only); the
    frontier id carries the reading session's opening token; the gate uses
    `pg_try_advisory_xact_lock_shared` and denies rather than waiting behind recovery; a failed
    session open releases what it took; `execution._require_control` locks the scope row before
    asking the witness (no FOR SHARE → FOR UPDATE upgrade). Residual: nothing checks that a
    `ReleaseGate` shares its consumer's connection and scope; composed handlers own that binding.

## Consequences

Fenced scopes keep the deployment reset-only until RB7 readmission (D-OPS01-2). A recovery that
holds the exclusive lock makes releases deny immediately instead of queueing.

## Alternatives

Counting a fenced intent as settled was rejected, because it reads lost context as reconciled.
Waiting on the deployment lock with a timeout was rejected, because denial is simpler and always
fails closed.

## Revisit trigger

Composed handlers bind a `ReleaseGate` to their own connection and scope.
