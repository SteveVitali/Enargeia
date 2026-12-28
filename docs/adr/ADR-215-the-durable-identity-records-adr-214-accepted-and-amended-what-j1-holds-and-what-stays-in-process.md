# ADR-215: The durable identity records: ADR-214 accepted and amended; what J1 holds and what stays in process

- **Status:** Accepted
- **Date:** 2026-12-28
- **Ticket:** ADMIN02 (140), continuations 3 and 4; its B22 leg of D-FUND03-2 (D-ADMIN02-1) and of D-AMEND01-2
- **Accepts and amends:** ADR-214 (pushed in PR #85, so it is not edited)
- **Requirement ids:** none of its own. It serves D-FUND03-2, D-ADMIN02-1, D-ADMIN02-8, D-AMEND01-2 and
  D-CODEORG01-3.
- **Spec:** the ticket's 2026-11-17 amendment (B22); ADR-070 §4, ADR-071 §4, ADR-085 §2, ADR-014 (AM-02),
  ADR-132 (the durable policy records pattern), ADR-212 (the grant book), ADR-214.

## Context

ADR-214 planned the durable identity store. Continuations 3 and 4 built it: the store seam (203d9464), the J1
backend `engine.database.identity_records.IdentityRecordStore` and the two-backend test run. G1 (f5326e8a) made a
grant in force only under its subject's current membership generation. The installed J1 schema turned out to hold
only part of the identity, and four points need the operator's reading.

## Decision

1. **ADR-214 §§1-3, 5, 6 and 8 are accepted as built.**
   - The backend is `engine/database/identity_records.py` (`database -> security`, already allowed). It is a
     target-layout package module, so `check_review.py live` accepts it without a map row, as OPS03's
     `durable_records` was. The layer table is unchanged.
   - The seam is public and lazily exported: `IdentityRecords`, `IdentityChange`, `RecordChange`,
     `StoredIdentity`, `IdentityRecordsUnavailable` and `IN_PROCESS_RECORDS` from `engine.security` (through
     `engine.security.identity.store`, which stays Django-free). `INTERNAL_SUBPACKAGES` is unchanged. The
     Django-free child-process test now covers `engine.database.identity_records`.
   - `IdentityAuthority(..., store=...)` takes the backend; the default `IN_PROCESS_RECORDS` keeps the whole
     authority in process. Every flow module and public name is unchanged. There is one authority.
   - `RateWindow` is bounded (`RATE_KEYS_MAX` = 4096 keys; a key is forgotten once its hits expire; a full table
     counts a new key as exceeded until a tracked key expires). `tests/engine/security/test_rate_window.py` proves
     the bound.
   - No grant ships. Tests grant the validated writer only in throwaway databases (`tests/support/identity_store.py`).
2. **What one act stores (ADR-214 §4, as built).** Each outermost hold of the store's lock is one act. On exit the
   store projects every row the act changed into its J1 record and hands the backend one `IdentityChange`, which
   is written in one transaction in `RECORD_ORDER`:
   - `g2_contract.tenant` (`auth_generation`, `state`);
   - immutable `j1_contract.document` evidence: `J1.MailboxVerification`, `G3.RecoveryRequest` (one document per
     request and state, with no conflict clause, so a state is stored once across processes), and `G3.Principal`,
     `G3.Membership` and `G3.CredentialMetadata` bodies (content addressed);
   - the current rows `j1_contract.principal`, `membership` and `credential`, inserted or updated only by
     compare-and-set from the state the act read.

   A refused write restores the act's rows and fails the act with `identity_store_unavailable` (503). An unknown
   commit outcome also fails the authority closed: every later act is refused. Authentication, current authority
   and `membership_generation` re-read the stored rows at every check.
3. **Amendment: what stays in process.** J1 has no home for credential verifiers, password hashes, session
   timestamps and scopes, challenge verifiers, replayable effects, idempotent actions, signups or rate windows.
   These stay in process, so a restarted process authenticates nobody it did not itself issue a credential to.
   Restart-safe login, multi-process sessions and API keys are therefore not delivered. D-FUND03-2 and D-ADMIN02-1
   go to PARTIAL, not DONE. Following ADR-214 §4, no table was invented.
4. **Amendment: the tests that plant rows run in process only.** 18 identity tests (98 cases) plant or tamper with
   the authority's in-process rows outside an act (fixture rows, forged generations, rebound principals). Such a
   row never reaches the durable records, so on the durable backend the stored rows answer and the check fails
   closed. These tests carry `tests.support.identity_store.in_process_only`, an explicit backend selection; no
   assertion changed. Every other identity and authorization test runs on both backends, with the teardown mirror
   check. The durable cases those tests cannot cover are `tests/engine/security/identity/durable/`.
5. **Amendment: the workbench wiring is deferred (ADR-214 §7).** No `workbench -> database` edge is added. The
   shipped runtime connects no database and builds its `IdentityAuthority` in process. Wiring the backend needs a
   connection, the shipped writer grants (F-018, D-ADMIN02-7) and the real policy and retention rows (below). It
   moves to a new row, D-ADMIN02-10.

## Operator findings (each a DEFERRALS row for the operator's reading)

- **F-A, the mailbox-ref translation (D-ADMIN02-11).** In process, `_Principal.verified_email_ref` is the id of
  the mailbox evidence. J1 reads the `G3.Principal` body's `verified_email_ref` as the verified mailbox itself
  (`core_tail.sql:291`), and the row's `verified_mailbox_evidence_id` as the evidence. The store translates: the
  body carries the mailbox, and the row cites `J1.MailboxVerification/<evidence id>`. This is the reading the
  installed trigger accepts. Whether it is the G3 field's intended meaning is the design owner's call.
- **F-B, J1 holds only part of the identity (D-FUND03-2 PARTIAL).** See §3. Restart-safe credentials need a home
  the installed schema lacks, for example a verifier table under its own grant. That is a schema decision, not a
  worker's.
- **F-C, grant reactivation (D-ADMIN02-12).** G1 keys a grant to the membership's `scope_revision`, read only
  while the principal is active. A compromise suspension answers `None` (the grant is out of force). The accepted
  compromise recovery advances the principal's security generation but keeps the membership revision. So a grant
  issued before the suspension is in force again after recovery: generation 0, then `None`, then 0, reproduced on
  the in-process backend. The most restrictive repair is to bind the grant to the principal's security generation
  too, or to advance the membership revision at recovery. Either changes the grant contract (ADR-212), so it is
  routed to the operator rather than chosen here.
- **F-D, the synthetic F6 row (D-OPS03-1).** Every document cites a `policy_binding_id` and a
  `retention_disposition_id` that the caller supplies. The tests use one synthetic tenantless `F1.UseEvaluation`
  and one synthetic `F6.RetentionDisposition` validated record. They stand in for rows that the policy owner and
  the retention writer (still owed, D-OPS03-1) must produce, and are never evidence of a real decision. A
  production caller needs real rows, and a reading of whether one binding may cover every identity document.

## Consequences

- D-ADMIN02-1, D-FUND03-2 and D-CODEORG01-3 are PARTIAL. D-ADMIN02-8's re-check leg is closed by G1, which leaves
  the production provider and F-C.
- The durable tests are restart, a stored compare-and-set conflict, a stored revocation seen on the next check
  (credential, principal, membership and tenant), a lost commit outcome failing closed, single-use recovery
  records and the writer matrix. They are guarded and their removal mutants are recorded in the run ledger.
- Operator surfaces are unchanged.

## Alternatives considered

- **A verifier or session table added by this ticket.** It would invent schema. Rejected (ADR-214 §4).
- **Running the row-planting tests on PostgreSQL by also writing the planted rows.** That would test a fixture
  writer, not the store. Rejected in favour of an explicit in-process selection plus dedicated durable cases.
- **Fixing F-C here.** It changes the grant contract. Routed to the operator.

## Revisit trigger

Reopen this ADR on any of these: an operator reading of F-A to F-D; the F-018 decision; a schema home for
credential verifiers; the ticket that wires the workbench to a database.
