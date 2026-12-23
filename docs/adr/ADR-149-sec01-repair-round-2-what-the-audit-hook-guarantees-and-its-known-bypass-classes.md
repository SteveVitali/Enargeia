# ADR-149: SEC01 repair round 2: what the audit hook guarantees, and its known bypass classes

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** SEC01 (row 124a), repair round 2 (re-review of PR #69 after repair round 1)
- **Amends:** ADR-148 §1, §2, §6 and §9, and the matching sentences of ADR-147 §§4–9. ADR-147
  and ADR-148 are unchanged; read them with this record, which wins where they differ.
- **Requirement ids:** none owned. Contributions unchanged: REQ-SEC-0002 (owner FUND03),
  REQ-POL-0008 (owner DISC03B)
- **Spec:** G3 section 6 ("Parser", "Archive extension", "Redirects"), threat cases
  G3-SEC-03, -04, -08 and -09

## Context
The re-review of repair round 1 found that ADR-148 still claimed more than the sandbox's audit
hook does. With no hook tampering, all of these ended `Completed`:

- **M1.** A `str` or `bytes` subclass as the path. Its own `startswith` or `decode` decided
  where `os.path.join` and `os.fsdecode` put the path. A parser could write, rename, read and
  list anywhere the UID can.
- **M2.** Standard-library modules that act on files with no audit event, or with one the hook
  ignored:
  - `_dbm`, `readline` and `_posixshmem`;
  - `sqlite3`, through `connect` and `ATTACH`;
  - `posix.mkfifo` and `posix.mknod`, the unwrapped names of the `os` wrappers.

  The import check admitted the whole standard library.
- **m1.** A refusal whose record could not be built. The hook raised instead of exiting, and
  the child caught the exception and went on.
- **m2.** A ZIP64 locator hidden in a comment. `zipfile` follows it whatever the end record's
  markers say; the guard did not. As a result, the guard walked one directory and `zipfile`
  parsed another (a 13.85 s, 164 MB flood, or a symlink entry never checked).
- **m3.** `RedirectChain` took headers from the caller on every hop and judged "same origin"
  against the previous hop. Credentials came back on a CDN-to-CDN hop.
- **m4.** Three round-1 guarantees had no test that failed without them:
  - the completion record;
  - the first local-header offset;
  - the local-versus-central name match.
- **Nits.**
  - C1 controls and U+2028/U+2029 passed `forwarded_headers`.
  - `output_bytes` had no ceiling.
  - The TLS handshake had no bound of its own.
  - The `PinnedPeer` seal was content equality, so copies and pickles were sealed.
  - The fixture-activation guard is a name scan.

Probing the fix found two more cheap bypasses of the same control:
- the bootstrap is `__main__`, so `import __main__` reached its tables;
- the hook looked up built-ins such as `any` by name, so a parser could rebind them.

## Decision
1. **Path arguments are judged only when they are exactly the built-in types.**
   - A path argument of an audited event or a wrapper must be exactly `str` or `bytes`. An
     exact `int` descriptor is allowed where the event takes one.
   - An `os.PathLike` counts only through `os.fspath`, and only if that returns an exact `str`
     or `bytes`. A wrapper passes the converted value on, so it cannot change between the check
     and the call.
   - Anything else is refused, including a `str` or `bytes` subclass, a `bool` and a mode or
     flags value of another type. The bootstrap never calls a method of a caller's subclass.
   - `bytes` are decoded with the filesystem encoding captured at bootstrap. Joining and
     splitting use `str` methods on exact strings, not `posixpath`.
2. **The import check is a strict allowlist that covers the standard library.**
   - `STDLIB_IMPORTS` lists, by exact name, what the strict-JSON and XML entry points and their
     engine packages import, with the platform variants they try.
   - Every other module is refused by not being listed, among them `sqlite3`, `_sqlite3`,
     `dbm`, `_dbm`, `readline`, `mmap`, `ctypes`, `_ctypes`, `_posixshmem`, `multiprocessing`,
     `runpy`, `tempfile`, `gc` and `zipimport`.
   - The `_imp` primitives that create a module with no import event are wrapped and refuse an
     unlisted name: `create_builtin`, `create_dynamic`, `init_frozen` and `get_frozen_object`.
     `create_dynamic` also refuses a file outside the standard library and the allowed
     packages, or one whose name is not the module's.
   - These events are refused too: `sqlite3.*`, `mmap.*`, `_interpreters.*` and
     `cpython.PyInterpreterState_New`.
   - The stat-like wrappers (adding `statvfs` and `pathconf`) and the `mkfifo`/`mknod`
     wrappers are installed under both `os` and `posix`.
   - **DISC04 duty:** an entry point imports every module and codec it needs at module level.
     A lazy import during the parse is new code and is refused (re-review n4).
3. **The hook's state is captured, not looked up.**
   - Everything the hook reads is bound as a local of `main()` before the entry point loads:
     the built-ins, copies of the tables (a private `MappingProxyType` for the path events) and
     the `os`, `stat` and `json` functions it calls.
   - Rebinding a built-in, a module attribute or the bootstrap's own globals afterwards changes
     nothing the hook reads.
4. **A refusal is final.**
   - The hook first writes a fixed-format marker, `{"refused": "<event>"}`. It names the event
     only (restricted characters, else `refused`) and never a caller's text. It is written
     through the captured `os.write`.
   - The hook then tries to write a detail record. The detail is never rendered through a
     caller's `__str__` or `__repr__`.
   - The hook ends the process through the captured `os._exit`, in a `finally`.
   - Every check runs inside a catch-all, so a check that raises is a refusal.
   - The runner treats a report line that is not a JSON object as a refusal
     (`report_unreadable`).
   - An import or attribute error before the parse is reported by name only, with no
     traceback (printing one would import more).
5. **Completion carries a per-run token.**
   - The runner writes a random token to a pipe. The bootstrap reads that pipe and closes it
     before it imports the entry point.
   - `Completed` needs a completion record carrying exactly that token. A forged
     `{"done": true}` or an early `os._exit(0)` is `Crashed`.
   - **What this does not claim:** the token stays in the bootstrap's frame. An entry point
     that walks frames to read it can forge completion. That is a hook-state bypass (below),
     not a guarantee.
6. **`output_bytes` has a ceiling.** G3 does not bound it, but the parent buffers the output.
   `OUTPUT_CEILING` is therefore the parser memory bound: a larger value is refused, and
   `effective` clamps to it.
7. **Archives: the directory `zipfile` reads is the one walked.**
   - **This replaces ADR-148 §9's first bullet.** The end record is found as `zipfile` finds
     it.
   - A ZIP64 locator right before the end record is followed whatever the markers, as `zipfile`
     follows it, and its ZIP64 record must:
     - sit immediately before the locator (no extensible data);
     - be on one disk;
     - declare a size of 44.
   - The end record's count, size and offset must equal the ZIP64 record's or be the markers.
   - After `zipfile` parses the archive, its `start_dir`, entry count and each entry's
     local-header offset must equal the walked ones (`directory_mismatch`).
   - The first local-header offset check and the local-versus-central name match now have
     tests that fail without them.
8. **Redirects: the chain holds the original request.**
   - `RedirectChain(plan, request, headers=...)` keeps the original headers and origin.
     `follow(response, resolver)` takes no headers.
   - "Same origin" means the original request's origin.
   - Once any hop has left that origin, only `FORWARDED_HEADERS` are forwarded for the rest of
     the chain, even back on the original origin.
   - `redirect_decision` alone keeps the caller's headers only for hop 1 on the current
     origin, and forwards only `FORWARDED_HEADERS` for any later hop.
   - On the same origin, `same_origin_headers` keeps every token-named header but `Host`.
   - No hop forwards a value with a C0 or C1 control (`\x85` included), DEL, U+2028 or U+2029.
   - A relative `Location` is refused (`unparseable`), never resolved against the current URL.
9. **The dial.**
   - The TLS handshake is bounded by the connect bound: the dialled socket's timeout is set to
     it before the wrap, and a socket that cannot take one is refused
     (`handshake_timeout_unset`).
   - **This replaces ADR-148 §6's first bullet.** The `PinnedPeer` seal is the object's
     identity: an id-keyed registry with a weak reference, and each field compared by identity
     with what was sealed. No copy, deep copy, pickle round trip, peer rebuilt from the same
     fields or equal-looking replacement field is sealed.
   - The seal is a tripwire inside one process. The guard is `open_connection`'s re-check at
     the dial: deny ranges, port, host and bounds.
10. **The fixture activations guard names only.** `test_library_boundary.py` scans production
    modules for the names `fixture_activation`, `fixture_enabled` and `_ACTIVATION`. Code that
    builds the name as a string and calls `getattr` passes the scan. Without the activation
    object, neither path can be enabled: a rewritten `enabled` is refused and rewritten hops
    give no allowance. DISC03B and DISC04 must not obtain an activation by any means (the
    D-SEC01-2 note).

## What the hook guarantees, and what it does not
This corrects ADR-148 §1 ("every path is judged where the kernel will resolve it") and §2 ("a
refusal is final, whatever the exit code").

**What the hook guarantees, within the child process and absent the bypass classes below:**
- each audited event and each wrapped call is judged on exact-type arguments;
- the judgment follows symlinks in kernel order;
- the first refused act ends the process after a refusal marker the parent reads;
- the runner never returns `Completed` for a run that leaves any trace the parent can see:
  - a refusal marker or an unreadable report line;
  - a non-zero exit;
  - a missing or wrong completion token;
  - a wall-clock overrun;
  - pipes still held after exit;
  - an over-large scratch total.

**What the hook does not guarantee:** that writes outside scratch, reads outside the roots or
any other refused act are impossible in-process. They are not. These are the known bypass
classes, and they are listed in `runner.FIXTURE_BYPASSES`:
- reaching the hook's state through closures, frames, generator frames or tracebacks, for
  example to rewrite its tables or read the completion token;
- racing a check from a second thread (macOS lets one start under `RLIMIT_NPROC = 0`);
- patching a standard-library function or class that a module the parser imports relies on;
- removing the meta-path finder before the parse to load an unlisted pure-Python module (native
  modules still go through the wrapped `_imp` factories);
- using a module loaded before the hook (`posix`, `_imp`, `marshal`, `_io`, `_thread`,
  `_signal`, `zipimport` and the rest of `sys.modules` at that point) in a way that raises no
  event;
- an operation with no audit event that is not wrapped;
- an unaudited call on a file descriptor the child legitimately holds;
- a judged path that changes before the kernel resolves it, for example:
  - another process changing a symlink;
  - a pure-Python event whose `os.PathLike` returns another path on its second call (the
    audited operations beneath it are judged again).

A bypass that leaves no trace the parent sees can still end `Completed`. Stopping these classes
is the OS sandbox's job (OPS04, D-SEC01-1). `SandboxReport.fixture_controls` now states only
what each control judges.

## Correction to the record: the round-1 UDP datagram
During repair round 1, the base-failure run of the datagram control
(`test_a_datagram_send_fails_the_test`) sent one real UDP datagram to 192.0.2.1:53 (TEST-NET-1,
a documentation address). The base network guard did not intercept `sendto`. The test now
uses loopback (127.0.0.1:9), so a regressed guard sends nowhere real. This round sent no
datagram and opened no socket other than `socketpair` doubles:
- every egress test ran under `forbid_network`;
- no sandbox entry point used the network.

## Consequences
- Each fix has a test that fails at 7930ef51: 54 node ids fail and one teardown errors. The
  error is the shared-memory object the old code left, which the test then removed.
- Of 35 mutants on `git archive` copies, 33 are killed. The two survivors are defence in
  depth that no reachable path exercises, and both are recorded in the run ledger:
  - the symlink-target type check alone (the catch-all refuses the same shape, and the double
    mutant is killed);
  - the `sqlite3.*`/`mmap.*`/interpreter events (their modules are off the allowlist, and
    `_imp` is wrapped).
- New tests: `test_sandbox_exact_controls.py` and `test_archive_directory_agreement.py`, plus
  additions to `test_redirect_chain.py` and `test_dial_time_checks.py`. They are mapped in the
  G3-SEC-03/04/08/09 coverage.
- Consumers:
  - DISC03B builds `RedirectChain(plan, request, headers=...)` with the request's own headers,
    and passes no headers per hop.
  - DISC04 entry points import everything up front.
  - Neither may obtain a fixture activation.
- No new dependency, grant, route or production adopter.

## Alternatives considered
- **Narrowing the claims only, with no code change.** Rejected: the subclass and stdlib holes
  were three-line bypasses of the exact control the ticket requires (writes outside scratch,
  imports outside an allowlist), and closing them was cheap.
- **Refusing every archive with a ZIP64 locator while archives are fixture-only.** Rejected for
  mirroring `zipfile`. Honest ZIP64 archives keep a positive control, and the agreement checks
  cover the differential shapes.
- **Making the completion token unforgeable.** Not possible in-process: anything the bootstrap
  holds, the entry point can reach by introspection. The claim is narrowed instead.

## Revisit trigger
- OPS04's runtime qualification (D-SEC01-1).
- The first adopter, DISC03B or DISC04 (D-SEC01-2).
- A Python version that changes the `open`/path audit events, the `_imp` factories, the
  `zipfile` end-record logic or the set of modules loaded before the hook.
