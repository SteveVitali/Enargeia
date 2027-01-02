# ADR-183: SEM03A repair round 1 — carried revalidation, provider-bound processors, expected heads and currentness

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM03A (133) repair round 1, branch `sem03a-fix1` from the PR #78 head 444743cd
- **Requirement ids:** REQ-P2-ADMIN-0012 (unchanged layer: MET-ENGINEERED / fixture-verified at the library and
  direct-HTTP layers; the HTTP expected-head leg is now D-SEM03A-8)
- **Inputs:** the independent review of PR #78 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5), the adversarial
  audit (F1-F14), the CI failure of run 51616753631, the coordinator's mutants on 444743cd (one survivor), the
  repair brief, ADR-182, C202 `TaskPolicyVersion`/`ModelProgramVersion`/`ModelCallReceipt`/`BudgetProfile`,
  E201 `PromptVersion`/`ResourceState`/`ModelInspection`, F1 `UseScope`, packet `b97` and owner sections 07 §6.1
  and 10_admin_api §6 (CRUD: "update appends a revision with expected base")

## Context

The review found that any revision, even a byte-identical one, lifted a required revalidation (MAJOR-1 = audit
F3) and that the production processor authority's re-judgement by the one evaluator was unpinned (MAJOR-2;
surviving mutants M1, M2). The audit added that a `process_external` review was never bound to the program's
provider or a purpose (F1), that policy and program revisions had no typed expected head (F2; the coordinator's
mutant removing the in-lock head check survived), that dependencies were judged only when recorded (F4), that the
owner hashed `repr(float)` (F5), and smaller gaps (F6-F14). CI failed because `engine/task_configuration/budget.py`
imports `engine.execution` and is not a permitted importer.

## Decision

1. **Carried revalidation (R1, review MAJOR-1, audit F3).** A `required` receipt stays with the program record
   until a later version **answers** it. A new version answers a receipt when it has the provider the receipt
   was observed from and the receipt, judged against the new version's declared identity with `observe`, is
   `same_observable_identity`. A version that does not answer every outstanding receipt is recorded awaiting
   revalidation itself (`revalidation[<version>]`, the carried receipts as evidence of its `revised` event).
   An unchanged, unrelated or other-provider revision therefore keeps the block, and a version that answers
   all of them releases the record. This is the narrowest reading of "changed observable triggers adopted
   revalidation": the packet defines no other challenger evidence SEM03A holds (evaluation and assurance are
   SEM03B's and the evaluator's, D-SEM03A-6). The reading is in D-SEM03A-4.
2. **Provider-bound processor authority (R2, review MAJOR-2, audit F1).** `ProcessorAuthority.judge` takes the
   program body, not only its ref. `DeskProcessorAuthority(desk, task_purposes)` permits only when all of these
   hold, in this order:
   - the review's act is `process_external`;
   - its F1 `UseScope.processors` names the program's `provider` (`processor_provider_not_reviewed`);
   - its `purpose` is one of the operator-declared task-processing purposes the authority is built with
     (`processor_purpose_not_task`). The packet names no purpose vocabulary, so none is guessed and none is
     declared in production: until the operator names them every program is refused (D-SEM03A-4);
   - `evaluate_use` permits the review's exact request now. A hold or withdrawal after the review denies, and a
     `GateFailure` or unavailable control raises `unavailable`.

   The tests compose the real admission desk (`contract_world(native_acts=("process_external",))`) with
   `TaskConfigurations`; they kill M1 and M2.
3. **Typed expected heads (R3, audit F2).** `TaskConfigurations.revise` takes a required keyword `expected`:
   for a policy or program, the exact C202 `ArtifactRef` of the head being revised; a prompt's is its body's E201
   `expected_previous`. The library compares it with the head **inside the lock** at the append and refuses
   409 `<kind>_head_changed` (missing: `expected_head_missing`). This single in-lock comparison replaces the
   earlier check against the head read at entry. A two-thread test (two revisions of one head interleaved at the
   processor judgement) kills the coordinator's survivor.
   **Stopped, as the brief requires:** C202 `TaskPolicyVersion` and `ModelProgramVersion` have no expected-head
   member, and no public interface of `engine.workbench.commands` gives a handler the head its admission bound
   (`Invocation` has no admitted precondition). The shared protocol is not changed. So the owner passes the
   head it reads when its handler starts, and a revision committed between a command's admission and its
   handler is still not caught over HTTP. The audit's admission-race probe is therefore not shipped (it would
   fail). The gap is D-SEM03A-8. Its two candidate fixes are for the coordinator: the shared protocol hands the
   admitted `owner_head_refs` to the handler (ADMIN01B line), or the operator reads a revision body's own
   `artifact` member as its expected base.
4. **Checks under the lock (R4, review MINOR-1).** Just before the append, inside the lock, `create` and
   `revise` judge again whether any cited program version awaits revalidation (409
   `model_program_revalidation_required`). A receipt recorded between the checks and the append is never missed
   (two-thread test).
5. **Currentness (R5, audit F4).** `program_problems` judges a program version's prompt (exact recorded prompt
   with the same schemas), retrieval packages (exact recorded, unretired) and cited refs. It runs at recording,
   at every `availability` (a stale dependency is `disabled` with `<code>:<pointer>`), in `policy_omissions`
   (`model_program_stale:<id>:<code>`), and at citation: a new policy citing a stale program is 409
   `model_program_dependency_stale`. A policy's own citations (schemas, population, sources) are judged at every
   read too (`reference_unresolved:<pointer>`).
6. **A dropped observable is a change (R6, review MINOR-2).** A receipt that reports null for a revision or
   fingerprint the version declared is `unknown`/`required` (`DROPPABLE`); it never matches. Model ID is not
   droppable: a call that reports nothing comparable stays `unknown`/`unavailable`.
7. **Resource state (R7, review MINOR-3, audit F11).** The `ResourceState` availability is `unavailable` for an
   expired policy and for a disabled program or model, and `partial` for any other omission that no longer
   holds, for unknown authority and for omitted receipts. It is `available` otherwise.
8. **Further gaps (R8).**
   - **Currency (M7).** `KernelCeiling.exceeds` with a paid ceiling against a root of another currency is tested.
   - **Model read query (M10).** A model read refuses a query, and this is tested.
   - **Tools and tokens (F10).** A model policy's program declares tool schemas exactly when the policy allows
     tools (`model_program_tools_mismatch`), and a model method needs input and output tokens
     (`input_tokens_zero`, `output_tokens_zero`).
   - **Policy substitution (F9).** A policy revision that changes the providers or models of its cited
     programs is recorded `revised:substitution`.
   - **Model view (F6).** It lists only its own version's receipts and names the rest
     (`receipts_of_other_versions:<n>`).
   - **Model page (F8).** The page stops before `PAGE_BYTES` (1 MiB). Each shown item's omissions become the
     page's (`receipts_truncated:<id>`, so the page is `partial`).
   - **Receipts (F12).** A receipt observed before its version was recorded is `observed_before_version`. A
     repeated provider response for the same version replays the recorded receipt; a different body for it is
     `receipt_identity_conflict`.
   - **Double judgement (review NIT).** The model read now judges availability once.
9. **Exact decimals, owner half (R9, review MINOR-5, audit F5).** A non-integer number is stored and hashed as its
   exact decimal (`exact_number`). A codec `JsonNumber` or a `Decimal` is kept as given. A binary float is
   stored as its own exact value: the shared transport passes only a float exactly equal to the decimal
   written. It is never stored as `repr(float)`. Non-finite values are refused.
   The read side has a limit. The owner serves a decimal as the JSON float exactly equal to it, but the shared
   JSON response encoder writes that float by shortest repr (`0.1`). A decimal with no equal float (one recorded
   through the library, such as 0.7) is refused 503 `exact_number_unservable`, never served as another number.
   The transport half is unchanged: `read_body` → `json_instance` refuses non-binary decimals for every owner,
   DISC02 `exploration_share` included, and the response encoder cannot write an exact decimal. Both are for the
   coordinator's cross-ticket finding F-056 (ADMIN01B line), noted on D-SEM03A-5.
10. **Remaining audit findings (R10) and CI.**
    - **Prompt list (F7).** A prompt page's cursor always names its last item, so paging with `limit=1` names
      every prompt. A lost create's prompt is still not named by its lookup (the record ID comes from the
      server's command ID), which D-SEM03A-7 now says.
    - **Reported revision (F13a).** An author-reported revision is `provider_revision:declared_not_observed`
      until a receipt of that version reports it with the same identity.
    - **Large integers (F13b).** A program's `seed` and `max_output_tokens` take any non-negative integer, since
      C202 sets no maximum. Budget counts keep their typed `budget_count_unsafe` reading (D-SEM03A-4).
    - **Instants (F14).** Every instant must match the RFC 3339 `date-time` grammar before it is parsed.
    - **CI.** `engine/task_configuration/budget.py` is a permitted kernel importer, by file, in
      `test_nothing_in_production_mounts_or_imports_the_kernel`. The reason is that it reads the kernel's own
      vocabulary (`BUDGET_DIMENSIONS`, `DECISION_CURRENCIES`) and value types (`Usage`, `Limits`), so no second
      dimension list exists, and it registers, claims, schedules, reserves, adopts and mounts nothing. No
      sanctioned vocabulary path outside `engine.execution` exists. The guard's intent is kept by a new test,
      `test_the_task_budget_reader_takes_kernel_vocabulary_only`, which pins exactly those four names, permits
      only the `Usage` constructor call and requires every other module of the package to import nothing from the
      kernel. A mutant adding `RootLedger` is killed.

**Existing assertions changed (flagged):**

- `test_model_observations.py`: two observation cases. A dropped revision and fingerprint now read
  `unknown`/`required`, where they read `same_observable_identity`/`not_due` and `unknown`/`unavailable` (§6).
  Their intent was to compare observables with the declared identity, and it is kept; nothing-comparable has a
  new case.
- `test_configuration_routes.py::test_read_refusals_and_paging`: the last prompt page's cursor is the item's ID,
  where it was null (§10). Its intent, that the cursor identifies the record, is strengthened.
- `test_processor_authority.py`: the judge takes a program, and the authority takes the declared purposes (§2).
- Fixture builders: `TaskWorld.observation` defaults `observed_at` to the world clock, where it was T0, which
  preceded every version (§8). `TaskWorld.revise` passes the previewed head as `expected` (§3). The
  `test_task_policy_versions.py` kernel-dimensions case gives its program a tool schema (§8).
- No expected value, digest or pinned fixture changed.

## Consequences

- **Production processor permission.** No production processor permission exists until the operator declares
  task-processing purposes (D-SEM03A-4) and a runtime connects the owner (D-SEM03A-2).
- **Lost updates over HTTP.** A lost update between admission and handler remains possible for policy and
  program revisions over HTTP (D-SEM03A-8). The library and every later in-process caller (SEM03B) are protected.
- **Stricter blocking.** A model program blocked by a receipt now stays blocked across unchanged revisions,
  which is stricter for operators. Conflicting receipts that no single declaration answers keep the record
  blocked until evaluation evidence exists (D-SEM03A-6).
- **Served decimals.** The digest of a served program with a binary decimal temperature is over the exact
  written decimal; the served JSON text is the float's shortest repr until F-056.

## Alternatives considered

- **Lift the block only through an evaluator seam.** Rejected for now: SEM03A owns no evaluation evidence. The
  narrowest answer-the-receipt reading keeps the block where nothing changed.
- **Read the client's `artifact` member as the expected base.** This would close D-SEM03A-8 without a protocol
  change. It was not taken: the brief reserves the choice, and it reinterprets an identity member.
- **Remove the kernel import by copying the dimension names.** Rejected: that makes a second list. No
  sanctioned vocabulary module exists outside the kernel.

## Revisit trigger

- The shared protocol passes admitted owner heads to handlers, or the operator rules on the `artifact` reading
  (D-SEM03A-8).
- The operator declares task-processing purposes or corrects a reading (D-SEM03A-4).
- F-056 changes the transport or the response encoder.
- SEM03B adds evaluation evidence that can clear a revalidation.
