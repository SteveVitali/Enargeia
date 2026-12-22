# ADR-137: Catalog inventory and source group operations on the shared protocol

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01A (122)
- **Requirement ids:** REQ-P2-DISC-0001 (handler and mounted legs at fixture/engineered layers;
  staging-verified parity owed, D-DISC01A-2)
- **Spec:** docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md (AC-UI);
  E201 capabilities C201-UI01, C201-UI04; 10_admin_api.md §§3–7; ADR-104, ADR-123, ADR-124

## Context

DISC01A owns the thirteen C201-UI01/UI04 operations: three reads and three commands for catalog
objects (`/v1/engine/catalog/objects`, item, history; create, revisions, retire) and three reads
and four commands for source groups (create, revisions, retire, resolve-members). The shared
command protocol (ADMIN01B) owns admission, idempotency, scope, epoch, control generation and
budget root; owners install handlers with `with_handler` and declare one purpose (ADR-124 §3).

## Decision

1. `engine.workbench.source_catalog.SourceCatalogOwner` installs the seven handlers under the
   purpose `source catalog`; `read_source_catalog` serves the six reads after the same
   `scope_for` check; `target_head` gives the record's transport ETag and exact head so a stale
   preview is 412. The routes are `routes.SOURCE_CATALOG_ROUTES` (view
   `views/source_catalog.py` through `serve_owned`); `Runtime.source_catalog` is `None` in the
   shipped runtime, so every route is a typed 503.
2. A list read returns each record's head; `filter_ref` returns one record's versions (the
   version comparison of the editor); cursors are the last shown version digest (bounded 1..200);
   a well-formed cursor whose version is no longer listed (the record was revised between pages)
   is 410 `expired` (start again), a malformed one 400.
3. A record's `ResourceState`: `lifecycle` is an object's readiness or a group's
   `frozen`/`retired`; each resource action cites exactly the head; links name history,
   dependents (objects naming it as a parent, groups naming it as a member), parents and each
   group member with its eligibility (`member_<state>`); a group with a non-current member is
   `partial` with `member_<state>` omissions.
4. A retirement or resolution takes the E201 `ControlInput`: `target_ref` must be the record's
   exact versioned ref of its own schema (422 otherwise), no checkpoint applies (422), a
   retirement needs a basis (422). Refusals: shape 400 (`/input` field pointers), absent 404,
   stale head or retired record 409, invalid meaning 422.
5. History pseudonymises other principals and withholds their command identifiers (ADR-124 §6).
6. The catalog workbench panel (`frontend/src/catalog/catalog-panel.tsx`, module `catalog`) shows
   each record as its own identity, versions side by side, dependents, frozen members with
   eligibility, and every command through `prepare`/`CommandReview`. The shell serves
   `data-catalog-purpose`. The browser test server adds `connect_catalog`, `lose_catalog_answer`,
   `revoke_catalog`, `advance_catalog_epoch` (mirrored in `ServerCommand`).

## Consequences

Browser and API clients reach the same handler, version, digest and head; the mounted and direct
HTTP tests use injected fixture providers only (engineered/fixture evidence, never staging).

## Alternatives considered

- *A catalog list of every version*: rejected for the inventory (heads are what an operator
  browses); every version stays reachable through `filter_ref` and history.

## Revisit trigger

A real current-control, budget-root and grant provider connects (D-DISC01A-2, F-018), the durable
store lands (D-DISC01A-1), or the shared filters (`e201_filters_*`) gain an owner.
