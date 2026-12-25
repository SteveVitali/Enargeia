# ADR-201: RES01A round-2 CI corrections: the bounded child's own peak, and a stop reason that survives capture

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), CI fix of repair round 2, branch `res01a-fix2b` from the PR #82 head 686118d2
- **Requirement ids:** unchanged from ADR-198 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** ADR-196 §12, ADR-198 §7 (test harness only)
- **Amends:** ADR-198 §7 ("its own peak resident set"), which stays as written
- **Inputs:** CI run 51805008085 on 686118d2 (7 failed, 9923 passed, every failure in
  `tests/harness/test_bounded_process.py`) and the coordinator's CI-fix brief. Round 2 was written under a host
  hold and its harness tests never ran before CI.

## Context

On Linux CI six harness tests failed with only `bounded test <node> failed in its child:` and no output. The
seventh (the talkative child) failed with `child watchdog: peak resident set 847 MiB above 512 MiB`. The
interpreter's bounded tests (1024 MiB) passed, and so did the one long harness test whose parent is a fresh
`python -c` process (the child dies with its parent).

There were two faults:

1. **The watchdog read an inherited peak.** The child's watchdog measured its peak with `getrusage`'s
   `ru_maxrss`. On Linux, a child forked from the pytest session starts with the session's resident set as
   its `ru_maxrss`. `fork` copies the resident pages' accounting into the child's memory map, and `execve`
   keeps that map's high-water mark in the process's `maxrss`. The harness forks, because a `preexec_fn`
   rules out `vfork`. By the time it ran, the CI session's resident set was about 847 MiB, so every child with
   a bound under that stopped itself on its first watchdog tick. A probe in a local Linux container
   (aarch64, Python 3.14) showed it. The parent held 400 MiB resident and forked in the harness's shape
   (`preexec_fn`, `start_new_session`, `pass_fds`). The child read `ru_maxrss` 412 MiB, but `VmHWM` 12 MiB.
   macOS has no such carry-over, which is why the fault only appears on Linux.
2. **The reason was lost.** The watchdog wrote its reason to file descriptor 2 and then sent `SIGKILL`.
   pytest's `fd` capture holds descriptor 2 during collection and during each test. The line went into
   pytest's capture file and died with the process. So the parent saw a signal, no breach and no output, and
   the failure message gave no exit status. Only the talkative child's stop came after pytest had stopped
   capturing.

## Decision

1. On Linux the watchdog bounds the child's own peak: `VmHWM` from `/proc/self/status`. That is the current
   memory map's high-water mark, and it is fresh after `execve`. On macOS it reads `ru_maxrss` (in bytes), as
   before. A peak that cannot be read stops the child: `peak resident set not measurable (fail closed)`.
2. Before it kills the child, the watchdog appends `bounded child stopped: <reason>` to the outcome file the
   parent named. The parent reads the outcome file after reaping the child, and a stop line there is the
   breach. The watchdog also writes the line to the stderr the child started with, duplicated when `-p`
   imports the plugin, before capture starts. That copy is a courtesy for the output tail. `faulthandler`'s
   deadline traceback goes to the same descriptor.
3. Every failure message names the child's exit status, as `exit code N` or
   `killed by signal N (SIGNAME)` (`bounded_process.exit_status`). It also carries one diagnostic line: the
   platform, the raw outcome file, the last resident set the parent polled and this process's own peak (the
   figure Linux hands a forked child). An empty tail reads `(no output)`.
4. New harness tests:
   - `test_a_child_is_not_charged_this_sessions_peak_memory` holds 320 MiB resident in the parent while a
     192 MiB-bounded child naps. Before the fix it fails on Linux, because the watchdog stops the child at
     once. macOS cannot fail it, since there is no carry-over there.
   - `test_every_child_failure_names_its_exit_status` checks a silent `os._exit(3)` child (`exit code 3`) and
     a parent kill (`killed by signal 9 (SIGKILL)`).

No existing assertion changed. The parent poll, the kernel limit, the time bound, the parent-death pipe and
the exactly-one-pass rule are unchanged.

## Consequences

- The six empty-output failures should pass on Linux. The talkative child is bounded by its own peak. If its
  own `VmHWM` really passes 512 MiB, the next CI log will say so, with numbers.
- The harness stays fail-closed: an unreadable peak stops the child, and `ps` failing is still a breach. A
  stop line that is lost anyway still shows as a signal exit and fails the test.
- None of this has run under pytest here (the host hold). Hosted Linux CI is the first run.

## Alternatives considered

- **Subtract a baseline from `ru_maxrss`.** This fails. `ru_maxrss` is a maximum, so it does not move until
  the child's own peak passes the inherited figure.
- **Spawn without `preexec_fn`** (`vfork` or `posix_spawn`). The probe showed this still inherits the peak.
  It would also lose `PR_SET_PDEATHSIG` and `RLIMIT_AS`.
- **Disable capture in the child (`-s`).** That changes what the child test sees, and it still loses a line
  written while a test captures with `capsys` or `capfd`.

## Revisit trigger

A Linux CI log that still shows a watchdog stop at a peak the child's own allocations cannot explain, or a
platform other than Linux or macOS adopting the harness.
