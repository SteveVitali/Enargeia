# ADR-214: The durable identity store plan (D-FUND03-2) behind the same `IdentityAuthority` API

- **Status:** Proposed
- **Acceptance:** ADMIN02 continuation 3 accepts or amends this plan when it builds the store, before the ticket
  is pushed.
- **Date:** 2026-12-26
- **Ticket:** ADMIN02 (140); its B22 leg of D-FUND03-2 and of D-AMEND01-2
- **Requirement ids:** none of its own. It serves D-FUND03-2, D-AMEND01-2, D-CODEORG01-3 and D-DISC01B-3.
- **Spec:** the ticket's 2026-11-17 amendment (B22) and 2026-11-26 routing note; ADR-070 §4 and ADR-071 §4 (the
  store lives in `engine.database` and the interface is Django-free); ADR-085 §2 (ADMIN02 shapes the durable
  interface and decides the internal import); ADR-014 (AM-02), ADR-132 (the durable policy records pattern).

## Context

The ticket owns the durable identity store: principals, memberships, credentials, challenges and mailbox evidence
in the J1 tables, behind the same FUND03 `IdentityAuthority` API, with no second identity authority. It also owns
the minimum writer grants on the tables it writes (its leg of D-AMEND01-2).

The first run and continuation 1 built the operator surfaces (ADR-212) on the in-process store. The 2026-12-26
disk hold forbids PostgreSQL tests, which this store needs, so continuation 2 writes only records.

`engine.security.identity` is an internal subpackage (`INTERNAL_SUBPACKAGES` in
`tests/architecture/test_dependency_rules.py`). A store in `engine/database/` that imports
`engine.security.identity.store` is reported as an internal import.

## Decision (the plan continuation 3 follows)

1. **Home.** The PostgreSQL store is `engine/database/` (ADR-070 §4; `database -> security` is allowed), in a
   module named by its responsibility (for example `engine.database.identity_records`). It is added to the module
   map, the review checker and the layer table in the same change.
2. **Public seam, no exception.** The store interface is exported through a public seam rather than recorded as
   an internal-import exception:
   - the identity package root exports, lazily, the interface type continuation 3 shapes from `IdentityStore`'s
     readers and writers (rows, indexes, the one lock or transaction scope, the rate windows);
   - the root stays Django-free, and the child-process test is extended to the new name;
   - `INTERNAL_SUBPACKAGES` is unchanged.
3. **Same API.** `IdentityAuthority` takes its store by construction, with the in-process store as the default.
   Every flow module (`signup`, `sessions`, `api_keys`, `account_actions`, `recovery`, `email_change`,
   `challenges`, `generations`) and every public name stays as it is. There is one authority with two store
   backends, not a second authority. `membership_generation` (ADR-212 §1) is one of the readers.
4. **Semantics on PostgreSQL.**
   - Single-use challenges and codes are atomic under concurrent sessions: one transaction, row locks, compare
     and set on generations.
   - Generation advance and re-binding are one act.
   - Revocation is visible on the next check.
   - A lost commit outcome fails the authority closed, as `DatabaseRecordStore` does (ADR-132).
   - Tenantless principal documents go through the AM-02 writer-only path (`validated_writer`; F-003,
     D-FUND03-4).
   - The J1 `document` evidence cites typed authority rows: the sealed `F1.UseEvaluation` row exists
     (`DatabaseRecordStore.record_evaluation`), but the `F6.RetentionDisposition` row is still owed (D-OPS03-1).
     Where the installed schema has no home, continuation 3 stops at that point, keeps the authority in process
     for the rest, and routes the gap to the operator, as OPS03 did (ADR-132). It never invents a table.
5. **Bounds.** The durable store bounds or expires rate windows and records (D-CODEORG01-3). A test shows the
   number of tracked keys stays bounded under many distinct identifiers.
6. **Grants.** No F-018 decision is recorded, so no runtime grant ships (D-ADMIN02-7). Tests grant the writer only
   in throwaway databases (`tests/support/` builders, as `policy_store.py` does). The owed minimum grants are
   listed in the D-AMEND01-2 note.
7. **Wiring.** The workbench wires the store, so continuation 3 adds `workbench -> database` to the layer table by
   its own ADR (ADR-070 §4). The shipped runtime connects no database.
8. **Verification.** The whole identity and authorization suite (`tests/engine/security/identity/` and
   `tests/engine/security/test_authorization.py`) runs on both backends through an autouse backend fixture, with a
   teardown mirror check (the ADR-132 pattern). Restart, concurrency and revocation cases are added, along with the
   AMEND01 writer matrix with the test-only grants. All of this waits for the coordinator to lift the disk hold.

## Consequences

- D-FUND03-2 stays PARTIAL until continuation 3 lands. D-ADMIN02-1 tracks the leg.
- The operator surfaces need no change: the access owner reads `IdentityAuthority` only.
- If the installed schema cannot hold some identity record, part of the identity stays in process, and that is
  recorded rather than worked around.

## Alternatives considered

- **A narrow, seeded internal-import exception.** It is smaller, but it makes a private module a cross-layer
  contract. Rejected in favour of a public seam.
- **The store inside `engine.security`.** `security -> database` is not an allowed edge, and ADR-070 §4 places
  the store in `engine.database`. Rejected.
- **A second identity authority over PostgreSQL.** The contract forbids it. Rejected.

## Revisit trigger

Reopen when any of these happens:

- continuation 3 finds the installed J1 tables cannot hold a record the flows need;
- the operator decides F-018 or D-OPS03-1;
- the shape of the store interface would change a public `IdentityAuthority` name.
