PR-Identity: ADMIN02

## ADMIN02 — Finite bulk and full original-origin operator work/access surfaces

Contract: `docs/tickets/140_ADMIN02__finite-bulk-and-full-original-origin-operator-work-access-surfaces.md` (with the
2026-11-17 B22 amendment and the 2026-12-26T16:36:10Z dispatch note). Base: 4fd5f30e (the DATA00J2 tip) + dispatch
b76adef4.

Requirements stamped:
- **REQ-P2-ADMIN-0015** `met-engineered(D-ADMIN02-3, D-ADMIN02-4, D-ADMIN02-5, D-ADMIN02-9)`
- **REQ-P2-ADMIN-0019** `met-engineered(D-ADMIN02-5)`

Only the engineered and fixture layers are reached; the mounted and staging legs are deferred.

**Status: partial.** The owned durable identity store leg (D-FUND03-2, B22) is continuation 3 (D-ADMIN02-1,
ADR-214). The fail-before and the 57 written removal mutants are pending under the 2026-12-26 disk hold.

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
- Shipped runtime: `Runtime.bulk`, `.access` and `.filters` are `None`, so every route is a typed 503. There is no
  grant (F-018) and no panel (F-054).

### Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 typed interfaces, sole writers, disabled states | engineered | fixture | met-engineered(D-ADMIN02-5) | typed-503 tests; `test_bulk_routes.py`, `test_access_and_filter_routes.py`, `test_duty_register.py` |
| AC2 oracles; removal kills | fixture | fixture (oracles) | partial | the route, unit and PostgreSQL tests pass; fail-before and mutants pending (hold) |
| AC3 mounted parity, real transactions, current-control paths | staging | fixture | met-engineered(D-ADMIN02-5) | `tests/engine/workbench/jobs/test_operator_surfaces_pg.py`, `test_duty_work_pg.py` over the real job owner |
| Human and gate legs | engineered | engineered | met-engineered(D-ADMIN02-5, D-ADMIN02-7) | DEFERRALS |
| B22 durable identity store | engineered, fixture | — | not done (D-ADMIN02-1) | ADR-214 plan |
| Universal | agentic | — | partial; CI pending (coordinator) | lint, offline tests, validator |

### Verification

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
- **Noted:** D-FUND03-2, D-AMEND01-2/D-OPS02-1, D-ADMIN01B-2, D-OPS02-10, D-DISC01A-6, D-CODEORG01-3, D-DISC01B-3 and
  D-OPS03-10.

### Not done or unverified

- The durable identity store and its writer grants (D-ADMIN02-1).
- The fail-before and the 57 removal mutants (disk hold; the coordinator runs them after).
- The mounted panels, staging, human and source evidence.
- Hosted CI.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
