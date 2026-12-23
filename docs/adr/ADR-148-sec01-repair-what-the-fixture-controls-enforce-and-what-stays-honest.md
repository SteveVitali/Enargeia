# ADR-148: What the SEC01 fixture controls enforce, and how an outcome stays honest where they cannot

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** SEC01 (row 124a), repair round 1 (independent review and security audit of PR #69)
- **Amends:** ADR-147 §§4–9 (ADR-147 is unchanged; read it with this record)
- **Requirement ids:** none owned. Contributions unchanged: REQ-SEC-0002 (owner FUND03),
  REQ-POL-0008 (owner DISC03B)

## Context
The independent review and the adversarial audit of SEC01 found claims in ADR-147, the
docstrings and the PR body that the code did not keep:

- the sandbox hook checked only the first path argument, judged `dir_fd` opens and symlink
  targets from the working directory, and let a parser list any directory (review F1, audit S1);
- a child that rebound `os._exit` turned every refusal into a no-op, and the runner trusted the
  exit code, did not measure the wall clock itself and left `setsid` descendants alive (S2);
- `chmod 0` or `chflags` in scratch made `run_sandboxed` raise and leave its run directory (R1);
- `open_connection` dialled any `PinnedPeer` (F3, E1), cross-origin redirects forwarded `Host`
  and custom credential headers, hops were caller-counted (F6, F7, E2), and nothing bounded a
  blocking read (E3);
- the limit types could be built above the G3 ceilings (F2);
- the archive ratio used the declared compressed size, the member bound came after `zipfile`
  parsed the whole directory, collisions raised, partial writes stayed, and several entry checks
  were evadable (F4, F5, F9, A1–A4);
- a huge integer parameter and an unknown XML encoding raised past the outcome types.

Python audit hooks are not an isolation boundary, and the OS sandbox stays OPS04's (D-SEC01-1).
This repair makes each stated guarantee true at the fixture layer or narrows it, and records
what in-process code cannot enforce.

## Decision
1. **Every path is judged where the kernel will resolve it.** The bootstrap's hook:
   - checks every path argument of each path event: both ends of `os.rename`/`os.replace` and
     `os.link`, a symlink's location, and the `shutil` copy/move destinations;
   - resolves every path through symlinks, component by component, with `lstat`/`readlink`
     captured before the entry point loads, so `..` after a link is taken from the link's
     target, as the kernel does, never lexically;
   - checks a symlink's target from the link's own directory and refuses a link that leads out
     of scratch;
   - refuses any `dir_fd` argument, any open of a directory (so no directory descriptor exists
     to resolve a relative path against) and `os.chdir`/`os.fchdir` (the working directory stays
     scratch), and refuses changes made through a descriptor (`fchmod`, `fchown`, `futimes`).
     Only `ftruncate` is allowed, since it needs a descriptor opened for writing inside scratch;
   - refuses listing (`os.listdir`, `os.scandir`, `os.walk`, `os.fwalk`, `glob`) outside
     scratch, the input, the standard library and the allowed packages. Each configured
     `sys.path` entry may be listed itself, because the import system lists it; that shows only
     the names directly under it. `stat`, `lstat`, `access` and `readlink` raise no audit event,
     so they are wrapped in `os` with the same rule, and `mkfifo`/`mknod` are wrapped to scratch
     only. Calling `posix.stat` directly bypasses the wrappers. A stat reveals whether a path the
     parser guessed exists, never a name.
   - allows a single-file entry-point module (and its cached `.pyc`) under a path root to be
     read.
2. **A refusal is final, whatever the exit code.** The hook writes the refusal to the report
   descriptor through `os.write` and `json.dumps` captured at bootstrap, then exits through the
   captured `os._exit`. Rebinding `os._exit` changes nothing, and the child never goes on to
   print. The runner reads every report line and returns `Rejected` when any refusal was
   recorded, even after a clean exit.

   `Completed` now needs four things: exit 0, a completion record, no refusal record, and every
   limit kept.
3. **The parent owns the wall clock and the process group.**
   - The runner measures time with its own clock (`runner._clock`). It waits with
     `waitid(WNOWAIT)`, so the exited leader stays unreaped and its process-group id cannot be
     reused. It kills the group before it reaps the leader.
   - A run whose measured time exceeds `wall_seconds` is `Killed("wall_seconds")`, with no
     output, whatever its exit code.
   - If the child's pipes are still held after it exits, a descendant escaped the group, and the
     run is `Killed("descendant_held_pipes")`.
   - The child sets `RLIMIT_NPROC = 0`. Before the hook exists it makes one `fork` attempt, and
     the OS must refuse it. `process_count` counts as enforced only if the limit reads back and
     the probe was refused, on a platform known to enforce it. Linux and macOS enforce it for an
     unprivileged user; root ignores it. When it is not enforced, `not_enforced["descendants"]`
     says so.
   - `-S` keeps `site` and `.pth` code from running before the limits.
   - While the parse runs, `exec`/`eval` of a code object, `marshal` loads and code or function
     construction are refused, as source compilation already was.
4. **Platform honesty is an allowlist.** `ENFORCING_PLATFORMS` (replacing `KNOWN_UNENFORCED`)
   names the limits each platform is known to enforce:
   - Linux: all six;
   - macOS: all but `memory_bytes`;
   - any other platform: none, so nothing is claimed there.

   ADR-147 §7's "on a platform known to enforce them" now holds as written. `SandboxReport`
   gains `probes`, and `parent_enforced` (wall, output, scratch total) is accurate.
5. **Cleanup never raises.** Before removal the runner clears BSD file flags and restores
   `0700` on every directory, without following a link. A run directory that still cannot be
   removed turns the outcome into `Rejected("cleanup_failed: …")`; it is never an exception.
6. **The dial re-checks everything it is handed.**
   - Only `resolve_and_pin` seals a `PinnedPeer` (a content seal, as in `engine.use_policy`'s
     gate). A peer built directly, copied with `dataclasses.replace` or rewritten in place is
     unsealed, and `open_connection` refuses it.
   - `open_connection` re-checks every peer anyway: the deny ranges, port 443, a canonical host,
     positive bounds, and a connect timeout of `min(plan, 10 s)`.
   - `PinnedPeer` carries the request bound, and the stream's per-read timeout is set to it.
     `Connection.limit_next_read(remaining)` narrows the timeout to what is left of the request.
7. **Redirects carry only what they must.**
   - Across origins only `Accept`, `Accept-Encoding`, `Accept-Language` and `User-Agent` are
     forwarded (`forwarded_headers`). Names are compared case-insensitively with surrounding
     whitespace ignored, and a value with a control character is dropped. `Host`, credentials,
     cookie variants and custom key headers never cross an origin.
   - On the same origin every header except `Host` is kept.
   - `without_credentials` also ignores surrounding whitespace.
   - A hop number must follow the request it answers, re-checked against the plan.
     `RedirectChain` counts hops itself and closes at its first refusal.
   - A plan admits `LIMITS.redirects_initial` (0) hops. Listing hops needs
     `fixture_activation()`, and the effective allowance follows it.
8. **Limits cannot exceed the ceilings.**
   - `EffectiveLimits`, `SandboxLimits` and `ParseLimits` refuse a value above its G3 ceiling at
     construction, as `ArchivePolicy` already did.
   - `read_bounded`, `run_sandboxed` and `bounded_json` re-check the value they receive, so a
     rewritten instance is refused too.
   - A huge integer parameter is refused before it is rendered. An encoding expat cannot decode
     is `XmlRefused`.
9. **Archives are measured on their own bytes.**
   - The end-of-central-directory record (and its ZIP64 form) is parsed first. The central
     directory is walked entry by entry and stops after `members + 1` entries, before `zipfile`
     reads it. A prefix or a concatenation is refused.
   - Each member is decompressed by the guard from its local header, whose name must equal the
     central directory's. The ratio counts the compressed bytes actually consumed, and the
     compressed size, size and CRC must match what is declared.
   - These are refused:
     - a ZIP signature anywhere in a member, or anywhere but offset 0 in the content
       (`embedded_archive`, whatever the policy);
     - a raw name holding a NUL;
     - an over-long name or segment;
     - a colon;
     - a file that is another member's directory;
     - a symlink or special mode for any host system;
     - an executable name, matched case-insensitively with trailing dots and spaces removed
       (`.hta`, `.lnk` and others added).
   - Nothing is written until every member has passed. A failed write removes what was written
     and lists it in `ArchiveRefused.removed`.
   - An enabled policy needs `ArchivePolicy.fixture_enabled()`. No production module names a
     fixture activation (`tests/engine/egress/test_library_boundary.py`).
10. **Cheap detection gaps closed.** `classify_response` now catches all of these:
    - a `cf-mitigated: challenge` among several values;
    - JSON login answers;
    - a BOM or UTF-16 head;
    - a head that is still compressed, which is `Failed`.

    It also refuses a 429 retry when the plan admits no wait, even for `Retry-After: 0`. An
    ISATAP address is prohibited when the IPv4 address it embeds is. The test network guard
    covers UDP `sendto`/`sendmsg`.

## What stays unenforceable in process, and how the outcome stays honest
- **The audit hook remains bypassable** by code in the child.
  - The child can reach the hook's state through `gc` or frame objects, or race a check from a
    second thread. Linux refuses that thread under `RLIMIT_NPROC = 0`; macOS does not.
  - It can call `posix.stat` directly to learn whether a guessed path exists.
  - It can use unaudited calls on descriptors it legitimately holds.

  The outcome stays honest wherever a violation leaves a trace the parent can see:
  - a recorded refusal;
  - a wall overrun;
  - a pipe still held after exit;
  - a non-zero exit;
  - a scratch-total overrun;
  - a missing completion record.

  Each of these gives no output. A bypass that leaves no trace is exactly what the OS sandbox
  must stop. Every such claim stays with OPS04 (D-SEC01-1), and `SandboxReport.fixture_controls`
  keeps labelling the hook as a fixture control.
- **A setsid descendant on a platform where `RLIMIT_NPROC` is not enforced**, for example when
  the child runs as root, survives the group kill. The report says so in
  `not_enforced["descendants"]`, and a descendant that keeps the pipes makes the run `Killed`.
- **`read_bounded` checks time between chunks.** A blocking read is bounded only by the
  connection's per-read timeout. `open_connection` sets that timeout to the request bound. The
  collector must call `Connection.limit_next_read` with the time left of the request before each
  read; without it, one read may take up to the whole bound beyond the request's start. This is a
  DISC03B duty, recorded on D-SEC01-2 (b).
- **Python immutability is not tamper-evidence.** A plan or limits value rewritten with
  `object.__setattr__` is caught only where a consumer re-checks: `read_bounded`,
  `run_sandboxed`, `bounded_json` and `open_connection` do. `EgressPlan`'s digest is recomputed
  on use. `SubrequestLog` is a mutable record that its consumer keeps.
- **Login and challenge recognition** sees only the first 64 KiB of the decoded head. A marker
  past it is not seen. Later strict-JSON admission refuses HTML in any case.

## Consequences
- Each fixed vector has a test that fails at 04342170. The review's mutants M28 and M29, which
  were the per-member ratio and the streamed member bound, are now killed.
- The new tests are mapped in the threat-coverage map (G3-SEC-02..09).
- Consumers keep their duties. DISC03B builds requests with `RedirectChain` and calls
  `limit_next_read` before each read; DISC04 must not grant an archive activation.
  D-SEC01-2 gains a dated note.
- No new dependency, grant, route or production adopter.

## Alternatives considered
- **Refusing `os.symlink` and `os.link` outright.** This is simpler, but it would refuse
  legitimate in-scratch links. Resolving every path in kernel order covers links made by any
  means, including a link moved out by a rename.
- **Stripping a longer denylist of credential headers.** Rejected: a denylist always misses the
  next custom key header, and an allowlist does not.
- **Trusting `zipfile`'s own CRC and size checks for the ratio.** Rejected: `zipfile` reads the
  declared compressed size, so the actual ratio is not measurable through it.

## Revisit trigger
- OPS04's runtime qualification (D-SEC01-1).
- The first adopter, DISC03B or DISC04 (D-SEC01-2).
- A Python version that adds audit events for `stat`-like calls, or changes the `open` event's
  arguments.
