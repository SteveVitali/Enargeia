PR-Identity: ADMIN02

## ADMIN02 — Finite bulk and full original-origin operator work/access surfaces

Contract: `docs/tickets/140_ADMIN02__finite-bulk-and-full-original-origin-operator-work-access-surfaces.md` (with the
2026-11-17 B22 amendment and the 2026-12-26T16:36:10Z dispatch note). Base: 4fd5f30e (the DATA00J2 tip) + dispatch
b76adef4.

Requirements stamped:
- **REQ-P2-ADMIN-0015** `met-engineered(D-ADMIN02-3, D-ADMIN02-4, D-ADMIN02-5, D-ADMIN02-9)`
- **REQ-P2-ADMIN-0019** `met-engineered(D-ADMIN02-5)`

Only the engineered and fixture layers are reached; the mounted and staging legs are deferred.

**Status: partial.** Continuations 3-4 added G1 (a grant is in force only under the subject's current
membership generation) and the durable identity records (ADR-215). J1 holds only part of the identity, so
D-FUND03-2 and D-ADMIN02-1 are PARTIAL. Two sharpened durable tests and the guarded reruns of mutants C02/C03 are
unrun (PostgreSQL paused).

### Summary

- **`engine.security.AuthorityGrants`**: the root security owner's scoped-grant book (ADR-212 §§1-2).
  - A grant is one principal, tenant, realm and purpose, with exact operations and their catalog permissions.
  - Issuing needs independent recorded approval, the issuer's own recent step-up and the subject's current
    membership generation (new reader `IdentityStore.membership_generation`).
  - At most one active grant per subject and purpose, so grants never union. No roles. Revocation appends a final
    inactive version.
- **`engine.workbench.bulk`** (`e201_bulk_1/2/3`, ADR-212 §3).
  - Finite frozen plans of at most 100 members, with a server-recomputed membership digest and explicit selection
    manifests only.
  - Every member is rechecked at its own act (its purpose, permission, handler, head and the original root) and
    dispatched to its one installed handler under a stable `<plan>:<index>` identity. A retry runs only unresolved
    members.
  - Each member has its own honest outcome. Remaining obligations stay owed. A revocation stops the later members.
- **`engine.workbench.access`** (`e201_access_1…6`, ADR-212 §§4-5).
  - Grant issue, revoke, list, inspect and history over the grant book. The approvals seam has no production source
    (503).
  - The inherited duty register: all 28 H5 duties on every read, pinned to the H5 and E201 bytes. Their work is
    re-resolved at the job owner (`JobsOwner.duty_work`). The register is `unknown` without a work source, and the
    later customer-service duties stay `restricted`.
- **`engine.workbench.filters`** (`e201_filters_create/read`, ADR-212 §6): closed, immutable, tenant-scoped
  `FilterDraft`s (`first-filter` first). They are stored, never evaluated (no SQL).
- **Protocol** (ADR-213): `Invocation.security` carries the minted context to the two owners that re-derive per-act
  authority. `require_budget_root`, `Guard` and `Scope` are public.
- **G1** (D-ADMIN02-8): `AuthorityGrants(permission_of, membership_generation=...)` re-reads the identity store's
  membership generation at every use.
- **Durable identity records** (ADR-215, accepting and amending ADR-214):
  - `engine.database.identity_records.IdentityRecordStore` behind the public, lazily exported seam
    (`engine.security.IdentityRecords`); `IdentityAuthority(..., store=...)`, in process by default.
  - Each act writes its tenant, principal, membership, credential-metadata, mailbox-verification and
    recovery-request records in one transaction, with compare-and-set on the current rows. Checks re-read the
    stored rows. An unknown commit outcome fails the authority closed.
  - Verifiers, hashes, sessions, challenges and rate windows have no J1 home and stay in process.
    `RateWindow` is bounded.
  - Not wired into the workbench (D-ADMIN02-10). No grant ships.
- Shipped runtime: `Runtime.bulk`, `.access` and `.filters` are `None`, so every route is a typed 503. There is no
  grant (F-018) and no panel (F-054).

### Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 typed interfaces, sole writers, disabled states | engineered | fixture | met-engineered(D-ADMIN02-5) | typed-503 tests; `test_bulk_routes.py`, `test_access_and_filter_routes.py`, `test_duty_register.py` |
| AC2 oracles; removal kills | fixture | fixture | partial | fail-before exit 4 (coordinator); 57 + 14 mutants, all killed except C02/C03 (rerun owed against sharpened tests) |
| AC3 mounted parity, real transactions, current-control paths | staging | fixture | met-engineered(D-ADMIN02-5) | `tests/engine/workbench/jobs/test_operator_surfaces_pg.py`, `test_duty_work_pg.py` over the real job owner |
| Human and gate legs | engineered | engineered | met-engineered(D-ADMIN02-5, D-ADMIN02-7) | DEFERRALS |
| B22 durable identity store | engineered, fixture | fixture (J1-representable records) | partial (D-ADMIN02-1, D-FUND03-2) | 266 PostgreSQL legs with the mirror check; 17 durable cases; 11 seam tests; ADR-215 |
| Universal | agentic | — | partial; CI pending (coordinator) | lint, offline tests, validator |

### Verification

- Continuation 4 (guarded PostgreSQL): 266 identity and authorization legs passed with the teardown mirror check
  (18 row-planting tests, 98 cases, run in process only); `test_operator_surfaces_pg.py` 8 passed; durable
  cases 17 passed. Offline: architecture and security 787 passed, plus 11 seam tests.
- Coordinator: fail-before on 4fd5f30e plus the new tests exit 4 (collection `ImportError` on `AuthorityGrants`);
  57 mutants, 50 killed offline, the 7 survivors killed by 4349f858.

- `make lint`: exit 0.
- Offline subset (`-m "not pg"`): 475 passed (continuation 2).
- Earlier contexts: 34 route, 17 grant-book unit, 12 `membership_generation`, 2 + 8 PostgreSQL, 348 architecture
  and 1358 workbench non-PostgreSQL tests passed. The PostgreSQL suites passed (599), plus 1043 security, execution
  and architecture tests.
- No full local `make test`; CI is the full-suite gate.

### Deferrals

- **Opened:**
  - D-ADMIN02-1: the durable identity store leg, continuation 3;
  - D-ADMIN02-2: durable grants;
  - D-ADMIN02-3: durable bulk and filter stores;
  - D-ADMIN02-4: select-all manifests;
  - D-ADMIN02-5: mounted panels, F-054;
  - D-ADMIN02-6: approvals source;
  - D-ADMIN02-7: shipped grants, F-018;
  - D-ADMIN02-8: production provider reading the grant book;
  - D-ADMIN02-9: the `cancelled` → `accepted` reading, for the operator.
- **Continuations 3-4:** D-ADMIN02-1, D-FUND03-2 and D-CODEORG01-3 → PARTIAL; opened D-ADMIN02-10 (workbench
  wiring), -11 (mailbox-ref translation, operator) and -12 (grant reactivation after compromise recovery,
  operator); notes on D-ADMIN02-8, D-AMEND01-2/D-ADMIN02-7 and D-OPS03-1 (synthetic F1/F6 rows in tests).
- **Noted:** D-FUND03-2, D-AMEND01-2/D-OPS02-1, D-ADMIN01B-2, D-OPS02-10, D-DISC01A-6, D-CODEORG01-3, D-DISC01B-3 and
  D-OPS03-10.
- **Repair round 1 (ADR-216):** opened D-ADMIN02-13 (a home for verifiers, sessions, challenges and rate windows:
  ADR-215 F-B, operator). Corrected D-ADMIN02-3 and the D-ADMIN01B-2 note: bulk members bypass the namespace
  ledger and get no receipt. D-ADMIN02-1 and D-FUND03-2 are re-homed to the operator's F-B decision, at the latest
  PROOF04; the dropped cross-tenant `@in_process_only` cases are owed. There are notes on D-ADMIN02-5, -6, -8, -9
  and -12.

### Repair round 1 (ADR-216)

- Bulk: every per-member step is inside that member's handling. The version reached is appended in a `finally`.
  The head is re-read under the claim. Refusal codes are typed. Member identities are per dispatch.
  - `skipped` is the preview word.
  - `cancelled` is read per operation.
  - An all-failed plan is `partial`.
- Grants:
  - an approval is bound and used once;
  - the operations must belong to the purpose and be held by the issuer;
  - a closed tenant ends a grant;
  - expiry is at most 90 days;
  - `opens` names the exact operations.
- `RateWindow` is fail-safe at its key cap.
- Hosted CI's 3 failures are fixed (ADR-080 errors, `_ActLock._is_owned`).
- `Invocation.security` is opt-in and pinned by an architecture test.
- NULs are refused in grant requests and plans.
- An identity outage is a typed 503.
- The CAS covers `role`, `expires_at` and `metadata_id`.
- A nested act restores the caller's tenant context.

### Repair round 2 (ADR-217)

- An approval has its own identity (`Approval.approval_id`). The grant book consumes it and refuses a repeat by
  that identity, so a consumed approval cited in another form (with `version` and `digest` added) backs no
  second grant.
- The 90-day grant cap is routed to the operator (D-ADMIN02-14). The duty-to-handler source is routed too
  (D-ADMIN02-15), and ADR-212 §5's "handlers are retained" is superseded.
- New tests: the stored closed-tenant path of `membership_generation` and the credential CAS's `metadata_id`
  (PostgreSQL). The bulk head-type test now reaches its check; round-1 mutant B11 survived it.
- Fail-before on 876d43f1: the three approval-identity tests fail. Removal mutants: 8 of 8 are killed (5 offline,
  3 PostgreSQL, guarded).

### Not done or unverified

- Restart-safe login, sessions and API keys (no J1 home for verifiers; D-FUND03-2). Shipped writer grants (F-018).
- Unrun under the PostgreSQL pause: the two sharpened durable tests and the guarded reruns of mutants C02/C03.
- The mounted panels, staging, human and source evidence.
- Repair round 1, not yet run: every PostgreSQL leg (R8) and 41 of the 43 removal mutants. The disk guard tripped
  at 13.9 GiB free.
- Hosted CI.
- Update for round 2: the coordinator has since run the 41 round-1 mutants (40 killed, B11 survived) and C02/C03
  (killed, guarded); round 2 kills B11. Not run on the round-2 head: `make test` and hosted CI.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
