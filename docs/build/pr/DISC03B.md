PR-Identity: DISC03B

# DISC03B — refresh scheduling, acquisition runs and exact checkpoints (C201-UI08/UI09/UI11)

Implements docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md
(chain row 126), including the 2026-11-17 amendment (every fetch, redirect, read bound and
classification through SEC01; D-SEC01-2 leg (b)) and the 2026-12-23T16:02:26Z dispatch note.
Decision: ADR-152.

Requirements (all legs beyond engineered/fixture stay at their gates):

- **REQ-POL-0008** — MET-ENGINEERED(D-DISC03B-3, D-DISC03B-4)
- **REQ-ACQ-0001** — MET-ENGINEERED(D-DISC03B-1, D-DISC03B-3; batch acceptance D-DISC03A-5/DISC03C)
- **REQ-ACQ-0002** — MET-ENGINEERED(D-DISC03B-3, D-DISC03B-8)
- **REQ-P2-DISC-0006** — MET-ENGINEERED(D-DISC03B-3)
- **REQ-P2-DISC-0010** — MET-ENGINEERED(D-DISC03B-3)

## Summary

### `engine.acquisition`

New layer `acquisition -> native_contracts, admission, use_policy, egress, execution, control,
security, codec`; in process (D-DISC03B-1), tenant-private, no grant.

- **Refresh schedules, separate from discovery:** versioned E201 `ScheduleDraft`s of an exact
  current stream version, CAS at the head, pause/resume; one run per due slot `(schedule,
  version, stream, tenant, slot)`; earlier pending slots recorded `coalesced`, slots passed while
  paused `missed` (never observed); run-now outside the cadence; lag visible.
- **Runs:** an immutable F2 `RunPlan` of one qualified stream version with one required
  `PartitionPlan` per pageable admitted template (offset, cursor with its first page, one page,
  or byte-range windows with `range_resume`); F2 `FetchAttempt` and `EvidenceObject` (bytes stored
  once, each fetch its own observation); C201 `Checkpoint`s committed atomically with counters and
  the evidence manifest under the claim's fence; cancel wins before commit; a failed required
  partition keeps its place and the run is never staged.
- **Resume (AC1):** every checkpoint binding (plan, epoch → `rebaseline_required`, connector,
  parser, projection, root, generation, cursor digest, stream) and the first response
  (validator, coding, media type, echoed cursor); a `200` to a range window is never
  concatenated.
- **Every request through SEC01:** a fresh `NativeContracts.egress_plan` per request, one token
  from the shared origin budget, `build_request`, `resolve_and_pin`, `open_connection`,
  `limit_next_read` before every read, `read_bounded`, `classify_response`, `RedirectChain`;
  `json_page_rows` and retained bytes enforced; retries are the plan's; no second guard.
- **Kernel:** each attempt a child job of the run's budget root (`KernelRuns`), one lease key per
  stream, run by `AcquisitionRunHandler`; `engine.scheduling.PayloadHandlers` lets one worker run
  discovery and acquisition `acquire` jobs (D-DISC02-3 (a)).
- **Coverage:** the denominator stays unknown; only a complete immutable/snapshot frame supports
  `not_observed_in_declared_view_only`; a mutable sweep only `not_seen_during_sweep`.
- **Evidence:** F2 documents (no raw bytes); replay and retention proposals recorded immutable.

### `engine.workbench.acquisition`

The 24 C201-UI08/UI09/UI11 operations on the shared protocol (ten handlers under the purpose
`source acquisition`; pause and cancel accept the record's own exhausted root), routes
`ACQUISITION_ROUTES`, typed 503 in the shipped runtime; a compact catalog-module panel over the
same handlers (152,401 of 153,600 compressed bytes).

## Acceptance layers

| AC | Layer |
|---|---|
| AC1 | fixture-verified |
| AC2 | fixture-verified (kernel bridge on PostgreSQL) |
| AC-UI | staging-verified leg as mounted fixture only (D-DISC03B-2) |
| AC-AUTH | engineered |

## Verification

See docs/build/runs/DISC03B.md: `make lint`, Linux mypy, targeted pytest (incl. PostgreSQL),
frontend unit, Playwright (refresh-acquisition, layout-accessibility), both build-memory
validators, 22 worker mutants (21 killed, 1 equivalent). CI: pending (F-048).

## Deferrals

Opened D-DISC03B-1..9; notes on D-SEC01-2, D-DISC03A-2/-3/-5/-6/-7, D-ADMIN01A2-2, D-DISC01B-7,
D-DISC02-3/-4/-8, D-FUND06-1, D-OPS02-1, D-AMEND01-2.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
