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

🤖 Generated with [Claude Code](https://claude.com/claude-code)
