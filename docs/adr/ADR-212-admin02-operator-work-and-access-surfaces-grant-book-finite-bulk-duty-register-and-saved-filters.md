# ADR-212: ADMIN02 operator work and access surfaces: the grant book, finite bulk, the inherited duty register and saved filters

- **Status:** Accepted
- **Date:** 2026-12-26
- **Ticket:** ADMIN02 (140), first run and continuations 1-2, branch `admin02-work` from the dispatch commit b76adef4
  (base 4fd5f30e, the DATA00J2 tip)
- **Requirement ids:** REQ-P2-ADMIN-0015 (bounded source-group control), REQ-P2-ADMIN-0019 (inherited work
  integration). Both reach the engineered and fixture layers only (`met-engineered`, D-ADMIN02-1…9).
- **Spec:** the ADMIN02 packet (`docs/build/planning/v09/packets/ADMIN02/`: E201-BULK, E201-ACCESS, the saved-filter
  operations, H5 §4 M01-M28, E201 `/inherited_manual_duties` and `/fixed_denominator_rule`), the ticket's B22
  amendment and dispatch note, ADR-104 (the shared command protocol), ADR-125/126 (the job and work owner),
  ADR-008/085 (identity). The `Invocation.security` protocol change is ADR-213; the durable identity store plan is
  ADR-214.

## Context

ADMIN02 owns eleven operation handlers: `e201_bulk_1/2/3`, `e201_access_1…6` and `e201_filters_create/read`. They
must:

- reuse the shared command protocol (admission `If-Match`, idempotency, scope, policy epoch, control generation and
  the original budget root) and the landed owners, never a second registry, ledger, validator or scheduler;
- keep authority per act: a bulk plan never grants a union of its members' authority, and no grant is a mass
  identity, activation or role grant;
- list all 28 inherited H5 duties on every read, whatever their current work;
- store finite typed filters, never arbitrary SQL or a policy bypass.

The engine has no durable store for any of these records yet, no production command provider, no approvals
source and no F-018 grant decision. The shell bundle has about 6 compressed bytes of headroom (F-054).

## Decision

### 1. The grant book lives in `engine.security`, not in a second identity authority

`engine.security.AuthorityGrants` (`engine/security/grants.py`) is the root security owner's scoped-grant book.
It is in `engine.security` because a grant changes what a principal may do, and G3 makes the security root the
only owner of that. It is not a second identity authority:

- it mints no `SecurityContext`, stores no credential, session or secret, and authenticates nobody;
- it reads identity only through one new read on the one identity store,
  `IdentityStore.membership_generation(principal_id, tenant_id)`. That read returns the `scope_revision` of an
  active membership under an active principal, or `None`. It answers only exact rows (type-exact, well-formed
  generation) and never a guessed revision. Callers reach it through `IdentityAuthority`;
- the permission each operation needs is the capability catalog's, passed in as `permission_of`. The book holds
  no second permission table.

The book is Django-free (added to `tests/architecture/test_django_free_imports.py`) and stays inside the
`security -> control, codec` layer. The workbench access owner (§4) resolves current state and calls the book. A
grant takes effect only where a command provider's `current` scope reads `active_for`. The fixture provider
(`tests/support/operator_surfaces.py`) does this. No production provider exists (D-ADMIN02-8).

### 2. Grant rules

A grant names one principal, tenant, realm and purpose, and its exact operations, each with its catalog
permission. It also carries its scope references, its expiry, the command's control generation, the subject's
membership generation, its review references and the server's step-up proof reference. Issue refuses before any
change, in this order:

- a tenant or realm other than the command's;
- a self-grant;
- any role ID;
- no operations, a repeated operation or an unregistered operation;
- more than 1000 operations or scope references;
- an expiry not in the future;
- no approval;
- an approval with no recorded approver, or one made by the issuer or the subject;
- a subject with no current membership;
- a membership generation other than the expected one;
- an active grant for the same (tenant, realm, purpose).

Revocation appends an inactive version of the exact head (version and digest). It is final. Versions are
immutable and the history only grows. Each version's digest is SHA-256 over its canonical body (`engine.codec`
`encode`).

Where the contract is silent, these are the most restrictive readings:

- at most one active grant per subject and (tenant, realm, purpose), so grants never union;
- no role table is registered, so role names never grant a permission (G3);
- a grant is inactive from its expiry on, with no new version;
- a revocation is final.

The book is in process under one lock. The durable grant store is D-ADMIN02-2.

### 3. Finite bulk: frozen membership, per-member rechecks, honest outcomes, the digest

`engine.workbench.bulk.BulkOwner` (purpose `operations bulk`) installs `e201_bulk_1` (freeze) and `e201_bulk_2`
(execute) through `with_handler`; `read_bulk` serves `e201_bulk_3`.

**The plan is closed.**
- At most 100 members (`MEMBERS_MAX`). Each member is one of the E201 `BulkPlan` operations (pause, resume, cancel,
  retry; never a merge, activation or grant).
- Each member names an exact versioned target, the target's expected ETag and a `ControlInput` whose target must
  be the member's (`member_input_target_differs`). An operation and target pair appears at most once.
- The plan also names the command's own original budget root (`budget_root_differs`) and a finite
  `maximum_new_work`.
- **Membership digest:** SHA-256 of the canonical encoding of `[[operation_id, target_ref, expected_etag], …]` in
  member order. The server recomputes it and it must equal the client's (`membership_digest_mismatch`).
- The selection manifest must be the explicit selection's `BulkSelection` `selection:<digest>`. "Select all
  matching" needs a server manifest, which nothing can resolve yet (`selection_manifest_unresolvable`;
  D-ADMIN02-4). A plan version's own digest covers its result body, members, root, bound, manifest, membership
  digest, dispatch count, time and command.

**Freeze previews and runs nothing.** Each member is checked independently under the caller's current authority:
- the member operation's own declared purpose and permission (`service.scope_for`);
- its installed handler;
- the original root (`require_budget_root`, now public; ADR-213);
- no milestone phase (`member_milestone_bound`);
- its exact current head and ETag.

Each member is recorded as `accepted` or `blocked`.

**Execute rechecks every unresolved member, in order, just before dispatch.**
- It needs the exact current plan head (412 `plan_head_changed`) and allows one execution at a time (409
  `plan_executing`).
- Each member goes to its operation's one installed handler, under the member command identity `<plan>:<index>`,
  which is stable across retries. A plan retry therefore runs only members not yet resolved and never repeats a
  success or an unknown.
- Member outcomes:
  - `succeeded`;
  - `accepted`: dispatched, the owner's effect still running;
  - `blocked`: refused before any effect, and it adds no work;
  - `failed`;
  - `skipped`: past `maximum_new_work`, or after an authority loss;
  - `outcome_unknown`: a lost answer or an invalid owner result. It is never retried here; the member owner
    reconciles it.
- A member that finds its authority lost (`unauthenticated`/`forbidden`) is `blocked`, and every later unresolved
  member is `skipped`.
- This is not a cross-source transaction: earlier effects stay when a later member fails.
- Every unresolved member's target stays in `remaining_obligation_refs`.
- Plan state: `complete` (all succeeded), `partial` (any succeeded, accepted or unknown) or `blocked`.

**Reading of a member that answers `cancelled`.** A member owner's reported Operation state maps as follows:
`succeeded`, `failed`, `blocked` and `outcome_unknown` keep their names, and every other state is `accepted`. So a
member whose owner answers `cancelled` (for example a cancel whose job reached `cancelled`) is recorded as
`accepted`, not `succeeded`, and its target stays in the remaining obligations. This is the conservative reading:
the bulk owner never claims a member's effect is complete unless the owner says `succeeded`. The operator must
confirm or amend it (D-ADMIN02-9).

**Per-member authority.** The minted context the command was authenticated under is passed to the owner as
`Invocation.security` (ADR-213). The owner uses it only to re-derive each member's current scope and to pass it to
that member's own handler. It is never a claim and never widened.

The plan store is in process (D-ADMIN02-3).

### 4. The access owner

`engine.workbench.access.AccessOwner` (purpose `access administration`) installs `e201_access_4` (issue) and
`e201_access_5` (revoke) through `with_handler`. `read_access` serves `e201_access_1` (the tenant's grants), `_2`
(one grant), `_3` (its history) and `_6` (the duty register, §5), after the same current-scope check. It resolves
only what the book needs:

- the subject's membership generation, from `IdentityAuthority`;
- each approval reference's recorded approver, through the `Approvals` seam. None is connected in production, so
  an issue is 503 `approvals_unavailable` (D-ADMIN02-6);
- the issuer's own recent step-up, from its minted context (`recent_reauthentication` within
  `LIMITS.reauthentication_seconds`, 300 s), else 403 `reauthentication_required`. The recorded proof reference is
  the server's (`proof_ref(context)`). The client's `recent_auth_proof_ref` is never evidence.

A grant inspection shows its subject, scope, permissions, expiry, generations and reviews, never a credential. A
tenantless caller is 403 `platform_scope_required` (D-OPS03-10).

### 5. The inherited duty register and its pins

`engine.workbench.access.duties.DUTIES` holds the 28 H5 §4 duties, M01-M28. Each row has:

- the E201 `/inherited_manual_duties` title;
- the trigger and accountable owner, which are the first cell of the H5 §4 row split at its last `"; "`, without
  the closing period;
- whether E201 lands the duty on the later customer service.

`tests/engine/workbench/operator_surfaces/test_duty_register.py` checks every value against the SHA-256-pinned H5
bytes (`H5_SHA256` cf46041c…) and E201 capabilities bytes (`CAPABILITIES_SHA256` e905a747…), so the table cannot
drift. Never edit the pins to pass a test.

The denominator is fixed: every read lists every duty (paged by duty ID), whatever its work.

- With no work source connected, every duty is `unknown`, the page's completeness is `unknown` and its omission is
  `work_register_unavailable`.
- With the job owner connected, `JobsOwner.duty_work(grant, duty_ids, per_duty)` (new) re-resolves each duty's
  work items now, at their actual owners, exactly as `c201_ui16_5` shows them: its frame and its withholding. It
  returns at most `WORK_PER_DUTY` (1000) items per duty, and `work_items_truncated` beyond that. It uses the new
  SQL helper `work_items.duty_heads`.
- The later customer-service duties (M07, M13-M16, M20, M26) stay listed and `restricted`
  (`later_customer_service_gated:<id>`). Their handlers are retained and nothing commercial runs.

Closure is the work projection's: `close_allowed`, unresolved effects, `first_detected_at`, active intervals
against waiting time, and per-currency cash all come from the J1 origin semantics of the job and work owner.
Browser dismissal never closes a duty. An origin the caller may not see is withheld and named as withheld.

### 6. Saved filters

`engine.workbench.filters.FiltersOwner` (purpose `catalog filters`) installs `e201_filters_create`; `read_filter`
serves `e201_filters_read`.

- A filter is a closed E201 `FilterDraft`: one resource kind, at most 20 clauses over the closed field and
  operator vocabularies (at most 50 values each), and one of the closed sorts.
- The server assigns the identity. The first filter of a tenant is `first-filter`; each later one gets a fresh
  opaque identifier. The operator's optional `id` is not part of the closed draft.
- A draft is immutable: a change is a new filter.
- A filter belongs to its tenant and realm (another tenant's is absent), with at most 1000 filters per tenant.
- The draft is stored, not evaluated. No SQL is built, no selection is resolved and nothing grants access.
  Expansion to source-group members or a bulk manifest is the owners' work behind their seams (D-DISC01A-6,
  D-ADMIN02-4).
- Reads go through the shared current-scope check, so a revoked read scope closes the read.
- The store is in process (D-ADMIN02-3).

### 7. Wiring, disabled state and the UI

- Routes: `routes.BULK_ROUTES`, `ACCESS_ROUTES` and `FILTER_ROUTES`, with views `views/{bulk,access,filters}.py`
  over the shared command view.
- `Runtime.bulk`, `.access` and `.filters` are `None` in the shipped runtime, so every route is a typed 503 and the
  capability GET reports the routes unconnected.
- No grant ships (no F-018 decision; D-ADMIN02-7).
- No mounted panel: the bundle cannot hold one (F-054). AC-UI is proven by direct HTTP through the mounted routes
  and the shared handler; the mounted leg is D-ADMIN02-5.

## Consequences

- Each member's authority, root, head and handler are checked at its own act. A revocation between members stops
  the rest, and the result says which members remain owed.
- Grants are visible, versioned and never unioned. While no production provider reads them, they change no
  production authority (D-ADMIN02-8). As written, `active_for` does not re-check the subject's membership
  generation after issue. Membership removal still ends authority through the shared identity check, but the
  production provider must also refuse a grant whose recorded membership generation is no longer current
  (D-ADMIN02-8).
- The register always shows all 28 duties, and closure stays with the actual owners.
- Restarting the process loses plans, grants and filters (D-ADMIN02-2, -3).
- The fail-before and the 57 written removal mutants were not run, because of the 2026-12-26 disk hold. They are
  owed before this ticket closes (run ledger).

## Alternatives considered

- **A grant table inside the identity store.** This would have made the identity store an authority owner and
  mixed credentials with grants. Rejected.
- **Unioning several active grants.** This would let a member act on the union of its grants, which G3 forbids.
  Rejected.
- **A bulk executor with its own effect path.** This would duplicate the members' owners. Rejected: each member
  goes to its one installed handler.
- **Reading `cancelled` as `succeeded`.** This would claim an effect the bulk owner cannot see. Rejected for the
  conservative reading (D-ADMIN02-9).
- **Evaluating filters into SQL.** This would put an unbounded query surface in front of current policy. Rejected.

## Revisit trigger

Reopen when any of these happens:

- a durable store lands for grants, plans or filters (D-ADMIN02-2, -3);
- a production command provider or approvals source is connected (D-ADMIN02-6, -8);
- the operator decides F-018 (D-ADMIN02-7) or the `cancelled` reading (D-ADMIN02-9);
- a server selection manifest exists (D-ADMIN02-4);
- the bundle budget changes (D-ADMIN02-5);
- the H5 or E201 pinned bytes change.
