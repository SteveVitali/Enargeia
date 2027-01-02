# ADR-205: RES01A repair round 4: exact descendant cleanup, a reachable zone overflow and a pinned visit-once walk

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), repair round 4, branch `res01a-fix4` from the PR #82 head ffccc509
- **Requirement ids:** unchanged from ADR-195 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the RES01A contract; ADR-195, ADR-196, ADR-198, ADR-201, ADR-202
- **Amends:** ADR-202 §3 (the harness) and its Consequences, and corrects ADR-202 §4's wording; ADR-202 stays as
  written
- **Inputs:** re-review 3 at ffccc509 (READY WITH MINORS: MINOR-1, NIT-1..7) and the coordinator's guarded mutant run
  on ffccc509 (98 mutants: 85 killed, 9 STALE, 4 SURVIVED: `W3-zone-overflow`, `A1-memo`, `Y4-pdeathsig`,
  `Y4-descendants`)

## Context

ADR-202 §3 said the harness "never leaves a descendant". The mechanism could miss a descendant that left the
child's group and that no poll saw: one started just before the child passed, a daemonizing double fork, or one
started while the sweep listed. Three mutants survived because no test needed the code they removed: the
`OverflowError` handler around `zone.offsets`, `require_tree`'s memo (the 2^20 size cap ends a walk without it) and
the parent's listed-descendant sweep (the recorded sweep and the group kill covered every test). The round-3 note
"A1 hangs without the fix" was wrong: without the memo the walk is bounded by the size cap, about 1 s per entry
point.

## Decision

1. **Descendant cleanup, made stronger and stated exactly (MINOR-1, Z1, Z4).**
   - **Linux child subreaper.** `preexec_fn` sets `PR_SET_CHILD_SUBREAPER` after `PR_SET_PDEATHSIG` (each result
     checked; both are kept across `execve`). An orphan of any descendant is adopted by the child, so while the
     child lives every descendant is listed under it, double-forked or in a new session.
   - **The child's exit sweep.** `bounded_child.pytest_unconfigure` stops and kills every descendant listed under
     the child (a pass, a failure or an interrupt), while the child is still their ancestor.
   - **Stop, then list.** `bounded_process.stop_descendants(roots)` sends `SIGSTOP` to every descendant listed under
     `roots` and lists again until a listing finds none not yet stopped (at most `STOP_ROUNDS` = 32 listings). It
     returns what it stopped and whether `ps` answered every listing. The parent's `_sweep` first stops the child's
     whole group, then stops the recorded descendants that are still the same process, then runs
     `stop_descendants` over the child and those, kills all of them and then kills the group. The child's stop and
     exit sweep use the same function.
   - **Each step regardless (NIT-1).** The child's `_stop` runs the report, the descendant pass and the group kill
     each under its own `suppress(BaseException)`, so a `MemoryError` in the pass never spares the group. The
     parent closes the death pipe and reaps the child in a `finally` around `_sweep`.
   - **No self-listing.** `_ps_listing` returns the listing and its own `ps` pid, and `process_table` drops that
     pid, so a sweep never signals a reaped `ps` pid that another process may hold.
   - **Seam.** `Guards.record_descendants` (default `True`) turns the parent's recording off, so the harness tests
     prove each listing sweep alone.
   - **Exact claim (module docstring, `bounded_child` docstring).** Killed: every descendant listed under the child
     while it is alive (by a poll, later killed while still the same process; by the child's exit sweep or stop; or
     by the parent's sweep of a living child), every member of the child's group, and on Linux therefore every
     descendant while the child lives. Possibly missed, outside the child's group and never listed under it: on
     macOS one whose own parent (not the child) exited before any listing (`launchd` adopts it at once); on both,
     one alive when the child ended without its exit sweep (`os._exit`, a fatal signal, an outside `SIGKILL`, the
     `faulthandler` deadline) that no poll recorded; one the child's own still-running test thread starts after the
     last listing of the child's own stop (a process cannot stop itself before it kills its group); one a fork chain
     starts faster than 32 listings; and a process given a recorded pid within the same second (`lstart` has
     one-second resolution: re-review NIT-3, left as is).
   - **SIGUSR2 timing (NIT-2).** The Linux parent-death signal's handler runs only when the main thread next runs
     Python code. A child stuck in one long C call that holds the interpreter lock survives its parent until the
     `faulthandler` deadline (`seconds + 5`), then exits without killing its group. It stays bounded by the
     deadline and `RLIMIT_AS`. Stated in the `bounded_child` docstring.
   - **New public harness names:** `STOP_ROUNDS`, `stop_descendants`, `Guards.record_descendants`. `_ps_listing`
     (a private seam) now returns `(listing, ps_pid)`; a test that replaces it with `lambda: None` is unchanged.
2. **The zone overflow is reachable (Z2).** `TzifZoneRules.offsets` raises `OverflowError` when a wall time's two
   fold readings differ at the calendar's edge: checking either one steps past 9999-12-31. A zone whose footer
   rule ends daylight time at 23:30 on 31 December does this at 23:00 on 9999-12-31. The test support gains
   `edge_fold_tzif()` (a synthetic TZif v2 zone with the rule `EST5EDT,J1/1,J365/23:30`). The new test
   `test_a_fold_at_the_calendar_edge_is_out_of_range_never_an_error` shows `offsets` raising, and `parse_date`
   answering `invalid date_out_of_range` under `local_datetime` and `instant`. The handler is live code, not
   defence in depth.
3. **The visit-once walk is pinned (Z3, NIT-4, NIT-5).**
   - `require_tree` now tests a node's type (`_is_container`), then the memo, and only then copies its members
     (`_members`, the one place they are read and the test seam). So each distinct container's members are read
     once, and a re-visit costs nothing.
   - `test_each_shared_container_is_read_once` counts `_members` calls over an 18-list doubling DAG within the size
     bound: exactly 18, each list once. Without the memo there would be 2^18 - 1 calls; with the memo checked after
     the copy, 35.
   - `joins.deduplicate_witnesses` calls `require_tree` on each declared key value before `plain`. A cyclic, too
     deep or too large value is kept apart and never copied, as a value with no canonical form already was (it was
     a `RecursionError` or an exponential copy). Test: `test_a_witness_value_no_copy_may_walk_is_kept_apart`.
4. **The two Linux-only and the one redundant survivor.**
   - `Y4-pdeathsig` (and its new form, the removed `PR_SET_PDEATHSIG` check) acts only on Linux. Alone it is
     redundant there with the parent-death pipe, so it is classified as a Linux-only redundant layer. It is killed
     together with the pipe's removal (`Y4-parent-death+Y4-pdeathsig`).
   - `Z1-subreaper` (the removed subreaper) acts only on Linux. Its killer,
     `test_a_double_forked_grandchild_is_adopted_by_the_child_and_swept`, is skipped on macOS. Hosted Linux CI is its
     only run.
   - `Y4-descendants` is no longer redundant: `test_the_parent_sweep_lists_the_descendants_of_a_running_child` runs
     with recording off, and only the parent's listing kills its grandchild (mutant `Z1-listed`).
5. **The nine STALE mutants.** Their target strings were rewritten by rounds 2 and 3:
   - `W1-registry`, `W1-transforms`, `W1-conditions`, `W1-citations`: the per-evaluation re-judge became ordered
     `Authority` acts replayed through one `CurrentnessWalk` (ADR-198 §1). Its mutants `Y1-*`, `Y5-order` and
     `Y3-transform-*` were killed.
   - `W7-native-state-literal`: the guard was deleted as unreachable, with a proof (ADR-198, MINOR-3c).
   - `W9-join-subject`: `join_subject_repeated` was removed (ADR-198, MINOR-5). `Y7-*` were killed.
   - `W6-unit-output`, `W6-literal-digits`, `W9-emits-target`: the checks remain, rewritten through `number_digits`
     or reformatted. They are re-expressed this round as `W6-unit-output-r4`, `W6-literal-digits-r4` and
     `W9-emits-target-r4`.
6. **ADR-202 §4 wording (NIT-7).** `exact_context` is package-internal (`geometry.py` imports it from
   `decimals.py`), not module-internal. It still has one owner.
7. **D-RES01A-2 (f) wording (NIT-6).** A pair matched under several keys that no group supports is retained once
   as a candidate only under `multiple_matches: retain_candidates`. Under `abstain` it is dropped and its groups
   are counted. This is corrected by a new DEFERRALS note.

**Existing assertions:** none changed. The new tests sit beside the existing ones, and `SPAWNING_WAITING` gains an
opt-in fault (`BOUNDED_BREAK_SWEEP`).

## Consequences

- A bounded child's descendants die in every case the module docstring lists as killed. The cases it lists as
  possibly missed are test-only and named.
- Each bounded child makes one or two more `ps` listings at exit. The parent's sweep stops the group for the
  duration of its listings, typically tens of milliseconds.
- If the parent is killed between its group `SIGSTOP` and its `SIGKILL` (one listing), the stopped child cannot
  read the death pipe. It stays stopped until something kills it. Its group is orphaned from the start (a new
  session), so the kernel sends it no `SIGCONT`. The window is one `ps` run.
- A future fork-bomb test that outruns 32 listings would be partly missed. No test does this.

## Alternatives considered

- Narrowing the wording only. Rejected: the subreaper, the exit sweep and the group stop were cheap and testable.
- Reading `/proc` on Linux (exact start ticks; no `ps` child, which would allow `RLIMIT_NPROC` = 0 before the
  child's own last listing). Deferred: two listing paths for one harness; the residuals it would close are named.
- `PR_SET_CHILD_SUBREAPER` in the pytest session: still rejected for ADR-202's reason. The subreaper is the
  child's.

## Revisit trigger

A bounded test that needs a descendant outside the stated guarantee; a CI runner where `prctl` refuses
`PR_SET_CHILD_SUBREAPER`; a second listing source.
