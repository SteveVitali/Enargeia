# ADR-132: Durable policy records in the installed schema, and what it cannot hold

- **Status:** Proposed
- **Date:** 2026-12-21
- **Ticket:** OPS03 (121) continuation, branch `ops03-work2` from 839545a7
- **Requirement ids:** none new (FUND04's REQ-POL-0001/0003/0004/0009 registry, persisted part)
- **Spec:** DEFERRALS D-FUND04-2 (row and its ADR-108 dated notes); F1 logical storage
  (packets/FUND04/prose.md line 40: "append-only `SourceResource`, `PolicyEvidence`,
  `AdmissionDecision`, `FieldPolicy`, `LifecycleTransition`, `UseEvaluation`, `ExceptionCase` and
  `CorrectionDirective` records, with a permitted mutable current-version index"); pinned J1 SQL
  `engine/database/core_contract/sql/core_base.sql`, `core_tail.sql`; AM-02 (ADR-014); ADR-009,
  ADR-108, ADR-131; LEDGER GATE DECISIONS B15-B18, B22; F-018; DEFERRALS D-AMEND01-2, D-OPS02-1
- **Amends:** ADR-009 §4 ("The registry is in-process ... durable persistence is D-FUND04-2"),
  for the records named in §1 below only

## Context

D-FUND04-2 asks that the registry's records persist behind the same `PolicyRegistry` /
`PolicySource` API, with one set of rules, and that the whole use-policy suite pass against
PostgreSQL. The coordinator's brief for this continuation binds the store to the installed schema
(`g2_contract.validated_record`, its catalog, the AM-02 tenantless writer path), forbids any
pinned-SQL change, and says to stop on a record type the installed schema cannot hold, record the
constraint and do the rest. The OPS03 dispatch note adds: no grant, role or policy until the
operator's F-018 decision.

Reading the pinned SQL record type by record type:

| record | installed home | constraint |
|---|---|---|
| `F1.SourceResource`, `F1.FieldPolicy`, `F1.AdmissionDecision` | `validated_record`, identity `id+version` | catalog rows core_base.sql:502-504 |
| `F1.UseEvaluation` | `validated_record`, identity `id`, version key `''` | catalog row core_base.sql:505; CHECK core_base.sql:75 |
| `F1.LifecycleTransition`, `F1.ExceptionCase` | none usable | `validated_record.record_type` REFERENCES `g2_contract.schema_catalog` (core_base.sql:53), which has no row for them (core_base.sql:502-506). The J1 document catalog has them (core_tail.sql:11, 13; document FK core_tail.sql:217), but `check_document_authority_refs` (core_tail.sql:221-230) refuses a document whose `policy_binding_id` is not an actual `F1.UseEvaluation` row and whose `retention_disposition_id` is not an actual `F6.RetentionDisposition` row. No use evaluation governs the registry's own records, and inventing one would be fabricated authority. |
| FUND04 `Delegation`, `SourceHold`, `CustomerEntitlement` | none | FUND04-internal records (ADR-009 §3), not F1 schema types: no row in either catalog (the `g2_contract.schema_catalog` INSERTs of core_base.sql:502-545 and the `j1_contract.schema_catalog` INSERTs of core_tail.sql, lines 2-628; checked on an installed database by the durable tests), so neither `validated_record` nor `document` can be typed as one. |
| registry facts about a record: a decision's purpose class, recording actor; a resource's proposer | none | `validated_record.body` is the exact F1 record (core_base.sql:60; the version key is "never inserted into body", :55; the body is validated against the F1 schema) and the table has no other column for them; the evaluator needs the purpose class (`evaluation.py` `_current_entry`) and the write guards need the proposer (`registry.py` `_no_self_admission`). |

So the installed schema cannot restore a registry: a lifecycle state, a hold, a delegation, an
entitlement, an exception or a decision's purpose class would be lost on restart. Restart-safe and
multi-process policy *authority* is not achievable without a storage decision this worker may not
make.

## Decision

1. **The registry keeps its authority in process and writes through a record store.**
   `PolicyRegistry(appointments, *, store=IN_PROCESS)`. Every write runs its unchanged rules on a
   working copy of the state (`_State.copy()`, under the one lock); `_commit(now, *records)` hands
   the store the records the write created that have an installed home, and only after the store
   returns does the copy become the state and the epoch advance. A write the store refuses is
   refused whole (nothing in memory, nothing in the database). The in-process store
   (`durable_records.IN_PROCESS`) persists nothing: the fixture backend. One evaluator, one rule
   set, one API; no second registry.
2. **`DatabaseRecordStore` (engine/use_policy/durable_records.py) persists the four holdable F1
   types** as the G2 pattern the other owners already read (OPS01 readmission citations,
   ADR-117 §4; OPS02 current records). It first checks each body against its F1 type
   (`SourceResource`/`FieldPolicy`/`AdmissionDecision.from_json`) and the identity the record
   claims; an `F1.UseEvaluation` is stored only by `record_evaluation`. Then per write, in one
   transaction, one `commit_point` whose `sequence` is allocated by advancing the registry control
   scope's `knowledge_high_water` (`UPDATE ... RETURNING`: the row lock serializes every writer of
   the scope and keeps the scope's high-water mark true; commit order whatever the records'
   timestamps say); per record a tenantless `validated_record` row
   (`storage_revision` 0, the exact body, `body_sha256` over its canonical codec bytes, the F1
   schema source digest as `validator_contract_sha256`, `validated_at` the recording clock, a
   caller-supplied `retention_disposition_ref`); a `record_edge` `supersedes` row from a decision
   version to the one it supersedes; and the object's `semantic_head` moved by compare-and-set
   from the version the registry holds current (a decision: its `supersedes`; a field policy: the
   prior current version). Storage ids are deterministic per `(type, id, version)`, so a second
   write of a version meets the primary key. A registry that does not know the stored head
   (another process, or a restarted one) is refused (`StoreConflict`) rather than forking the
   stored history. Only inserts are issued, except the head, the one mutable index F1 permits,
   and the high-water advance. The connection state is explicit: a default store needs an idle
   connection and commits each write itself; `nested=True` makes each write a savepoint of the
   caller's transaction (the tests). A write refused before its commit raises `StoreConflict`
   (history or identity) or `StoreUnavailable` and stores nothing; an error after the last
   statement leaves the outcome unknown, so the store refuses every later write and the registry
   **fails closed**: it refuses every write and `snapshot()` is `None`, so `evaluate_use` and
   `gate` answer `policy_service_unavailable` (the row may be stored while memory lacks it).
3. **Evaluations.** `DatabaseRecordStore.record_evaluation(evaluation)` stores only the exact
   sealed object `evaluate_use` produced, as its unversioned `F1.UseEvaluation` row (version key
   `''`, `object_id` its id) of the evaluation's own tenant, with its own head; a tenant row needs
   that tenant's context. Tenantless records are refused under a tenant context.
4. **What is not stored.** `durable_records.UNSTORED_WRITES` names the writes whose records have no
   installed home (transitions, exceptions, delegations and their revocation, holds and their
   release, entitlements and their revocation). They advance the in-process epoch and write no
   row, so the durable commit sequence counts stored writes only.
5. **Grants: none added.** Reading: B22 moves D-AMEND01-2's writer grants to "whichever ticket
   first writes each amended table", and this store is the first writer of tenantless
   `validated_record` rows; but the OPS03 dispatch note (2026-12-21T19:17:56Z) defers every grant,
   role and policy to the operator's F-018 decision (D-OPS02-1), and nothing mounts the store at
   runtime. So no grant is added and the minimum is recorded as owed: for the
   `validated_writer` role, USAGE on `g2_contract` and `j1_contract` (the J1 preference-body guard
   on every `validated_record` insert runs as the writer, core_base.sql:1150), SELECT and INSERT
   on `validated_record`, `record_edge` and `commit_point`, SELECT/INSERT/UPDATE on
   `semantic_head`, SELECT/UPDATE on `control_scope` (the high-water advance), plus
   `require_row_security` accepting exactly those. The tests grant these (and INSERT on
   `control_scope`, to create each registry's scope) to the bound writer role only in throwaway
   databases, like the AMEND01 behaviour world.
6. **Tests.** The use-policy conftest runs every test of the package twice (`policy_backend`):
   in process, and with each registry's `DatabaseRecordStore` on the validated writer's
   connection to a row-security database (deferred keys checked at each statement), rolled back;
   at teardown each store must hold exactly its registry's resource, field-policy and decision
   versions, bodies, supersessions and current heads. A database is one deployment's identity
   space (the unique key core_base.sql:66 has no scope), so the two independent registries some
   tests make get one database each. `tests/engine/use_policy/durable/` adds the durable cases:
   exact bodies, versions, supersession, heads and dense commit order; unstored writes; a refused
   store write leaving the registry unchanged; a second registry refused at the head; restart
   (a new connection reads exactly what was committed); two concurrent writers serialized onto
   distinct commit points; the evaluation row and its tenant; body/identity and connection-state
   refusals; an unknown commit outcome failing the registry closed; the installed schema's
   refusals above. **Existing tests changed (intent and assertions kept, flagged):** three construction
   sites now call `tests.support.use_policy.new_registry(...)` instead of `PolicyRegistry(...)`
   (`test_registry.py::test_no_appointment_records_nothing`,
   `test_registry_write_guards.py` lines 351 and 465) so they run on both backends; no assertion
   changed.

## Consequences

- The F1 records the registry writes and the evaluations a caller stores are now durable G2 rows
  that OPS01's readmission citations, OPS02's current-record checks and J1 documents'
  `policy_binding_id` (D-FUND03-2) can name; cross-process forks of those histories are refused.
- The registry's authority is still in process: a restart loses lifecycle states, holds,
  delegations, entitlements, exceptions, decision purpose classes and proposers, and the stored
  rows alone do not rebuild it. D-FUND04-2 stays PARTIAL; the storage decision is D-OPS03-9.
- The in-process and durable epochs differ (the durable sequence counts stored writes only), and
  a gate still reads the in-process snapshot. "Epoch advance visible to the next gate" holds in
  process only.
- A store given a connection already inside the caller's transaction writes a savepoint the
  caller decides; the registry cannot see a later rollback (documented on the class).
- Each write copies the registry state (linear in its size): adequate for the fixture layer.
- The registry's epoch is not `control_scope.policy_epoch` (OPS01's current-control epoch, an
  installed column): the durable store neither reads nor drives it, because the authority whose
  epoch the gate checks is still the in-process one.

## Independent review (fresh context, read-only) and dispositions

Repaired: `persist` stored any body (now type- and identity-checked); a connection already in a
transaction silently turned writes into savepoints (now explicit `nested`); an unknown commit
outcome diverged memory from the database (now fail-closed); a private advisory-lock allocator
bypassed `knowledge_high_water` (now the scope row's high-water advance); the suite's postgres run
never compared memory with the database nor checked deferred keys (now both); the
`UNSTORED_WRITES` text for transitions and exceptions named only the catalog (now also the J1
document trigger); `_State.copy` named its list-valued fields (now generic).
Residuals, recorded and not repaired: `record_evaluation` does not bind an evaluation to the
registry that sealed it (a sealed evaluation of another registry can be stored in this scope);
the registry lock is held across database I/O with no `lock_timeout`; `records()` (an inspection
read) loads `body` through psycopg's jsonb loader, not the codec; a tenant evaluation's id is in
`semantic_head`, which has no row security (privilege isolation only); `decision_epoch` and
`exception_opened` are set after the store write; every package test also runs twice when it
makes no registry; the concurrency test's 1 s wait could be short on a loaded host.

## Alternatives considered

- **New catalog rows** for `F1.LifecycleTransition`/`F1.ExceptionCase` and invented ones for the
  FUND04 records: changes verified catalog content and invents schema URIs. Not this worker's
  decision; offered to the operator (D-OPS03-9).
- **A new schema** (a policy-registry journal table): AGENTS.md lets a new schema avoid the
  pinned digests, but it is a canonical storage design (a second home for F1 records beside G2,
  with its own row security) outside the brief's "installed schema" bound. Offered to the operator.
- **J1 documents for transitions and exceptions** with a bootstrap evaluation and disposition:
  fabricated authority. Rejected.
- **Encoding registry metadata in free text columns** (`effect_key`, `commit_id`): misuses G2
  columns. Rejected.
- **Replaying stored writes to rebuild state**: impossible without the unstored records.

## Revisit trigger

The operator decides D-OPS03-9 (a home for transitions, exceptions, FUND04 delegation/hold/
entitlement records and the registry's record facts), or the F-018 decision assigns the writer's
grants (D-OPS02-1, D-AMEND01-2); then the registry loads its state from the store and the
restart and multi-process authority legs of D-FUND04-2 are verified.
