PR-Identity: DISC03B

# DISC03B — refresh scheduling, acquisition runs and exact checkpoints (C201-UI08/UI09/UI11)

Implements docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md
(chain row 126), including the 2026-11-17 amendment (every fetch, redirect, read bound and
classification through SEC01; D-SEC01-2 leg (b)) and the 2026-12-23T16:02:26Z dispatch note.
Decisions: ADR-152; repair round 1 ADR-153 (amends ADR-152 by reference).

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

### Repair round 1 (ADR-153; review CHANGES REQUIRED and adversarial audit of d8f92c39)

- **Denials suspend the route:** a 401, 403 or challenge suspends the run before any other
  partition is fetched (exactly one request); a suspended run resumes only by `resume` after a
  fresh qualification. (At d8f92c39 a denial failed one partition and the run went on; the run
  ledger's REQ-POL-0008 claim is corrected there.)
- **Per-act limits and route binding:** rows and retained bytes (per run) are judged against the
  fresh plan fetched for the act; a fresh plan reaching another host or path is `route_changed`
  before any request, so a cursor never leaves its route.
- **Framing read once:** repeated `Content-Encoding` lines reach SEC01 as one list (refused);
  repeated `Content-Type`/`Content-Range`/`Content-Length`/`ETag` refused; a 206 window must match
  its `Content-Range` length, coding and the first window's variant; an unrequested 206 is refused;
  page validators are per page; a mid-body timeout or reset is a recorded failed attempt.
- **Retry-After honoured:** no request, retry, resume or continuation before it; the kernel job's
  `not_before` is the wait's end.
- **Linked recovery:** `partial`/`failed`/`suspended` are never re-entered; resume and retry of a
  terminal run return a linked run (`parent_run_id`); a suspended run can be cancelled.
- **Nothing changes before the kernel admits:** run now, tick, resume, retry and continuation take
  the kernel admission; a refusal leaves no run, slot record or charged retry.
- **Continuation:** runs continue past one attempt through the kernel (`continuations`,
  `continue_run`, `AcquisitionOwner.tick`).
- **Schedules:** bounded integers, integer slot arithmetic, no back-dated or re-triggered slots
  after a revision, pause-time accounting, run-now refused while paused, cap overflow named.
- **Readings, tenancy:** invalid page readings quarantined; a bad source cursor ends only its
  partition; commit-time policy re-check; triggers and retained bytes keyed by tenant; keyed
  cursor digests; the panel percent-encodes identifiers.
- **CI (F-050):** the test harness pins the external DSN's host as `hostaddr` at session scope;
  the network guard is unchanged.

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
validators, 22 worker mutants (21 killed, 1 equivalent). Repair round 1: the review's mutant
script on the tip 24 killed, 2 (near-)equivalent survivors, 6 no longer applicable; 53 adapted and
repair mutants, all killed (one on PostgreSQL); `test_run_jobs_pg.py` passes through a DSN naming
`localhost` (F-050). Bundle 152,452 of 153,600 compressed bytes. CI: pending (coordinator).

## Deferrals

Opened D-DISC03B-1..9; notes on D-SEC01-2, D-DISC03A-2/-3/-5/-6/-7, D-ADMIN01A2-2, D-DISC01B-7,
D-DISC02-3/-4/-8, D-FUND06-1, D-OPS02-1, D-AMEND01-2. Repair round 1: opened D-DISC03B-10;
notes on D-SEC01-2 (correction of the leg (b) note) and D-DISC03B-1/3/5/7/8/9.

## Coordinator verification

- **Coordinator mutants.** Each ran on a `git archive` copy, with `engine.__file__` checked inside
  the copy:
  - **First run (8b93eb4c):** 7 of 8 killed (validator, encoding, cursor, coalescing, the 206
    window, epoch, 200-for-206). The survivor, the cancellation check at the top of the step
    loop (F-049), proved near-equivalent and is pinned by round 1.
  - **Round 1 (c9508822):** 10/10 killed: route binding, per-act rows and retained-bytes limits,
    an unrequested 206, the 206 length, denial suspends, Retry-After, run-now while paused, the
    interval bound, repeated framing headers. The unmutated control passed all 196 tests.
- **Independent review: CHANGES REQUIRED.** M1: a 401, 403 or challenge failed one partition
  instead of suspending the route. M2: row and retained-byte ceilings came from the frozen plan
  only. M3: red CI (F-050). Plus 9 minors and 11 real mutant survivors.
- **Adversarial audit:** nothing crossed tenants or reached a real network. Reachable in the
  caller's own tenant: an unbounded refresh interval (A7) and run-now on a paused schedule (A8).
  Latent: A1–A6 (duplicate Content-Encoding, 206 length, range media type, an unbound route,
  Retry-After ignored, an orphan slot) and A9–A15.
- **Repair round 1 (ADR-153)** closed them. It also pins the test DSN host with `hostaddr=` at
  session scope; the network guard is unchanged (F-050).
- **Focused re-review: READY WITH MINORS.** The new minors are recorded on D-DISC03B-4, -8 and
  -9: a denial with an unreadable body; an integer `more` flag; runs stopped by the origin budget
  never continuing; an unrecorded request; four untested behaviours; linked runs re-freezing their
  limits.
- **CI:**
  - 51396679972 on d8f92c39: failed (5 setup errors, F-050).
  - 51431554014 on 9109cb09: success (Python 7373 + 3 skipped, review checker 356, Chromium 153).
- **Rule slips:** first run: older DEFERRALS rows were read by scan, not in full, and there was no
  `date -u` at the start. Round 1: one temporary file was written to `/tmp` and removed at once.
- **Ready for the operator.** Held for you: D-DISC03B-1..10, D-SEC01-2, F-018/D-OPS02-1 (grants)
  and F-051 (a flaky scheduling test whose cause is known).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
