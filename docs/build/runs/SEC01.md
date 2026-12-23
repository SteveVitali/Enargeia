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

## Repair round 1 (2026-12-23T05:20:35Z)

Worker: fresh build worker, branch `sec01-fix1` from 04342170, checkout
`/Users/stevenvitali/Enargeia-wt/sec01`. Inputs: the independent review (verdict CHANGES
REQUIRED: F1 MAJOR, F2–F10) and the adversarial audit (S1, S2, R1, E1–E3, A1–A4, C1, nits).
Decision record: ADR-148 (ADR-147 unchanged). Deferrals read in full; D-SEC01-1, D-SEC01-2 and
D-DISC02-4 gain dated notes, and no row is opened or closed (nothing new is deferred).

### Findings → disposition
| finding | disposition | code | test (fails at 04342170) |
|---|---|---|---|
| F1, S1(a) every path argument | fixed | `engine/parser_sandbox/bootstrap.py` `PATH_EVENTS`, `check_path_event` | `test_every_path_argument_must_stay_in_scratch` (rename, replace, hard link, symlink placed, FIFO) |
| S1(b) `dir_fd` | fixed: `dir_fd` arguments, directory opens and `chdir` refused | `check_open`, `check_path_event`, `DENIED_EVENTS` | `test_no_descriptor_or_working_directory_can_move_a_relative_path` |
| S1(c) symlink target | fixed: kernel-order resolution (`_realpath`), target from the link's directory | `_realpath`, `in_scratch` | `test_a_read_is_judged_where_the_kernel_resolves_it`, `test_a_symlink_target_is_resolved_from_the_links_own_directory`, `test_a_link_cannot_lead_out_of_scratch` |
| S1(d), F1 related: listing and `stat` | fixed (listing by the hook; `stat` family wrapped in `os`, `posix.stat` bypass recorded) | `LISTING_EVENTS`, `STAT_FUNCTIONS` | `test_names_outside_the_readable_roots_are_not_visible` |
| S2 exit-code trust | fixed: captured `os.write`/`os._exit`; any refusal record is final | bootstrap `refuse`; `runner._outcome` | `test_a_recorded_refusal_is_final_whatever_the_exit_code` |
| S2 wall bound | fixed: parent clock and post-exit check | `runner._run`, `_Group` | `test_a_run_measured_past_its_wall_bound_never_completes` |
| S2 group / setsid | fixed where the OS enforces `RLIMIT_NPROC`; group killed before the leader is reaped; held pipes → `Killed`; reported otherwise | `_Group`, `_probe_process_limit`, `_report` | `test_the_process_limit_is_read_back_and_probed`, `test_the_report_claims_only_what_was_read_back_probed_and_known` |
| R1 cleanup | fixed: unlock then remove; never raises | `runner._remove_owned`, `_unlock` | `test_a_scratch_the_child_locked_is_still_removed`, `test_a_scratch_directory_made_unreadable_is_still_removed` |
| F3, E1 forged pin | fixed: seal plus dial-time re-check | `resolution.PinnedPeer.sealed`, `connection._recheck` | `test_only_a_peer_resolve_and_pin_sealed_is_dialled`, `test_a_sealed_peer_rewritten_in_place_is_refused`, `test_even_a_sealed_peer_is_rechecked_at_the_dial`, `test_the_dial_timeout_is_cut_to_the_g3_connect_ceiling` |
| F6, E2 headers | fixed: allowlist across origins; `Host` never forwarded | `connection.forwarded_headers`, `redirects.redirect_decision` | `test_a_cross_origin_hop_carries_only_allowlisted_headers`, `test_a_same_origin_hop_never_forwards_the_old_host_header` |
| F7 hop state, `redirects_initial` | fixed: `_require_in_chain`, `RedirectChain`, `fixture_activation()` | `redirects.py`, `plans.EgressPlan.redirect_allowance` | `test_a_hop_number_must_follow_the_request_it_answers`, `test_a_redirect_chain_counts_its_own_hops_and_closes_at_a_refusal`, `test_a_plan_lists_hops_only_under_the_fixture_activation` |
| E3 blocking read | fixed in part: per-read timeout = request bound, `Connection.limit_next_read`; the per-read narrowing is DISC03B's duty (D-SEC01-2 note) | `connection.open_connection` | `test_every_read_is_bounded_by_what_is_left_of_the_request`, `test_a_stream_without_a_read_timeout_is_refused` |
| F2 ceilings | fixed: construction and consumer re-check | `plans.EffectiveLimits.check`, `runner.SandboxLimits.check`, `strict_json.ParseLimits.check`, `budget._coding` | `test_effective_limits_above_the_g3_ceilings_cannot_be_built_or_read`, `test_sandbox_limits_above_the_g3_ceilings_cannot_be_built_or_run`, `test_parse_limits_above_the_g3_ceilings_cannot_be_built_or_used` |
| A1, F9 ratio | fixed: own decompression, ratio on consumed bytes | `archives._member_bytes` | `test_an_overstated_compressed_size_does_not_hide_a_ratio_bomb`; `test_the_member_ratio_counts_actual_bytes_not_the_whole_archive` (kills M28; passes at the base, which checked the honest declared size) |
| A2 member count | fixed: EOCD and a bounded walk before `zipfile` | `archives._central_names` | `test_too_many_members_are_refused_before_zipfile_reads_the_directory` |
| F4, A3 collisions, long names | fixed | `_inspect_zip`, `_check_entry` | `test_collisions_and_overlong_names_are_refusals_not_errors` |
| F5, A3 partial writes | fixed: buffer, then write; removal listed | `_write_all` | `test_a_later_refusal_leaves_no_member_in_scratch`, `test_a_failed_write_removes_and_lists_what_was_written` |
| A4 symlink host codes, NUL, prefix, executables, activation | fixed | `_check_entry`, `inspect_archive`, `ArchivePolicy.check` | `test_a_symlink_mode_is_refused_whatever_host_system_wrote_it`, `test_a_nul_in_a_raw_member_name_is_refused`, `test_a_zip_behind_a_prefix_is_never_passed_on`, `test_a_member_hiding_a_zip_behind_junk_is_a_nested_archive`, `test_executable_names_are_refused_in_any_case_or_trailing_form`, `test_an_enabled_policy_needs_the_fixture_activation`, `test_no_production_module_grants_a_fixture_activation` |
| F10 (M29) streamed bound | made testable by the own decompression | `_member_bytes` | `test_an_understated_size_is_stopped_at_the_member_bound_while_streaming` (kills M29) |
| raw exceptions | fixed | `plans.ParameterType.text`, `xml_parsing.hardened_xml` | `test_a_huge_integer_parameter_is_refused_not_raised`, `test_an_encoding_expat_cannot_decode_is_a_refusal_not_a_raw_error` |
| C1 detection gaps | fixed (JSON login, BOM, UTF-16, compressed head, first of several `cf-mitigated`); markers past 64 KiB are by design (ADR-148) | `classification._challenge` | `test_login_and_challenge_shapes_that_evaded_detection_stop_the_act`, `test_a_head_that_is_still_compressed_is_not_classified` |
| ISATAP | fixed | `addresses.isatap_ipv4` | `test_an_isatap_address_embedding_a_prohibited_ipv4_is_refused` |
| `-S`, marshal/exec | fixed | runner argv; `CALL_PHASE_EVENTS` | `test_no_site_code_runs_before_the_limits`, `test_no_new_code_runs_during_the_parse` |
| harness UDP | fixed | `tests/support/network_guard.py` | `test_a_datagram_send_fails_the_test` (fails with the base guard) |
| F8 `Retry-After: 0` | fixed | `classification._retry` | `test_a_429_never_retries_when_the_plan_admits_no_wait` |
| single-file entry points | fixed | bootstrap `readable_files` | `test_a_single_file_entry_point_may_read_its_own_module` |
| darwin `KNOWN_UNENFORCED`, ADR §7 | replaced by the `ENFORCING_PLATFORMS` allowlist | `runner.ENFORCING_PLATFORMS` | `test_the_report_claims_only_what_was_read_back_probed_and_known` |
| docstring overclaims | corrected in every touched module (runner, bootstrap, archives, connection, resolution, redirects, plans, budget, classification, addresses) | — | — |
| EgressPlan `object.__setattr__`, `SubrequestLog` mutability | recorded (ADR-148: consumers re-check; no Python-level tamper evidence) | — | — |

### Base-failure proof
`git archive 04342170` into a scratch copy, with this branch's `tests/` tree laid over it
(`engine.__file__` inside the copy). Two proof-only shims let the old code collect: the support
plan helper tolerates the missing `fixture_activation`, and two archive parameters use the old
`ArchivePolicy(enabled=True, …)` spelling. Result: of the new tests, 104 node ids failed and 9
passed. The 9 that passed are:
- the positive ISATAP control;
- the M28-killing ratio test, because the base checked the honest declared size;
- the Unix-host symlink parameter, because the base handled host 3;
- the three link-creation shapes the base's first-argument check already refused;
- the activation scan, because no activation exists at the base;
- the reordered `cf-mitigated` case, which was rerun in the audit's order and then failed;
- the datagram control, which was rerun with the base guard and then failed.

Failures are assertion failures or missing-API errors (`sealed`, `_seal`, `RedirectChain`,
`_clock`, `removed`, `process_count`).

Three tests were added after that run and each fails at the base:
- the link-directory positive control (Rejected at the base);
- the understated-size streaming bound (`corrupt_archive` at the base, not `member_too_large`);
- the report unit test (4 node ids; the base `_report` has no probes argument).

Correction to the record: the datagram control's base run sent one real UDP datagram to
192.0.2.1:53 (TEST-NET-1), because the base guard does not intercept `sendto`. The test now
uses loopback (127.0.0.1:9), so a regressed guard sends nowhere real.

### Mutants (43, on `git archive` copies; each runs `tests/engine/egress tests/engine/parser_sandbox`)
43/43 were killed. They cover every must-fix item, as listed in the PR body. The review's M28
and M29 were re-expressed on the rewritten archive code, because their old anchors no longer
exist, and both are killed. N10b (the process limit claimed without the probe) survived the
macOS run until the report unit test was added; it was rerun and killed.

### Verification
- Targeted tests:
  `pytest tests/engine/egress tests/engine/parser_sandbox tests/engine/security tests/architecture docs/engineering/review/test_check_review.py`
  gave **1697 passed, 1 skipped** (the Linux-only memory probe). Of these, egress and the parser
  sandbox gave 594 passed and 1 skipped (the base had 478 and 1); the PostgreSQL harness ran
  through Docker.
- `make lint`: exit 0.
- The full `make test` was not run locally (shared disk). CI carries it.

## Repair round 2 (2026-12-23T06:23:55Z)

Worker: fresh build worker, branch `sec01-fix2` from 7930ef51, checkout
`/Users/stevenvitali/Enargeia-wt/sec01`. Input: the re-review of repair round 1 (verdict CHANGES
REQUIRED: M1 and M2 MAJOR; m1–m4 MINOR; n1–n8), with its probes reused. The decision record is
ADR-149; ADR-147 and ADR-148 are unchanged. Deferrals were read in full. D-SEC01-1 and D-SEC01-2
gain dated notes. No row is opened or closed: nothing new is deferred beyond the OS sandbox
D-SEC01-1 already owns.

### Findings → disposition
| finding | disposition | code | test (fails at 7930ef51) |
|---|---|---|---|
| M1 subclass paths | fixed: exact `str`/`bytes` (exact `int` fd where allowed; `os.PathLike` via `os.fspath` to an exact type); wrappers pass the converted value; `bytes` decoded directly | `bootstrap.main` `exact`, `absolute`, `check_open`, `check_path_event`, `guarded`, `scratch_only` | `test_a_path_argument_that_is_not_exactly_text_is_refused` (write, read, bytes read, list, bytes list, rename, bytes rename, stat, symlink target; the `PathLike` case is a control that passes at the base) |
| M2 stdlib allowlist | fixed: strict `STDLIB_IMPORTS`; `_imp` factories wrapped (name, and the extension file's place); `posix` aliases, `statvfs`, `pathconf` wrapped; `sqlite3.`, `mmap.`, interpreter events denied | `bootstrap.STDLIB_IMPORTS`, `MODULE_FACTORIES`, `from_spec`/`from_file`/`from_name` | `test_unaudited_standard_library_primitives_are_refused` (sqlite3, readline, `_dbm`, posix.mkfifo, posix.mknod, posix.stat, statvfs, pathconf, `_imp.create_builtin`, `_imp.create_dynamic`, extension from scratch, rebound globals and builtins, meta-path finder removed; `dbm` passes at the base, which denied it), `test_a_shared_memory_object_cannot_be_created` (teardown error at the base: the object was left and then removed), `test_the_allowlist_admits_no_known_unaudited_module` |
| found while fixing M2: `import __main__` and rebound built-ins | fixed: the hook reads only locals of `main()` | `bootstrap.main` | `rebound-globals-and-builtins` case above |
| m1 silent refusal | fixed: fixed-format marker first, exit in `finally`, catch-all around every check, unparseable report line is a refusal | `bootstrap.refuse`, `hook`; `runner._records`, `_outcome` | `test_a_refusal_ends_the_child_even_when_its_record_cannot_be_built` (raising `__str__` path and module name, broken encoder, unjudgeable event), `test_a_report_line_that_cannot_be_parsed_is_a_refusal` |
| m2 ZIP64 locator | fixed: followed as `zipfile` does, record right before it, end record must agree, `start_dir` and header offsets compared | `archives._central_directory`, `_inspect_zip` | `test_a_zip64_locator_hidden_in_a_comment_is_followed_as_zipfile_follows_it`, `test_a_directory_flood_behind_a_hidden_locator_never_reaches_zipfile`, `test_an_end_record_naming_another_directory_than_its_zip64_record_is_refused`, `test_zipfile_must_have_parsed_the_directory_the_guard_walked` |
| m3 redirect chain | fixed: the chain holds the original headers and origin; once crossed, only the allowlist; the stateless decision forwards only the allowlist after hop 1 | `redirects.RedirectChain`, `_decide`; `connection.same_origin_headers` | `test_credentials_never_come_back_once_a_chain_has_left_the_origin` (the cdn-to-cdn shape), `test_a_chain_that_returns_to_the_origin_does_not_restore_credentials`, `test_a_chain_on_the_original_origin_keeps_its_headers_but_host`, `test_a_later_hop_decided_without_its_chain_forwards_only_allowlisted_headers` |
| m4 test gaps | tests added; the completion record now carries a per-run token | `runner._run` (token pipe), `_outcome` | N4: `test_completion_needs_the_bootstrap_record_with_the_runs_token` (forged record fails at the base; the early exit is the N4 killer and passes there); N10: `test_a_member_the_directory_never_lists_is_never_passed_on`; N11: `test_a_local_header_name_must_equal_the_central_name` (both mutant killers; they pass at the base) |
| n1 seal by content | fixed: identity-keyed registry, fields compared by identity | `resolution.PinnedPeer.sealed`, `_seal` | `test_no_copy_of_a_sealed_peer_is_sealed`, `test_a_field_replaced_by_an_equal_looking_object_unseals_the_peer` |
| n2 activation scan | stated in ADR-149 §10 and on D-SEC01-2 (c) | — | — |
| n3 C1 controls and separators | fixed (both header paths) | `connection._safe_value` | `test_no_hop_forwards_a_value_with_a_control_or_separator` |
| n4 lazy import | documented as a DISC04 duty | — | `test_the_shipped_parsers_still_run_under_the_allowlist` (positive control) |
| n5 output ceiling | fixed: `OUTPUT_CEILING` = parser memory bound | `runner._SANDBOX_CEILINGS`, `SandboxLimits.effective` | `test_the_output_bound_has_a_ceiling` |
| n6 TLS handshake bound | fixed: socket timeout = connect bound before the wrap | `connection.open_connection` | `test_the_tls_handshake_is_bounded_by_the_connect_bound`, `test_a_socket_that_cannot_take_a_handshake_timeout_is_refused` |
| n7 relative `Location` | documented and tested (refused, never resolved); the other n7 residue is noted on D-SEC01-2 | `redirects` docstring | `test_a_relative_location_is_refused_never_resolved` (passes at the base: documents behaviour) |
| n8 records | the UDP incident is recorded in ADR-149 and the PR body; the counts below are this round's | — | — |
| claims | rewritten: ADR-149 corrects ADR-148 §1, §2, §6 and §9; `FIXTURE_CONTROLS` says what each control judges; `FIXTURE_BYPASSES` lists the bypass classes; the bootstrap, runner and package docstrings agree | `runner.FIXTURE_CONTROLS`, `FIXTURE_BYPASSES` | `test_the_report_states_what_the_controls_judge_and_what_they_do_not` |

### Base-failure proof
- **Setup.** `git archive 7930ef51 engine tests pyproject.toml uv.lock docs/build/planning/v09/packets`
  was extracted to a scratch copy. This branch's changed and new test files were laid over it:
  the four test modules, `tests/engine/parser_sandbox/support.py`, `tests/support/egress.py`,
  `tests/support/sandbox_entrypoints.py` and `tests/support/sandbox_imports/`. Then
  `engine.__file__` was confirmed to be inside the copy.
- **Run.** `test_dial_time_checks.py`, `test_redirect_chain.py`,
  `test_archive_directory_agreement.py` and `test_sandbox_exact_controls.py`.
- **Result.** 54 failed, 1 error, 27 passed.
  - The error is the shared-memory teardown: the base left the object, and the fixture removed
    it.
  - The failures are behavioural: `Completed(...)` where a refusal is due, archives inspected
    through the other directory, credentials forwarded, `sealed` true for copies and no
    handshake timeout. Three are missing-API errors: `same_origin_headers`, `OUTPUT_CEILING`
    and `FIXTURE_BYPASSES`.
- **The 27 that pass** are all expected:
  - pre-existing tests in the same modules;
  - the positive controls (`PathLike` in scratch, an honest ZIP64 archive, the shipped
    parsers);
  - the `PathLike`-outside control;
  - the `dbm` case, which the base also denied;
  - the three mutant-killer tests (early exit, orphan local member, local-name mismatch);
  - the relative-`Location` documentation test.

### Mutants (35, on a `git archive HEAD` copy; each runs `tests/engine/egress tests/engine/parser_sandbox`)
33 of 35 are killed. Every fix has at least one killed mutant:
- **M1:** R2-01 (subclasses accepted).
- **M2:**
  - R2-04 (whole-stdlib allowlist);
  - R2-05, R2-05b and R2-05c (`posix` aliases and `statvfs`/`pathconf` unwrapped);
  - R2-06 (`_imp` unwrapped);
  - R2-07 and R2-07b (globals and built-ins read by name);
  - R2-08 (extension origin unchecked).
- **m1:** R2-09 (no marker), R2-10 (no `finally`), R2-11 (unparseable lines ignored) and R2-12
  (no catch-all; killed after the unjudgeable-event test was added).
- **Token:** R2-13.
- **m4:** N4, N10 and N11.
- **m2:** R2-14 to R2-18.
- **m3:** R2-19 to R2-22.
- **Nits:** R2-23 and R2-24 (n3), R2-25 (n6), R2-26 and R2-27 (n1), R2-28 (n5).
- **Double mutant:** R2-02+12 is killed.

The two survivors are defence in depth with no reachable path:
- R2-02, the symlink target's type check alone. The hook's catch-all refuses the same shape,
  because decoding a subclass raises.
- R2-08b, the `sqlite3.*`, `mmap.*` and interpreter events. Their modules are off the
  allowlist, and the `_imp` factories are wrapped.

### Network and held data
- No real network. Every egress test ran under `forbid_network`. The sandbox entry points open
  no socket, at this head or at the base. The only sockets were `socketpair` doubles.
- No held data was read. The "outside" directories are synthetic (`tmp_path`, and the scratch
  dir for the outcome print). The one shared-memory object the base run made was removed by the
  test's own teardown.

### Verification
- `pytest tests/engine/egress tests/engine/parser_sandbox`: **660 passed, 1 skipped** (the
  Linux-only memory probe). Round 1 had 597 passed and 1 skipped.
- `pytest -m "not pg" tests/engine/security tests/architecture docs/engineering/review/test_check_review.py`:
  **1100 passed**.
- `make lint`: exit 0.
- `uv run mypy --platform linux`: no issues in 288 files.
- `uv run mypy --platform linux tools tests/support`: no issues in 42 files.
- The full `make test` was not run locally (shared disk). CI carries it.
