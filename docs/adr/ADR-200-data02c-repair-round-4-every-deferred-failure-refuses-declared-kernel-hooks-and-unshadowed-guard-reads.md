# ADR-200: DATA02C repair round 4: every deferred failure refuses, declared kernel hooks, unshadowed guard reads

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), repair round 4, branch `data02c-fix4` from the PR #81 head b530dc16
- **Requirement ids:** contributor only (as ADR-191)
- **Spec:** canonical v0.9 §11.3, §11.4; D202 §4.3; ADR-194, ADR-197, ADR-199
- **Amends:** ADR-197 §1 (residuals), §2 (baseline refusals) and §3 (a failing deferred check "left to the caller's
  COMMIT"); ADR-197 and ADR-199 stay as written
- **Inputs:** the narrow re-review of round 3 at b530dc16 (READY WITH MINORS: MINOR-1..5, NIT-A..G; probes Q1-Q5,
  N1-N4, D1, G1; mutants R1-R21) and the coordinator's round-4 brief. ADR-197 §1's threat model stands: the guard is
  a detector among cooperating owners; containment is D-DATA02C-6.

## Context

Round 3 fired every pending deferred trigger in a rolled-back savepoint before `accept_change` returned, and left
a failing check to the caller's COMMIT. Two defects followed. PostgreSQL fires deferred events in queue order and
stops at the first error, so a kernel-writing trigger queued after a failing check was never judged, yet fired at
the caller's COMMIT once the caller fixed its own check (MINOR-2). And only `IntegrityError` and `RaiseException`
were caught, so every other SQLSTATE of a deferred check (an invalid parameter, a privilege error, a lock timeout)
escaped `commit_change` as a raw error where it used to be `commit_refused` (MINOR-3, a regression).

The baseline accepted a committed foreign trigger or rule on a kernel table. The kernel's own writes fired it, and
the post-write rebase absorbed its kernel rows (MINOR-1). The guard's catalog queries named `pg_locks`,
`pg_inherits` and the rest without a schema. The session's temporary schema is searched before `pg_catalog` for
relations, so a phase's temporary view could hide its locks and children, and a `search_path` could shadow the
functions (MINOR-4). The native attachment writer's conditions were tested only together, and it was bound to any
native post-assignment phase rather than to the registration's own `then` (MINOR-5).

## Decision

1. **Every deferred failure in the probe refuses (Z1, Z2).** PostgreSQL cannot go on firing deferred events after
   the first error in a statement, and there is no exact way to name only the pending events. So
   `Guard.settle_deferred` refuses the acceptance outright whenever a deferred check fails inside the forced
   savepoint:
   - a serialization failure or deadlock (`phase_guard.RETRIED`, also `acceptance._RETRIED`) propagates, and
     `commit_change` retries it as it does at COMMIT;
   - a connection that is closed, broken or no longer in its transaction propagates the error;
   - any other `psycopg.Error` first re-checks the counters, since the server keeps an aborted trigger's
     attempted insert, so a kernel write made before the failure is still `subtype_kernel_write`. Otherwise it is
     `CommitRefusal("commit_refused", "unavailable")`, with the error as its `__cause__`.

   In `commit_change` nothing runs between the probe and COMMIT, so the outcome is as before round 3:
   `commit_refused`, and never a raw error, for any SQLSTATE. An operational error in the probe (a lock timeout or
   a cancellation) is now a definite refusal rather than an unknown outcome, because nothing was committed. The
   behaviour changes for one kind of caller: one that runs `accept_change` or `accept_registration` in its own
   transaction while a deferred check of its own is still failing (a child whose parent it inserts later). It is
   now refused, where round 3 returned. No production caller does this. `commit_change` and the workbench run the
   acceptance first in their own transaction, and `accept_registration` has no production caller.

2. **No existing assertion changes for §1.** `test_a_commit_refused_for_a_row_then_wrote_is_a_definite_refusal`,
   the race and native classification tests keep `commit_refused` and its `ForeignKeyViolation` cause, and the
   connection is still idle afterwards.

3. **Unshadowed catalog reads (Z3, NIT-G).** Every catalog relation, function, type and operator in `_SNAPSHOT`,
   `_DEFINITIONS` and the new `_HOOKS` is named in `pg_catalog`. The operators are written as their functions
   (`oideq`, `int4eq`, `texteq`, `array_position`), the texts are built with `concat`, and the casts name
   `pg_catalog.text`. No temporary view and no `search_path` changes what the guard reads, and no GUC is set or
   restored. `pg_locks` (`pg_lock_status()`) is read once per snapshot, in a `MATERIALIZED` CTE.

4. **Declared hooks at the baseline (Z4).** `start` reads the non-internal triggers and every rewrite rule on the
   kernel tables (`kernel_hooks`). It refuses `phase_integrity_unavailable` unless they are exactly
   `INSTALLED_HOOKS`, that is `KERNEL_TRIGGERS` (the three `typed_document_reference` triggers on
   `j1_contract.job`, `cancellation_scope` and `root_budget`), each enabled (`O`), and no rule. This check is
   cheap and exact:
   - it is one catalog query, at the baseline only;
   - `tests/engine/canonical_commits/test_kernel_hooks.py` pins the constant to the packaged SQL, which declares
     145 triggers, three of them on kernel tables, and no rule;
   - internal (RI) triggers that subtype foreign keys add only check, and are not counted.

   A foreign trigger, a rule or a disabled kernel trigger committed before the acceptance is therefore refused
   before any validator code or kernel write runs. Changed test:
   `test_a_replaced_trigger_function_is_refused_without_any_table_lock` committed a foreign trigger first, which
   the baseline now refuses. It now replaces the installation's own `j1_contract.typed_document_reference()` with
   its own definition (`pg_get_functiondef`), so only the function's catalog row changes. The intent and the
   expected `subtype_kernel_write` are unchanged.

5. **Residuals stated (administrator, F-018 trust, D-DATA02C-6).** The fingerprint does not see these lock-free
   changes:
   - a kernel trigger's function replaced before the acceptance;
   - a function that such a trigger calls;
   - a domain constraint of a kernel column (`ALTER DOMAIN`).

   A concurrent administrator's lock-free change is seen at READ COMMITTED only. A SERIALIZABLE transaction's
   catalog reads use its snapshot (NIT-D). Taken by reflection, the counting call can cover raw inserts:
   `count(conn, t, n)` followed by exactly `n` raw inserts passes (NIT-C). That is the stated reflection residual.
   `LOCK TABLE … IN ACCESS SHARE / ROW SHARE / ROW EXCLUSIVE MODE` takes a row mode and is not flagged: ADR-199
   §1's "every mode that DDL, TRUNCATE and `LOCK TABLE` take" reads "every mode beyond the row modes" (NIT-F).

6. **A supplied `Dispatched` is copied (NIT-A).** `SubtypeValidators(installed)` copies the identity of a
   caller-supplied `Dispatched` with `_snapshot`, as `with_validator` does. A subclass of `Dispatched` is a
   `TypeError`.

7. **The native writer is bound to the registration's own `then` (Z5, NIT-E).** `_attachment_writer` returns the
   writer and `writing(conn, slot)`. `_phase`'s `then` enters `writing` for the whole call. The writer stores only
   when all of these hold:
   - the record is a mapping whose `artifact` is a mapping of kind `NativeHandleAttachment`;
   - the registration slot is set and is the slot whose `then` runs on this connection;
   - an acceptance view exists, a phase runs, the commits were assigned, and the dispatched type is exactly
     `NativeRegistrationValidator`;
   - `producer_ref` is a mapping equal to the dispatched reference.

   Anything else is `artifact_kind_owned` before the connection is touched. A non-mapping record or reference is
   no longer a raw `AttributeError`, `TypeError` or `ValueError`.
   `test_each_condition_of_the_native_writer_refuses_alone` breaks each condition alone, against stand-ins for the
   acceptance view and the store. The residual is deliberate: importing the private `_ACTIVE`, `_writing` and
   `_store_attachment`, or reflection, as D-DATA02B-9 states.

8. **NIT-B wording.** The guard docstring names the catalogs it fingerprints and no longer says "any changed
   definition".

9. **Tests (new; CI is their first run, host hold):**
   - `test_a_hook_the_installation_does_not_declare_cannot_be_guarded` (foreign trigger, rule, disabled kernel
     trigger; Q1);
   - `test_a_deferred_failure_of_any_sqlstate_is_commit_refused` (22023, 42501, 55P03; Q3);
   - `test_a_deferred_trigger_that_writes_a_kernel_row_and_then_fails_is_a_kernel_write` (D1, R8);
   - `test_a_deferred_failure_cannot_hide_a_later_kernel_writing_trigger` (Q2);
   - `test_the_guards_catalog_reads_cannot_be_shadowed` (a temporary `pg_locks`, a temporary `pg_inherits` with
     P1's child, and a `search_path` function; Q4, Q5);
   - the `grant` case of `DEFINITION_CHANGES` (G1);
   - `test_kernel_hooks.py` (2, offline);
   - `test_each_condition_of_the_native_writer_refuses_alone` (12; N1-N4, R16-R20, NIT-E);
   - `test_a_supplied_dispatched_entry_has_its_identity_copied` (NIT-A).

## Consequences

- A cooperating owner's deferred failure is always a typed refusal, and no deferred trigger can hide behind one.
  A caller-transaction user of `accept_change` must satisfy its own deferred checks before it calls.
- A database with a foreign hook on a kernel table cannot accept anything until the hook is removed. Fail-closed,
  administrator action.
- Verification is CI's. Under the host hold no pytest or database ran: only `ruff`, `ruff format --check` and
  `mypy --platform linux`. The fail-before and 15 removal mutants are scripted and pending (run ledger).

## Alternatives considered

- Firing each deferrable constraint by name (`SET CONSTRAINTS <name> IMMEDIATE`, one savepoint each) so that a
  first failure does not stop the rest: rejected. The pending events cannot be enumerated, and nameless or
  ambiguous constraint names make it inexact.
- A transaction-local `search_path = pg_catalog, pg_temp` around the guard's reads: rejected. It takes extra
  statements and a GUC restore, and qualified functions are exact without it.
- Recording the foreign-hook gap as a residual only: rejected. The exact check costs one query.

## Revisit trigger

A packaged migration that adds or changes a trigger or rule on a kernel table (`test_kernel_hooks.py` fails), a
production caller of `accept_change` inside its own transaction, or D-DATA02C-6 (a restricted phase role that
would replace the detector).
