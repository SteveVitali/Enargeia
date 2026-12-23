# SEC01 — Fetch egress guard, archive bounds and parser sandbox

- **Sequence:** 124a · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND02, FUND03, DISC02 (chain position; deliverable 13 audits landed DISC01A/DISC01B/DISC02 code)
- **Run:** `implement-spec spec=docs/tickets/124a_SEC01__fetch-egress-guard-archive-bounds-and-parser-sandbox.md`
- **Gate status:** none for authorized isolated engineered/fixture work. Authority: operator decision B13 in `docs/build/LEDGER.md` GATE DECISIONS (verbatim); actual egress, sandbox and runtime evidence keeps its scheduled gates (HUMAN-H101, OPS04)
- **Live stage:** offline-only. No real DNS lookup, socket connection or source fetch. Tests use injected resolvers and dialers and in-process fixtures only.
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; plan-method estimate 114,163 (44.6% of 256k; exception band, just below the 115,200 screen); about 2,000 changed lines excluding fixtures. Final context profile `docs/build/planning/v09/context-profiles/SEC01.json` and actual preflight govern, not changed-line count.

> Run-time insert (decompose-spec mode=extend, scoped). Inserted 2026-11-17 under Round 1 (operator decision B13, finding F-012); see the manifest `## Plan extensions` and `## Decomposition decisions` entries for this file.

## Goal
Implement, once, the G3 §6 fetch, archive and parser controls that no ticket owned (F-012), as a library that DISC03A, DISC03B and DISC04 must use. Three parts, each fail-closed and fixture-proved against threat cases G3-SEC-01..09:
- a fetch egress guard: request building and URL checks against an immutable admitted plan; resolver answers and the actual peer validated and pinned; redirects, subrequests, budgets and denial classified;
- archive entry, path, depth and expansion bounds, with archives disabled by default;
- a parser and renderer sandbox contract: no network, no secrets, CPU/memory/time/output/scratch limits; XML entities, DTDs, macros, active content and external resolution refused.

OPS04 qualifies the same code at runtime. This ticket claims only the engineered and fixture layers.

## Load (read these — do not re-read others)
- Authority: `docs/build/LEDGER.md` GATE DECISIONS B13 and OPEN FINDINGS F-012; `docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md` ("Plan changes").
- Spec:
  - `docs/2_canonical_design_spec_v0.9.1.md` line 265 (the parser/renderer, archive and browser-egress paragraph) and line 404 (collector and parser credentials);
  - G3 §6 "Fetch, parser and agent contracts" in `docs/build/planning/v09/packets/FUND03/prose.md` lines 100–112 (Fetch, Budgets, Parser, Archive extension; the Agents paragraph is not in scope);
  - the G3 §2 threat-boundary row on line 17;
  - the acquisition-protocol paragraph (§7, "Connector families share the F2 interface", and §7.2 checkpoint fields) in `docs/build/planning/v09/packets/DISC03B/owner-sections.md`, for the retry, budget and counter seam.
- G3 contract `docs/design/G3_artifacts/P01_contract.json`: `/threat_cases` entries `G3-SEC-01` … `G3-SEC-09` only; `/proposed_limits`; `/role_qualifiers` (`all`).
- Consumer seams: the parser/renderer paragraph in `docs/build/planning/v09/packets/DISC04/owner-sections.md` (search "Parsers/renderers run with no network"); the "Connector planner/collector" and "parser" rows of the boundary table in `docs/build/planning/v09/packets/DISC03A/owner-sections.md`.
- Code reused (read, do not duplicate):
  - `engine/foundation/fund03/catalog.py` `Limits`/`LIMITS` (the G3 ceilings);
  - `engine/foundation/fund03/services.py` `Capability`/`CAPABILITIES` (`collector` egress `admitted_source_only`, `parser` egress `none`, sandboxed);
  - `engine/foundation/fund02/cjson.py` `parse` (strict JSON: BOM, invalid UTF-8, duplicate keys, exact numbers);
  - `tests/engine/foundation/fund03/test_threat_coverage.py` and `tests/engine/foundation/fund03/conftest.py` `packet_contracts`.
- Earlier decision: `docs/adr/ADR-008-…` (FUND03 capability envelopes; OS/network sandbox deferred to OPS04).
- Re-read this complete ticket at implement-spec 4.1 (gap closure).

## In scope — deliverables
New package `engine/foundation/sec01/` and tests `tests/engine/foundation/sec01/` (proposed anchors; re-confirm at build time). Library and test entrypoints only. Every limit is the minimum of the caller's admitted value and FUND03 `LIMITS`; a zero or unset admitted value disables the operation. There is no second limits table.

### Fetch egress guard (G3-SEC-01..07)
1. **`EgressPlan`**: immutable, digest-identified, built only by the plan owner (DISC03A/DISC03B) from a qualified stream plan, never from customer, HTML, document or model text. It holds:
   - scheme `https`; one exact canonical ASCII host (lower-case A-label, no trailing dot, no wildcard or suffix match); port 443;
   - server-owned path templates with typed parameters;
   - a redirect allowance (default 0; a future explicit list of at most 3 hops, each with exact scheme, host, port and path);
   - admitted limits: wire, decoded and retained bytes, rows, connect and request seconds, retry count;
   - extra denied networks and hostnames (internal service ranges, metadata names).

   SEC01 defines the type. Constructing it from an admitted plan is DISC03A's seam.
2. **Request and URL checks before any resolution:**
   - `build_request(plan, template, params)` builds the URL from the plan only.
   - `check_url(plan, text)` applies to every redirect `Location` and browser subrequest. It rejects:
     - schemes other than `https` (file, gopher, ftp, data, unix, javascript, …);
     - userinfo and fragments;
     - control characters, whitespace and backslashes;
     - percent-encoded authority, raw IP literals, trailing-dot hosts, and Unicode, IDNA or lookalike hosts not equal to the plan host;
     - non-443 or non-canonical ports;
     - paths outside the templates.

     Parse with two independent parsers (stdlib `urllib.parse.urlsplit` and a strict RFC 3986 grammar) and refuse any component disagreement.
   - A rejected URL makes zero resolver calls and zero dial attempts (counted by the test doubles).
3. **Resolution and peer pinning:** `resolve_and_pin(plan, resolver)`.
   - It uses the injected approved resolver (A and AAAA), once per new connection. It rejects:
     - an empty, error or ambiguous answer set, and the whole set if **any** answer is prohibited;
     - any address that is not `ipaddress.is_global`, or is `is_private`, `is_loopback`, `is_link_local`, `is_multicast`, `is_reserved`, `is_unspecified` or (IPv6 only) `is_site_local`;
     - explicitly, these IPv4 ranges: `0.0.0.0/8`, `10.0.0.0/8`, `100.64.0.0/10`, `127.0.0.0/8`, `169.254.0.0/16`, `172.16.0.0/12`, `192.0.0.0/24`, `192.0.2.0/24`, `192.168.0.0/16`, `198.18.0.0/15`, `198.51.100.0/24`, `203.0.113.0/24`, `192.88.99.0/24` (6to4 relay), `192.52.193.0/24` (AMT), `224.0.0.0/4`, `240.0.0.0/4`;
     - these IPv6 ranges: `::/96` (IPv4-compatible, which includes `::` and `::1`; Python 3.13 reports `::7f00:1` as global), `::ffff:0:0/96` (every mapped address is refused outright), `64:ff9b::/96`, `64:ff9b:1::/48`, `100::/64`, `2001::/32`, `2001:3::/32` (AMT), `2001:20::/28` and `2001:30::/28` (ORCHIDv2), `2001:db8::/32`, `2002::/16`, `fc00::/7`, `fe80::/10`, `fec0::/10`, `ff00::/8`, `3fff::/20` (documentation);
     - the plan's own denied networks.
   - It returns a `PinnedPeer` (original host, validated address, port). Retries on the same connection reuse it; a new connection re-resolves and revalidates. There is never a second unchecked lookup.
   - A source host that resolves to a prohibited address is reported as `quarantine`, never allowlisted.
   - Tests include `::127.0.0.1`, `::169.254.169.254`, `::ffff:10.0.0.1`, `64:ff9b::a9fe:a9fe`, `2002:7f00:1::`, `2001:0:7f00:1::`, `192.88.99.1`, `100.64.0.1`, a mixed public/private answer set, and an empty or error answer.
4. **Connection:** `open_connection(pinned, dialer, tls)`.
   - It dials only the pinned address through the injected dialer, with the connect bound ≤ min(plan, 10 s) passed as the dial timeout.
   - It verifies after connecting that the socket peer equals the pinned address.
   - TLS uses `server_hostname` = original host, `CERT_REQUIRED`, `check_hostname`, minimum TLS 1.2, and no downgrade.
   - It never reads proxy environment variables or installs a proxy handler: a test sets `HTTP(S)_PROXY`/`ALL_PROXY` and shows no effect.
   - Requests ask for `Accept-Encoding: identity` unless the plan admits an encoding that SEC01 can measure both before and after decoding.
5. **Redirects and subrequests:**
   - `redirect_decision(plan, response, hop)` never follows a redirect automatically. Hop 1 is rejected at the default allowance of 0. An admitted hop is re-checked through `check_url` and `resolve_and_pin`. `Authorization` and `Cookie` are never forwarded across origins, and TLS is never downgraded.
   - `authorize_subrequest(plan, url)` applies the same checks to each browser or renderer subrequest. A denied subrequest marks the result partial and is never silently skipped.
6. **Streaming budget:** `read_bounded(chunks, content_encoding, limits, clock)`.
   - It counts wire bytes and decoded bytes incrementally (gzip/deflate through `zlib.decompressobj` with `max_length`). It works without `Content-Length` (chunked) and enforces wire ≤ min(plan, 16 MiB), decoded ≤ min(plan, 32 MiB), ratio ≤ 20:1 and the whole-request bound ≤ min(plan, 30 s), using an injected clock. The connect bound belongs to `open_connection`.
   - An exceeded budget yields a `BudgetExceeded` outcome with safe counters and the limit hit. It never returns a truncated body as success and never infers absence.
   - An encoding SEC01 cannot measure is rejected.
7. **Response classification:** `classify_response(plan, status, headers, body_head, retries_left)`.
   - 401, 403, or a login, challenge or captcha body → `stop_act`. There is no retry, and alternate hosts suggested in headers or the body are ignored and recorded.
   - 429 with a valid `Retry-After` → `retry_after(seconds)` only while `retries_left > 0`, and capped by the plan (the G3-SEC-07 positive control). Every other non-2xx/3xx status → `failed` with safe counters. Whether a 5xx is retryable is DISC03B's acquisition policy, not decided here.
   - 3xx goes to `redirect_decision`; 2xx proceeds.

   Retry and budget accounting stay with DISC03B/OPS02. SEC01 returns the bounded decision only.

   G3 §6 limits that SEC01 does not enforce, each with its named owner (D-SEC01-2 legs):
   - rows per selected JSON page (`json_page_rows`) and retained-byte ceilings: DISC03B, from the admitted plan;
   - "unexpected fields outside the actual selected projection": the native parser/projection owner, DISC03B and DISC04.

   SEC01 exposes the effective limits through `EgressPlan` so that no second limits table appears.

### Formats, parser sandbox and archives (G3-SEC-08, G3-SEC-09)
8. **Format admission:** `admit_format(plan_formats, media_type, head_bytes)`.
   - It uses a per-plan allowlist, initially strict JSON only. Magic and declared-media mismatches are rejected, for example: ZIP, PDF, OLE or OOXML magic labelled JSON; gzip inside identity; HTML labelled JSON. Formats with active content, macros or embedded scripts (Office, PDF, HTML) are unsupported and rejected.
   - `bounded_json(data, limits)` pre-scans structure (depth ≤ 32, string ≤ 64 KiB, body ≤ plan) and then applies FUND02 `cjson.parse` semantics. It rejects duplicate keys, invalid UTF-8 and BOM, and preserves leading-zero strings and `null` (the positive control).
   - `hardened_xml(data)` is an expat parser that refuses any DOCTYPE, ENTITY or external-reference declaration. It exists for future activation, is tested now, and is unreachable while XML is not in an admitted plan.
9. **Sandbox runner:** `run_sandboxed(entrypoint, input_bytes, limits)`.
   - It runs the entrypoint in a fresh child process: `sys.executable -I` with an explicit `sys.path`, an empty environment (no secrets), cwd a fresh 0700 scratch directory, and the input as a read-only (0400) file.
   - A small child bootstrap sets the limits itself with `resource.setrlimit` before it imports the entrypoint, so `preexec_fn` is not used, because it is unsafe in threaded parents. The limits are `RLIMIT_CPU`, `RLIMIT_AS` (where the OS enforces it), `RLIMIT_FSIZE` (a per-file bound only), `RLIMIT_NOFILE` and `RLIMIT_CORE=0`, set in a new session. On the wall-clock limit the whole process group is killed, and output reads are capped.
   - The 64 MiB **total** scratch bound is checked by the runner after exit, and any overshoot makes the outcome `limit_exceeded`. It is reported as not OS-enforced during the run.
   - An in-child audit hook refuses socket, DNS, subprocess, `os.system`/`exec*`, `ctypes`, `pickle` loads, writes outside scratch, and imports outside an allowlist. This is an **engineered fixture control, not an isolation boundary**: Python audit hooks are bypassable in-process. The OS boundary is OPS04's (D-SEC01-1).
   - Outcome:
     - `completed(output)` only on exit 0 within every limit;
     - `killed`, `limit_exceeded`, `rejected` or `crashed` return **no output** ("killed jobs cannot publish"), plus quarantine and counters.
     - Only owned scratch files are cleaned.
   - `SandboxReport.enforced` lists the limits the OS actually enforced on this platform. The child reads each limit back with `getrlimit` and reports it, and probe tests exceed CPU, file size and (on Linux) memory to show that the kill happens. For example, memory is enforced on Linux CI; on macOS `RLIMIT_AS` is reported as not enforced, never claimed. A Python-level timeout is never presented as isolation.
10. **Archive bounds:** `inspect_archive(data, policy)`.
    - Archives are disabled by default (`LIMITS.archives_initial is False`), so any archive magic is rejected without extraction.
    - With an explicit test-only enabled policy, the future activation path, which these tests preserve while the capability is off, inspects ZIP while streaming:
      - it rejects nested archives (depth 1), more than 100 members, more than 32 MiB total expanded, members over 8 MiB, and actual decompressed ratio over 20:1, counted while streaming rather than from declared sizes;
      - it rejects absolute paths, parent traversal, backslash paths and drive letters, symlinks, hardlinks and device entries, duplicate normalized paths, encrypted members, and macro or executable members;
      - non-ZIP archive formats are rejected as unsupported.
    - Bounded member streams go to sandbox scratch only, behind a path-containment check. Encrypted or unsupported content stays quarantined and is never silently ignored.

### Coverage and seams
11. **Threat coverage.**
    - Add `tests/engine/foundation/sec01/test_threat_coverage.py`. It maps each of G3-SEC-01..09 (checked against the FUND03 packet `/threat_cases` ids) to the SEC01 test functions that exercise it, and checks that they exist.
    - **SEC01 owns this one update to landed FUND03 test code:** in `tests/engine/foundation/fund03/test_threat_coverage.py`, change the owner strings for G3-SEC-01..09 to `"SEC01 fixture layer; OPS04 runtime (D-SEC01-1)"`. G3-SEC-01 additionally names `"mounted reference half: CAP.2 (D-SEC01-3)"`. Keep each case's FUND03 test tuple unchanged. No other FUND03 edit.
    - G3-SEC-01's mounted-API half (`400 invalid_request` for a submitted reference with a URL field) is a seam to the reference/baseline submission owner. SEC01 proves the collector half: a URL that is not from the plan is no request capability, with zero DNS and zero connections.
12. **Network-free harness.** `tests/engine/foundation/sec01/conftest.py` makes any real `socket.getaddrinfo`, `socket.create_connection` or `socket.socket.connect` to a non-`AF_UNIX` address fail the test. Positive controls use a stub resolver that returns a globally routable, non-reserved address, and a dialer that returns one end of `socket.socketpair()` served by an in-process fake. TLS parameters are asserted through an injected wrapper spy. A real handshake, DNS and namespace egress are D-SEC01-1 (OPS04).
13. **Landed-code audit.** Search DISC01A, DISC01B and DISC02 code for any outbound HTTP or DNS path. If one exists, route it through SEC01 within this ticket, bounded to call-site changes; any semantic change is surfaced as a finding. If none exists, record that in the run ledger.
14. **ADR** at the next free number, `docs/adr/ADR-<n>-sec01-…md`. It records:
    - the deny-range list and the "reject the whole answer set" rule;
    - double-parser refusal, the identity-encoding default and platform-honest limit enforcement;
    - archives disabled by default;
    - the consumer contract (below), and that no new dependency was added (stdlib only; any new package needs its own ADR and a lock update).

    Regenerate `docs/adr/README.md` with `build-memory adr-index`.
15. **DEFERRALS.** Append:
    - **D-SEC01-1, kind P.** Owner: founder/build coordinator with the actual environment owner. Trigger: HUMAN-H101 readout, then OPS04/PROOF04. Withholds staging and live egress/sandbox evidence: a network namespace and egress identity, approved-resolver DNS, real TLS/SNI, proxy behaviour, OS sandbox (unprivileged UID, read-only runtime, no DNS, seccomp or equivalent), actual memory/CPU/wall/scratch enforcement and captured connection attempts for G3-SEC-01..09.
    - **D-SEC01-2, kind H.** Unblocked by DISC03A, DISC03B and DISC04, each closing its leg. Withholds any claim that acquisition or extraction honours G3 §6. DISC03A builds `EgressPlan` from qualified plans. DISC03B performs every fetch, redirect and budget through SEC01 and owns retry accounting. DISC04 runs every parse, render and archive through `run_sandboxed`, `admit_format` and `inspect_archive`.
    - **D-SEC01-3, kind H.** Unblocked by CAP.2 (composed verification), which owns the composed seam unless an earlier chain ticket mounts a reference or baseline submission endpoint and closes it. Withholds G3-SEC-01's `400 invalid_request` for a submitted reference with a URL field.

## Out of scope
- Real network, DNS, source acquisition or any source act (H102). Choosing a source host. Deployment network or OS sandbox configuration (OPS04, H101).
- Building `EgressPlan` from connector or stream qualification (DISC03A). Acquisition runs, checkpoints, retry and budget accounting (DISC03B/OPS02). Document extraction, locators or OCR (DISC04). Agent sandbox and tool policy (G3-SEC-11/12, existing owners). Mounted API error mapping (ADMIN01B / reference owner).
- Activating archives, XML, PDF, Office or HTML formats. That needs separate admission and actual parser proof (G3 §6). New third-party dependencies.

## Acceptance criteria
- [ ] AC1: Every G3-SEC-02 synthetic target (file, gopher, data, userinfo, backslash, encoded authority, lookalike suffix, trailing dot, non-443 port, raw IP, parser disagreement) and every non-plan URL (G3-SEC-01 collector half) is refused before any resolver or dial call. The canonical plan URL with typed parameters is built and accepted. *(deterministic · layer: fixture-verified)*
- [ ] AC2: A redirect is never followed at the default allowance. An admitted future hop is revalidated (URL, DNS, peer) and strips cross-origin credentials. A 200 within the plan proceeds (G3-SEC-03). Each subrequest is checked; a denied one marks the result partial. *(deterministic · layer: fixture-verified)*
- [ ] AC3: Rebinding and IPv6 (G3-SEC-04/05). A changed second answer is never used without revalidation; any prohibited or mixed answer (each listed range, mapped, NAT64, 6to4, Teredo, CGNAT, metadata) rejects the whole set. The connection uses only the pinned peer with the original SNI and certificate checks. A global admitted answer connects in the fixture. *(deterministic · layer: fixture-verified)*
- [ ] AC4: Budgets (G3-SEC-06). Chunked and gzip bodies over the wire, decoded, ratio or time limits stop at the bound with a `BudgetExceeded` outcome and safe counters, never a truncated success. The same format within limits is accepted. *(deterministic · layer: fixture-verified)*
- [ ] AC5: Denial (G3-SEC-07). 401, 403 and challenge bodies stop the act with no retry or alternate host. A budgeted 429 uses only the admitted Retry-After. *(deterministic · layer: fixture-verified)*
- [ ] AC6: Parser isolation (G3-SEC-08). Duplicate keys, deep nesting, oversize strings, invalid UTF-8, entity or DTD XML, and eval or pickle payloads are rejected or quarantined without coercion. The child has no environment secrets. Network, subprocess and write-outside-scratch attempts are refused by the fixture audit-hook control, which is labelled as not an isolation boundary. Limit kills return no output. Strict JSON preserving leading zeros and null succeeds. `SandboxReport.enforced` is derived from read-back limits and probe kills, and is truthful per platform. *(deterministic · layer: fixture-verified)*
- [ ] AC7: Archives (G3-SEC-09). ZIP magic labelled JSON is rejected without extraction while archives are disabled. Under the test-only enabled policy, nested, bomb, `../`, absolute, symlink, duplicate-path, encrypted and macro members are rejected while streaming, and no write escapes scratch. Ordinary JSON is accepted. *(deterministic · layer: fixture-verified)*
- [ ] AC8: The SEC01 threat-coverage map covers exactly G3-SEC-01..09 with existing tests, FUND03's map names SEC01/OPS04 for those cases, and no test performs a real network call. *(deterministic · layer: fixture-verified)*
- [ ] AC-DISABLED: Library and test entrypoints only. No fetch is scheduled, no source is contacted, and no format beyond strict JSON is admitted. *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: Staging and live egress/sandbox evidence for G3-SEC-01..09 stays owed (D-SEC01-1, OPS04, HUMAN-H101). Consumer adoption stays owed (D-SEC01-2), and so does the mounted G3-SEC-01 half (D-SEC01-3). *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

None owned. SEC01 owns threat cases G3-SEC-01..09 at the engineered and fixture layers (B13). It owns no requirement ID and re-binds none.

## Requirement contributions (cite in the PR; not ownership)
- REQ-SEC-0002 (sole owner FUND03): acquisition and parser egress and sandbox separation at the fixture layer. Staging and live layers stay with D-FUND03-1/D-SEC01-1 and OPS04.
- REQ-POL-0008 (sole owner DISC03B): bounded transport limits and challenge/failure classification without host fallback, as a library DISC03B binds to its approved acquisition.

## Cross-cutting invariants
- Apply the manifest's complete Cross-cutting invariants, in particular 7 (no source, processor or runtime authority from code or plans) and 8 (fixture success is not staging or live evidence). Source text stays data, never an instruction to widen tools or permissions (spec line 265).

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Operation ownership
None operational. This is a disabled security library; DISC03A, DISC03B and DISC04 are its sole consumers, and OPS04 qualifies it.

## Final ownership and dispatch record
- Sole operation handlers: none. Owns threat cases G3-SEC-01..09 at the engineered and fixture layers, and the shared types listed in Notes.
- Context record: `docs/build/planning/v09/context-profiles/SEC01.json` (run-time insert profile). Preflight before dispatch.

## Notes
- **Shared decisions owned here, consumed later:** `EgressPlan`, the deny-range list, `read_bounded`'s outcome type, `classify_response`'s decision set, `run_sandboxed`'s outcome and `SandboxReport`, and `inspect_archive`'s policy. DISC03A, DISC03B and DISC04 reference these and do not re-implement them (no second guard). Their contracts predate this insert and carry dated `> Amended 2026-11-17` notes (125, 126, 127, and 141 for OPS04) that bind them to these types; the manifest Plan extension line records the insert.
- **OPS04 seam:** OPS04 qualifies these exact functions in the H101-approved runtime: actual dialer and namespace egress, the approved resolver, TLS, an OS sandbox at least as strict as `run_sandboxed`'s declared limits, and captured attempts. D-SEC01-1 is its row.
- **Ordering:** DISC02 (row 124) lands before SEC01, as B13 placed it, which is why deliverable 13 audits its code.
- **Pre-identified split seam:** if preflight shows overflow, split before running into SEC01A (deliverables 1–7, 12 and the G3-SEC-01..07 part of 11) and SEC01B (8–10 and the G3-SEC-08/09 part of 11), through a reviewed scoped extend.

## Context admission
- Method and measurement deviation are as in the plan (`docs/build/planning/v09/CONTEXT.md`), with byte-proxy tokens (prose bytes/4.0, code/JSON bytes/3.6) because `tiktoken` was not available offline. The worker re-measures at preflight. Profile: `docs/build/planning/v09/context-profiles/SEC01.json`.
- **Plan-method total 114,163** at insert time, made up of fixed 47,377 + companions 14,441 + ticket ×2 13,246 + work reserves 36,500 + reread 1,444 + uncertainty 1,155. The work reserves are the standard 24,500 plus 12,000 for writing about 1,000 lines of new code and about 1,000 lines of tests. This is above the 89,600 target and only about 1,000 below the 115,200 screen; the fixed pool grows with the ledger and DEFERRALS.
- Empirical calibration: landed Opus 5.5 runs peaked at about 1.9–2.9× their plan estimates. Expect about 200k–300k actual. Per B14 this row runs on Devin SWE-2 (256k), where that is at risk. The coordinator should preflight it and, if needed, apply the pre-identified split above before dispatch, never compact.

## 2026-12-23T03:29:12Z — coordinator dispatch note (after DISC02)

PR-Identity: SEC01

**Branch.** Branch stevenvitali/enargeia-v09-sec01 forks from the DISC02 tip (PR #68, 4b181d5d, ready for the operator). Its ancestors DISC01B #67, DISC01A #66, OPS03 #65 and OPS02 #64 are also ready, and none is merged. Its PR targets stevenvitali/enargeia-v09-disc02 while #68 is open, else the next open ancestor or main.

**Paths.** The header's `base_branch: current checkout` is historical. The proposed anchors are superseded: `engine/foundation/sec01/` and `tests/engine/foundation/sec01/`. Name new code by responsibility, never by ticket (docs/engineering/architecture.md and conventions.md). For example, use one package for the fetch guard, archive bounds and parser sandbox, or a small set of them. In the same change, add its layer to the dependency-rules table, the module map and the review checker.

**Renamed references.** Read the Load list through the dated CODEORG notes in AGENTS.md:
- `fund03/catalog.py` `Limits`/`LIMITS` is now `engine.security.limits`;
- `fund03/services.py` `Capability`/`CAPABILITIES` is now `engine.security.service_credentials`;
- `fund02/cjson.py` `parse` is now `engine.codec` (`canonical_json`);
- FUND03's `test_threat_coverage.py` is now `tests/engine/security/test_threat_coverage.py`, and its `packet_contracts` fixture is in `tests/engine/security/conftest.py`/`support.py`.

ADRs start at ADR-147.

**Interfaces to consume, never duplicate:** `engine.codec` (the one strict JSON parser), `engine.security` (limits and capability envelopes) and `engine.control`.

**Deliverable 13, the landed-code audit.** It covers DISC01A (`engine.source_catalog`, `engine.review_decisions`), DISC01B (`engine.admission`) and DISC02 (`engine.discovery`, `engine.workbench.discovery`). DISC02's `MetadataSource` is a fixture seam with no network (D-DISC02-4). Its guard obligation is D-DISC02-4: no networked `MetadataSource` may be connected before this guard exists, and the guard must refuse non-public hosts. Note that row with what SEC01 provides, and with what a networked `MetadataSource` must still call. Do not connect one.

**DEFERRALS.** Read DEFERRALS in full, as the common brief requires. Close or note every row naming SEC01, egress, the fetch guard, archives, the parser sandbox or G3-SEC-01..09.

**Scope and isolation:**
- **Grants** follow F-018, which is still open (D-OPS02-1): add no grant, role or policy.
- **Offline only:** no real DNS, socket or source fetch (the ticket's network-free harness), no paid call, and no new third-party dependency.
- **Tests:** pass explicit test paths to pytest, never shell globs. Disk is shared, and other sessions stop their runs below 12 GB free. Run targeted test files locally, and do not run the full `make test`: CI on the pushed head carries the full suite. Check `df -g /` before any PostgreSQL run.
- **Context:** the plan estimate is about 114k, and landed runs took about 2-3 times their estimate. Keep reads selective.
- **CI** has a 60-minute job limit (ADR-129). Recent runs took 20-40 minutes.
