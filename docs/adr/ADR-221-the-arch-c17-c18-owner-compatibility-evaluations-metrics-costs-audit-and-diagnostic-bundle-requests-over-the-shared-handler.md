# ADR-221: The ARCH-C17/C18 owner: compatibility evaluations, metrics, costs, audit and diagnostic-bundle requests over the shared handler

- **Status:** Proposed
- **Date:** 2026-12-28
- **Ticket:** OPS04 (141), continuation branch `ops04-cont1`
- **Requirement ids:** REQ-OPS-0002 (AC-UI legs), REQ-JOB-0002 (costs and audit read)
- **Spec:** ticket 141 AC-UI; E201 `arch_c17_1..4`, `arch_c18_1..6` (wire `Wire_arch_c17_*`, `Wire_arch_c18_*`,
  `CompatibilityEvaluationDraft`, `DiagnosticBundleDraft`, `CompatibilityInspection`, `AuditInspection`);
  G5 `MetricObservation` and the 30-day diagnostics maximum; ADR-104 (the shared protocol); F-054

## Context

The ten ARCH-C17/C18 operations had no owner, so the capability catalog named routes that served
nothing. The shell bundle has about 6 bytes of transfer headroom (F-054), so a new panel does not fit.

## Decision

1. `engine.workbench.qualification.QualificationOwner` (purpose `operations qualification`) installs
   `arch_c17_4` and `arch_c18_6` with `CommandRegistry.with_handler` and serves the eight reads through
   `views/qualification.py` and `serve_owned`; routes `routes.QUALIFICATION_ROUTES` (the POST
   `/v1/engine/compatibility/evaluations` is listed before `{id}`). `Runtime.qualification` is `None`
   in the shipped runtime, so every route is a typed 503 and `installed()` is false for both commands.
2. `arch_c17_4` records a closed `CompatibilityEvaluationDraft` (`activation_allowed` must be `false`)
   as a version of its named evaluation, compare-and-set on `expected_previous` (409 on a stale head
   or a repeated version). Recording runs and activates nothing. The inspection reads each case's
   state from the `CaseResults` seam (`unexecuted` without a result; a raising or out-of-shape answer
   is `unknown`); a feature is eligible only when there is at least one case and every case passes.
   Each item embeds the caller's own retained `Operation` receipt; a record whose receipt the caller
   cannot see is omitted (`receipt_unavailable`, partial).
3. `arch_c18_6` records a closed `DiagnosticBundleDraft`: secrets and source payloads are the constant
   `false`, `from < until`, retention at most 30 days (422 `invalid_semantics`). It assembles nothing
   (D-OPS04-7).
4. Metrics, costs and audit come only from the `OperationalSources` seam: metrics through the closed G5
   check (`inventory.metric_observation`, made public from the inventory owner, unchanged), cost
   readouts and audit entries by their exact member sets; a missing source is 503
   `dependency_unavailable`, a lost, raising or out-of-shape answer 503 `current_authority_unknown`.
   Audit actors are pseudonymized (`actor_display`) and say so (`actor_pseudonymized`).
5. Records are the creating tenant's (another tenant gets 404 and its own heads); in process.
6. No panel: AC-UI is proved over direct HTTP; the mounted leg is D-OPS04-8.

## Consequences

The catalog's ARCH-C17/C18 entries now have a real owner and typed refusals. Nothing is connected:
the sources, the durable store and grants are D-OPS04-9.

## Alternatives considered

A minimal panel (does not fit F-054's budget). Serving placeholder metrics (refused: unknown is never
a value).

## Revisit trigger

Bundle headroom (D-DISC03A-6/F-054), a connected metrics, cost or audit owner, or a durable store.
