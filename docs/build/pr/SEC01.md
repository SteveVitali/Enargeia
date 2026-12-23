PR-Identity: SEC01

# SEC01 — fetch egress guard, archive bounds and parser sandbox (G3-SEC-01..09)

Implements docs/tickets/124a_SEC01__fetch-egress-guard-archive-bounds-and-parser-sandbox.md (chain
row 124a, run-time insert, operator decision B13, finding F-012). No requirement id is owned.
Contributions (cited, not stamped): **REQ-SEC-0002** (owner FUND03) and **REQ-POL-0008** (owner
DISC03B). Decision: ADR-147.

## Summary

### `engine.egress`, the fetch egress guard

New layer `egress -> security, codec`.

- **`EgressPlan`:** immutable and identified by digest. It names one exact canonical host,
  https on 443, typed path templates, at most 3 exact redirect hops, the admitted limits and the
  denied networks and names. Its effective limits are the minimum of the admitted value and
  `engine.security.LIMITS`; zero or unset disables.
- **`build_request` and `check_url`:**
  - URLs come from the plan only;
  - `urlsplit` and a strict RFC 3986 grammar must agree;
  - the check is pure, so a refused URL makes zero resolver calls and zero dials.
- **The deny-range list and `resolve_and_pin`:** if any answer is prohibited, the whole answer
  set is refused and the host is marked for quarantine. `PinnedPeer` is reused by retries; a new
  connection revalidates.
- **`open_connection`:**
  - it dials the pinned address only, then checks the actual peer;
  - TLS uses SNI = the original host, `CERT_REQUIRED`, `check_hostname` and a 1.2 floor;
  - no proxy; `identity` encoding unless a measurable coding is admitted.
- **Redirects and subrequests:** `redirect_decision` admits zero hops by default; an admitted hop
  is revalidated in full and drops cross-origin credentials. `authorize_subrequest` records each
  decision in a `SubrequestLog`, and a denied subrequest makes the result partial.
- **`read_bounded`:** a streaming wire, decoded, ratio and time budget. gzip and deflate are
  decoded with `max_length`. It returns `BudgetExceeded`, never a truncated success.
- **`classify_response`:**
  - `StopAct` for 401, 403, challenge and login, with alternate hosts recorded and ignored;
  - `RetryAfter` only within the retry budget;
  - otherwise `Redirect`, `NotModified`, `Proceed` or `Failed`.

### `engine.parser_sandbox`

New layer `parser_sandbox -> security, codec`.

- **`admit_format`:** strict JSON only. A media type or magic mismatch is refused: archives,
  OOXML, PDF, OLE, HTML, XML, BOMs or binary content labelled JSON.
- **`bounded_json`:** a depth, string and body pre-scan, then the codec's strict `parse`.
- **`hardened_xml`:** no DOCTYPE, entity or external reference. No plan can reach it.
- **`inspect_archive`:** disabled by default. The future ZIP path runs under
  `ArchivePolicy.fixture_enabled()`, is bounded while streaming and writes only inside scratch.
- **`run_sandboxed`:**
  - a fresh `-I -B` child sets its own rlimits before the import, with an empty environment, a
    0400 input and a 0700 scratch directory;
  - the parent kills the process group at the wall bound and checks the scratch total after
    exit;
  - audit-hook fixture controls refuse network, DNS, processes, ctypes, pickle, eval, imports
    outside the allowlist, writes outside scratch and reads outside the allowed roots; they are
    labelled as not an isolation boundary;
  - only `Completed` carries output;
  - `SandboxReport.enforced` comes from the read-back values, so memory is not claimed on macOS.

### Tests

- Tests sit behind a network-free harness in `tests/engine/egress/` and
  `tests/engine/parser_sandbox/`.
- The G3-SEC-01..09 map is checked against the packet and against a live collection of marked
  tests.
- FUND03's threat map now names "SEC01 fixture layer; OPS04 runtime (D-SEC01-1)" for G3-SEC-01..09.
  Only its owner strings changed.
- A library-boundary guard checks that neither package has a network route or reads the
  environment, and that no production module imports them yet.

### Deliverable 13 audit

There is no outbound HTTP or DNS path in DISC01A, DISC01B or DISC02. The only network-adjacent use
is `urlsplit` normalization of locators. `MetadataSource` has no production implementation.
D-DISC02-4 now records what a networked source must call.

## Design (ADR-147)

- **Sole owners.** The G3 ceilings come from `engine.security.LIMITS`, and the canonical bytes
  and strict parse from `engine.codec`. Neither package adds a second limits table, parser or
  serializer.
- **Deny ranges.** The explicit IPv4 and IPv6 ranges are checked before the `ipaddress` flags,
  because Python 3.13 calls `::7f00:1` global. Every mapped address is refused.
- **Platform-honest limits.** An audit hook is not isolation. The OS sandbox is OPS04's.
- **Consumer contract.**
  - DISC03A builds plans.
  - DISC03B fetches through the guard and owns retries, rows and retained bytes.
  - DISC04 parses through the sandbox.
  - A networked `MetadataSource` uses the same functions.
- **Stdlib only.** No new dependency was added.

## Acceptance criteria → evidence

| AC | layer | evidence |
|---|---|---|
| AC1 | fixture-verified | tests/engine/egress/test_url_checks.py, test_plans.py |
| AC2 | fixture-verified | tests/engine/egress/test_redirects_subrequests.py |
| AC3 | fixture-verified | tests/engine/egress/test_resolution_pinning.py, test_connection.py |
| AC4 | fixture-verified | tests/engine/egress/test_streaming_budget.py |
| AC5 | fixture-verified | tests/engine/egress/test_response_classification.py |
| AC6 | fixture-verified | tests/engine/parser_sandbox/test_strict_json.py, test_format_admission.py, test_hardened_xml.py, test_sandbox_runner.py |
| AC7 | fixture-verified | tests/engine/parser_sandbox/test_archive_bounds.py |
| AC8 | fixture-verified | tests/engine/egress/test_fetch_and_parse_threat_coverage.py, test_network_free_harness.py |
| AC-DISABLED | fixture-verified | tests/engine/egress/test_library_boundary.py |
| AC-LAYERS | met-engineered | D-SEC01-1 (staging/live, H101/OPS04), D-SEC01-2 (consumer adoption), D-SEC01-3 (mounted G3-SEC-01 half, CAP.2) |

## Deferrals

- New rows:
  - D-SEC01-1 (P): owner founder/coordinator with the H101 environment owner; trigger the H101
    readout, then OPS04/PROOF04;
  - D-SEC01-2 (H): DISC03A, DISC03B and DISC04 legs;
  - D-SEC01-3 (H): CAP.2.
- Notes on D-DISC02-4 (what SEC01 provides and what a networked `MetadataSource` must call),
  D-DISC02-3, D-FUND03-1, D-OPS02-1 and D-AMEND01-2. Every status is unchanged.

## Verification

- `make lint`: exit 0.
- `pytest tests/engine/egress tests/engine/parser_sandbox`: 478 passed, 1 skipped (the
  Linux-only memory kill probe on macOS).
- `pytest -m "not pg" tests/engine/security tests/architecture
  docs/engineering/review/test_check_review.py`: 1100 passed.
- Own mutants on `git archive` copies: 8/8 killed. They cover the deny ranges ×2, whole-set
  refusal, double-parser refusal, zero resolver calls on a refused URL, the budget stop, archive
  path containment and no output on a kill. One earlier survivor (the `::/96` range) was fixed by
  pinning the specified lists as an oracle.
- Build-memory validators: tree ✓ and history range ✓, with no violations.
- Full `make test` was not run locally (shared disk). CI carries it.

## Repair round 1 (ADR-148)

The independent review and the security audit found guarantees the code did not keep. Each one
is now true at the fixture layer, or is narrowed and recorded in ADR-148. ADR-147 is unchanged.

- **Sandbox paths (F1, S1).**
  - Every path argument is checked, both ends of a rename or link included.
  - Paths resolve through symlinks in kernel order, and a link target resolves from the link's
    own directory.
  - `dir_fd` arguments, directory opens, `chdir` and changes through a descriptor are refused.
  - Listing and `os.stat` outside the readable roots are refused; `posix.stat` called directly
    is a recorded bypass.
- **Honest outcomes (S2, R1).**
  - A refusal goes out through the captured `os.write`/`os._exit`, and any recorded refusal is
    `Rejected` whatever the exit code.
  - The parent measures the wall clock and kills the group before it reaps the leader. A run
    whose pipes are still held after exit is `Killed`.
  - The child sets `RLIMIT_NPROC = 0` and runs a fork probe.
  - The child runs with `-S`, and new code is refused during the parse.
  - Cleanup undoes `chmod 0` and `chflags` and never raises.
  - `ENFORCING_PLATFORMS` (an allowlist) replaces `KNOWN_UNENFORCED`.
- **Dial and redirects (F3, F6, F7, E1–E3).**
  - Only a `PinnedPeer` that `resolve_and_pin` sealed is dialled, and every peer is re-checked:
    the deny ranges, port 443, and a connect bound of at most 10 s.
  - The stream's per-read timeout is the request bound. `Connection.limit_next_read` narrows it,
    and calling it is DISC03B's duty.
  - Headers cross origins by allowlist only, and `Host` is never forwarded.
  - Hops are bound to the chain (`RedirectChain`). A plan lists hops only under
    `fixture_activation()`, because `LIMITS.redirects_initial` is 0.
- **Ceilings and raw exceptions (F2).** `EffectiveLimits`, `SandboxLimits` and `ParseLimits`
  refuse values above G3, and their consumers re-check. A huge integer parameter is `UrlRefused`;
  an unknown XML encoding is `XmlRefused`.
- **Archives (F4, F5, F9, A1–A4).**
  - The EOCD record and a bounded walk of the central directory run before `zipfile`.
  - A prefixed or embedded ZIP is refused.
  - Each member is decompressed here, with the ratio on the compressed bytes actually consumed.
  - Path conflicts, long names, raw NULs, symlink modes for any host, and executable names in
    any case or with trailing dots and spaces are refused.
  - Writes are buffered, and a failed write removes what was written.
  - An enabled policy comes only from `fixture_enabled()`.
- **Also:**
  - JSON, BOM and UTF-16 login pages, compressed heads and repeated `cf-mitigated` headers are
    caught;
  - ISATAP-embedded IPv4 is checked;
  - `Retry-After` is refused when the plan admits no wait;
  - single-file entry points work;
  - the test guard covers UDP.

What stays unenforceable in process is listed in ADR-148, on D-SEC01-1 and on D-SEC01-2. That
covers hook bypasses through `gc`, frames or thread races, `posix.stat`, `setsid` descendants
where `RLIMIT_NPROC` is not enforced, and the per-read narrowing. The runner never returns
`Completed` where it can see a refusal or a limit overrun.

**Verification (repair round 1):**
- targeted tests (egress, parser_sandbox, security, architecture, review checker):
  1697 passed, 1 skipped;
- `make lint`: exit 0;
- each fix's test fails at 04342170 (the base proof is in the run ledger);
- 43/43 own mutants killed, including the review's M28 and M29 re-expressed on the new code;
- build-memory validators: tree and range both pass.

Behaviour changes for later consumers:
- `ArchivePolicy(enabled=True)` and a plan listing hops without the activation are now refused;
- `KNOWN_UNENFORCED` is gone;
- `PinnedPeer` and `Connection` gain fields;
- `resolve_and_pin` now also needs a request bound.

No production module adopts either package yet.

## Repair round 2 (ADR-149)

The re-review found that repair round 1 still claimed more than the audit hook does. A `str`
or `bytes` subclass path, and standard-library modules that act on files with no refused audit
event, both reached writes and reads outside scratch, and each run still ended `Completed`.
This round closes those holes and states exactly what the hook guarantees. ADR-149 corrects
ADR-148 §1, §2, §6 and §9; ADR-147 and ADR-148 are unchanged.

- **Exact path types (M1).**
  - Path arguments are judged only when they are exactly `str` or `bytes`. An exact `int`
    descriptor is allowed where the event takes one, and an `os.PathLike` is admitted only
    through `os.fspath` to an exact type.
  - Every other type is refused, and no method of a caller's subclass is ever called.
- **A strict import allowlist (M2).**
  - `STDLIB_IMPORTS` lists exactly the standard-library modules the strict-JSON and XML entry
    points import. `sqlite3`, `dbm`, `readline`, `mmap`, `ctypes`, `_posixshmem` and the rest
    are refused by omission.
  - The `_imp` module factories are wrapped, so `create_builtin` and `create_dynamic` cannot
    skip the check.
  - So are the `posix` aliases of the `os` wrappers, `statvfs` and `pathconf`.
  - The hook reads only state it captured before the entry point loaded, so rebinding
    `__main__` globals or built-ins changes nothing.
  - DISC04 entry points must import everything up front.
- **Final refusals (m1).**
  - A refusal writes a fixed-format marker first and exits from a `finally`. A check that
    raises is a refusal.
  - A report line the runner cannot parse is a refusal.
  - Completion needs a per-run token, read from a pipe that is closed before the entry point
    loads. Reading it by frame introspection is a listed bypass, not a guarantee.
- **Archives (m2).**
  - A ZIP64 locator is followed exactly as `zipfile` follows it, and its record must sit right
    before it.
  - The end record must agree with the ZIP64 record.
  - `zipfile`'s `start_dir` and header offsets must equal the walked directory.
- **Redirects (m3).**
  - `RedirectChain(plan, request, headers=...)` holds the original headers and origin.
    Credentials never come back once a hop has left that origin.
  - `redirect_decision` alone forwards only the allowlist after hop 1.
- **Tests for round-1 guarantees (m4).** The completion record, the first local-header offset
  and the local-versus-central name match now have tests that fail without them.
- **Nits.**
  - No forwarded header value carries a C1 control, U+2028 or U+2029.
  - `output_bytes` is capped at `OUTPUT_CEILING`.
  - The TLS handshake gets the connect bound.
  - The `PinnedPeer` seal is identity-keyed, so no copy or pickle is sealed. The dial-time
    re-check remains the guard.
  - A relative `Location` is documented as refused.
  - The activation boundary test is stated to guard names only.

**What the hook does not guarantee.** It does not make writes outside scratch or reads outside
the roots impossible in-process. `runner.FIXTURE_BYPASSES` and ADR-149 list the known bypass
classes:
- hook state reached through closures, frames or tracebacks;
- thread races;
- patched standard-library functions or classes;
- a removed meta-path finder;
- modules loaded before the hook;
- unwrapped primitives with no audit event;
- calls on held descriptors;
- paths that change before the kernel resolves them.

Stopping these is OPS04's job (D-SEC01-1).

**Correction to the record (repair round 1).** The base-failure run of the datagram control sent
one real UDP datagram to 192.0.2.1:53 (TEST-NET-1), because the base network guard did not
intercept `sendto`. The test now uses loopback (127.0.0.1:9). This round used no network.

**Verification (repair round 2):**
- egress and parser_sandbox: 660 passed, 1 skipped;
- security, architecture and the review checker (not pg): 1100 passed;
- `make lint`: exit 0;
- `mypy --platform linux`: no issues;
- 54 new node ids fail at 7930ef51 (the proof is in the run ledger);
- 33 of 35 mutants are killed; the two survivors are defence in depth with no reachable path;
- build-memory validators: tree and range both pass.

Behaviour changes for later consumers:
- `RedirectChain.follow` takes no `headers`, and `RedirectChain` takes `headers=`;
- `DialedSocket` needs `settimeout`;
- `SandboxLimits` refuses `output_bytes` above `OUTPUT_CEILING`;
- the parser child refuses any standard-library module not in `STDLIB_IMPORTS`;
- an archive whose directories disagree is `directory_mismatch`.

## Coordinator verification

- **Coordinator mutants.** Each ran on a `git archive` copy, with `engine.__file__` checked inside
  the copy, and every one was killed:
  - **First run (7bbc7773):** any connected peer accepted; credentials sent across origins; the
    expansion-ratio budget off; a 403 not stopping the act; the TLS floor off.
  - **Round 1 (af405aac):** a recorded refusal ignored on exit 0; no deny re-check at the dial; only
    the first path argument checked; every header forwarded.
  - **Round 2 (69a54627):** subclass paths accepted; `sqlite3` allowlisted; the chain forgets a
    crossing; a completion without the token counts.
- **Independent review: CHANGES REQUIRED.** Sandbox writes outside scratch through rename, link and
  symlink, plus six minors.
- **Adversarial audit:** no live bypass, because nothing consumes either package. But four claims
  were false:
  - the hook could be bypassed by rename, `dir_fd` and symlink;
  - an `os._exit` override hid refusals;
  - the wall bound was not parent-enforced;
  - the archive ratio and count came from declared data.
- **Repair rounds:**
  - **Round 1 (ADR-148)** closed the review and audit findings. Its focused re-review was CHANGES
    REQUIRED: `str` subclass paths, stdlib modules writing outside scratch, refusals that were not
    final, a ZIP64 locator, and per-hop headers.
  - **Round 2 (ADR-149)** closed those and states the hook as a fixture tripwire, with its bypass
    classes listed (`runner.FIXTURE_BYPASSES`). The OS sandbox is OPS04's (D-SEC01-1).
  - **The last focused check: READY WITH MINORS.** Its minors are recorded on D-SEC01-1 and
    D-SEC01-2: base `site-packages` readable; `pwd`/`grp` read the user database; two
    load-bearing controls untested.
- **CI:**
  - 51246556939 on 04342170: success; the Linux memory kill ran.
  - 51255830227 on 073176d4: failed at lint (`os.chflags` under Linux mypy), fixed by the
    coordinator in 7930ef51.
  - 51256258197 on 7930ef51: success.
  - 51266630007 on 3319004b: attempt 1 failed only one browser race test (F-047, untouched by SEC01); attempt 2 succeeded (Python 6954, review checker 356, Chromium 144).
- **Rule breach in round 1:** one real UDP datagram was sent to 192.0.2.1:53 (TEST-NET-1, not routed
  on the internet). It is recorded in ADR-149 and the ledger.
- **Ready for the operator.** These are held for you: D-SEC01-1 (staging and live egress, and the OS
  sandbox: HUMAN-H101 and OPS04), D-SEC01-2 (consumer adoption: DISC03A, DISC03B and DISC04),
  D-SEC01-3 (CAP.2) and F-018/D-OPS02-1 (grants).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
