# ADR-260: Method comparison routes and one list window

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150)
- **Requirement ids:** contributes to REQ-P2-ADMIN-0013, REQ-P2-EVAL-0002, REQ-P2-EVAL-0004
- **Spec:** E201 `e201_comparison_inspect`, `c201_ui18_2`, `c201_ui18_4`; F-054; F-018

## Context

Three operations had no handler. The shell bundle has no room for a panel (F-054), so the workbench part
is the routed HTTP owner.

## Decision

1. `engine.workbench.method_comparison` (purpose `method comparison`) is the sole owner of the three
   operations: GET `/v1/engine/baseline-comparisons` and `/{id}`, and POST
   `/v1/engine/promotion-proposals`. The proposal goes through the shared command protocol
   (admission, idempotency, scope, epoch, original budget root). It is admitted against the collection,
   which has no head. An exhausted root is refused (429).
2. `Runtime.method_comparison` is `None` as shipped: every route is a typed 503. No grant is added.
3. Another tenant's comparison is 404, and a scope without a tenant is 403
   `platform_scope_required`.
4. A list row that cannot be judged or served is named (`comparison_unknown:`,
   `comparison_unservable:`, or `arms_not_same_frame:`) and the rest is served. Runs with no comparison yet are named too.
5. The inspection names every recorded proposal with its standing, every investigation, the remaining
   obligations and, for an unresolved method with none, `investigation_unrecorded`. Negative results
   stay visible.
6. An untyped failure that recorded nothing is a typed 503 and releases the command's key. One after the
   proposal was recorded stays an unknown outcome until it is looked up.
7. `engine.workbench.resources.page_window` is the one list window; the evaluation run owner uses it
   too. That owner's refusal, tenant and review-body helpers are now public names of its package.
8. Investigations have no contract operation, so there is no route for recording one (D-EVAL02B-4).

## Consequences

The panel and staging proof are owed (D-EVAL02B-4). The list judges each row and is linear in the
tenant's completed runs.

## Alternatives considered

- *A new route for investigations*: no contract operation exists, and the packet closes the set.
- *Failing the list on one bad row*: one bad row would hide every other result.

## Revisit trigger

Bundle room for a panel, or a contract operation for investigations.
