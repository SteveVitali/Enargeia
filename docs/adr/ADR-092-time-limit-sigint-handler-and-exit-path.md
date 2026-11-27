# ADR-092 — The time limit delivers SIGINT to its own handler and owns its exit path

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG11A (115o) repair round, B45
- **Requirement ids:** B45; CODEORG11A AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115o_CODEORG11A__schema-test-readability.md; ADR-091 §5 and its
  Consequences (amended here; ADR-091 is pushed and stays unchanged)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

An independent review of ADR-091's `time_limit` (`tests/support/deadlines.py`, a watchdog calling
`_thread.interrupt_main`) found:

- **Major.** When the limit fires inside a long C call that ends the body (`sum(range(10**8))`,
  a backtracking regular expression), the pending interrupt is delivered at the first check in
  `__exit__`, before its `try`, so it escapes as a raw `KeyboardInterrupt` and aborts the pytest
  session. Deterministic. This contradicted the module docstring and ADR-091 §5.
- **Minor.** `interrupt_main` does not wake a blocking system call (`time.sleep(2)` under a 0.2 s
  limit ran 2 s), so ADR-091's "interrupted as the SIGALRM handler was" was wrong; and the exit
  loop swallowed a real Ctrl-C (or an outer limit's interrupt) arriving during an inner exit.
- **Nit.** The `__name__` guard seed in `test_review_journey_import_guard.py` is also caught by
  the guard's text and string-constant checks; only the direct scan control decides that branch.

## Decision

1. **Delivery.** While any limit is armed, `time_limit` installs one `SIGINT` handler (main
   thread only; still refused on another thread, and still refused when the current handler is
   not a Python callable). The watchdog sends `SIGINT` to the main thread with
   `signal.pthread_kill`, which wakes a blocking system call as `SIGALRM` did. No interval timer
   or `SIGALRM` is used (the module-map `absent` row holds). The previous handler is restored
   when the last limit ends.
2. **Attribution.** At most one watchdog signal is in flight (`_Armed.signal_sent`, set under the
   lock by the watchdog, cleared when a received signal is attributed). A received signal with a
   watchdog signal in flight means the outermost armed limit that has fired: every fired limit is
   marked, and that outermost limit's own `TimeoutError` instance is raised. Any other signal is
   a real interrupt and goes to the previous handler (normally `KeyboardInterrupt`). So nested
   limits each report their own `TimeoutError`, and an outer limit firing in an inner body or
   inner exit surfaces as the outer `TimeoutError`.
3. **The exit path is owned.** When the handler sees `TimeLimit.__enter__` or `__exit__` in the
   interrupted frame chain, it only records the signal. The context manager then finishes its
   bookkeeping: stops the watchdog, waits (bounded, 5 s, defensive) until a signal its watchdog
   already sent has been received, removes itself, restores the previous handler when it was the
   last, attributes the recorded signals and only then raises: a real interrupt through the
   previous handler first, then a limit's `TimeoutError`. A signal therefore cannot escape before
   the bookkeeping, cannot be lost, and cannot reach code after the limit. A signal recorded while
   entering undoes the entry before it is raised (`__exit__` would not run).
4. **Controls.** `tests/harness/test_deadlines.py` adds child pytest sessions (an escaping
   `KeyboardInterrupt` aborts the child, "no tests ran", and fails the control): a limit firing in
   a C call that ends the body (two calls) raises `TimeoutError` and leaves nothing armed; a 5 s
   sleep under a 0.2 s limit is woken; a real `SIGINT` in the body and one during the exit
   propagate as `KeyboardInterrupt`; nested limits report 0.05 s then 0.4 s; an outer limit firing
   during an inner exit raises the outer `TimeoutError`; 300 bodies ending around the limit (sleep
   and C call) each finish or raise their `TimeoutError`, nothing stays armed and no interrupt
   arrives later. Removal receipts are in the CODEORG11A run ledger's repair round.
5. **Nit.** The seed carries a comment that the guard's text checks also catch it; the direct
   control `test_a_relative_import_module_against_dunder_name_is_resolved` decides the branch.

## Consequences

- Corrects ADR-091 §5 and its Consequences: a blocking system call is woken; a body inside one
  C call holding the GIL is interrupted only when that call returns (its watchdog cannot even run
  before), and the fire then lands in the body or the exit and becomes `TimeoutError` either way.
  The race at the limit now has removal-sensitive controls (the C-call and boundary sessions).
- Correctness of the frame test relies on CPython running Python signal handlers between
  bytecodes with the interrupted frame (Python 3.13 is pinned). A real `SIGINT` arriving while
  a watchdog signal is in flight can be counted as it (the two may merge), and the watchdog's then
  as the real one; the real interrupt still propagates. A second signal in the few bytecodes
  between the final attribution and the raise is attributed at the next limit's enter or exit.
- `time_limit` now changes the `SIGINT` handler while armed (restored afterwards); code under a
  limit that installs its own `SIGINT` handler would bypass it. No test does.

## Alternatives considered

- **Keep `interrupt_main` and guard `__exit__` with `try`.** Rejected: the interrupt can arrive at
  the first bytecode of `__exit__`, before any `try`, and it does not wake a sleep.
- **Block `SIGINT` with `pthread_sigmask` during exit.** Rejected alone: a signal already received
  is still handled at the first check before the mask call.
- **pytest-timeout or a body thread.** Rejected as in ADR-091.

## Revisit trigger

A Python upgrade that changes when signal handlers run; any test needing its own `SIGINT`
handler under a limit; CODEORG11B's reuse of `tests/support/deadlines.py`.
