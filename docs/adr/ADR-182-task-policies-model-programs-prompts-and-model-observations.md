# ADR-182: Task policies, model programs, prompts and model observations

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM03A (133), branch `sem03a-work` from the dispatch commit 0625eb86 (SEM01B tip 62c8ea6f)
- **Requirement ids:** REQ-P2-ADMIN-0012 (fixture-verified and engineered at the library and direct-HTTP
  layers; the mounted panels are D-SEM03A-3, the durable store D-SEM03A-1)
- **Inputs:** the SEM03A contract and dispatch note (2026-12-24T14:52:41Z), the SEM03A packet's owner sections
  (07 §6.1, §6.3; E201 §3-7, §17), C202 `TaskPolicyVersion`, `BudgetProfile`, `ModelProgramVersion`,
  `ModelCallReceipt` and their semantic constraints, E201 `PromptVersion`, `ModelInspection` and the
  `sem_c06_7`-`24` operation rows, ADR-106/107 (the kernel's budget dimensions), ADR-178/179 (the knowledge
  package registry and `DeskEntryUse`), ADR-133 §5 and ADR-139 §1 (tenant scope)

## Context

SEM03A owns the immutable authoring and current inspection of task policies, model configurations (model
programs and their prompts) and challenger versions; executing a task is SEM03B's (`sem_c06_1`-`6`). No
model is ever called: a model configuration is a recorded, versioned description. C202 `TaskPolicyVersion`
and `BudgetProfile` are production schema selections; `ModelProgramVersion` and `ModelCallReceipt` are not;
E201 is not a registered schema document. The packet's `unresolved_interpreted_body_roots` is empty. The shell
bundle has 6 compressed bytes left (F-054) and the transport refuses bodies over 16 KiB (F-055).

## Decision

1. **One library, `engine.task_configuration`** (layer `task_configuration -> semantic_knowledge, admission,
   use_policy, execution, schemas, codec`), in process and tenant-private (D-SEM03A-1 owes the durable store).
   `TaskConfigurations` assigns opaque ids (`scoped_id` over the command identity), versions every change
   immutably (`seal`: the C202 `ArtifactRef` and its `logical-artifact/1` digest through the codec; a prompt,
   which has no `artifact` member, by the `logical-artifact/1` digest of its owner record) and keeps an
   append-only history. Every write takes a tenant; a tenantless grant is 403 `platform_scope_required` at the
   owner (D-OPS03-10). No second codec, validator, registry, ledger or evaluator is added.
2. **Closure (AC-AUTH).** Bodies interpreted, rendered, compared or hashed here are exactly the packet's
   materialized closure (50 definitions, pinned by `test_materialized_closure.py`). `TaskPolicyVersion` and
   `BudgetProfile` are checked by the one `schema_validator()`; `ModelProgramVersion`, `ModelCallReceipt` and
   E201 `PromptVersion` by closed decoders of exactly their pinned members (the two C202 decoders are checked,
   in tests, against `schema_registry().extend("TASK-CONFIGURATION-TEST-ORACLE", ...)`; the production registry
   is not extended). Producer bodies outside the closure are never read: a knowledge package is compared by
   exact identity through SEM01B's `KnowledgePackages` (the owned interface; its lifecycle read for
   retirement), and every other cited artifact (schemas, demonstrations, prohibitions, tool schemas, change
   policies, charge bounds, scope sources and populations) by exact identity through the `CitedReferences`
   seam. The F1 `UseScope` is hashed only with `engine.use_policy.body_sha256`.
3. **Budget dimensions are the kernel's (AC1).** `kernel_ceiling` reads a `BudgetProfile` as
   `engine.execution.Usage` over every kernel dimension: `attempts`, `model_calls`, `tool_calls`,
   `input_tokens`, `output_tokens` and `child_jobs` map by name, `evidence_bytes` -> `input_bytes`,
   `output_records` -> `records`, `human_seconds` -> `review_seconds` (readings, D-SEM03A-4); the kernel
   dimensions the profile does not name (`requests`, `decoded_bytes`, `output_bytes`, `effect_units`) are
   explicit zeros; `candidate_pairs`, `incident_reserved_seconds` and `review_queue_limit` are kept by name for
   their owners. Cash counts only with a non-null `charge_bound_ref` and a kernel currency
   (`DECISION_CURRENCIES`); otherwise paid dispatch is blocked and named. `KernelCeiling.exceeds(limits)`
   names the dimensions an adopted root would exceed. Nothing here adopts, opens or widens a root
   (D-FUND06-5 stays with the budget owner).
4. **A task policy is finite and typed (AC1).** Its budget is an exact current profile (resolved through the
   `BudgetProfiles` seam, identity and digest re-verified, unexpired). A method that calls no model has no
   model program and zero model calls and tokens; `fixed_model`/`adaptive_proposal` need a program and at
   least one model call. Listed tools need tool calls; no tools need zero; tools are distinct. Each model
   program is an exact recorded version of the tenant (kind, id, version, digest and schema version), not
   awaiting revalidation, whose input and output schemas are the policy's input and result schemas, whose
   `max_output_tokens` fits the budget and whose processor permission is current. Every read of a policy
   judges its expiry, budget and programs again now and names what no longer holds.
5. **Current processor permission.** A program's `processor_authority_ref` is the exact C202 `ArtifactRef`
   (`processor_authority_ref(review)`) of a recorded admission desk use review whose act is
   `process_external`; `DeskProcessorAuthority` evaluates its exact request again now with the one evaluator
   (`evaluate_use`), as SEM01B's `DeskEntryUse` does. Only `permit` permits; a program is recorded only under
   a permit (403 `processor_not_current`); unknown control is 503 and, at a model read, `unknown` availability.
6. **A model configuration never claims fixed hidden weights (AC2).** The digest binds our own configuration
   and the constants `config_artifact_immutable: true` and `remote_behavior_immutable_claim: false`
   (enforced). `reported` needs a version and an observation time; `unknown`/`unavailable` keep the version
   null; an observation time is present exactly when a version or fingerprint was observed and never in the
   future. The prompt must be an exact recorded prompt of the tenant with the same input and output schemas;
   each retrieval package an exact, unretired package version. Every revision is a challenger version
   (`challenger_of:<n>`, `assurance_not_inherited`; `assurance_refs` are always empty here); a provider or
   model change is recorded as `revised:substitution`, never invisibly. Cost is `unknown` (no price is owned).
7. **A changed observable triggers the adopted revalidation (AC2).** `record_receipt` is the executor's seam
   (SEM03B): it takes a call's observables only, and the server judges them against the version's declared
   model ID, revision and fingerprint: a differing value is `changed`, an observable the version never declared
   is `unknown`, both `required`; nothing comparable is `unknown`/`unavailable`; otherwise
   `same_observable_identity`/`not_due`, which proves nothing more (readings, D-SEM03A-4). A `required`
   receipt disables that version for new task policies (409 `model_program_revalidation_required`; existing
   policies name it) until a challenger version is recorded; the canary, downgrade and quarantine under the
   version's `change_policy_ref` are the evaluator's and SEM03B's (D-SEM03A-6).
8. **Prompts.** `expected_previous` is null on create and exactly the head's E201 ref on revise (409
   `expected_previous_missing`/`_stale`); variable names are distinct; the schema refs are versioned. A
   `PromptVersion` carries no identity of its own, so a prompt list item is identified only by the page cursor
   (the contract's shape; D-SEM03A-7).
9. **The workbench owner is `engine.workbench.task_configuration`** (purpose `task configuration`; six
   handlers via `with_handler`, twelve reads; routes `routes.TASK_CONFIGURATION_ROUTES`; `target_head` for the
   revisions, so a stale If-Match is 412). `Runtime.task_configuration` is `None` in the shipped runtime: every
   route is a typed 503. The model reads use the catalog's exact permission `engine.meaning.read.read`.
10. **AC-UI is met at direct HTTP only.** A minimal generic `RecordPanel` configuration for the four families
    and six commands, measured in a scratch build, adds 220 gzip bytes of JavaScript (149,860 -> 150,080 at
    level 6) plus the shell's purpose attribute; 6 bytes remain. The budget is not raised and no other panel is
    shrunk: the panels are D-SEM03A-3 (with D-ADMIN01A2-2).
11. **F-055.** Realistic policy and program commands are well under 16 KiB; a prompt whose instruction text is
    near its 65,536-character maximum is not, and the transport refuses it (400) before any handler. The
    transport is unchanged; the measurement is noted on D-SEM01B-8 and owed as D-SEM03A-5.

## Consequences

- Task configurations exist only in process until D-SEM03A-1; a restart loses them.
- No production `BudgetProfiles` or `CitedReferences` source is connected (D-SEM03A-2); tests use fixtures.
- The shared transport refuses a non-integer number that is not exactly a binary float (`0.1`) as non-JSON
  (ADR-029): a `temperature` such as `0.7` cannot be sent over HTTP today (D-SEM03A-5).
- No grant, role, policy, SQL or core-contract object is added (F-018).

## Revisit trigger

The durable store (D-SEM03A-1), production budget and reference sources (D-SEM03A-2), the panels once
load-on-selection chunks exist (D-SEM03A-3, D-ADMIN01A2-2), the operator's answer on the readings
(D-SEM03A-4), a transport change for large prompts or decimals (D-SEM03A-5), the executor's revalidation
(D-SEM03A-6) or an E201 prompt identity member (D-SEM03A-7).
