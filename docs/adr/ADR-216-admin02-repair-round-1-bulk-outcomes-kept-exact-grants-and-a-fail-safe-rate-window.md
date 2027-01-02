# ADR-216: ADMIN02 repair round 1: bulk outcomes are never lost, grants bind exactly, and the rate window fails safe

- **Status:** Accepted
- **Date:** 2026-12-28
- **Ticket:** ADMIN02 (140), repair round 1 (review CHANGES REQUIRED; audit 1 HIGH, 6 MEDIUM, 9 LOW; hosted
  CI run 52344160403 red)
- **Amends:** ADR-212 §§2-3, ADR-213 §2, ADR-215 (rate window; all pushed, so none is edited)
- **Requirement ids:** REQ-P2-ADMIN-0015, REQ-P2-ADMIN-0019 (layers unchanged)
- **Spec:** E201-BULK, E201-ACCESS (prose §17.6, 10_admin_api §6), G3 `/proposed_limits`, ADR-080, ADR-132

## Context

The independent review (M1) and the audit (H1) found that a fault part-way through a bulk execute lost the
outcomes of members already dispatched. The member's guard (`service.control_generation`) was built outside the
per-member `try`; the head was read before the execution claim; and `_problem` raised `KeyError` for a member
refusal with an unregistered code. Each of these let effects happen while the plan kept its old version, the key
was released, and the next execute recorded the success as `blocked`. Hosted CI had three failures (M2). The audit
also found that an approval was bound to nothing (M1), a grant conferred permissions rather than operations (M2),
and the rate window's key cap was a global lockout (M3) with unbounded hits per key (M4). Fifteen review mutants
and twelve audit mutants left survivors.

## Decision

### R1: a dispatched member's outcome is kept and never repeated

1. Every per-member step (recheck, guard build including `control_generation`, dispatch, reading the answer) is
   inside that member's own handling (`BulkOwner._member`, which never raises). A recheck fault blocks that member
   and nothing was dispatched. A dispatch fault or an answer outside the owner's contract is `outcome_unknown`.
2. `_run` appends the version reached so far in a `finally`. An exception that still escapes (a defect outside any
   member) then propagates as a non-refusal, so the shared protocol marks the command `outcome_unknown` and never
   releases its key.
3. `execute` re-reads the head after `claim` and refuses with 412 `plan_head_changed` before any member when
   another execution appended in between. Interleaved executions never both dispatch.
4. A refusal code outside the closed `Problem` codes is typed and never a `KeyError`. Before dispatch it is
   `current_authority_unknown`. From a member owner it is `outcome_unknown`. `_problem` is total.
5. **Identities per dispatch.** A member's identity is `<plan>:<index>` for its first dispatch that may have had
   an effect, and `<plan>:<index>:<n>` for its n-th (`member_identity`; `PlanVersion.attempts`). A recorded
   dispatch is never sent again under the same identity. An unrecorded one (a lost process) is resent under the
   identity its owner may already know. A member owner's typed refusal is made before any effect (the shared
   protocol's own reading): it adds no work and uses no identity, whatever its status.

### R2: hosted CI

6. `identity_records._Refused` is `(MigrationError, RuntimeError)`. The argument checks raise
   `IdentityRecordsConfigurationError(MigrationError, ValueError)` and `IdentityChangeTypeError(MigrationError,
   TypeError)`. The three are added to `test_migration.py`'s `ORIGINAL_BUILTIN_BASE`, as every new database error is.
7. The session test calls `authority._lock._is_owned()`. ADR-215's `_ActLock` replaced the `RLock` without that
   method, so the test's lock-discipline check broke. `_ActLock._is_owned()` now delegates to its `RLock`. The
   test is unchanged.

### R3: the grant book binds exactly

8. `Approval(approver_id, principal_id, tenant_id, realm, purpose, operation_ids)` is what the `Approvals` seam
   answers (`approval(realm, tenant, ref)`, replacing `approver`). The book refuses an approval that approves
   anything else (`approval_not_for_this_grant`). An approval backs one grant only: once cited it is consumed, even
   after that grant is revoked (`approval_consumed`; `approval_repeated` within one request).
9. `AuthorityGrants(permission_of, *, purpose_of, membership_generation)`. Every granted operation must belong to
   the grant's purpose (`operation_outside_purpose`). The caller passes `issuer_operations`, the operations the
   issuer holds now under that purpose. The access owner resolves them through the issuer's own current scope
   (`AccessOwner(..., service=...)`). Anything not held is 403 `issuer_lacks_operation`.
10. A grant opens only its named operations (`GrantVersion.opens`). The fixture provider now applies a grant as
    its operations plus the protocol's own operations, with exactly their permissions. D-ADMIN02-8's production
    provider must do the same.
11. `membership_generation` answers `None` for a closed tenant, both in process and from the stored row, so a
    grant ends when its tenant is closed. "Closed" follows the session check: a `pending` tenant is not closed.
12. **Reading: expiry bound.** A grant lives at most `GRANT_SECONDS_MAX` = 90 days. The packet and prose state no
    grant bound. G3's support-operator rule asks for an exact expiry grant, and the longest credential lifetime G3
    states is `api_key_default_seconds` (7,776,000 s), so the bound is taken from that.
13. The `grants.py` docstring now says that a suspension pauses a grant rather than ending it (D-ADMIN02-12).
    The ADR-212 Consequences sentence that `active_for` does not re-check the generation is superseded by
    ADR-215 G1.

### R4: the rate window fails safe

14. Each key keeps at most `limit` hits (`deque(maxlen=limit)`). The answer is unchanged, because a key is
    exceeded exactly while its `limit` latest hits are inside the window.
15. At the key cap, a new key evicts the key whose latest hit is oldest. Keys are kept in the order of their
    latest hit, so expired keys go first and no full sweep is needed. `exceeded` never answers `True` for an
    untracked key. This replaces ADR-215's "conservative" refusal, which let 4,096 invented keys lock out every
    other user. Attackers who rotate more than 4,096 keys can evict older keys, which weakens the window but never
    locks anyone out. The old test `test_a_full_table_refuses_a_new_key_only_until_a_window_passes` asserted that
    refusal. It is replaced by `test_a_full_table_never_throttles_a_key_it_does_not_track`; this is a reversal of
    intent by this decision.

### R6: smaller fixes

16. An identity store outage (`SafeFailure`) during an issue is 503 `current_authority_unknown` (a typed refusal
    before any change), so the key is released and the same key is admitted again.
17. NULs are refused in a whole grant request (400 `nul_character`) and in the book's scope refs (422), in each
    plan member and in the plan's root.
18. A frozen, eligible, never-run member reads `skipped` with no problem, not `accepted`.
19. **`cancelled` (D-ADMIN02-9, amended reading).** A terminal `cancelled` answer is `succeeded` for a cancel
    operation (`CANCEL_OPERATIONS`: the six members whose permission is `*.cancel`). For any other member it is
    `failed` (`member_reported_cancelled`; the effect did not happen). A plan is `blocked` only while every member
    is blocked or skipped, so a plan whose members all failed is `partial`.
20. The compare-and-set also compares a credential's `expires_at` and `metadata_id` and a membership's `role`.
21. A nested store act restores the caller's `app.tenant_id` at its end instead of clearing it.
22. **`Invocation.security` is opt-in:** `with_handler(..., reads_security=True)`. `submit` and the bulk owner pass
    it only to declared owners (`e201_bulk_1`, `e201_bulk_2`, `e201_access_4`). Every other owner gets `None`.
    `tests/architecture/test_invocation_security_readers.py` pins both the declaring call sites and every
    `<invocation>.security` read to those two files. The option chosen is opt-in with a guard test, not a guard
    test alone.

### Assertions changed (intent kept unless stated)

- `test_bulk_routes.py::test_a_frozen_plan_previews_each_member_and_runs_nothing`: the preview word `accepted`
  becomes `skipped` with no problem (§18).
- `test_operator_surfaces_pg.py`: the real cancel reads `succeeded` (§19), so its remaining obligations no longer
  name `job-c`. The withdrawn-witness preview reads `skipped` (§18).
- `test_authority_grants.py`: the helper passes `approvals`/`issuer_operations`, each request has its own approval
  reference, and the no-union case widens within one purpose.
- `SurfaceWorld.grant_request` records a bound approval and expires in 30 days. The fixture `FixtureMembers` gains
  `calls`, `steady`, `answers` and `securities`.
- `test_rate_window.py`: one test is replaced (§15).

## Consequences

- REQ-P2-ADMIN-0015's partial-outcome and never-repeat legs now hold under faults and races, offline.
  D-ADMIN02-3 still owes durability: bulk members get no namespace-ledger entry or receipt (D-ADMIN02-3 note).
- The `Approvals` seam's interface changed before any production source exists (D-ADMIN02-6 now names it).
- Mutant R07 (removing only the `owner_result_invalid` guard) is equivalent: `require_owner_result` raises with
  code `outcome_unknown`, which the first clause already catches. The behaviour is pinned by
  `test_an_invalid_owner_answer_is_unknown_and_never_retried` and killed through X12's whole condition.
- The PostgreSQL legs (§§20-21 and the two R8 identity tests) need the guarded run after clearance.

## Alternatives considered

- **Treating `failed` as resolved,** so no member is re-dispatched. This was rejected: the contract retries
  unresolved members, and an owner that ran and reported no effect is unresolved.
- **A finally-only fix without per-member handling.** This was rejected: a guard fault would still end the loop
  and skip the remaining members.
- **Holding the claim across the first head read.** This was rejected: the claim is per plan, and re-reading under
  it is the narrower change.
- **A global NUL refusal in the shared `FieldReader`.** This was rejected for this round: it changes every owner's
  refusals.
- **Rate window: refuse a new key at the cap (ADR-215).** This was rejected because it is a lockout. Evicting at
  random was rejected because it is not reproducible.

## Revisit trigger

The operator's D-ADMIN02-9 or D-ADMIN02-12 reading; a production `Approvals` source or command provider
(D-ADMIN02-6/-8); a durable bulk store (D-ADMIN02-3); or a G3 or packet grant-lifetime value.
