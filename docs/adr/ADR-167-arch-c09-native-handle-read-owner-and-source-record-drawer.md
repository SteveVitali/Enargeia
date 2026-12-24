# ADR-167: The ARCH-C09 native handle read owner and the source-record drawer

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** DATA02B (129)
- **Requirement ids:** contributor only (original slice DATA02; consumer-only REQ-P2-ARCH-0001,
  REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); AC3's staging-verified layer is reached as the
  mounted fixture run only (D-DATA02B-6)
- **Spec:** ticket 129 AC3, API/admin co-delivery (`e201_native_handle_read`); E201 capability
  ARCH-C09 (operations/6), `Wire_e201_native_handle_read`, `ResourceState`, `Ref`, `Problem`,
  x-operation-contracts/467; OpenAPI `GET /v1/engine/source-records/{id}`; 10_admin_api §§3, 4, 7,
  10; ADR-133 §5, ADR-139 §1, ADR-163, ADR-166

## Context

The ticket co-delivers one operation: `e201_native_handle_read` (`GET
/v1/engine/source-records/{id}`, permission `engine.knowledge.read`, owner D201 ARCH-C09, UI route
`/workbench/knowledge`), whose wire is exactly `{state: ResourceState, document:
SourceRecordHandleV2}`. The shell bundle had 529 compressed bytes of headroom and no code splitting
(D-ADMIN01A2-2). Handles are shared tenantless records, but no platform scope exists (D-OPS03-10).

## Decision

1. **Owner.** `engine.workbench.native_handles` (edge `workbench -> native_handles`):
   `NativeHandleStore` (one fresh connection per read, a `REPEATABLE READ, READ ONLY` snapshot rolled
   back, the grant's tenant as `app.tenant_id`; a database error is a typed 503) and
   `NativeHandlesOwner` under the purpose `native handles`; `read_native_handle` after the shared
   current-scope check (grant, permission, policy epoch, control).
2. **Read.** The document is the exact stored body; the state is an unversioned E201 `Ref`
   (`urn:enargeia:phase2:D201:contracts:1`, `SourceRecordHandleV2`, the id), `etag` the stored body
   hash, lifecycle `registered`, availability `available`, no action (a handle is immutable) and one
   link to its registration's commit group receipt (`arch_c03_2`). Another tenant's handle and an
   unknown id are the same 404 `source_record_absent`; a body whose digest no longer verifies is 503
   `handle_body_unverified`; a grant with no tenant 403 `platform_scope_required`; a query parameter
   or an engine key 400. `Runtime.native_handles` is `None` in the shipped runtime (typed 503).
3. **Drawer.** `frontend/src/knowledge/source-records-panel.tsx` is a configuration of the shared
   `RecordPanel` (collection `source-records`, no list, history or command), mounted in the
   knowledge module; `RecordPanel` now omits its command fieldset when a configuration has no
   command. Measured shell transfer: 1,470 + 149,772 + 1,955 = 153,197 of 153,600 compressed bytes.
   The dedicated ARCH-C09 panels are owed (D-DATA02B-7).

## Consequences

- API and keyboard browser paths share one handler: the blocked state without an owner, first use
  (an unregistered id is absent), the registered handle as native identity only and a revoked
  permission refused alike (`source-records.spec.ts`); 403 bytes of shell headroom remain.
- The read has no precondition, command or effect, so the precondition lookup and unknown-outcome
  journeys of AC3 do not apply to it; the registration's own lost-acknowledgement recovery is the
  library's (ADR-166).

## Alternatives considered

- **Show attachments and subjects in the read.** Rejected: the wire is closed (`state`, `document`).
- **A load-on-selection chunk.** Deferred: no splitting exists and the configuration fits.

## Revisit trigger

The ARCH-C09 `arch_c09_*` owner or load-on-selection chunks land, or a platform scope is defined.
