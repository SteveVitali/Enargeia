# SEM03A — Task policies, model configurations and challenger versions

Spec: docs/tickets/133_SEM03A__task-policies-model-configurations-and-challenger-versions.md (incl. the 2026-12-24T14:52:41Z coordinator dispatch note)
Base: 0625eb86 (the coordinator's SEM03A dispatch on the SEM01B tip 62c8ea6f)
Branch: sem03a-work (worktree /Users/stevenvitali/Enargeia-wt/sem03a); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No model is called.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T14:53:17Z
Closed: 2026-12-24T15:37:07Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem03a.md, worker-common.md), the ticket in full
with its dispatch note, the packet companions (contract.factored.json decoded in full, owner-sections,
requirements, interface-contracts), the LEDGER head and the last PHASE LOG entries, manifest row 133 and its
global rules, architecture.md and conventions.md, the SEM01B and OPS02/FUND06 library interfaces consumed, and
the DEFERRALS rows named by the dispatch note plus a full search for SEM03A, task policies, model
configurations, prompts, challengers and sem_c06 (no row names them).
Rule slips: ACTIVE_WORK.md and EXECUTION_PROTOCOL §2 were not re-read; DEFERRALS outside the named rows was
read by search and headings, not line by line.

## Deferrals read

D-FUND06-1, -5, -8, D-OPS02-1 (F-018), D-ADMIN01A2-2, D-ADMIN01B-4, D-SEM01B-2, -4, -8, D-OPS03-10.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-ADMIN-0012 | MET-ENGINEERED / fixture-verified at the library and direct-HTTP layers (finite typed task policies in the kernel's budget dimensions with current processor permission; model programs with no fixed-weights claim, a null unknown revision and challenger revisions; prompts; server-judged observations that require revalidation; SEM-C06 configuration over the shared protocol); mounted-panel and staging legs D-SEM03A-3, durable store D-SEM03A-1 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_task_policy_versions.py (17: exact current unexpired budget, kernel dimensions and zeros, paid blocked without charge bound or kernel currency, method/model and tool/tool-call agreement, program exact, schemas equal, max_output_tokens fits, processor current, read-time re-judgement, immutable versions), test_processor_authority.py (the real admission desk: `process_external` permit, other acts and inexact refs refused) |
| AC2 | fixture-verified | test_model_programs.py (11: `remote_behavior_immutable_claim` false enforced, unknown revision null, reported needs version and time, prompt and package exact and unretired, challenger and substitution), test_model_observations.py (6: changed/undeclared observable `required`, nothing comparable `unavailable`, same `not_due`, a required receipt blocks new policies until a challenger), test_prompt_versions.py, test_closed_decoders.py (closed decoders against the extended test oracle) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM03A-3 (measured need 220 gzip bytes, 6 left) | tests/engine/workbench/task_configuration/ (21: the 18 routes bound once; typed 503 with no owner; empty complete lists; prompt → program → policy create, item, list, model and history reads; challenger revision history; expected_previous 409; 422 with `/input/...` pointers; wrong kind; stale If-Match 412; other tenant 404/empty; permission 403 per exact string; unknown authority 503; processor denied and unknown; changed observable visible and blocking; partial omissions; read refusals 400/404/410 and paging; tenantless 403; lost answer `outcome_unknown` with lookup `unknown`; same key same operation; body-size and decimal measurements) |
| AC-AUTH | engineered | test_materialized_closure.py: the packet's materialized closure is exactly 50 bodies, every producer body present (0 missing); the stop condition did not trigger |
| universal | locally-green | commands below; ci pending |

## Plan

1. Library `engine.task_configuration` (vocabulary, records, documents, budget, processor, registry) with its
   tests and the closure test.
2. Workbench owner `engine.workbench.task_configuration`, view, routes, runtime and dispatch wiring and the
   direct-HTTP route tests.
3. Removal pass on an isolated copy; ADR-182; DEFERRALS; AGENTS note; architecture guide; closeout.

B45 layout preflight: named by responsibility, nothing under `engine/semantics`; the layer is in the
dependency-rules table, the module map and the review checker in the same change; `check_review.py live` PASS.

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support, wire check, tsc/ESLint/Prettier, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 406 files |
| `pytest tests/engine/workbench` | 1627 passed, 0 skipped (13 min 50 s; PostgreSQL throwaway container, 26 GB free) |
| `pytest tests/engine/task_configuration tests/engine/workbench/task_configuration tests/engine/semantic_knowledge tests/architecture` (after the last test edits) | 591 passed, 0 skipped |
| Bundle measurement (scratch build, esbuild as `npm run build`, gzip level 6) | a minimal SEM-C06 `RecordPanel` configuration adds 220 bytes (149,860 -> 150,080); not shipped (D-SEM03A-3) |
| Body sizes (F-055) | realistic policy and program commands fit 16,384 bytes; a prompt fits up to about 14,000 characters of instruction text; a 65,536-character prompt is refused 400 by the transport; temperature 0.7 is refused 400 `malformed_body` (D-SEM03A-5) |
| build-memory validator (pin ca89962), tree and history `--range 62c8ea6f..HEAD` | results in the PHASE LOG done entry and the hand-back |

The frontend is unchanged, so no frontend unit or Playwright run was needed.

## Mutants (isolated copy /private/tmp/claude-501/s/634250339942/scratchpad/sem03a/mutcopy, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/sem03a/mutcopy/engine/__init__.py; runner sem03a/mut/mutants.py, logs mutants.log and spot.log)

41 of 41 killed, each by assertion failures (no collection error): method/model budget (m01, m02), tools and
tool calls (m03, m27, m31), schema mismatch (m04), processor at policy (m05) and at recording (m35), at read
(m23), processor act and exact ref (m19, m20), revalidation blocks policies (m06) and availability (m22),
budget identity and expiry (m07, m08), revision state and version (m09, m10), observation judgement (m11,
m12, m13, m28, m30, m37, m38), prompt schemas (m14), retired package (m15), expected_previous (m16),
variable names (m17), fixed-weights claim (m18), owner tenantless 403 (m21), paid cash (m24, m34), exact
schema version (m25), cited references (m26), substitution (m29), output tokens (m32), policy expiry at write
(m33) and read (m41), item query refusal (m36), versioned refs (m39), duplicate programs (m40).
Fail-before: the new test files cannot be collected on the base 0625eb86 (`engine.task_configuration` does
not exist), so their assertion-level evidence is these removal mutants.

## Fixes and changes outside the new packages

- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the routes, the `task_configuration`
  runtime field (`None` shipped), its purpose and installed checks.
- `docs/engineering/review/module-map.json`, `tests/architecture/test_dependency_rules.py`,
  `docs/engineering/architecture.md`: the new layer.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable store | D-SEM03A-1 |
| Production budget and reference seams; runtime connection | D-SEM03A-2 |
| SEM-C06 panels (220 B needed, 6 B left) and staging | D-SEM03A-3 (with D-ADMIN01A2-2) |
| Readings to confirm | D-SEM03A-4 |
| 16 KiB prompts; non-binary decimals at the transport | D-SEM03A-5 (with D-SEM01B-8) |
| Executor revalidation, fallback, paid dispatch | D-SEM03A-6 (SEM03B) |
| Prompt list items carry no identity | D-SEM03A-7 |
| Budget adoption | D-FUND06-5 (unchanged; the budget owner) |
