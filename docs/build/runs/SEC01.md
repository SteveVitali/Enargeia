# SEC01 — fetch egress guard, archive bounds and parser sandbox

Spec: docs/tickets/124a_SEC01__fetch-egress-guard-archive-bounds-and-parser-sandbox.md (incl. the 2026-12-23T03:29:12Z coordinator dispatch note)
Base: bec99b57 (DISC02 tip 4b181d5d + the coordinator's SEC01 dispatch commit)
Branch: sec01-work (worktree /Users/stevenvitali/Enargeia-wt/sec01); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc02 while #68 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-23T03:36:15Z (the run's first recorded `date -u`)
Closed: 2026-12-23T04:17:57Z
ci: pending (coordinator records at push)

## Deferrals read

docs/tickets/DEFERRALS.md: the id/unblocked-by/status index of every open row (all 822 lines
scanned), every dated note from the DISC02 sections (lines 761-822) in full, and a keyword scan
(SEC01, egress, fetch guard, archive, sandbox, parser, G3-SEC-0[1-9]). Rows naming this work:
D-FUND03-1 (egress/sandbox staging and live layers), D-DISC02-3 (the streaming byte budget
"is SEC01's egress guard"), D-DISC02-4 (no networked `MetadataSource` before SEC01; the guard
must refuse non-public hosts). Also read D-OPS02-1/D-AMEND01-2 (no grant). LEDGER head read
through CURRENT STATE, OPEN FINDINGS (F-012 resolved by B13), GATE DECISIONS B13 and the last
three PHASE LOG entries.

## Requirements

None owned (B13: SEC01 owns threat cases G3-SEC-01..09 at the engineered and fixture layers).
Contributions, cited not stamped: REQ-SEC-0002 (owner FUND03; acquisition and parser egress and
sandbox separation at the fixture layer), REQ-POL-0008 (owner DISC03B; bounded transport limits
and challenge/failure classification without host fallback, as a library).

## Acceptance criteria

AC1-AC8 (fixture-verified), AC-DISABLED (fixture-verified), AC-LAYERS (agentic; staging and live
legs owed at their gates) and the universal phase-gate AC.

## Plan

Two packages named by responsibility (dispatch note; never `engine/foundation/sec01`), both
`-> security, codec`:

- `engine.egress`: `refusals`, `addresses` (deny ranges), `plans` (`EgressPlan`,
  `EffectiveLimits`), `urls` (two parsers, `check_url`, `build_request`), `resolution`
  (`resolve_and_pin`, `pin_url`), `connection` (`open_connection`, `tls_context`,
  `request_headers`), `redirects` (`redirect_decision`, `authorize_subrequest`), `budget`
  (`read_bounded`), `classification` (`classify_response`).
- `engine.parser_sandbox`: `refusals`, `formats` (`admit_format`), `strict_json`
  (`bounded_json`), `xml_parsing` (`hardened_xml`), `archives` (`inspect_archive`,
  `ArchivePolicy`), `runner` (`run_sandboxed`, `SandboxReport`), `bootstrap` (the stdlib-only
  child script), `entrypoints` (`STRICT_JSON`). The root resolves the runner names lazily, so a
  child importing an entry point never imports `subprocess`.
- Layer rows in tests/architecture/test_dependency_rules.py, docs/engineering/review/module-map.json
  and architecture.md; ADR-147; D-SEC01-1..3; AGENTS note.

## Test matrix

| AC / deliverable | tests |
|---|---|
| AC1 (G3-SEC-01/02; d1, d2) | tests/engine/egress/test_url_checks.py (43 synthetic targets, each by its own rule; zero resolver calls and zero dials for every one; reference/page/model URLs; canonical plan URL built and accepted; typed parameters; parser disagreement), test_plans.py |
| AC2 (G3-SEC-03; d5) | tests/engine/egress/test_redirects_subrequests.py |
| AC3 (G3-SEC-04/05; d3, d4) | tests/engine/egress/test_resolution_pinning.py (34 prohibited answers, the specified range lists as an oracle, mixed sets, empty/error/ambiguous, rebinding), test_connection.py (pinned peer, SNI, TLS context, peer mismatch, TLS floor, proxy env, dial/TLS failure) |
| AC4 (G3-SEC-06; d6) | tests/engine/egress/test_streaming_budget.py |
| AC5 (G3-SEC-07; d7) | tests/engine/egress/test_response_classification.py |
| AC6 (G3-SEC-08; d8, d9) | tests/engine/parser_sandbox/test_strict_json.py, test_format_admission.py, test_hardened_xml.py, test_sandbox_runner.py (CPU and file-size probes; Linux memory probe; macOS honest report) |
| AC7 (G3-SEC-09; d10) | tests/engine/parser_sandbox/test_archive_bounds.py, test_format_admission.py |
| AC8 (d11, d12) | tests/engine/egress/test_fetch_and_parse_threat_coverage.py, test_network_free_harness.py; tests/engine/security/test_threat_coverage.py (owner strings) |
| AC-DISABLED | tests/engine/egress/test_library_boundary.py (no network route, no environment read, no production adopter), test_format_admission.py (no format beyond strict JSON), test_archive_bounds.py (archives disabled) |

## Progress

- 2026-12-23T03:36:15Z: recovery reads done (AGENTS, SETUP, worker-context, DEFERRALS index and
  DISC02 notes, LEDGER head, ticket and dispatch note, manifest global and operating rules,
  architecture.md and conventions.md, G3 section 6 and the threat cases).
- b1310005: both packages, tests, layer tables, FUND03 owner strings.
- a0aa24f8: library-boundary guard, ADR-147, D-SEC01-1..3 and notes, AGENTS note.
- Own mutants on a0aa24f8: M1 (remove `::/96`) survived. `::127.0.0.1` is also caught by the
  `ipaddress` reserved flag, and the range test iterated the module's own list. e28c3620 pins
  both specified lists as an independent oracle; all mutants killed on e28c3620.
- c51853b2: ruff SIM300 in that test (operand order only).

## Deliverable 13: landed-code audit

DISC01A (`engine.source_catalog`, `engine.review_decisions`), DISC01B (`engine.admission`) and
DISC02 (`engine.discovery`, `engine.workbench.discovery`, plus `engine.workbench.source_catalog`,
`engine.workbench.admission` and `engine.workbench.review_decisions`) were searched for
`socket`, `ssl`, `urllib.request`, `http.client`, `requests`, `httpx`, `aiohttp`, `getaddrinfo`,
`create_connection`, `urlopen`, `gethostbyname`, `HTTPConnection`, `subprocess`, `zipfile`,
`tarfile`, `xml.` and `expat`. There is **no outbound HTTP or DNS path**:

- The only network-adjacent use is `urllib.parse.urlsplit`, for string normalization of
  locators (`engine/discovery/frontier.py` `normalized`/`origin_of`/`fingerprint`;
  `engine/discovery/campaigns.py` `_absolute`). It is not a request.
- `MetadataSource` (`engine/discovery/sources.py`) is a Protocol with no production
  implementation. Only the tests' `FixtureSource` implements it.

No call-site change was needed and no finding is raised. What a future networked
`MetadataSource` must call is recorded on D-DISC02-4.

## Gap table

Re-read of the complete ticket at gap closure (2026-12-23T04:1xZ). Code follows
architecture.md and conventions.md:
- the new layers are in the dependency-rules table, the module map and the review checker;
- names are by responsibility, with no ticket ids in paths or symbols;
- one error base per package; no `assert` in runtime code;
- tests mirror `engine/`, and the conftests declare fixtures only.

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| d1 `EgressPlan` | engineered | fixture-verified | met | engine/egress/plans.py:269 (`canonical_host` :49, `PathTemplate`, `RedirectHop`, `AdmittedLimits`, `EffectiveLimits`, digest); test_plans.py |
| d2 request and URL checks | fixture | fixture-verified | met | engine/egress/urls.py:119 `read_url` (two parsers), :184 `check_url`, :241 `build_request`; resolution.py:86 `pin_url`; test_url_checks.py |
| d3 resolution and pinning | fixture | fixture-verified | met | engine/egress/addresses.py:25/:47/:95; resolution.py:50; test_resolution_pinning.py |
| d4 connection | fixture | fixture-verified | met | engine/egress/connection.py:82 `open_connection`, :63 `tls_context`, :120 `request_headers`; test_connection.py |
| d5 redirects and subrequests | fixture | fixture-verified | met | engine/egress/redirects.py:52, :92; test_redirects_subrequests.py |
| d6 streaming budget | fixture | fixture-verified | met | engine/egress/budget.py:78; test_streaming_budget.py |
| d7 classification (+ D-SEC01-2 legs for rows/retained/fields) | fixture | fixture-verified | met | engine/egress/classification.py:86; test_response_classification.py; `EffectiveLimits.rows`/`retained_bytes` exposed |
| d8 format admission, bounded JSON, hardened XML | fixture | fixture-verified | met | engine/parser_sandbox/formats.py:80, strict_json.py:47, xml_parsing.py:35; tests as matrix |
| d9 sandbox runner | fixture | fixture-verified | met | engine/parser_sandbox/runner.py:201 (`_outcome` :327, `_report` :363), bootstrap.py:115 (`_set_limits` :102); test_sandbox_runner.py |
| d10 archive bounds | fixture | fixture-verified | met | engine/parser_sandbox/archives.py:122 `inspect_archive`, :54 `ArchivePolicy`, :232 `contained_path`; test_archive_bounds.py |
| d11 threat coverage + FUND03 owner strings | fixture | fixture-verified | met | tests/engine/egress/test_fetch_and_parse_threat_coverage.py; tests/engine/security/test_threat_coverage.py G3-SEC-01..09 owners only (tuples unchanged) |
| d12 network-free harness | fixture | fixture-verified | met | tests/support/network_guard.py:23 (autouse in both conftests); test_network_free_harness.py seeded controls |
| d13 landed-code audit | engineered | engineered | met | section above (none found) |
| d14 ADR | — | — | met | docs/adr/ADR-147-…; README regenerated |
| d15 DEFERRALS | — | — | met | D-SEC01-1 (P), -2 (H), -3 (H); notes D-DISC02-4/-3, D-FUND03-1, D-OPS02-1/D-AMEND01-2 |
| AC-DISABLED | fixture | fixture-verified | met | test_library_boundary.py; strict JSON only; archives disabled |
| AC-LAYERS | staging/live at gates | engineered | met-engineered(D-SEC01-1, D-SEC01-2, D-SEC01-3) | DEFERRALS rows |
| Out of scope respected | — | — | met | no network, DNS or source act; no plan built from qualification; no format activation; no dependency; no grant |
| Operating clauses (manifest) | — | — | met | dates from `date -u`; no living-record pins; DEFERRALS/LEDGER append-only; harness in header; protected records untouched |

## Evidence log

- `make lint` exit 0 at c51853b2. It ran ruff, format, mypy strict (282 files), the wire
  generator check, tsc, eslint, prettier and the review checker (inventory, map and live PASS).
- New suites at c51853b2: `pytest tests/engine/egress tests/engine/parser_sandbox`. 478 passed,
  1 skipped. The skip is the Linux-only `RLIMIT_AS` kill probe on macOS; its macOS counterpart
  asserts memory is reported not enforced. That is 331 egress and 148 parser-sandbox tests
  collected.
- Affected existing suites: `pytest -m "not pg" tests/engine/security tests/architecture
  docs/engineering/review/test_check_review.py`. 1100 passed. None of these is PostgreSQL-marked,
  so the filter deselected nothing.
- Full `make test` was not run locally (shared disk; CI carries the full suite).
- Own mutants on `git archive` copies (script
  /private/tmp/claude-501/s/242790496519/scratchpad/mutants/run.py; `engine.__file__` asserted
  inside each copy; copies deleted).
  - **On e28c3620: 8/8 killed.**
    - M1: remove `::/96`.
    - M1b: remove 192.88.99.0/24.
    - M2: the deny check judges the first answer only.
    - M3: the parsers need not agree.
    - M4: resolve before `check_url`.
    - M5: `BudgetExceeded` becomes a truncated success.
    - M6: archive containment off.
    - M7: a killed run publishes its output.
  - Earlier, on a0aa24f8, M1 survived (fixed above).
- Build-memory validators at c51853b2:
  - tree: ✓ no violations, 19 known warnings (18 `reqindex`, 1 `trace`);
  - history `--range $(git merge-base origin/main HEAD)..HEAD`: ✓ no violations.

## Evidence report

All of the following are met at the fixture-verified layer.

- **AC1:** every G3-SEC-02 synthetic target and every non-plan URL is refused by its rule, with
  zero resolver calls and zero dials. The canonical plan URL with typed parameters is built and
  accepted.
- **AC2:** hop 1 is refused at the default allowance before `Location` is read. An admitted hop
  is revalidated through URL, DNS and peer, and cross-origin credentials are stripped. A 200
  proceeds. A denied subrequest marks the result partial.
- **AC3:**
  - each listed range, mapped, NAT64, 6to4, Teredo, CGNAT and metadata answer, and any mixed
    set, refuses the whole set with quarantine;
  - rebinding is never used without revalidation;
  - the dialer gets only the pinned address, and TLS keeps the original SNI and certificate
    checks;
  - a global answer connects in the fixture.
- **AC4:** chunked and gzip/deflate bodies stop at the wire, decoded, ratio and time bounds with
  counters, never a truncated success. A bomb is never inflated past bound + 1. Bodies within
  limits are accepted.
- **AC5:** 401, 403, challenge and login bodies stop the act with alternates recorded. A budgeted
  429 uses only the admitted Retry-After.
- **AC6:**
  - duplicate keys, depth, oversize strings, invalid UTF-8, BOMs, entities and DTDs are refused;
  - eval- and pickle-shaped payloads stay data;
  - the child has no environment secrets;
  - network, DNS, subprocess, exec, fork, eval, pickle, ctypes, out-of-allowlist imports,
    writes outside scratch and reads outside the readable roots are refused by the fixture
    audit control, which is labelled as not an isolation boundary;
  - kills return no output;
  - strict JSON keeps leading zeros and null;
  - `SandboxReport.enforced` comes from read-back values, and memory is not claimed on macOS.
- **AC7:** ZIP magic labelled JSON is rejected without extraction. Under the fixture policy,
  nested, bomb, `../`, absolute, symlink, device, duplicate, encrypted, macro and executable
  members are rejected while streaming. No write escapes scratch, even through a symlink.
  Ordinary JSON is accepted.
- **AC8:** the map covers exactly G3-SEC-01..09 with collected marked tests, FUND03's map names
  SEC01/OPS04, and the harness fails any real DNS or connect.

**AC-DISABLED: met.** **AC-LAYERS: met-engineered** (D-SEC01-1, D-SEC01-2, D-SEC01-3). No
requirement id is stamped. Deviations: ADR-147 §11 (extra arguments) and §5 (304 →
`NotModified`, 305 fails).
