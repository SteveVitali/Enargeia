PR-Identity: SEM03A

# SEM03A — Task policies, model configurations and challenger versions (SEM-C06 configuration)

Implements docs/tickets/133_SEM03A__task-policies-model-configurations-and-challenger-versions.md (chain
row 133), including the 2026-12-24T14:52:41Z dispatch note. Decision: ADR-182 (task policies, model
programs, prompts and model observations).

Requirement:

- **REQ-P2-ADMIN-0012**: MET-ENGINEERED / fixture-verified at the library and direct-HTTP layers. The
  mounted-panel and staging legs are D-SEM03A-3; the durable store is D-SEM03A-1.

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC-UI is met-engineered at **direct HTTP only**, across its states and negatives. There is no panel: the
  6 bytes of bundle budget left cannot hold the measured 220 bytes (D-SEM03A-3, with D-ADMIN01A2-2).
- AC-AUTH is engineered: the closure test finds all 50 producer bodies present and nothing outside it is
  interpreted.

No model is ever called. Synthetic fixture success supplies no source, runtime, human or production
evidence.

## What changes

- **`engine.task_configuration`** (layer `-> semantic_knowledge, admission, use_policy, execution, schemas,
  codec`; in process, tenant-private):
  - C202 `TaskPolicyVersion` versions are finite and typed. The budget is an exact, current, unexpired
    `BudgetProfile`, read in the kernel's own dimensions (`kernel_ceiling` gives an `engine.execution.Usage`
    over every dimension; unnamed ones are zero; paid use is blocked without a charge bound and a kernel
    currency). Method and model budget agree; tools need tool calls. Every model program is exact, not
    awaiting revalidation, carries the policy's input and result schemas, fits `output_tokens` and has a
    current processor permission. Each read judges expiry, budget and programs again.
  - C202 `ModelProgramVersion` versions never claim fixed hidden weights (`remote_behavior_immutable_claim`
    is false, enforced). An unknown provider revision stays null. Every revision is a challenger version
    (assurance never inherited); a provider or model change is recorded as a substitution. Cost is unknown.
  - Processor permission is a recorded admission desk use review of `process_external`, judged again with
    the one evaluator (`DeskProcessorAuthority`).
  - E201 `PromptVersion` versions use the `expected_previous` compare-and-set.
  - C202 `ModelCallReceipt` observations (the executor's seam, SEM03B) are judged by the server: a changed
    or undeclared observable requires revalidation, which disables that version for new policies.
- **`engine.workbench.task_configuration`**: the 18 operations `sem_c06_7`-`24` over the shared protocol.
  - The shipped runtime has no owner connected, so every route is a typed 503.
  - A tenantless grant is 403 `platform_scope_required`; another tenant's record is 404.
  - A stale If-Match is 412; a stale `expected_previous` is 409.
- The layer is added to the dependency rules, module map, review checker and architecture guide.

## Evidence

See docs/build/runs/SEM03A.md for the commands, test counts, mutants on an isolated copy, measurements and
the gap table. No grant, role, policy, schema object, pinned SQL or frontend byte is added (F-018, F-054).

## Deferrals

- Opened:
  - D-SEM03A-1: durable store;
  - D-SEM03A-2: production budget and reference seams, runtime connection;
  - D-SEM03A-3: panels (220 B measured, 6 B left) and the staging leg;
  - D-SEM03A-4: readings to confirm;
  - D-SEM03A-5: transport limits (prompts above about 14,000 characters; non-binary decimals);
  - D-SEM03A-6: the executor's revalidation, fallback and paid-dispatch side (SEM03B);
  - D-SEM03A-7: E201 prompt list items carry no identity.
- Notes on D-FUND06-5, D-ADMIN01A2-2, D-ADMIN01B-4 and D-SEM01B-8. No row named SEM03A, and none was closed.

## Repair round 1 (ADR-183)

Fixes the review's MAJOR-1, MAJOR-2 and MINOR-1..5, the audit's F1-F14, the CI failure and the coordinator's
surviving mutant. Each fix has a test that fails on 444743cd; 29 of 29 removal mutants are killed.

- **CI:** `engine/task_configuration/budget.py` is now a named kernel importer in
  `test_disabled_kernel.py`. A new test pins its four vocabulary names (`BUDGET_DIMENSIONS`,
  `DECISION_CURRENCIES`, `Limits`, `Usage`); the guard's intent is unchanged.
- **Revalidation:** a required receipt stays with the program record. A new version stays disabled unless it
  answers every outstanding receipt: the same provider, and the receipt matches its declared identity. An
  unchanged or unrelated revision keeps the block.
- **Processor authority:** `judge` takes the program. The desk review must name the program's provider and an
  operator-declared task purpose; none is declared in production (D-SEM03A-4). `evaluate_use` must permit now:
  a later hold denies, and unavailable control answers 503.
- **Expected heads:** policy and program revisions need an exact typed `expected` head, which the library
  compares inside its lock.
  - **Stopped, as the brief requires:** C202 has no expected-head member, and the shared protocol gives a
    handler no admitted head. So over HTTP the owner passes the head it reads when the handler starts
    (D-SEM03A-8, for the coordinator).
- **Under the lock:** the revalidation of cited programs is judged again before the append.
- **Currentness:** dependencies are judged again at read, in policy omissions and at citation
  (`model_program_dependency_stale`).
- **Observations:** a dropped revision or fingerprint means revalidation is required.
- **Resource state:** availability is `unavailable` or `partial` as appropriate.
- **Smaller fixes:** model reads refuse a query. Tools and tokens must agree with the policy. A policy that
  swaps provider or model is a substitution. A model view shows only its own receipts, and its page is
  byte-bounded. Receipts are ordered and deduplicated. A prompt page's cursor names its last item, and a
  reported revision is marked "declared, not observed". Program integers are uncapped, and instants must be
  RFC 3339.
- **Exact decimals:** they are stored and hashed exactly. Over HTTP they are served as the equal float, or
  refused 503 `exact_number_unservable`. The transport half is cross-ticket finding F-056 (ADMIN01B line,
  including DISC02 `exploration_share`).
- **Changed existing assertions** (flagged in ADR-183): two observation cases, the prompt-paging cursor, and
  the fixture default `observed_at`.

Deferrals:

- Opened: D-SEM03A-8.
- Notes on D-SEM03A-2, -4, -5, -6 and -7.

## Repair round 2 (ADR-184)

Fixes the focused re-review's MAJOR-A, MINOR-B and MINOR-C. Each fix has a test that fails on 2c71b95d, and
8 of 8 removal mutants are killed.

- **Revalidation by declared identity:** there is no record-wide answered set. A requiring receipt disables
  every version whose declared identity it contradicts, recorded before or after it, until a receipt observed
  later matches that identity. Answer-then-revert stays blocked.
- **List pages:** a record whose exact decimal no JSON float equals is withheld from list pages and named
  `exact_number_unservable:<id>` (`partial`). Paging continues past it. Its item read stays 503.
- **Changed existing assertion** (flagged in ADR-184): a later revision to an identity the receipt contradicts
  is now blocked.
- **Deferrals:** notes on D-SEM03A-4, -5 and -6. D-SEM03A-8 is unchanged.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
