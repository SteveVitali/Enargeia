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

🤖 Generated with [Claude Code](https://claude.com/claude-code)
