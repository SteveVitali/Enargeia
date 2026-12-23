# ADR-147: The fetch egress guard, archive bounds and the parser sandbox are one library each

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** SEC01 (row 124a; operator decision B13, finding F-012)
- **Requirement ids:** none owned. Contributions: REQ-SEC-0002 (owner FUND03), REQ-POL-0008 (owner DISC03B)
- **Spec:** canonical v0.9.1 lines 265 and 404; G3 section 2 (threat boundary row) and section 6
  (Fetch, Budgets, Parser, Archive extension); G3 `P01_contract.json` `/threat_cases`
  G3-SEC-01..09, `/proposed_limits`, `/role_qualifiers`

## Context
F-012 found that no ticket owned the G3 section 6 fetch validator, archive controls and parser
sandbox (threat cases G3-SEC-01..09). B13 inserted SEC01 to implement them once, as libraries
that the connector planner (DISC03A), the collector (DISC03B) and the extractor (DISC04) must use,
with OPS04 qualifying the same code at runtime. This ticket is offline: no real DNS, socket or
source act, and no new dependency.

## Decision
1. **Two packages, named by responsibility.** `engine.egress` (layer `egress -> security, codec`)
   is the fetch egress guard. `engine.parser_sandbox` (layer `parser_sandbox -> security, codec`)
   holds format admission, strict bounded JSON, the hardened XML parser, archive bounds and the
   sandboxed child-process runner. Both take every ceiling from `engine.security.LIMITS` (the
   effective value is the minimum of the admitted value and the G3 ceiling; zero or unset
   disables the operation) and take canonical bytes and the strict JSON parse from
   `engine.codec`. There is no second limits table, parser or serializer. The `EgressPlan`
   digest is SHA-256 of the codec's canonical bytes of the plan document (profile tag
   `egress-plan/1`; not a registered D201 digest profile).
2. **Request capability comes from the plan only.** `build_request` renders a server-owned
   template with typed parameters (integer, token or enum). `check_url` is pure and runs before
   any resolution: a refused URL costs zero resolver calls and zero dials. Every URL is parsed by
   `urllib.parse.urlsplit` **and** a strict RFC 3986 grammar. Any component disagreement,
   including one parser refusing what the other accepts or a different scheme case, is
   `parser_disagreement`. Only then do the policy rules run, and nothing is normalized into
   acceptance: a URL that is not already canonical is refused.
3. **The deny-range list and whole-set refusal.** An address is prohibited unless
   `ipaddress` reports it global, and it is prohibited when private, loopback, link-local,
   multicast, reserved, unspecified or (IPv6) site-local, or when it is in the explicit IPv4 list
   (0/8, 10/8, 100.64/10, 127/8, 169.254/16, 172.16/12, 192.0.0/24, 192.0.2/24, 192.168/16,
   198.18/15, 198.51.100/24, 203.0.113/24, 192.88.99/24, 192.52.193/24, 224/4, 240/4), the
   explicit IPv6 list (::/96, ::ffff:0:0/96, 64:ff9b::/96, 64:ff9b:1::/48, 100::/64, 2001::/32,
   2001:3::/32, 2001:20::/28, 2001:30::/28, 2001:db8::/32, 2002::/16, fc00::/7, fe80::/10,
   fec0::/10, ff00::/8, 3fff::/20) or the plan's own denied networks. The explicit ranges are
   checked first because the flags vary by Python version (3.13 calls `::7f00:1` global). Every
   mapped address is refused, whatever it maps to. If **any** answer is prohibited, the whole
   answer set is refused and the host is marked for quarantine. An empty, failed or ambiguous
   answer is refused as well, without the quarantine mark.
4. **Pinning.** The resolver is injected and called once per new connection. `PinnedPeer` is
   what the dialer receives (an address, never a host name) and what retries reuse. The actual
   peer is checked after connecting. TLS uses the original host as SNI, `CERT_REQUIRED`,
   `check_hostname` and a TLS 1.2 floor, and a lower negotiated version is refused. Nothing reads
   the environment, so proxy variables have no effect. Requests ask for `identity` unless the plan
   admits gzip or deflate, which `read_bounded` measures before and after decoding.
5. **Redirects, subrequests, budgets and denial.** No redirect is followed automatically.
   The default allowance is zero, so hop 1 is refused before `Location` is read. An admitted hop
   (at most 3, each exact) is revalidated in full and never carries `Authorization`, `Cookie`
   or `Proxy-Authorization` across origins. A denied subrequest makes the result partial.
   `read_bounded` returns `BudgetExceeded` with safe counters, never a truncated body.
   `classify_response` returns one bounded decision:
   - 401, 403, a challenge header, or a login, challenge or captcha body is `StopAct`, with
     suggested alternate hosts recorded and ignored;
   - 429 is `RetryAfter` only with a delta-seconds `Retry-After` within the plan's wait bound and
     a retry left. A longer wait fails; the retry is never moved earlier;
   - 304 is `NotModified` (a conditional revalidation, which discovery needs), and only
     301/302/303/307/308 are `Redirect`;
   - every other status is `Failed`.

   Retry and budget accounting stay with DISC03B and OPS02.
6. **Archives disabled by default.** `ArchivePolicy()` follows `LIMITS.archives_initial`
   (false), so any archive magic is refused before a reader is opened.
   `ArchivePolicy.fixture_enabled()` is the explicit test-only activation of the future path. It
   inspects ZIP only, refuses unsafe entries from the central directory, and bounds expansion on
   the bytes actually decompressed. It writes members only inside scratch, behind a resolved-path
   containment check (exclusive create, no symlink follow).
7. **Platform-honest sandbox limits.** `run_sandboxed` runs a fresh `python -I -B` child from a
   stdlib-only bootstrap script in a new session, with an empty environment, a 0700 scratch
   directory as its working directory and a 0400 input. The child sets `RLIMIT_CPU`, `RLIMIT_AS`,
   `RLIMIT_FSIZE` (per file), `RLIMIT_NOFILE` and `RLIMIT_CORE = 0` itself before importing the
   entry point; no `preexec_fn` is used. The parent kills the process group at the wall bound or
   on output overflow, and checks the total scratch size after exit. `SandboxReport.enforced`
   lists only the limits the child read back unchanged on a platform known to enforce them.
   macOS refuses `RLIMIT_AS` (it is not enforced there), so memory is reported not enforced,
   never claimed. Only `Completed` carries output; `Killed`, `LimitExceeded`, `Rejected` and
   `Crashed` carry none and are quarantined.
8. **The audit hook is a fixture control, not an isolation boundary.** The child's audit hook
   and first meta-path finder refuse:
   - sockets and DNS, processes and `os.system`/`exec`/`spawn`/`fork`, `ctypes` and pickle;
   - writes or file changes outside scratch, and reads outside scratch, the input, the standard
     library and the allowed packages' directories;
   - imports outside the allowlist: the standard library minus network, process, FFI and
     deserialization modules, plus the named engine packages;
   - source compilation once the parse has begun.

   A refusal ends the process at once. The report labels these controls as engineered fixture
   controls: they run inside the process they watch and are bypassable there. The OS boundary is
   OPS04's (D-SEC01-1). The bootstrap reports a child exception by name only, so it never formats
   a traceback, which would compile source in Python 3.13.
9. **The consumer contract.**
   - DISC03A builds `EgressPlan` from qualified stream plans, naming the plan in `plan_ref`.
   - DISC03B performs every fetch through `build_request`/`check_url`, `resolve_and_pin`,
     `open_connection`, `redirect_decision`, `read_bounded` and `classify_response`, and owns
     retries, retained-byte and `json_page_rows` enforcement and the counters.
   - DISC04 runs every parse, render and archive through `admit_format`, `bounded_json`,
     `inspect_archive`, `authorize_subrequest` and `run_sandboxed`, and owns the check for
     unexpected fields outside the selected projection.
   - A networked `MetadataSource` (D-DISC02-4) must call the same egress functions.
   - None of them may add a second guard (D-SEC01-2).
10. **No new dependency.** Only the standard library is used (`ipaddress`, `urllib.parse`, `re`,
    `ssl`, `zlib`, `zipfile`, `xml.parsers.expat`, `resource`, `subprocess`). Any new package needs
    its own ADR and a lock update.
11. **Signature notes.** Each of these functions takes more than the ticket's sketch, so that
    every check has its inputs and no global state:
    - `redirect_decision` also takes the resolver, the current request's `CheckedUrl` and the
      headers to forward;
    - `hardened_xml` takes a required `max_bytes`;
    - `run_sandboxed` takes `allowed_imports` and extra `roots`;
    - `read_bounded` takes an optional `started_at`.

## Consequences
- Every G3-SEC-01..09 case is fixture-verified by marked tests. The map in
  `tests/engine/egress/test_fetch_and_parse_threat_coverage.py` is checked against the packet
  and a live collection, and FUND03's map names SEC01/OPS04 for those cases.
- Staging and live evidence is owed (D-SEC01-1): the network namespace, approved resolver, real
  TLS, proxies, OS sandbox, actual memory, CPU, wall and scratch enforcement, and captured
  attempts.
- Until adoption, no production module imports either package
  (`tests/engine/egress/test_library_boundary.py`). Consumer adoption is D-SEC01-2. The mounted
  G3-SEC-01 half is D-SEC01-3.
- Login and challenge recognition is deliberately broad, so a false stop fails closed. The pre-scan
  measures a string on its source bytes, so an escape-heavy string is bounded slightly more
  strictly than its decoded length.

## Alternatives considered
- **One package for everything.** Fetching and parsing are separate trust domains: the
  collector has admitted egress, the parser has none (`CAPABILITIES`). Separate layers keep that
  visible and let the extractor import the sandbox without the egress guard.
- **Normalizing URLs.** For example, lower-casing the host or dropping `:443` before the
  comparison. Rejected: G3 says to refuse ambiguity, and redirects are zero-hop initially.
- **`preexec_fn` for the rlimits.** Rejected: it is unsafe in threaded parents, and it would set
  the limits before the bootstrap could read them back.
- **Trusting `ipaddress.is_global` alone.** Rejected: it varies by version and misses
  IPv4-compatible and transition forms.

## Revisit trigger
- The first adopting ticket: DISC03A, DISC03B or DISC04.
- An admitted format beyond strict JSON, or archive activation.
- OPS04's runtime qualification under H101, including any finding that the OS sandbox or network
  policy needs a different contract.
- A Python version that changes the `ipaddress` flags or the audit events relied on here.
