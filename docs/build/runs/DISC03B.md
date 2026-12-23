# DISC03B — refresh scheduling, acquisition runs and exact checkpoints

Spec: docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md (incl. the 2026-11-17 amendment, the 2026-11-18 ADMIN01A routing note and the 2026-12-23T16:02:26Z coordinator dispatch note)
Base: 6e5f9a94 (DISC03A tip 957ed15a + the coordinator's DISC03B dispatch commit)
Branch: disc03b-work (worktree /Users/stevenvitali/Enargeia-wt/disc03a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc03a while #70 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T16:02:26Z (dispatch); the run's first recorded `date -u` read 2026-12-23T17:04:41Z
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push; F-048 billing)

## Deferrals read

docs/tickets/DEFERRALS.md: the header rules, the row index and a keyword scan of the whole file
(DISC03B, DISC03, refresh, checkpoint, acquisition, resume, UI08/UI09/UI11, row_observation,
expire_body), and every section from OPS02 (2026-12-02) to the DISC03A re-review (2026-12-23T15:55)
in full. Rows naming this work: D-SEC01-2 leg (b) and its four notes, D-DISC02-3 (a), D-DISC02-4,
D-DISC02-7, D-DISC02-8 (e), D-DISC01B-7, D-DISC03A-2, -3, -5, -6, -7, D-ADMIN01A2-2, D-FUND06-1.
LEDGER head read through CURRENT STATE and the last three PHASE LOG entries. Deviation, stated
plainly: DEFERRALS lines 1-486 (the rows before OPS02) were read by index and keyword scan, not
line by line.

## Requirements

| id | disposition |
|---|---|
| REQ-POL-0008 | MET-ENGINEERED(D-DISC03B-3, D-DISC03B-4): every request bound to the qualified stream's admitted plan (transport, host, template, limits), the one origin budget, SEC01's classification; 401/403/challenge suspend the run with no fallback; a suspended run resumes only after re-qualification (fixture-verified) |
| REQ-ACQ-0001 | MET-ENGINEERED(D-DISC03B-1, D-DISC03B-3; acceptance D-DISC03A-5/DISC03C): immutable plans, every partition and attempt, safe counters, exact request digests and evidence hashes, private staging, fence-guarded atomic commits, idempotent retry/crash/duplicate; failed required partitions stay listed and never stage a run. Publication of an accepted batch is DISC03C's |
| REQ-ACQ-0002 | MET-ENGINEERED(D-DISC03B-3, D-DISC03B-8): parser, projection and epoch lineage bound in every checkpoint; duplicate observations kept with bytes stored once; unknown representation changes quarantine. Native parsing and key-level dedup are DISC04/DISC03C |
| REQ-P2-DISC-0006 | MET-ENGINEERED(D-DISC03B-3): checkpoints bind plan/representation/epoch/versions/durable unit/counters; resume detects validator/coding/cursor/parser/projection/epoch drift; same-root idempotency; no mixed-representation acceptance |
| REQ-P2-DISC-0010 | MET-ENGINEERED(D-DISC03B-3): run coverage keeps an unknown denominator unknown; partial and mutable observations cannot emit a stronger absence |

## Plan

One library named by responsibility, `engine.acquisition` (`-> native_contracts, admission,
use_policy, egress, execution, control, security, codec`): vocabulary, records (seams), documents
(F2/C201 builders), checkpoints, collector, schedules (`RefreshSchedules`), runs
(`AcquisitionRuns`), stepping (`KernelRuns`, `AcquisitionRunHandler`); `engine.scheduling`
`PayloadHandlers`; the owner `engine.workbench.acquisition` on the shared protocol, mounted in the
catalog module, typed 503 in the shipped runtime. In-process store (D-DISC03B-1). Native
acceptance stays DISC03C's; parsing DISC04's.

## Acceptance criteria and layers

| AC | What it became | Evidence | Layer |
|---|---|---|---|
| AC1 | `binding_problems` (plan, epoch → `rebaseline_required`, connector, parser, projection, root, generation, cursor digest, stream), `response_problems` (validator, coding, media type, echoed cursor), `range_problems` + any non-206 2xx to a window → `range_not_honoured`, never read on (engine/acquisition/checkpoints.py, runs.py `_commit`) | tests/engine/acquisition/test_checkpoint_resume.py (29), test_crash_atomicity.py (resume/unknown) | fixture-verified |
| AC2 | `RefreshSchedules` separate from discovery (slot identity, coalesced/missed recorded, run-now, CAS); runs of one root share the ledger with discovery; one lease key per stream; atomic commit at four boundaries; stale fence and moved generation refused; retry same identity; duplicate fetch distinct | test_refresh_schedules.py (13), test_crash_atomicity.py (12), test_run_jobs_pg.py (5, PostgreSQL), tests/engine/scheduling/test_payload_handlers.py (4) | fixture-verified |
| AC-UI | 24 routes over one handler for HTTP and the mounted panel: success, empty, unknown (503), stale (412), denied (403), partial (run/partition omissions), conflict (409), outcome_unknown with lookup and no new replay, history; permission, scope (other tenant 404), schema (400 pointers/422), heads, wrong kind (422), exhausted root (429 except pause/cancel) | tests/engine/workbench/acquisition/test_acquisition_routes.py (22); frontend/tests/browser/refresh-acquisition.spec.ts (3) | staging-verified (mounted fixture only; D-DISC03B-2) |
| AC-AUTH | Every recorded run document validates against its pinned F2/C201 definition through the one validator over an extended registry (oracle; seeded control); state machines, consistency, capability names and E201 input members/enums equal the contracts; missing closure (no qualified capability, no page reader, no origin authority) blocks dispatch | test_run_documents.py (10), test_egress_adoption.py (16), test_run_steps.py | engineered |
| universal | Verification green locally; DEFERRALS rows D-DISC03B-1..9 and notes; ADR-152; requirement ids stamped in the PR body | below | agentic |

## Verification (local)

| command | result |
|---|---|
| `make lint` | PASS (ruff, format, mypy strict engine/tools/tests/support, TypeScript, ESLint, Prettier, wire check, review checker inventory/map/live) |
| `uv run mypy --platform linux` | Success, 314 source files |
| pytest acquisition library + routes + payload handlers (incl. 5 PostgreSQL) | 130 passed |
| pytest -m "not pg" over tests/engine/workbench, native_contracts, discovery, egress, scheduling, architecture, disabled kernel, acquisition | 2260 passed, 2 failed, 398 deselected (pg). The two failures are timing bounds in tests/architecture/test_codec_sole_owner.py ("stays fast") under that 5-minute loaded run; the file alone: 72 passed, and an earlier tests/architecture run passed whole |
| Playwright catalog-module specs (native-contracts, discovery-campaigns, source-catalog, candidate-admission) | 16 passed (the new panel shares their page) |
| `pytest docs/engineering/review/test_check_review.py` | 356 passed |
| frontend unit (`npm run test:unit`) | 242 passed |
| Playwright `refresh-acquisition.spec.ts` | 3 passed |
| Playwright `layout-accessibility.spec.ts` | 13 passed; transfer 1,450 + 148,996 + 1,955 = 152,401 of 153,600 compressed bytes |
| build-memory validator (tree) | 0 violations (19 warnings: the 18 reqindex warnings of the base, plus the BM-TRACE notice about 43 earlier run ledgers without a trace file, none of them this ticket's; this run records docs/build/runs/DISC03B.trace.jsonl) |
| build-memory validator (`--range "$(git merge-base origin/main HEAD)..HEAD"`) | 0 violations, 0 warnings (206 record dates, 16003 changed protected lines judged) |
| full `make test` | not run (shared disk; CI carries it) |

## Mutants (worker; git archive copies, engine from the copy, asserted)

22 mutants on 44722bc3, one per key guard, run against tests/engine/acquisition (and the payload
handler test) or tests/engine/workbench/acquisition: 21 killed, 1 equivalent. Killed: parser
binding unchecked, validator change unchecked, 200 range honoured, non-206 read on, stale fence
commits, cancel loses to commit, page rows unbounded, retained bytes unbounded, no read bound
before chunks, no origin token, no coalesced records, paused slots not missed, sweep claims a full
frame, run-now under an exhausted root, unclaimed payload to the first owner, resume skips
bindings, unknown outcome ignored, cursor repeat allowed, echoed cursor unchecked, another
tenant's run visible, schedule root unchecked. Equivalent: m22 (the plan's own evaluation
dropped): `NativeContracts.egress_plan` already judges the same use review with the same
evaluator before the plan is built, so no input reaches the dropped branch. Copies deleted.

## Gap table (operating clauses and conventions)

| Clause | Disposition |
|---|---|
| Only the authorized build executes; offline fixtures only | No network, DNS, UDP, source, paid call or held data; every test autouses the network guard |
| Sole owners consumed, never duplicated | codec digests; the one evaluator (`evaluate_use`, `body_sha256`); `NativeContracts.egress_plan` (never a plan or `Qualification` built, `routes`/`observations` never assigned); SEC01 for every request; the one kernel and scheduler; the shared command protocol and inspection components |
| No grant, role or policy (F-018, D-OPS02-1) | none added |
| No reduced union under a producer URI; no packet registered | none; the oracle extends the registry in tests only |
| Tenant scope (ADR-133 §5, ADR-139 §1) | tenant-private records; no tenant: 403 `platform_scope_required` |
| Every act judged at the act | each request re-qualifies the stream (use review judged now); planning embeds the evaluation |
| Naming, layers, module map, review checker (B45) | responsibility names; `LAYERS`/`ALLOWED`, module map, architecture guide, Django-free list, egress `ADOPTERS`, disabled-kernel allowlist updated; checker PASS |
| Delegated validators landed and invoked | ADMIN01B protocol and E201 readers, DISC03A qualification/plans, DISC01B desk, FUND04 evaluator, SEC01 guard, OPS02 kernel/scheduler |
| Bundle | panel inline within the budget (152,401); dedicated forms D-DISC03B-6 |
| Nonautomatic legs recorded | D-DISC03B-2, -3; seams D-DISC03B-4, -5, -8; readings D-DISC03B-9 |

## Residual risks

- The collector, page reader and origin authority are seams with fixtures only (D-DISC03B-4, -8).
- Crash atomicity is the in-process boundary model (D-DISC03B-1).
- 1,199 compressed bytes of shell headroom remain (D-DISC03A-6, D-ADMIN01A2-2).
- Schedule list items carry no identity in E201 (D-DISC03B-7).
