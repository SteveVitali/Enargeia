# ADR-208: RES01A repair round 5: no process left stopped, a failed exit-sweep listing fails, and start-up-free harness stops

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), repair round 5, branch `res01a-fix5` from the PR #82 head 90cd716f
- **Requirement ids:** unchanged from ADR-195 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the RES01A contract; ADR-195, ADR-202, ADR-205
- **Amends:** ADR-205 §1 (its exact claim and the stop step) and its Consequences (the parent-death window);
  ADR-205 stays as written
- **Inputs:** re-review 4 at 90cd716f (READY WITH MINORS: MINOR-1..3, NIT-1..7)

## Context

Re-review 4 found three test-harness gaps. ADR-205's `SIGSTOP` step could leave a process stopped forever: when a
later listing raised (a `KeyboardInterrupt` in `ps.communicate`, a `MemoryError` near `RLIMIT_AS`), the map of what
`stop_descendants` had stopped was lost, and `_sweep` skipped the recorded pids it had stopped. A process stopped in
a new session is never resumed by the kernel. Two of round 4's recorded mutant kills (`Z1-listed`,
`Z1-fixed-point`) were start-up timeouts: on this host every harness child spends about 5 s collecting a node under
a `$TMPDIR` of ~43,000 entries, so a 3-4 s run-time deadline measured from the spawn ended the child before its
test body ran. On rerun with a clean `TMPDIR`, `Z1-fixed-point` was killed in only 2 of 4 runs, because the test
checked only the pids the spawner wrote, and a process forked just before the spawner was stopped has none written.
ADR-205 §1's "exactly" list left out a failed listing and a process started after the exit sweep.

## Decision

1. **Nothing a sweep stopped is left stopped (MINOR-1).**
   - New `bounded_process.kill_all(pids)`: `SIGKILL` to each pid, every one even when one raises, the first
     exception raised again afterwards.
   - `stop_descendants` records each pid before it stops it, and on any exception (`BaseException`) kills every
     process it stopped before the exception propagates. Its normal contract is unchanged: the caller kills what it
     returns.
   - The parent's `_sweep` collects every pid it stopped (the recorded ones, then those `stop_descendants`
     returned) and kills them in a `finally`, then the group in a nested `finally`.
   - The child's `_sweep_descendants` kills with `kill_all` and returns whether `ps` answered.
   - Tests: `test_an_interrupted_listing_leaves_no_process_stopped[KeyboardInterrupt/MemoryError]` (the second
     listing raises after the first stopped a marked sleeper in a new session; the sleeper must be gone) and
     `test_an_interrupted_sweep_leaves_no_recorded_process_stopped` (the descendant pass raises after `_sweep`
     stopped a recorded sleeper; the sleeper and the holder's group must be gone). Each kills its marked
     processes and holder in a `finally`.
2. **The exit sweep honours `answered` and never raises (MINOR-3 (a), NIT-2).** `pytest_unconfigure` writes a stop
   line (`child exit sweep: ps did not answer (fail closed)`) when a listing failed, and
   `child exit sweep failed: <type>: <message>` when the sweep raised (never a pytest INTERNALERROR). The parent
   reads the line as a stop, so the test fails. Test: `test_a_failed_exit_sweep_listing_fails_the_test[silent/
   raising]`. The child's stop (`_stop`) still suppresses a failed descendant pass so that the group kill runs; that
   miss is listed in §3.
3. **The exact claim (MINOR-3; module docstrings).** Added to ADR-205 §1's list of what can be missed, outside the
   child's group and never listed under it:
   - on both platforms, one a failed listing would have found: `ps` not answering within `PS_SECONDS`, or the
     child's stop's descendant pass raising (suppressed). The exit sweep now reports its own failure (§2). The parent
     reports a failed listing only when it recorded a descendant, so with nothing recorded (or `UNRECORDED`) that
     miss is silent;
   - on both, one started after the exit sweep's last listing (by another thread of the child, a later
     `pytest_unconfigure` hook or an `atexit` hook) that no later listing finds.

   **Correction to ADR-205's Consequences (the parent-death window).** If the parent is killed during its sweep,
   after the group `SIGSTOP` and before the `finally` kills, the window is at least two listings (`process_table`,
   then the first of `stop_descendants`) and at most `STOP_ROUNDS` + 1 = 33, not "one `ps` run". The child and every
   out-of-group process the sweep stopped so far stay stopped: nothing resumes a stopped process in a new session.
   This is stated in the `bounded_process` docstring.
4. **The parent's stops no longer depend on start-up time (MINOR-2).** The tests that need the parent to stop a
   running child now trigger the parent's memory poll by growth inside the test body (`SPAWNING_GROWING`; and
   `SPAWNING_STEADILY` grows 1 MiB per start), so the stop comes a fixed amount of work after the body starts,
   however long collection took. Guards: `POLL_STOPS` (the parent's poll alone; no memory check in the child, whose
   own stop would sweep first; the Linux kernel limit at 16 times the bound) and `POLL_STOPS_UNRECORDED`. The run-time
   bound is 60 s and only a backstop. No deadline was raised to hide a hang.
   - **Every process these tests start carries a marker.** A fixture `marker` sets `BOUNDED_MARKER` to 12 random
     digits; the grandchild and the spawner carry it as an argument and each steady sleep is `sleep 60.<marker>`.
     The check (`_marked_left`) lists every live process whose arguments hold it, so a process forked too late for
     its pid to be written is still found. The fixture kills every marked process at teardown, so an escape never
     outlives the test (the orphaned `sleep 60` of re-review 4).
   - **The steady spawner starts its marked sleeps back to back** (it slept 20 ms between starts), so a start is
     nearly always in flight when a sweep stops it; that is the race a single listing loses (`Z1-fixed-point`). It
     keeps at most 40 alive (killing and reaping its oldest) and stops after 600 starts, so the process count and
     its growth stay bounded whatever the poll does.
   - **Existing assertions changed, intent kept:**
     - `test_a_grandchild_dies_with_the_child[False/True]`: was `run_bounded(seconds=5)` and `"ran longer than 5 s"`;
       now `POLL_STOPS` and `"parent poll: resident set"`. It still proves that the grandchild (in the group or in a
       new session) dies when the parent stops the running child. The time bound itself stays proved by
       `test_a_child_running_past_its_time_is_killed`.
     - `test_the_parent_sweep_lists_the_descendants_of_a_running_child`: was `seconds=3`, `UNRECORDED`,
       `"ran longer than 3 s"`; now `POLL_STOPS_UNRECORDED` and `"parent poll: resident set"`.
     - `test_the_parent_sweep_stops_the_group_before_it_lists[child/grandchild]`: was `seconds=4`, `UNRECORDED`,
       `"ran longer than 4 s"`, and each written pid gone; now `POLL_STOPS_UNRECORDED`, `"parent poll: resident set"`
       and no marked process left.
   - The unused `SPAWNING` body is removed.
5. **Mutant records corrected.** Round 4's run ledger is corrected by a new section, kept as written: `Z1-listed` and
   `Z1-fixed-point` first failed by start-up timeouts; `Z1-listed` was killed for the right reason on the
   reviewer's clean-`TMPDIR` rerun; `Z1-fixed-point` was killed in 2 of 4. This round re-runs both, and the new
   mutants, through `pytest_guarded.py` with a fresh `TMPDIR` each, several times; each recorded kill names its
   failing assertion, never a start-up or pid-file timeout. `Z1-subreaper` has never been run as a mutant (only its
   killer, on hosted Linux CI, at head; re-review 4 NIT-4).

## Consequences

- A sweep interrupted mid-listing leaves no stopped process. The remaining way to leave one stopped is the
  parent's own death inside its sweep (§3), test-only and named.
- A bounded child whose exit sweep cannot list fails its test rather than pass silently.
- The changed harness tests no longer fail on a host with a large `$TMPDIR` (head, default `TMPDIR` of ~43,000
  entries: all pass). They grow a child to about 192 MiB (the bound) once each; `SPAWNING_STEADILY` has at most
  40 sleeps alive and 600 starts, and is stopped well before that.
- Left as re-review 4 stated (not in this round's scope): NIT-1 (a comment's 2\*\*19), NIT-3 (`Y4-pdeathsig` never
  run alone), NIT-5 (the round-1 fan tests' fail-before rests on the earlier 5.3 GB observation), NIT-6 for other
  harness tests (each harness child still collects under `$TMPDIR`; only the parent-stop tests are freed of it),
  NIT-7 (CI time, F-058).

## Alternatives considered

- Counting the parent's run-time bound from a ready signal the child sends after collection. Rejected for this round:
  it changes the bound of every bounded test and needs a matching change to the child's own deadline and
  `faulthandler`; the memory trigger frees the affected tests without touching the harness's bounds.
- Raising the short deadlines. Rejected: it would hide a slow start-up rather than remove the dependence, and add
  CI time (F-058).
- Making `stop_descendants` kill everything itself. Rejected: callers kill after all listings, and a second kill of
  a reaped pid could signal another process.

## Revisit trigger

A sweep path that stops a process outside `stop_descendants` or `_sweep`; a host where `sleep` refuses a fractional
argument; a harness test that needs a run-time stop of a running child.
