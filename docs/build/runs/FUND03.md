# Run ledger — FUND03 Scoped identity, browser security and privilege isolation

- **Spec:** `docs/tickets/109_FUND03__scoped-identity-browser-security-and-privilege-isolation.md`
- **Base:** `stevenvitali/enargeia-v09-fund02` @ `63290cbc8e88b975f14eaecca606e129b088faa3`
- **Branch:** `stevenvitali/enargeia-v09-fund03`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-16T21:34:44Z
- **Closed:** 2026-11-16T22:35:36Z
- **ci:** pass #7@5d4e368 (check 43971000769) · stack: #6 #5 #4 #3 pass — ci-boundary.sh --pr 7 --stack on the records head (the first code head 527188e failed only the tree validator: stale ADR index, regenerated in 5d4e368)

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01).
- The later-activation and commercial skeleton rows are not unblocked by this ticket.
- D-FUND01.1-1, D-FUND01.2-1 and D-FUND02.1-1 (kind P, HUMAN-H101) stay OPEN: H101 is PENDING.
  This ticket resolves the F-001 residual that D-FUND01.1-1 names (PUBLIC type USAGE), but only on
  databases where `apply_isolation` ran. The rows' runtime/verifier duty is unchanged.
- D-FUND02.1-2 (`check_page_tokens`) does not block FUND03, which writes no `page_result`.
- D-FUND02-1/2 are not touched; FUND03 computes no D201/D202 digest.
- D-FUND01.1-2 is verified but OPEN (F-005). `date -u +%F` at closeout is 2026-11-16, so it stays OPEN.

## Requirements

Sole owner of REQ-SEC-0001 and REQ-SEC-0002 (`requirements-owner.json`: G3 "Spec requirements
emitted"; original layers engineered, fixture-verified, staging-verified, live-executed; gates
G-RUNTIME and G-NATIVE; "all legs unperformed" before this run). Mandatory inputs read in full:
packet `contracts.json` (19 roots, decoded: G3 design schema, permission catalog, role
permissions/qualifiers, endpoint permissions, lifecycle, semantic invariants, proposed limits, 34
threat cases, deferred contracts; J1 effective security schema, permission extension, seams,
typed projections; E201 semantic guards and authoring-kind permissions; both requirement
definitions), `prose.md` (G3 §§2-8 and `browser-security.md`) and `requirements-owner.json`.
SHA-256: contracts `3dbb08bc…b67a`, prose `3824ad95…81e8`, requirements-owner `db6bdc16…e331`.

## Acceptance criteria

| AC | required layer | achieved layer | status |
|---|---|---|---|
| AC1 every read/replay/page/effect checks current actor/realm/tenant/generation/permission; unavailable guard denies until OPS01 | engineered + fixture | fixture-verified | met (engineered/fixture); runtime legs D-FUND03-1 |
| AC2 single-use mailbox/recovery proof bound to principal/mailbox, expiry/revocation, no URL secrets | engineered + fixture | fixture-verified | met; MFA/recovery-code mechanism D-FUND03-3 |
| AC3 session/CSRF/Origin/Referer/Sec-Fetch-Site rules, mixed-auth rejection, safe methods never mutate | engineered + fixture | fixture-verified (Django test client) | met at the transport layer; real browser/proxy probes D-FUND03-1; session binding at mount D-FUND03-2 |
| AC4 separate service credentials/egress/private metadata; sandbox blocks network/native SQL | engineered + fixture | fixture-verified (credentials, DB roles/CONNECT on real PG); egress/OS sandbox declared only | met for credentials/DB; egress/OS sandbox D-FUND03-1 |
| AC-DISABLED | fixture | fixture-verified | met: library/test/migration entrypoints only |
| AC-LAYERS | agentic | agentic | met: staging/live legs D-FUND03-1/3; writer path D-FUND03-4; durable store D-FUND03-2 |
| Universal phase-gate AC | agentic | agentic | met (this ledger, ADR-008, rows, BUILD_INDEX, LEDGER) |

## Plan

1. `catalog`: exact G3 + J1 + E201 values, checked against the pinned packet.
2. `context`: an authenticator-minted SecurityContext with the J1 schema rules.
3. `authorization`: a pure ReleaseCheck/NoticeReleaseCheck over current state and the OPS01 witness (shipped: always unavailable).
4. `identity`: an in-process authority for signup/verification, sessions, API keys, account actions, reset, compromise recovery and email change.
5. `passwords` (Django hashers), `opaque` (256-bit secrets, HMAC verifiers).
6. `browser`: route table, transport proof, Django middleware, headers, settings.
7. `services`: per-function credentials, capability envelopes, support grants, agent tools.
8. `isolation`: administrator role statements, `apply_isolation`/`verify_isolation`, `tenant_transaction`.

## Test matrix

| boundary | positive control | negatives (tests) |
|---|---|---|
| catalog fidelity | packet equality | `test_catalog.py` (permissions, roles, ops, purposes, lifecycles, limits, E201, refused transitions) |
| ReleaseCheck | own-tenant read | `test_authorization.py`: witness-default deny, other-tenant = absent 404, entitlement/policy/lineage/retention/chunk, revocation at gate, stale generation, relabelling, correction authority ×10, step-up, API delegation, scope/role, forged/copied contexts, notice check |
| identity/credentials | signup → verify → login | `test_identity.py`: single-use + 8-way concurrent verification, expiry/purpose, replay binding, pre-claim/squat, uniform login failure + throttle + window expiry, idle/absolute expiry, reauth rotation/throttle, API key scopes/expiry/digest-only/kind separation, rotation overlap/emergency/revival, account actions conflict/idempotency/actor binding/unsupported, password change, suspension, 6-way concurrent reset, superseded codes, send throttle, compromise recovery (no lockout, no existence leak, digest proof), email change, realm separation, production PBKDF2 + policy |
| browser transport | same-origin token flows | `test_browser.py`: origin/referer parsers, route table, transport matrix, HTML GET, safe JSON (token+origin / referer+fetch metadata), unsafe JSON/form, session-bound token, 405/HEAD/OPTIONS/404, API key + mixed auth, headers on every response incl. errors, cookie/settings, escaping, ASCII hosts, error headers |
| services | each function's own credential | `test_services.py`: no identity substitution, rotation, capability envelopes, support grants, agent tool allowlist |
| DB isolation (PG 18.6) | isolated install verifies | `test_isolation_pg.py`: F-001 PUBLIC type USAGE, attributes/CONNECT/TEMP, no-DB functions cannot connect (real login), gateway escalation/storage/temp/schema/SET ROLE/SESSION AUTHORIZATION denials, spoofed GUC, unsafe-role refusals (BYPASSRLS, pg_read_all_data, INHERIT, search_path, cluster-wide setting, superuser, non-owner, J1-only), re-apply refused, drift reported, pooled A→B, abort → anonymous, stale SET discarded, denied decision refused |
| threat-case map | — | `test_threat_coverage.py`: all 34 G3-SEC ids mapped to tests here or a named owner |

## Progress

- 2026-11-16T21:34:44Z: read AGENTS, SETUP, worker-context, DEFERRALS, manifest global rules and own rows, ledger, ticket, packet (all three files decoded in full), skill; prior installers fund01_2/fund02_1.
- Implemented the modules and tests; first full suite 610 passed. Commit `8cd1f22`.
- Independent review (below), fixes in commits ae4c2d4, c87f643 and 527188e (two rechecks).
- Closeout records, validators, push, PR and CI (below).

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| Deliverable 1 principal/membership/credential generation, verification/recovery, permission primitives | engineered | fixture-verified | met (in-process store) | `identity.py`, `catalog.py`; durable store D-FUND03-2 |
| Deliverable 2 G3 semantics, J1 effective security, then platform/browser/E201 additions; engine credentials do not widen legacy definitions | engineered | fixture-verified | met | J1 scope enum and operation_map; api_key enum unchanged; E201 map exact |
| Deliverable 3 isolation configuration (OPS04 qualifies; ADMIN02 UI) | engineered | fixture-verified | met | `isolation.py`, `services.py`; D-FUND03-1 |
| Test obligation: all G3 threat cases / effective-security adversaries | fixture | fixture-verified for the FUND03-owned boundaries | met + mapped | `test_threat_coverage.py`; other boundaries named owners |
| Test obligation: actual browser/process/role/transport, sandbox/egress staging | staging | none | deferred | D-FUND03-1 |
| F-001 PUBLIC USAGE on types/domains | engineered | fixture-verified | resolved on isolated DBs | `apply_isolation`, `test_public_type_usage_is_revoked_f001` |
| F-003 / F-007 writer-only shared path; engine_p2 RLS | — | — | deferred (canonical) | D-FUND03-4; fail closed; no runtime privileges on engine_p2 |
| Out of scope: SEM/DATA/RES, second writer/registry/evaluator | — | — | met (not done) | library only |
| Cross-cutting invariants 2, 4, 7, 8 | — | — | met for this scope | single authority; disabled surfaces; no authority granted; layers stated |
| Universal: green, tests fail if removed, deferrals, ADRs, BUILD_INDEX/LEDGER, operating clauses | agentic | agentic | met | this ledger; ADR-008; D-FUND03-1..4 |

## Evidence log

- Local: `make lint` clean; `make test` 622 passed on PostgreSQL 18.6 (postgis/postgis:18-3.6
  digest 4a43e3c3…). This is locally green only.
- New dependency: Django 5.2.19 (canonical candidate pin), plus its dependencies asgiref 3.13.0
  and sqlparse 0.6.1, locked in `uv.lock`; ADR-008.
- Independent review: Claude Code subagent, model Claude Opus 5.5 (`opus`), effort high as
  dispatched, fresh context. It was given the ticket, packet, sources and diff, but not the
  implementer's conclusions. Security focus, with confirmed PoCs against `8cd1f22`.
  - **Major:**
    1. request_key replay leaked another principal's result.
    2. A signup could be pre-claimed or squatted (password set before mailbox proof).
    3. A bogus compromise-recovery attempt suspended any account.
    4. Step-up password checks were unthrottled.
    5. An API key could list all credentials.
    6. A copied or altered context was trusted for scopes and reauthentication.
  - **Minor:**
    - Rotation could revive a revoked key, and emergency revocation skipped the generation advance.
    - issue_key recorded a no-op commit.
    - Replay was not bound to the committing credential.
    - tenant_transaction accepted any context.
    - A Referer with a comma was rejected.
    - Error responses lacked headers.
    - The login rotation test proved little.
    - Routes matched `path` instead of `path_info`.
    - Hashing happened under the lock.
    - The notice/support checks accepted unauthenticated principals.
    - AC4 was overclaimed (tool denylist).
    - Cluster-wide role settings were ignored.
    - The pool test's role was not labelled.
    - The commit lacked its rows and ADR.
  - **Nits:**
    - IDNA lookalike hosts were accepted.
    - A localhost-prefix origin was accepted.
    - The duplicate-header docstring overclaimed.
    - ETag was not stripped.
    - settings_problems checked inert settings.
  - All were fixed with regression tests, except the items recorded as owed: Django-session
    binding and route resolve checks (ADMIN01A, D-FUND03-2), support-grant store (ADMIN02),
    other cluster databases and incremental re-apply for later migrations (ADR-008), and the
    gateway-role pool variant (D-FUND03-1).
  - Recheck 1 (ae4c2d4):
    - Most of the original findings were resolved.
    - New N1 (major regression): concurrent guesses bypassed the throttle, because the hash had
      moved outside the lock.
    - New N2-N4 (minor): hashing ran before the code check; a coalesced duplicate Referer was
      accepted; recovery attempts left unbounded records.
    - N5 (nit): stale documentation.
    - Partly resolved: #6 (forged expiry), #10 (Decision forgery and staleness), #16 (a replaced
      ServicePrincipal kept its seal).
    - All of these were fixed in c87f643: attempts are reserved before hashing; non-init seals on
      contexts, decisions and service principals; expiry, idle and authentication-time
      comparison; a 5 s decision TTL.
  - Recheck 2 (c87f643): every item resolved. One new minor (an unminted context could reach the
    action replay; rotation looked up the key before step-up) was fixed in 527188e, with a test.
- Context (estimates, not measurements): worker peak ≈ 290k tokens (one long fresh context, not compacted). Reviewer ≈ 216k
  harness-reported for the first pass (self-estimated peak ≈ 120k); rechecks ≈ 255k/268k cumulative harness-reported (self-estimated peak ≈ 150k).

## Evidence report

The PR body `docs/build/pr/FUND03.md` is the evidence report.
- **PR:** https://github.com/SteveVitali/Enargeia/pull/7 (stacked on #6; not merged, mergePolicy OPERATOR).
- **Layers:** every AC reached fixture-verified at most. No runtime, browser, human, provider,
  public or commercial evidence is claimed. Owed: D-FUND03-1 (P), D-FUND03-2 (H), D-FUND03-3 (P),
  D-FUND03-4 (D).
- **Operator questions relied on:**
  - `apply_isolation` relies on the transactional reading of "rollback" (ADR-003/005, pending).
    If the operator rules for a post-commit uninstall, a revert step is owed (ADR-008).
  - The D201 SourceRecordHandleV2 schema_catalog question is not relied on.
