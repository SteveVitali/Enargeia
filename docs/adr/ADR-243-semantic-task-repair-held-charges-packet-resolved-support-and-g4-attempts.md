# ADR-243: Semantic task repair: held charges, packet-resolved support and G4 attempts

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** SEM03B (146) repair round 1, branch `sem03b-fix1` from f31df2ab
- **Requirement ids:** REQ-P2-SEM-0007 (in part, rest owed); contributes to REQ-JOB-0002 (OPS04's)
- **Spec:** 07 §6.1 ("a matching string or existing ID is insufficient"), §6.3 (budgets and unknown
  charges), §8.1 (D2 fixed typed inference, D3 adaptive tool choice); C202 `EvidenceRef`,
  `SemanticMappingProfile`, `MappingProposal`, `JoinabilityProposal`, SEM-C06/SEM-C13; G4 §3
  (job states and transitions, terminal states); O207 `DraftProductionV1`
- **Amends:** ADR-242 §§2-5, 9 (where they differ, this record wins)

## Context

The SEM03B review (2 MAJOR, 11 MINOR) and audit (1 HIGH, 7 MEDIUM, 4 LOW) found these problems:

- An answered call with no reported charge took nothing from the cash left. The task then
  succeeded with a trusted draft while the kernel job was held (MAJOR-1, HIGH-1).
- A method could cite any support, choose its own `evidence_class`, claim a review or activation,
  or name another scope, and the result was still a trusted proposal (MAJOR-2, M7).
- Gateway, receipt and procedure exceptions left the attempt `running` (M2).
- A fixed model could choose tools, and the sink tool was offered (M3, M8).
- Cancel and the deadline were not checked inside an attempt (M5, M6).
- The lifecycle was not G4's.
- A retry replaced the earlier result and draft.

## Decision

1. **Unknown charges are held (MAJOR-1, HIGH-1).**
   - `Meter.hold(bound)` takes a call's whole declared bound from the cash left and sets the
     attempt's spend to unknown. It is called when:
     - an answered call reports no charge;
     - a sent call raised;
     - the receipt could not be recorded;
     - usage was unreported or above the reservation.
   - The next paid call is judged against what remains (`paid_dispatch_blocked`). With cash 5 and
     bound 5, or cash 100 and bound 60, the second call is never sent.
   - An attempt with an unknown spend is never a success or a proposal: `run_method` reports
     `outcome_unknown` (`charge_unknown`) with no output. The task store then holds the task in
     `reconciliation_hold` with no result and no draft, as the kernel job is. The handler raises
     `OutcomeUnknown` for an unknown status, a `None` spend or `usage_unknown`.
   - A bound that is not a non-negative `int` is `price_invalid`.
   - A token count that is negative or not an `int` is `usage_unreported`.
   - A charge that is negative, not an `int`, or above the bound is `usage_exceeds_reservation`.
2. **Support resolves against the packet and the receipt (MAJOR-2, M7).**
   `documents.resolve_evidence(item, packet, receipt_ref)` keeps a C202 `EvidenceRef` only when all
   of the following hold:
   - its `capture_ref` has the exact identity, digest included, of one of the packet's
     `catalog_refs` or `extraction_refs`;
   - its `representation_ref` is the packet's `projection_ref` or `schema_ref`;
   - its `locator` is one of the packet's `locator_ids` or a locator of its evidence lists;
   - its `current_use_ref` is the accepted consumer receipt (`receipt_artifact`).

   The `evidence_class` comes from the capture's source: `catalog_refs` give
   `publisher_documentation` and `extraction_refs` give `publisher_observation`. The method's
   class is replaced.

   Support, contrary and every join's `namespace_evidence` are resolved. An entry that does not
   resolve is dropped and named in `unresolveds` (`evidence_unverified:<pointer>:<reason>`). A
   proposal or typed judgment with any such entry becomes `needs_evidence`, and its outputs are
   cleared.

   A draft whose `scope` is not the task's is refused (`failed_contract` `scope_not_task`). So is a
   draft that claims a review:
   - a profile outside `draft`/`proposed`/`needs_evidence`, or with a `review_decision_ref` or
     `activation_binding_ref`;
   - a mapping outside `proposed`/`needs_evidence`;
   - a join outside `opportunity_only`/`proposed`/`needs_evidence`.

   The owner overwrites `author_task_id` and `production_trace_refs` (`seal_outputs`, run after the
   trace is built) and then seals the draft.

   **Left unresolvable here (D-SEM03B-7):**
   - the packet's C201 `EvidenceRef`s carry no version or digest;
   - its `admission` (an F1 `UseEvaluation`) has neither;
   - `extraction_version`, `coordinate_system` and `uncertainties` are not checked;
   - nothing checks that the content at the locator supports the claim;
   - the other draft refs (`profile_ref`, `evidence_view_ref`, …) are not resolved.

   Fixtures cite only packet refs (`SemanticTaskWorld.evidence`).
3. **Receipts first; exceptions end the attempt (M2, MINOR-1/-2).**
   - Every answered call goes to `record_receipt` before it is accounted, so an over-running or
     unreported call is still recorded.
   - Gateway exceptions are `outcome_unknown`, `GatewayFailure` code or `gateway_error:<type>`.
   - Receipt exceptions are `outcome_unknown` `receipt_unrecorded:<code>`.
   - Both hold the bound.
   - Procedure and tool exceptions are `failed_transient` (`procedure_error:<type>`,
     `tool_error:<type>`).
   - A procedure that swallows a refusal still stops.
   - Any other broker exception is `outcome_unknown` `broker_error:<type>`.
   - No attempt is left `running`. Cancel and retry then follow G4.
4. **The sink is never brokered (M3, MINOR-5).** `submit_proposal` (`SINK_TOOLS`) is refused at
   invoke, 403 `sink_tool_not_brokered`, before the packet is read. It is never offered to a model.
5. **Program discretion (M8, MINOR-4).**
   - Only `adaptive_proposal` (`ADAPTIVE`) is offered tools and may choose one.
   - A `fixed_model` gets an empty tool list. A tool request from it is `blocked_policy`
     `tool_choice_not_permitted`.
   - Assembling a fixed program's packet evidence into its template is the gateway's
     input-assembly seam (D-SEM03B-8).
6. **The milestone guard judges every task kind (M4).** `sem_c06_4` and the item read call
   `MilestonePhases.admit` once for each distinct kind: the policy's `task_kind`, its scope's
   `task_kind`, and the invocation scope's when present. A milestone kind in any of them is 409.
7. **Cancel and limits inside an attempt (M5, M6, MINOR-8).**
   - Before every tool call, model call and output, the attempt checks the cancel generation,
     then the deadline.
   - The deadline is the earlier of the invocation's and now plus the profile's `wall_seconds`
     left. Earlier attempts count their run time. One that started and never completed leaves
     nothing.
   - A cancel accepted after the broker's last check still ends `cancelled`, with no outputs.
8. **G4 states (MINOR-3).**
   - The task's `state` is a G4 job state: `ready`, `running`, `cancel_requested`, `retry_wait`,
     `succeeded`, `cancelled`, `dead_letter`, `reconciliation_hold`. `TERMINAL` is G4's
     `cancelled`, `succeeded` and `dead_letter`. `FAILED` is gone.
   - A retryable failure is `retry_wait` while attempts remain, else `dead_letter`.
   - A cancel while `running` is `cancel_requested`; repeated, it is 409
     `cancel_already_requested`.
   - A `ready` or `retry_wait` cancel records a cancelled result at once.
   - The projection's cancel view uses `TERMINAL`. Retry is offered only in `retry_wait`.
9. **Retries append (MINOR-7).** Each recorded result appends a `TaskResult` (version = its
   sequence) and a `DraftProductionV1` with its own trace and usage. `TaskState.results()` and
   `drafts()` keep them all; `result()`/`draft()` are the latest, and HTTP serves the latest.
10. **Lower findings.**
    - The package, the authority ref and the budget root are judged before the packet is read.
      `TaskJobs.root_state` answers: `None` is 503 `budget_root_unknown`, `absent` is 422
      `budget_root_absent`, and any other non-admitted answer is 429 `budget_exhausted`.
    - The lease key is scoped by realm, tenant, root ledger and task.
    - A lost admission is recorded with its command. The same command, or a retry, asks the
      kernel again with the same admission (idempotent). A changed body under that command is
      `command_reused`. A refusal on reconcile ends the task `dead_letter`, and nothing is
      overwritten. Over HTTP the shared ledger answers a replayed key with its stored 503, so
      reconcile there goes through `sem_c13_5`.
11. **Readings and routing.**
    - Challenger programs are not implemented. The earlier AC2 and REQ-P2-SEM-0007 sentences
      saying otherwise are corrected in the run ledger, and challengers stay with D-SEM03B-6.
    - SEM-C13's `{id}` is read as the task ID, not the shared protocol's Operation ID
      (D-SEM03B-9).

## Changed existing assertions (intent kept)

- A transient failure is `retry_wait` (was `failed`); `test_retry_cancel_and_one_root.py`.
- The tool-choosing tests use `adaptive_proposal`; `test_broker_attempts.py`,
  `test_retry_cancel_and_one_root.py`.
- `envelope(world, ...)` takes the world, so its support is the world's packet evidence. The
  invalid-output table became lambdas over the world.
- The profile fixtures carry the task's scope.
- The lease key value now includes the root ledger.
- The `FAILED` export was removed; `test_the_attempt_allowance_is_the_profiles` still expects 429
  `attempts_exhausted` from a `dead_letter` task.
- The typed-503 test now posts commands too. The permission test uses a valid If-Match and
  expects 403 or 404, never 412.

## Consequences

- An unknown spend can no longer become a trusted draft.
- Support counts only when it is the packet's own evidence.
- Method code cannot self-review, self-activate or leave its scope.
- `SemanticTasks` API changes:
  - additions: `CANCEL_REQUESTED`, `RETRY_WAIT`, `DEAD_LETTER`, `TERMINAL`, `ADAPTIVE`,
    `seal_outputs`, `resolve_evidence`, `TaskJobs.root_state`, `TaskState.results()` and
    `drafts()`;
  - `AttemptContext` now requires `deadline`, `scope`, `receipt` and `receipt_ref`;
  - `FAILED` was removed.

## Alternatives considered

- **Counting an unknown charge at zero and reconciling later:** rejected. It is the bug, and it
  lets a second paid call overspend.
- **Trusting the method's `evidence_class` after resolving the refs:** rejected, because 07 §6.1
  makes the source decide the class.
- **Letting a fixed model choose among its policy's tools:** rejected. That is D3, not D2
  (07 §8.1).

## Revisit trigger

Revisit when either of these happens:

- versioned, digest-bound C201 evidence refs and an F1 admission ref land (D-SEM03B-7);
- a dedicated semantic job kind and a durable task store land (D-SEM03B-5, D-SEM03B-1).
