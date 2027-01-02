# ADR-202: RES01A repair round 3: a linear structure bound, one pair once, swept descendants and exact pipelines

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), repair round 3, branch `res01a-fix3` from the PR #82 head 53552e68
- **Requirement ids:** unchanged from ADR-195 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the RES01A contract; 09 §4.1, §4.5 step 5; C202 `ApprovedJoinContract`; ADR-195, ADR-196, ADR-198,
  ADR-201
- **Amends:** ADR-198 §4 (shared subtrees), §6 (pairs) and §7 (the harness), which stay as written
- **Inputs:** the re-review of round 2 and its CI fix at e3eaa94b (READY WITH MINORS: MINOR-A..D, NIT-1..8,
  proposed mutants Y1-Y8, J1-J3, T1-T7, D1-D4, P1-P2, N1-N3, H1-H12)

## Context

Round 2's `require_tree` walked paths, not nodes, so a shared structure that doubles at each level (101 lists,
2^101 nodes once copied) passed the depth bound and hung the walk before any budget. A pair matching under two
keys was supported twice. The bounded harness swept no descendant after a child ended on its own, and on Linux
`PR_SET_PDEATHSIG` with `SIGKILL` ended the child before its guard could kill the group. The routed reading of
`local_datetime` did not describe what the code emits for an offset-bearing format.

## Decision

1. **A linear structure bound (MINOR-A).** `frame.require_tree` walks each container once. It remembers each
   walked container's height (in containers) and expanded size, and judges a shared container met again by those
   figures without walking it again. It refuses `invalid <code>` for a cycle, for nesting deeper than
   `MAX_NESTING_DEPTH` (128), and for a value that would copy to more than `frame.MAX_TREE_NODES` = 2^20 nodes,
   counting every container and scalar and a shared subtree once per path that reaches it. This is how `plain`
   and `freeze` expand it. The walk is linear in the distinct containers and their members, and it keeps every
   walked container alive so no id is reused. Shared subtrees within the bounds are still accepted (ADR-198 §4
   alternative stands). The bound is a new reading, routed to D-RES01A-2 (e).
2. **One pair once (MINOR-B).** `join_frame` keeps supported and candidate pairs keyed by `(left, right)`. A pair
   that any key group supports is supported once and is never also a candidate. A pair that only violated groups
   hold is retained once (`retain_candidates`). Its counts are frame-wide, so every group holding it holds the
   same `JoinedPair`. `abstained_groups` still counts groups. This is routed to D-RES01A-2 (f), with the
   alternative: demote a pair wherever any group holding it is violated.
3. **The harness never leaves a descendant (MINOR-C, NIT-7).**
   - **Parent side.** The parent waits with `waitid(WNOWAIT)`, so the child stays unreaped and keeps its group
     id. At every tick it records each descendant `ps` lists under the child, with its start time (`lstart`).
     However the child ends, it then sweeps before reaping: `SIGKILL` to every descendant listed now and to every
     recorded one that is still the same process (same start time), then `killpg`. macOS answers `EPERM` for a
     group whose only member is an unreaped zombie, and that is ignored. When `ps` cannot answer the sweep and a
     descendant was recorded, the run fails closed.
   - **Child side.** A child stop now kills the child's own descendants (`ps` under its pid), then its group. A
     watchdog exception is itself a stop (`child watchdog failed: <type>: <message>`).
   - **Linux parent death.** `DEATH_SIGNAL` is `SIGUSR2`, a catchable signal. Its handler is the same stop, so the
     kernel no longer ends the child before its group dies. Before the handler is installed, the default action
     still ends the child, and no test has started any grandchild by then.
   - **`preexec_fn`.** It checks `prctl`'s result (a failure raises, so `Popen` raises) and imports nothing.
     `resource` and `ctypes.get_errno` are bound before the fork.
   - **Bounded calls.** Each `ps` call is bounded by `PS_SECONDS` (5 s).
   - **Channels.** `Guards.stop_channels` names the channels a stop reports by. Each of the two (outcome file,
     stderr copy) is tested alone.
   - **New public harness names:** `DEATH_SIGNAL`, `CHANNELS`, `STOP_CHANNELS`, `PS_SECONDS`, `Listed`,
     `process_table`, `descendants`, `kill_quietly`.
4. **Exact pipelines (NIT-4).** A pinned pipeline's transform runs under
   `localcontext(exact_context(PIPELINE_PRECISION))`. That is 2 × `MAX_NUMBER_DIGITS` + 4 = 132 digits,
   half-even, the widest exponent range, with only `InvalidOperation`, `DivisionByZero` and `Overflow` trapped.
   So a sum of two bounded coordinates is exact, and an output past the bound is seen past it. `decimals._exact`
   is renamed `exact_context` (module-internal, one owner).
5. **Honest walk semantics (NIT-3).** `CurrentnessWalk` is spent once a judgment raises in it. `spent` is then
   true and every later `currentness` raises `ValueError`, so no half-judged record is ever answered as
   current. The docstring now says that a walk spans one replay.
6. **Unforgeable meter (NIT-6).** `_Meter` is a final slotted class that refuses assignment, deletion, copying
   and pickling. Only `_spend` advances it, and it accepts only a non-negative `int`.
7. **Checked on construction (NIT-8).** `AdmittedRecord` and `ExecutionFrame` run every check in `__post_init__`,
   and `admitted_record`/`execution_frame` only construct. A frame's records must each be an `AdmittedRecord`
   (new refusal `invalid frame_record_not_admitted` at `/records`). A non-mapping cell is `native_cell_invalid`.
   The codes and pointers are otherwise unchanged.
8. **`local_datetime` with an offset (MINOR-D).** The packet does not decide this. 09 §4.5 step 5 says only
   that a local datetime keeps its precision and that `parse_date.precision` must agree with its parameter
   artifact. The note now states what the code does, and routes it to D-RES01A-2 (g): a literal that writes an
   offset is an instant, whatever the declared time precision.

**NITs:**
- Fixed: NIT-3 (§5), NIT-4 (§4), NIT-6 (§6), NIT-7 (§3), NIT-8 (§7).
- NIT-5 is listed here: in round 2, `test_typed_outcomes.py`'s `kept` assertion (`1.` + 63 digits stays present)
  moved out of the parametrized, bounded `test_tiny_exponent_coordinates_are_not_representable` into
  `test_a_pipeline_output_past_the_number_bound_is_not_representable`. The intent is kept and it is still
  asserted.
- Left as they are, with reasons:
  - **NIT-1** (bind judges each distinct rule with a fresh, uncharged walk): it happens once per bind, never per
    evaluation, and it is bounded by the tenant's recorded closure. A shared per-bind walk would change no
    answer, but it needs a bind-scoped walk in the `RuleSource` interface. SEM02B owns that shape
    (D-RES01A-1), so it is left to that work.
  - **NIT-2** (the replay charges a count of records, not their work, after each act): stated in ADR-198 §1's
    sense. The overshoot is bounded by bind-time work, so the replay stays linear.

**Existing assertions:** none changed. `test_a_child_dies_with_its_parent` is kept as it is; the grandchild cases
are new tests.

## Consequences

- A caller structure over 2^20 copied nodes is refused before any copy, even when it is acyclic.
- Join consumers see each relation once.
- Every bounded child's descendants die however the child ends. A bounded child that relies on a descendant
  outliving it is now killed. No test does this.
- The harness depends on `ps -o lstart=` (macOS and procps both provide it) and on `os.waitid`.
- Coordinates from a pinned pipeline no longer depend on the host's decimal context. A pipeline that relied on
  28-digit rounding now sees its exact result, which past 64 digits is `coordinate_not_representable`.
- None of this has run under pytest here (the host hold). Hosted Linux CI is the first run of every new test.

## Alternatives considered

- Refusing every shared container in `require_tree`, as the codec's tree rule does. Rejected for the ADR-198 §4
  reason (callers legitimately share dicts).
- A per-call node cap tied to `MAX_EXPRESSION_NODES`. Rejected: one bound serves cells, programs and
  parameters, whose admitted sizes are not expressions.
- `PR_SET_CHILD_SUBREAPER` in the pytest session. Rejected: it would make every orphan of the session this
  process's zombie.
- A separate shepherd process per child. Rejected as too large for this round. The catchable signal and the
  child's own sweep close the ordering.

## Revisit trigger

An operator ruling on D-RES01A-2 (e)-(g); a legitimate admitted structure over 2^20 copied nodes; a CI runner
without `ps -o lstart=` or `os.waitid`; a bounded test that must keep a descendant alive.
