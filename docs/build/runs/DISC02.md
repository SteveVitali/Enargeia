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

## Gap table

(pending)

## Evidence log

(pending)

## Evidence report

(pending)
