# Enargeia: Devin SWE-2 High handoff plan

Status: **APPROVED, PAUSED at operator request (B52/B53).**

Prepared: 2026-11-24T19:42:27Z, from `date -u`.

## Decision requested

Approve the execution sequence below: finish the current quality obligations, complete the scheduled code-organization review and its necessary corrections, prepare the remaining drive for bounded 256k contexts, and deliver a tested, exact Devin bootstrap. The recommended transfer is immediately before **ADMIN01A2**. Codex remains coordinator until the transfer package is verified; Devin starts only after Codex relinquishes ownership.

Approval authorizes this preparation end to end within the existing build scope, including independently reviewed substantive splits where necessary. Routine commands, bounded repairs, sizing and already-authorized splits will not generate further permission requests. Genuine operator decisions and existing access/source/merge gates remain gates.

This document does not execute a harness switch, adopt a split, resolve a finding or declare a ticket complete. It is a local review artifact; it does not receive a separate PR.

## Verified starting point and remaining uncertainty

The original checkout is `/Users/stevenvitali/Enargeia`. At preparation:

| Item | Observed state |
| --- | --- |
| Branch | `stevenvitali/enargeia-v09-repair01d` |
| Local and pushed head | `50b055d80b17adf0f08715f4f7c8899942f524e9` |
| Tree | `98141a0bfd25e7851f0e5e4d9f50bd550ce02175` |
| Current ticket PR | [#37](https://github.com/SteveVitali/Enargeia/pull/37), open **draft**, base `main` |
| Exact-head hosted CI | Run `44839567178`, job `136644305026`, success |
| Observed origin/main | `f12d6708f3a9ebfd2687c170a65b692803aff02d` |
| Tracked working tree | Clean; existing untracked material preserved |
| Installed agent-skills revision | `e981ec57d487a2c41d416672483b5a4df15b1233`, immutable |
| Devin CLI | `3000.12.57 (96542e930752)` |
| Requested model | Installed catalog lists `swe-2-high`, label SWE-2 High, `max_context_tokens: 262000` |

The ledger still names REPAIR01D as next and ADMIN01A1 as last completed, with an outdated failed-CI blocker and historical chain tip. Passing current CI does **not** clear the substantive quality hold.

The latest independent review froze a high-severity finding: the browser reload test can select a response from the old document and assert it against the new document's UI. A targeted correction and fresh affected recheck remain. The reviewer’s final normal exit was not observed, so this is a frozen finding with incomplete final handback, not a completed review round.

Original AC1–5 negative-control evidence remains unverified under `D-REPAIR01D-1` / F-037. It blocks REPAIR01D readiness and CODEORG01. The final author/reviewer temporary directories have disappeared. Known original Codex session files still exist and may recover relevant receipts; tracked evidence archives through R21 remain. Recovery must distinguish recovered original evidence from newly rerun evidence. It must never invent original output, hashes or successful exits.

## 1. Reconcile and finish the current ticket

1. Reconcile the ledger against Git, all-state PR records, exact pushed heads, CI and operator merges. Preserve the previously accepted ancestry arrangement; do not rebase or retarget merely to make the graph tidier. Record the actual state in one concise batch with the next substantive work.
2. Recover only the missing relevant evidence from retained session records and tracked archives. Mechanically verify bulky inventories. If evidence cannot be recovered, rerun the necessary affected proof and label it as a new run. Avoid replaying accepted whole audits without a changed dependency or a specific assurance gap.
3. Dispatch a fresh implementation worker on the current ticket to bind reload/refresh selection to the request from the reloaded main document. Inspect the finite affected caller family. Preserve status, response-body, DOM and actor assertions and legitimate older-response selections in the generic helper.
4. Obtain a fresh independent affected recheck, with fail-before and targeted mutation evidence. Retain the existing accepted whole-diff audits to the extent their inputs and conclusions remain applicable; audit the new correction proportionately under E1.
5. Complete the original AC1–5 proof obligations, or identify the precise unresolved verification constraint. Earlier model refusals are not evidence of an OS/tool approval rejection. A model switch is not a means of evading safeguards, and approval of this plan does not waive those obligations. If a real gate remains unresolved, stop at it with an exact explanation rather than declaring the handoff drive-ready.
6. Finish required validation, real PostgreSQL tests, clean-worktree lint, relevant browser checks, build-memory tree/history validation and exact-head stacked CI. Reconcile the parent ADMIN01A1 hold, run ledger, BUILD_INDEX, deferrals and PR body truthfully. Keep implementation, repairs and closeout in **PR #37**. Published history is preserved; the missing trailer on the existing head is recorded as an exception and subsequent commits use the proper harness trailer.

The execution objective is verified behavior and closed defects, not additional reports. Every round must resolve a specific finding or missing proof. If a round only produces bookkeeping, simplify the process before continuing.

## 2. Complete the scheduled code-organization work

Execute the existing **CODEORG01** contract at its current position, after REPAIR01D and before ADMIN01A2. Review domain-oriented naming, ownership, module boundaries, import direction, public interfaces, test layout, discoverability and consistency with the intended product architecture.

Use its required independent review to produce a coherent corrective plan. Implement the necessary substantive corrections through the authorized workflow before further feature work. Preserve sole owners and frozen source artifacts; avoid a second implementation hidden behind renamed packages. Renames must carry imports, tests, documentation and consumer routing together, with verification of behavior and source pins.

The breadth of those corrections is not known yet. Do not pre-invent a number of tickets or a completion date. Genuine independently reviewable corrective contracts may become tickets; review retries, migration evidence, sizing and closeout may not. Each actual ticket has one PR throughout its lifecycle.

**Exit:** the organization corrections required at this gate are verified and the resulting semantic paths are stable enough to use in Devin's bootstrap. ADMIN01A2 is the intended first pilot; if the reviewed plan changes the immediate successor, instantiate the handoff from the actual adopted chain and explain the change.

## 3. Fit the drive to 256k without losing obligations

Use **256k as the conservative ceiling**, despite the catalog's 262,000 figure. Confirm the actual selected runtime model and effective limit during the execution-stage smoke test. Catalog metadata alone is not proof of session behavior.

Target roughly **180–200k tokens for a complete worker run**, including instructions, required sources, code, edits, tool output, verification, likely repairs and handback. Keep at least approximately 56k of capacity outside the 200k planning target. These are planning bounds, not guarantees or targets to fill. Estimate using the selected model's available accounting; identify tokenizer uncertainty and lower the work allocation when needed.

For every oversized assignment, in this order:

1. Remove duplicate history, transcripts and process-only input. Verify bulk inventories mechanically. Preserve mandatory reads and normative sources.
2. Separate author and independent reviewer contexts. Bound repairs by the actual finding. Maintain a concise current-state handoff rather than accumulating prior transcripts.
3. Use fresh bounded work packages inside the **same ticket, branch and PR** where the substantive contract remains one coherent unit. Preserve serial ownership and an integrated final review.
4. If a full coherent ticket still cannot fit, use the installed `decompose-spec` procedure to prepare a genuine substantive split and obtain fresh independent plan review. Conserve every requirement, acceptance criterion, deferral, source, dependency and sole-owner boundary. Append dated amendments; do not rewrite adopted history.

Do not split the current PR into new identities to escape its evidence obligations. Do not create PRs for split preparation. The operator's existing split authorization covers ordinary reviewed splits; return only for genuine scope or human-gate decisions.

Risk-screen **all remaining executable tickets** for model routing. Deep-size the initial dispatch batch through OPS03, then size later tickets just before dispatch against the actual codebase. Do not recursively elaborate the whole remaining build in advance.

Monitor actual context use. Stop and hand back before compaction would become necessary; a fresh bounded continuation retains the same ticket identity. Refresh the coordinator at ticket boundaries when needed. No mandatory source may be silently truncated to achieve fit.

## 4. Route work by consequence

| Work | Default execution policy |
| --- | --- |
| Sequencing, current-state recovery, PR/CI reads, bounded consumer and UI work | SWE-2 High coordinator and fresh SWE-2 High workers, within measured fit |
| Security, authorization, isolation, grants, sole codec/registry/validator/evaluator/fixture owners; transaction, execution, budget and effect kernels; interpreters/compilers; eligibility, lineage and proof boundaries | Stronger author or bounded stronger specialist work, with stronger independent review; no silent downgrade |
| Independent acceptance review | Fresh stronger-model context, contract/sources/diff first; author rationale only after findings form |
| Primitive/sole-owner tickets | Required second independent whole-diff audit, fixes and fresh rechecks under E1 |
| Operator rights, real source access, appointments, budgets, production and merge decisions | Operator gate; neither model infers approval |

SWE-2 coordination does not imply that every remaining implementation or audit should use SWE-2. ADMIN01A2 is a bounded consumer pilot, not a blanket capability certification. FUND06, REPAIR01A, OPS01 and later security/eligibility work retain elevated review. Completion through OPS03 is a useful integration checkpoint, but there is no point after which all later tickets become low risk.

During execution, verify that local Devin can dispatch fresh roles, propagate instructions and select the intended models. Prefer existing authenticated local harnesses and subscriptions for stronger reviewers. Do not introduce a paid API, new account or chargeable model route merely because it is listed in the model catalog. If the authorized stronger-model route is unavailable, report that specific dependency; do not quietly substitute a weaker review.

Use the smallest working integration. A new orchestration framework is not a deliverable.

## 5. Preserve operating controls across harnesses

The final bootstrap and every worker brief must explicitly carry the applicable operator rules. Devin does not automatically inherit Codex's personal instructions. Confirm actual rule loading rather than assuming that `.codex/AGENTS.md` is read.

- One PR per actual ticket, draft until all required quality checks and exact-head CI pass. Only the operator merges. Reuse open PRs; refuse a duplicate for a merged/closed ticket.
- Before creation run `python3 ~/.codex/scripts/ticket-pr.py check --repo SteveVitali/Enargeia --ticket ID --head BRANCH`; creation uses only that script's `create` command. Its filesystem location does not restrict using the guard from Devin. Verify compatibility read-only and with isolated test cases; never create a demonstration PR.
- Never create coordinator, retry, attestation, handoff or sizing PRs. Batch concise durable records into the relevant substantive ticket. Read-only review may proceed during CI; final readiness and stacking require exact-head green CI. Avoid administrative pushes that repeatedly restart it.
- Keep `/Users/stevenvitali/agent-skills` immutable at the verified revision. Do not change shared skills to compensate for harness limitations. Keep any necessary local adaptation explicit and small.
- Preserve held-file restrictions, prohibited/private branches, original sources, untracked files, exact-path staging, append-only contracts/ADRs/deferrals and actual `date -u` timestamps.
- Use isolated worktree environments: `UV_PROJECT_ENVIRONMENT=<worktree>/.venv uv sync --locked --offline`. Unset that variable in the original checkout; after worktree work verify `uv run --frozen python -c "import engine;print(engine.__file__)"` resolves to `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Run lint in a clean worktree. PostgreSQL verification must execute, never be reported as passed after a skip. Preserve required fail-before and mutation checks; do not alter fixtures, expected values or digests to obtain green tests.
- Preserve the latest operator disk gate: strictly above **4,000,000,000 bytes** free; automatically poll below it. Explicitly scope resource-guard budgets to this authorized floor, bound output/scratch and inspect final sizes. No blanket Docker cleanup or deletion of protected/foreign resources.
- Preserve F-018 before runtime access to job/outbox and other non-RLS J1 tables, AM-04 at the first engine_delivery writer, durable identity at ADMIN02, and all other live ledger/deferral gates.

No new source acquisition, held-data use, paid services, deployment, publication, production mutation, external messages outside the GitHub PR workflow or unauthorized merge follows from this plan.

## 6. Produce and rehearse the exact transfer

Deliver a compact durable package under `docs/build/planning/v09/devin-swe2-handoff/`:

| Artifact | Required content |
| --- | --- |
| `HANDOFF.md` | Verified baseline branch/SHA/tree, PR/base/CI and main relationship; exact next ticket; active obligations; accepted evidence and explicit limitations |
| `BOOTSTRAP.md` | Ordered current recovery reads, actual semantic code paths, required local tools and environments, proof/CI commands and bounded evidence locations |
| `RESUME_PROMPT.md` | Paste-ready prompt invoking the immutable orchestrate-build skill, with actual final state, model identifier, roles, context policy, PR guard, stop conditions and single-coordinator ownership |
| `MODEL_ROUTING.md` | Compact risk routing for remaining tickets and measured first-batch fit; links to adopted substantive splits |

Add a launcher or machine-readable inventory only if it materially improves reproducibility. Do not duplicate raw transcripts or retain disposable repositories. Required evidence must be durable, linked and hash-verifiable; no recovery step may depend on a vanished `/tmp` directory or this chat.

Verify the actual local CLI launch syntax and requested `swe-2-high` selection in a small read-only smoke test after approval. Test instruction propagation, fresh context, failure reporting, resource bounds and stronger-role routing. Do not substitute SWE-2.1 or a Lightning/paid variant silently.

Have a fresh independent context rehearse recovery using only the proposed persisted package and explicitly named local dependencies. It must identify the same next ticket, current PR state, unresolved obligations, applicable model route and correct guard commands without reconstructing historical conversation. The rehearsal must not implement a ticket or mutate external state.

Commit durable closeout/handoff records in the appropriate substantive ticket's existing PR, in one bounded batch, and run required checks on the resulting exact head. A file cannot embed its own eventual commit SHA: pin the verified baseline/tree in the artifact and provide the final published SHA and CI in the delivery message, with an explicit ancestry relationship.

## Completion and transfer criteria

The handoff is ready only when:

- Current quality holds and required code-organization corrections are resolved with preserved evidence; unresolved proof is never relabeled as a passing gate.
- Ticket identity and PR history satisfy the one-PR rule, required independent reviews are complete and exact-head CI is green.
- Tracked state is reconciled, pre-existing untracked material is untouched, the original editable environment is sound and installed skills remain unchanged.
- The next ticket and first dispatch fit are concrete; stronger roles and human gates remain enforceable.
- The independent recovery rehearsal succeeds without hidden session context or temporary evidence.

Then deliver the **exact launch command, exact context bootstrap and complete paste-ready resume prompt**, plus links and the final verified state. Stop Codex's coordinator ownership before the operator starts Devin. The receiving coordinator records the actual harness switch once, using the operator's approved wording and verified model identifier. Do not mark the whole build complete.

If an external constraint prevents these criteria, report the specific unfinished item and leave the state accurately held. The proposed plan does not promise that a model or process can never fail; it establishes concrete prevention and detection controls for the failures already observed.

## Approval record

Approval is recorded below and in LEDGER.md B52. Execute this plan within its stated scope; final transfer remains subject to the completion criteria above.

### 2026-11-24T19:46:23Z — operator approval

Operator: "approved, proceed". Recorded verbatim in LEDGER.md B52. Execute the plan within its stated scope; earlier proposed-status text describes the review state and does not add a second approval requirement.

### 2026-11-24T22:42:14Z — safe pause checkpoint

Operator: "actually, pause again when you reach a safe pause point. we will resume again tomorrow when credits reset so I can use the add-on-credits for other things". Ledger B53 records the pause. The current ticket remains REPAIR01D on its existing draft PR37. Reload correction0365e4f1 is locally committed and author-verified; fresh independent recheck remains incomplete after usage limits. Original AC1–5 proof remains held, now also with a distinct agent-service cybersecurity flag; no evasion or acceptance waiver. CODEORG01, actual splits, final admission and final bootstrap have not run. The handoff is not ready.

Resume from the ledger plus this plan, verifying live branch/head/PR/CI first. Preserve the difference between the prior model-authored refusals and the new service error. Relevant unfinished work is in /Users/stevenvitali/.codex/build-controls/enargeia-devin-handoff-20261124/: MODEL_ROUTING.draft.md, proof-assessment.md, capabilities.json and pause-preservation/preserved-files.json. These are intermediate preparation records, not final acceptance or the eventual Devin resume prompt. No model work resumes automatically.
