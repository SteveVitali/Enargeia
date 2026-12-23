# ADR-153: DISC03B repair round 1: route suspension, per-act limits, route binding, linked recovery, Retry-After and slot accounting

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC03B (126), repair round 1, branch `disc03b-fix1` from 22f18626 (draft PR #71)
- **Requirement ids:** REQ-POL-0008, REQ-ACQ-0001, REQ-ACQ-0002, REQ-P2-DISC-0006,
  REQ-P2-DISC-0010 (unchanged layers: engineered and fixture-verified; mounted fixture for AC-UI;
  later legs D-DISC03B-2, D-DISC03B-3)
- **Spec:** docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md
  (AC1, AC2, AC-UI; the 2026-11-17 amendment); packet DISC03B owner-sections §57 (denials,
  Retry-After); F2 `state_machines.run` ("recovery appends linked version"); C201 §7.2-7.3;
  G3 §6; ADR-152 (amended here by reference, not edited); ADR-128 §1; ADR-143 §7; ADR-151 §3;
  the independent review and the adversarial audit of d8f92c39; LEDGER F-049, F-050

## Context

The review of d8f92c39 returned CHANGES REQUIRED with three blockers: a 401, 403 or challenge
failed one partition while the run went on requesting the same origin (and the run ledger recorded
REQ-POL-0008 as met for it); the rows and retained-bytes ceilings were taken from the plan frozen
at planning, not from the plan fetched for the act; and CI was red (F-050) because the acquisition
suites' network guard refused psycopg's Python-side lookup of CI's `localhost` DSN. It also found
eleven non-equivalent surviving mutants, range windows that skipped the media-type check, a body
read error that escaped the step, slot-accounting edge cases, run-now admitted on a paused
schedule, commands that changed state before the kernel admitted their attempt, terminal F2 run
states re-entered, and no continuation past one attempt. The audit added a repeated
`Content-Encoding` read as identity, `206` bodies never checked against their `Content-Range`, no
binding of a run to the route it was planned under, `Retry-After` charged but never honoured,
unbounded schedule integers, unvalidated page readings, a bad source cursor suspending the whole
run, no commit-time authority check, an untenanted trigger index and a shared byte store across
tenants, and an unencoded panel identifier.

## Decision

1. **Amendments.** This ADR amends ADR-152 §§3, 5, 6, 7 and 10 by reference; ADR-152 stays as
   written. Where they differ, this ADR wins.

2. **A denial suspends the route (owner-sections §57; REQ-POL-0008).** A `StopAct` (401, 403 or a
   challenge) records the attempt `failed` with the classifier's reason, leaves the partition open
   at its checkpoint (reason `route_denied:<reason>`) and suspends the run
   (`route_denied:<reason>`) before any other partition of the origin is fetched: the step ends at
   once. Every partition of a run shares its one admitted route (one host), so suspending the run is
   suspending the route. A suspended run continues only by an operator's resume (`c201_ui09_9`)
   after a fresh qualification of the same stream version (its use review judged now) and the same
   route (§10); the automatic continuation (§11) never resumes it.

3. **Per-act limits (the 2026-11-17 amendment; ADR-151 §3).** `Collector.fetch` returns the fresh
   plan's `act_limits` with the result (`FetchResult.limits`), and the commit judges the page's
   rows and retained bytes against the minimum of the fresh and frozen values; the retained bytes
   are the run's partitions together (the run's budget; ADR-152 counted them per partition, audit
   A15). A route that tightens
   after planning applies to the next page; one that widens never raises the frozen bound. Wire
   bytes, decoded bytes and time are the fresh plan's inside `read_bounded`, as before; a byte-range
   window is still cut from the frozen plan (a smaller fresh bound refuses it as `budget`).

4. **Route binding (C201 §7.2).** A run binds the `route_digest` of the plan it was planned under:
   scheme, host, port, the typed path templates and the admitted codings (not the limits, which §3
   lets an act tighten, nor `plan_ref`). `Collector.fetch(..., route=)` refuses a fresh plan whose
   route differs (`route_changed`, before `build_request`, so no cursor or offset is ever sent to
   another host or path); the run is suspended, and a recovery (§10) refuses `route_changed` too.

5. **Framing headers are read once (G3 §6).** A repeated `Content-Type`, `Content-Range`,
   `Content-Length` or `ETag` is refused (`body:header_repeated:<name>`) before the body is read.
   Every `Content-Encoding` line goes to `read_bounded` as the one comma-joined list RFC 9110 makes
   of them (`content_coding`), so a repeated coding is SEC01's `encoding_not_measurable`; the
   representation, the attempt, the evidence object and the page reader all take the coding from
   that one parse, and the evidence's `encoding` is the coding SEC01 decoded the retained bytes
   from. A read that raises mid-body (a timeout, a reset) is a `failed` result with the bytes
   counted so far (`exchange:<type>`, retryable), never an exception that strands the kernel
   reservation.

6. **Range and page checks (AC1, EX3).** A byte-range `206` must carry exactly the requested
   window, a body of exactly `last - first + 1` bytes and `identity` coding (`range_encoded`
   otherwise, since a range counts encoded bytes); every later window is checked against the first
   window's validator and variant (media type and coding), and every window needs a strong
   validator (`validator_absent`). Any 2xx other than `206` to a window is `range_not_honoured`
   (a `204` included), which is what ADR-152 §7 said and the code now does. A `206` to a request
   that asked no range is `range_unrequested`. **Per-page validators:** a paged partition's pages
   are distinct resources (distinct request URLs), and a strong validator is a property of one
   selected representation of one resource (RFC 9110 §8.8.1), so a validator that differs between
   pages is legitimate and is never compared across pages; each page's checkpoint names the attempt
   that observed its own validator, and the variant and echoed cursor are still checked on every
   page. Comparing validators is right only where one representation is re-read: the windows of one
   byte-range object. A consistency claim stronger than `mutable_sweep` for paged reads comes from
   the capability (snapshot), never from page validators.

7. **Retry-After is honoured (owner-sections §57; G3: never an earlier retry).** A `RetryAfter`
   records the run's `not_before` (now plus the seconds). Until then no request of the run is sent:
   a step returns `retry_after_pending` before any fetch, a resume or retry is refused
   `retry_after_pending`, the continuation (§11) is not due, and `KernelRuns.register` admits a job
   whose `not_before` (and deadline window) starts at the wait's end, so the one scheduler cannot
   claim it earlier.

8. **Schedule slot accounting and bounds.** `interval_seconds` is 60 to `MAX_SCHEDULE_SECONDS`
   (ten 365-day years) and `max_lag_seconds` 0 to the same, refused at the route (400 with the
   pointer, `maximum`) and in the library (`interval_out_of_range`, `max_lag_out_of_range`); every
   slot computation is integer `timedelta` arithmetic. A version owns only the slots due at or
   after its recording (`first_slot`): a revision never back-dates or re-triggers a slot. When a
   version stops triggering (a pause or a revision), its slots that came due without a run are
   recorded then: the earlier ones `coalesced` into the latest, the latest `missed`. A resume
   records `missed` only the slots due from the stored pause time on. A tick records a slot's
   coalesced predecessors only once the slot triggered. One pass records at most `SLOT_RECORD_CAP`
   (1,000) slots and names the rest in the schedule's history (`slots unrecorded`). Run-now on a
   paused schedule is refused `schedule_paused` (409), as its projected action says.

9. **Nothing changes before the kernel admits the attempt.** `plan_run`, `resume`, `retry` and
   `continue_run` take the caller's kernel admission (`admit`) and call it under the registry's
   lock before the change is kept: a refusal (`AcquisitionRefusal`) leaves no run, no linked run,
   no reopened partition, no charged retry and (for a slot) no record, so the slot stays pending
   with its lag visible and the same command succeeds once admitted; an unknown answer keeps the
   change (the job may exist), records `admission outcome unknown` and is re-raised (the shared
   protocol reports outcome unknown). The workbench owner passes `admit` for run-now, tick, resume
   and retry. Admission runs under the registry lock: the kernel bridge calls back into the
   registry (`view_of`, `register_job`) on the same thread (the lock is re-entrant), and a step's
   commit waits for at most one admission round trip.

10. **Linked recovery (F2: terminal states, "recovery appends linked version").** `partial`,
    `failed` and `suspended` are never re-entered. A resume of a suspended run and a retry of a
    partial or failed run plan a **linked run** (`RunPlan.parent_run_id`) of the same stream
    version, capability, budget root and route, judged by the use review now, carrying every
    partition at its last checkpoint (validated ones with their evidence; the reopened ones with
    their cursor, offset or byte position, the retry charged to the carried count, so a retry chain
    never exceeds the plan's `retries`), with a first checkpoint bound to the linked run's own plan
    digest. The parent keeps its state and links the successor (`children`, projected as
    `recovered_by`; the successor as `recovered_from`); a second recovery or a cancel of the parent
    is refused `run_recovered`; the same recovery command returns the same linked run. A non-terminal
    run (after a reservation or a crash) is still resumed or retried in place. The tests that
    asserted in-place re-entry were corrected. **A suspended run can be cancelled**: it closes the
    run (`suspended` → `cancelled`, both terminal); nothing reopens and no request follows. This
    transition between two terminal states is a reading added to D-DISC03B-9.

11. **Continuation past one attempt.** A step that ends with work left (its reservation spent, or a
    `Retry-After`) records the run's `next_attempt_due`; `AcquisitionRuns.continuations` lists the
    tenant's runs due now and `continue_run` admits the next attempt of the same run, root and plan
    through the caller's kernel bridge (a new child job of the run's root), never before
    `not_before`. `AcquisitionOwner.tick` (the refresh wake-up, still without a production caller,
    D-DISC03B-8) admits them after the due slots; a refused continuation stays due. A suspended,
    finished or unknown-outcome run never continues by itself.

12. **Readings, source cursors, commit-time authority and tenancy.** A page reading must be a
    non-negative `int` row count (never a `bool`), a flag in `True`/`False`/`None` and non-empty
    text cursors, else the page is quarantined `page_reading_invalid` and nothing reaches the
    counters or the kernel usage. A source-supplied cursor or offset the plan's typed parameter
    refuses (`request_refused:invalid_parameters`) ends that partition `partial`
    (`cursor_invalid`/`offset_invalid`) with nothing sent, and the run goes on; any other refusal of
    the request (a host refused as an IP literal) still suspends the run. Current authority is
    judged again at the commit: a page whose use review no longer permits is not committed (the
    attempt is recorded `failed` with the evaluator's answer, no evidence, no checkpoint, the run
    suspended), unknown authority commits nothing; a committed page's attempt and evidence carry the
    commit-time `PolicyBinding`. The trigger index is keyed by `(realm, tenant, trigger)` and the
    retained bytes by `(tenant, sha256)`: identical bytes of two tenants are never one copy, so a
    later deletion of one tenant's bytes (D-DISC03B-5) cannot make another's evidence unretained.
    The panel percent-encodes the operator-entered identifier as one path segment of every read and
    command path.

13. **Review NITs.** Checkpoint cursor references are an HMAC-SHA-256 under a per-registry random
    key (`cursor_reference(cursor, key)`, `AcquisitionRuns.cursor_reference`), so a low-entropy
    cursor cannot be recovered from its reference; the durable store must persist that key with the
    checkpoints (added to D-DISC03B-1). The schedule reference kind `RefreshSchedule` under the E201
    `ScheduleDraft` URI is kept (E201 defines no kind for a recorded schedule and a draft carries no
    identity of its own; D-DISC03B-7 already owns the list identity) and recorded as a reading in
    D-DISC03B-9. Cross-reference: ADR-152 §10's admission of pause (`c201_ui08_6`) and cancel
    (`c201_ui09_8`) under the record's own exhausted root is a further reading of ADR-128 §1 beyond
    "only the jobs owner declares", as ADR-143 §7 was for discovery; it is ratified with D-DISC03B-9.

14. **The test harness pins the server address (F-050).** `tests/support/postgres.py`
    `session_server` resolves the host of `ENARGEIA_TEST_PG_DSN` once, at session scope (before any
    test's guard), and yields it with `hostaddr=` (an IPv4 address first; `pin_host_address`; the
    lookup is the seam `_resolve`). A numeric host, a socket directory, an explicit `hostaddr`, a
    multi-host DSN and a non-conninfo string are unchanged. The network guard is unchanged: it stays
    autouse in the acquisition suites and still refuses every lookup, `localhost` included. CI keeps
    its `localhost` DSN, which now exercises the pin.

## Consequences

- REQ-POL-0008's fixture leg now holds as recorded: a denial suspends the route with exactly one
  request, and the resume-after-requalification path is reachable and tested.
- `engine.acquisition`'s interface grows (DISC04 builds on it): `Collector.fetch(..., route=)`,
  `FetchResult.limits`, `route_digest`, `act_limits`, `content_coding`, `MAX_SCHEDULE_SECONDS`;
  `cursor_reference(cursor, key)` and `binding_problems(checkpoint, current, cursor_key)` take a key;
  `range_problems(..., size=)` and `response_problems(..., same_representation=)`;
  `plan_run/resume/retry(..., admit=)`, `continuations`, `continue_run`,
  `AcquisitionRuns.cursor_reference`; `RunView.parent_run_id`, `children`, `not_before`,
  `next_attempt_due`. A retry of a partial or failed run, and a resume of a suspended run, now
  return a **different** run (the linked successor). `PageReader.read` is unchanged; its
  `encoding` argument is the coding SEC01 decoded the given (decoded) bytes from.
- A run's attempts and evidence objects carry the commit-time policy binding, so they differ from
  the plan's binding (both are the one evaluator's).
- `RefreshSchedules.succeeded` still has no caller; the projection derives a schedule's last
  success from its staged runs (D-DISC03B-10).
- Slot records can be fewer than before (no back-dated slots after a revision) and are recorded at
  a pause or a revision as well as at a tick or a resume.

## Alternatives considered

- **In-place recovery (argued, not chosen).** F2 lists `partial`, `failed` and `suspended` as
  terminal and says recovery appends a linked version; `RunPlan.parent_run_id` exists for it. An
  in-place reading would contradict "terminal" for no gain.
- **Failing the denied partition and going on with others (ADR-152).** Refused: §57 suspends the
  route, and every partition of a run is the same route.
- **Allowing `localhost` (or loopback) in the network guard.** Refused: it would weaken what the
  guard refuses for the code under test; the harness's own connection is what needed the address.
- **Changing only the CI DSN to `127.0.0.1`.** Leaves the trap for any developer with a named
  DSN; not needed on top of the pin, and CI's `localhost` DSN now proves the pin.
- **Comparing page validators across pages (ADR-152).** Quarantines legitimate paged APIs (audit
  A9); a page's validator is its own.

## Revisit trigger

The durable store lands (D-DISC03B-1: the cursor key, linked runs and the slot records must move
with it), the refresh wake-up gets a production caller (D-DISC03B-8), the operator rules on
D-DISC03B-9's readings (linked recovery, cancel of a suspended run, per-page validators, slot
ownership by recording time), or a real HTTP framing (D-DISC03B-4) shows a framing header this
ADR's single-read rule does not cover.
