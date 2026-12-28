# ADR-222: OPS04 repair round 1: bound release decisions, live-rule journal replay, fresh reads, redacted secrets and one ARCH-C17 visibility rule

- **Status:** Proposed
- **Date:** 2026-12-28
- **Ticket:** OPS04 (141), repair branch `ops04-fix1` from d158bdab (PR #86)
- **Requirement ids:** REQ-POL-0010, REQ-JOB-0002, REQ-OPS-0002 (layers unchanged: fixture/engineered only)
- **Spec:** ticket 141 AC1-AC5, AC-UI; G4 `/release_guard`, `/repair_steps`, G4-JOB-24; G5 Rollback row
  and §6; B71; ADR-219, ADR-220, ADR-221; the OPS04 review (5 MAJOR, 11 MINOR) and audit (11 findings)

## Context

The independent review and the adversarial audit of d158bdab found CI red (two exact tables not
extended), a repair ledger that accepted a re-dated copy of its authorized decision and re-spent
decisions across repairs, a journal that replayed without the live rules and read empty under a
tenant context, a stale registry that kept serving, name-only secret detection that echoed values,
self-declared evidence classes, incidents resolved on stale evidence, held paths matched by raw
spelling, and an ARCH-C17 owner whose reads and heads disagreed. ADR-219 to ADR-221 are pushed and
immutable; this ADR records the corrections.

## Decision

1. **Release and repair** (`engine.release.repair`, `guard`). `deploy_observe` observes exactly the
   authorized decision: `decision_digest` (SHA-256 of the codec bytes of every `ReleaseDecision` member
   except `state` and `actual_deployed_artifact_digest`) must equal the authorized one, so expiry, plans,
   release owner, reviewer and compatibility ref cannot be swapped, and expiry is judged on the authorized
   value. Proposal digests and decision IDs are spent ledger-wide (`proposal_reused`, `decision_spent`).
   The semantic signer, the policy signer and the release owner are three distinct principals
   (`approvals_not_independent`); the proposal author never records `regression`, `sandbox_replay` or
   `semantic_policy_impact` on its own proposal (`self_review`). A failing result is kept per artifact
   across the ledger (`failing_result_flipped`); a pass needs a new artifact version, so `propose` is open
   again while the bound artifact has a failing result. Step times strictly increase
   (`step_time_not_after`, `time_invalid`). `release_authorization` is recorded by the decision's
   `release_owner_id` (`actor_not_release_owner`) and names the deployer (`deployer_id`: appointed G5
   deployer, not the author, the release owner or an agent; `deployer_required`); only that deployer
   records `deploy_observe` (`deployer_not_named`). G4's `ReleaseDecision` has no deployer member, so the
   deployer is named on the ledger's authorization record bound to the decision's digest (a reading,
   routed in D-OPS04-12). Rollback needs the current-control witness and `Current.schema_compatibility_ref`
   equal to the decision's (`rollback_control_unavailable`, `rollback_schema_incompatible`); otherwise a
   declared forward plan makes it forward repair required, else the denied observation is recorded with
   `recovery_unplanned` and the repair is `recovery_blocked` before the call raises. A naive decision or
   approval time denies (`time_invalid`) and never raises. The runtime proof of a rollback is D-OPS04-10.
2. **The policy-registry journal** (`engine.use_policy`). `writes_after`, `journal_head`, `load` and
   `refresh` refuse a tenant context with `TenantContextRefused` (a `StoreUnavailable`, nothing read).
   Replay re-makes each row through its live write method at the row's recorded time with the loading
   registry's appointments (same transition table, delegations, independence, time and hold rules); the
   live write must reproduce the row exactly. A row those rules refuse fails the load with
   `ReplayRefused(epoch, kind, reason)`; a row that is not its kind's record stays a `RecordError`.
   `_apply`'s hold-history copy is removed: `install_hold`/`release_hold` hold that rule and replay runs
   them (the M17 guard is now theirs and is mutant-pinned). **Freshness: refresh first.** Before serving,
   `snapshot()` reads the store's `journal_head`; behind it, it refreshes; a head it cannot read or a
   refresh that fails answers `None` (unavailable policy source), never the stale state.
   `require_fresh()` raises `StaleRegistry` instead. The head compare-and-set (M19) is pinned by a
   fact-less direct-store test.
3. **ADR-219 correction.** ADR-219 §2 ("append-only for every role, the superuser included") overstates.
   The trigger refuses UPDATE, DELETE and TRUNCATE by ordinary roles. The table owner can disable or drop
   it, and a superuser can bypass it (for example with `session_replication_role = replica`). The
   verifier reports a disabled trigger (`disabled_trigger_problems`, already tested); replica-mode DML
   leaves no catalog trace, so it is deferred (D-OPS04-13).
4. **Compatibility.** A configuration entry is secret-like by name or by value (URL userinfo, known key
   shapes, high-entropy tokens; `secret_reason`); its value is never recorded: `observed` is `REDACTED`
   and the reason `secret_value_in_configuration:<why>`. A role that reaches a superuser or `BYPASSRLS`
   role by membership (`pg_has_role(..., 'MEMBER')`, whatever its inherit or set options) is
   `role_reaches_privileged`. Evidence classes: this package mints only `design` and `fixture`
   (`evidence.require_mintable`, used by `build_matrix` and `OperationalBook.record`); `staging`, `live`
   and `human` need a sealed observation from their owner seam (`OBSERVATION_OWNERS`), none connected
   (`evidence_owner_unconnected`, D-OPS04-11). A check may still ask for those classes.
5. **Operational records.** `passes` is decided by the latest record at the class (observed or not) and
   is withdrawn by any later failed record of the kind and subject. `resolved` needs a passing canary
   observed after detection and a passing review after that canary; the incident keeps
   `resolved_class` and `resolved_on`.
6. **Licenses.** Held paths are matched after `normalize_path` (NFKC, format characters removed,
   backslashes, `//`, `.`, `..`, case folded). A file's category must be its path's (`path_category`:
   fixture directory, data extension or data directory, else software; `category_mismatch`). The manifest
   is checked: `manifest_empty`, `file_repeated`, and `artifact_digest_mismatch` against
   `manifest_digest` (codec bytes of the sorted `[normalized path, digest]` pairs). `NO_PUBLICATION`
   still refuses everything.
7. **ARCH-C17/C18 owner.** One visibility rule: a record belongs to its author within the tenant and realm
   (the namespace of the recording command's own receipt) for reads, history, list and the
   compare-and-set. Another member's same-name write is its own record and never moves the author's head.
   Any exception from a source, and a metric record or event whose time is not an aware instant, is a
   typed 503 (ADR-221 §4's wording now holds). A NUL anywhere in a submitted Ref is 400 `nul_character`.
8. **CI tables.** `ORIGINAL_BUILTIN_BASE` gains the three policy-registry errors and the dumps allowlist
   exact list gains `engine/release/records.py`; neither test is weakened.

Changed existing assertions (intent kept): the repair tests advance time per step and authorize as the
decision's release owner; the failing-result test now refuses the flip and passes on a new artifact; the
operational and license tests record `fixture` evidence and build manifests whose digests reproduce; the
secret test expects the `:name` reason; the member list test expects an empty page with no omission; the
PG journal tests and the suite's rebuild comparison load with the registry's appointments.

## Consequences

The release ledger, journal and owner now refuse every reproduced attack at the fixture layer. A loading
registry must be given the appointments the history was written under. Every `snapshot()` on a journaled
store reads the head first (one indexed query). ARCH-C17 records are per author; a tenant-wide shared
evaluation would need a receipt rule that discloses another member's receipt. Nothing ships a grant.

## Alternatives considered

Refusing stale reads instead of refreshing (rejected: refresh is atomic and keeps reads available).
Recording a write authority per journal row (rejected: replay through the live rules uses the existing
sole authority). Tenant-wide ARCH-C17 visibility (rejected: it would show another principal's receipt).
`ENABLE ALWAYS` on the journal trigger (rejected for this round: it changes pinned B71 SQL, and a
superuser can still drop the trigger).

## Revisit trigger

A real deployer field in G4, a connected evidence owner seam, a multi-process mount of the registry
(D-FUND04-2), or an operator decision on shared tenant evaluations.
