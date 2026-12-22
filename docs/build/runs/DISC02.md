# DISC02 — finite discovery campaigns and metadata freshness

Spec: docs/tickets/124_DISC02__finite-discovery-campaigns-and-metadata-freshness.md (incl. the 2026-12-22T15:31:16Z coordinator dispatch note)
Base: f87952aa (DISC01B tip a780dd32 + the coordinator's DISC02 dispatch commit)
Branch: disc02-work (worktree /Users/stevenvitali/Enargeia-wt/disc02); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc01b while #67 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-22T15:32:58Z (the run's first recorded `date -u`)
Closed: (open)
ci: pending (coordinator records at push)

## Deferrals read

docs/tickets/DEFERRALS.md: the id/status/item index of every row (212 table lines) and, in full, every
row and dated note from D-DISC01A-1 to the end of the file, plus a keyword scan (DISC02, discovery
campaign, frontier, freshness, UI05, UI07, campaign). Rows naming this ticket: D-DISC01A-1 (its
trigger names "DISC02 candidate production" as the first ticket needing a restart-safe catalog).
Rows touched by this ticket's consumers: D-DISC01A-6/-8/-9, D-DISC01B-1/-8, D-OPS03-10, D-OPS02-1,
D-FUND06-1, D-ADMIN01B-4. LEDGER head read through OPEN FINDINGS (keyword scan of the 35 KB block:
F-012 fetch validator → SEC01/DISC03A, F-018 grants open), RETURN PASS and the last three PHASE LOG
entries.

## Requirements

- REQ-P2-DISC-0002: recurrent finite discovery frontier separate from refresh, with provenance,
  dedup/expansion atomicity, scope/stop reason and cell fairness; a crash cannot lose children or
  exceed the root budget.
- REQ-P2-DISC-0003: per-field metadata freshness and validator scope; metadata revalidation cannot
  refresh row evidence or revive an unavailable body; impactful drift yields an owned typed event.
- REQ-P2-ADMIN-0007: discovery steering: expose candidate-producing seeded campaigns/frontiers,
  ranking/exploration/stop budgets and current provenance, separately from refresh schedules
  (C201-UI05; UI06 is DISC01B's, UI08 later).
- Deliverables 1-4: C201 producer types and semantic validation over the sole owners; the 13
  operation handlers c201_ui05_1..11 and c201_ui07_1..2 with editor/inspector/history/error/recovery;
  exact refs/versions/digests and current operation/purpose guards; owned compound legs with all
  downstream gates preserved.

## Acceptance criteria

- AC1 (fixture-verified): admitted seed + empty final catalog → candidate paths; denied and
  unexpanded candidates preserved.
- AC2 (fixture-verified): crash at every durable boundary of frontier consume/candidate/child
  insertion; no lost children, no duplicate accepted expansion.
- AC3 (fixture-verified): a metadata 304 revalidates only the exact currently retained
  representation; row freshness and a missing body stay distinct.
- AC-UI (staging-verified required): direct HTTP and mounted workbench through every display state
  with the same handler; permission, scope, schema/digest, currentness, heads, wrong kind.
- AC-AUTH (engineered): every omitted producer body consumed through its landed owner interface.
- Universal phase-gate AC.

## Plan

New library `engine.discovery` (layer `discovery -> admission, source_catalog, use_policy,
execution, control, codec`), named by responsibility:

- `vocabulary`: C201 campaign/frontier/observation enums, the frontier transition table, the rank
  tiers, the metadata acts, the C201 → G4 budget-dimension map.
- `documents`: closed decoder of the C201 `Campaign` document (server-owned fields recomputed) and
  the C201 `FrontierEntry`/`MetadataObservation`/`FieldObservation` document builders.
- `records`: inputs, recorded values and `DiscoveryRefusal`.
- `sources`: the fixture-only `MetadataSource` seam (no network: the egress guard is SEC01).
- `frontier`: per-iteration frontier with deterministic rank, exploration share, weighted cell/origin
  fairness, caps before enqueue, fence-guarded leases and the atomic observation+disposition+children
  commit; named crash seam for fault injection.
- `freshness`: per-catalog-object metadata observations (304 rule, bodyless 304, drift impact
  events, untouched row freshness) and MetadataCheckDraft versions (expected_previous CAS).
- `campaigns`: `DiscoveryCampaigns` (in-process, tenant-owned): seeds over desk use reviews,
  campaign versions with head CAS, pause/resume/cancel, iterations, the per-act use re-evaluation
  through the one evaluator, candidates recorded in the one catalog (idempotent by command id).
- `stepping`: the kernel bridge — `KernelIterations` registers each iteration as a child job of the
  campaign's budget root (never a new root), `FrontierStepHandler` (a `JobHandler`) runs it under
  the claim's fence and reports actual usage.

Workbench owner `engine.workbench.discovery` (purpose `source discovery`; routes
`routes.DISCOVERY_ROUTES`; view `views/discovery.py`; `Runtime.discovery` None in the shipped runtime →
typed 503; `MetadataCheckDraft` kind via `with_kind` for its read). Frontend `DiscoveryPanel` in the
catalog module. Browser server op `connect_discovery`. ADR-142. DEFERRALS rows D-DISC02-*.

## Test matrix

| AC | tests (planned) |
|---|---|
| AC1 | tests/engine/discovery/test_candidate_production.py (empty catalog → candidates with paths; denied, route-blocked, depth/cap-unexpanded kept) |
| AC2 | tests/engine/discovery/test_frontier_crash_safety.py (fault at every named boundary, rerun, exactly-once children/candidates; stale fence refused) |
| AC3 | tests/engine/discovery/test_metadata_freshness.py (304 exact representation, bodyless 304, unknown not upgraded, row freshness untouched, drift event) |
| rank | tests/engine/discovery/test_frontier_rank.py (tiers, exploration share, cell/origin fairness, explanation) |
| campaign | tests/engine/discovery/test_campaigns.py (create/revise CAS/pause/resume/cancel/seeds/iterations/tenant scope) |
| kernel | tests/engine/discovery/test_iteration_jobs_pg.py (child of the root ledger, worker runs the handler, reservation settled) |
| AC-UI | tests/engine/workbench/discovery/test_discovery_routes.py; frontend/tests/browser/discovery-campaigns.spec.ts |
| docs | tests/engine/discovery/test_documents.py (decoder vs the one validator over an extended registry) |

## Progress

- 2026-12-22T15:40:11Z: recovery reads done; plan recorded.
- 34e4ecac: engine.discovery library + tests (checkpoint).
- 61aad28e: workbench owner, panel, browser server ops, ADR-142, D-DISC02-1..6, AGENTS note.
- In-run independent review (fresh context): NOT READY, 6 major, 7 minor, 2 nits.
- 9c2a9bbd: repairs of M1-M6 and minors 1, 3-7 with tests; MINOR-2 recorded on D-DISC02-6.

## Gap table

Re-read of the ticket and packet at gap closure (2026-12-22T16:3xZ): no extraction drift; the
deliverables and AC list match the plan. Code follows architecture.md/conventions.md (new layer
`discovery` added to the dependency-rules table, module map and review checker; names by
responsibility; no assert in runtime code; tests mirror `engine/`).

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 producer types + semantic validation over sole owners | engineered | fixture-verified | met | engine/discovery/documents.py `decode_campaign` (oracle differential, test_campaign_documents.py), campaigns.py `_checked`; reuse of `C201Reader`, `owner_digest`, `evaluate_use`, `create_object`, `register_job` |
| D2 13 operation handlers + editor/inspector/history/error/recovery | staging-verified (AC-UI) | fixture-verified | met-engineered(D-DISC02-2) | engine/workbench/discovery/owner.py, projection.py; frontend/src/catalog/discovery-panel.tsx; test_discovery_routes.py (14), discovery-campaigns.spec.ts (2) |
| D3 exact schema/URN/version/digest; operation/purpose guards; closed kind | engineered | fixture-verified | met | `DISCOVERY_PURPOSE` via `with_handler`, `with_kind(MetadataCheckDraft)`, exact-ref checks (`campaign_ref_not_exact`, `catalog_object_ref_not_exact`), test_discovery_routes.py |
| D4 compound legs; downstream gates preserved | engineered | engineered | met | D-DISC02-2..6, ADR-142; no gate answered |
| AC1 | fixture-verified | fixture-verified | met | test_candidate_production.py, test_recurring_iterations.py |
| AC2 | fixture-verified | fixture-verified | met | test_frontier_crash_safety.py (5 boundaries × 3 visits + fence), test_recurring_iterations.py (cancel after commit) |
| AC3 | fixture-verified | fixture-verified | met | test_metadata_freshness.py (exact validator, unconditional 304, expired body, unretained body, unknown not upgraded, row clock untouched, drift, failed check) |
| AC-UI | staging-verified | fixture-verified | met-engineered(D-DISC02-2) | direct HTTP + headless Chromium with one handler; staging owed |
| AC-AUTH | engineered | engineered | met | dependency rules; kernel bridge against the real kernel/scheduler (test_iteration_jobs_pg.py) |
| REQ-P2-DISC-0002 | all layers at gates | fixture-verified | met-engineered(D-DISC02-4) | frontier + kernel bridge tests |
| REQ-P2-DISC-0003 | all layers at gates | fixture-verified | met-engineered(D-DISC02-4) | freshness tests |
| REQ-P2-ADMIN-0007 | design…human | fixture-verified (UI05 part) | met-engineered(D-DISC02-2, D-DISC02-4) | routes + panel; UI06 is DISC01B's, UI08 later |
| Out of scope respected | — | — | met | no network (fixture `MetadataSource`), no source/held data, no grant, no writer, no acquisition handler |
| Operating clauses (manifest) | — | — | met | clock from `date -u`; no living-record pins; append-only DEFERRALS/LEDGER; harness in header |

## Evidence log

(pending)

## Evidence report

(pending)
