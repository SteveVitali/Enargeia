## FUND03 — Scoped identity, browser security and privilege isolation

Implements `docs/tickets/109_FUND03__scoped-identity-browser-security-and-privilege-isolation.md`
(packet `docs/build/planning/v09/packets/FUND03/`). Stacks on #6 (FUND02).

**Requirement ids:** REQ-SEC-0001, REQ-SEC-0002 (sole owner FUND03).

### Summary
`engine/foundation/fund03/` is the sole current implementation of the G3 security primitives,
with the J1 effective-security and E201 additions. It provides library, test and migration
entrypoints only: nothing is mounted, sent, written to the J1 tables or made operational.

- **`catalog`**
  - The exact closed catalog: 27 G3 plus 3 J1 permissions.
  - Role allowlists, and a separate operator publication registry.
  - The operation → permission/purpose/credential-kind/step-up map (22 operations).
  - Lifecycles, proposed limits and the E201 authoring-kind permissions.
  - Everything is checked against the SHA-256-pinned packet.
- **`context` / `authorization`**
  - Only the authenticator mints a `SecurityContext`. Constructed or copied contexts are refused.
  - The ReleaseCheck compares every claim in the context with current authoritative state:
    principal, membership and credential state; generations; tenant (other-tenant and absent
    objects both give the same 404); scopes and role; reauthentication; delegation; expiry and
    idle deadline.
  - It also enforces the closed purpose mapping (relabelling is refused), the exact
    CorrectionAuthority lane, policy/lineage/retention and the 64 KiB chunk bound.
  - The shipped current-control witness `UNAVAILABLE_UNTIL_OPS01` denies everything (AC1).
  - NoticeReleaseCheck needs an authenticated billing_notice_worker.
- **`identity.IdentityAuthority`** (in-process restricted store, digest-only secrets)
  - **Signup:** the password is set only when the mailbox code is redeemed, so a signup cannot be
    pre-claimed. Codes are 43-character, single-use, purpose-, principal-, mailbox- and
    generation-bound, with expiry, and are safe under concurrency. Replays are bound to the same
    code and request key.
  - **Login and sessions:** uniform login failures. Failure throttles reserve each attempt before
    hashing, so concurrent guesses cannot exceed the limit. Sessions have idle and absolute
    expiry; reauthentication rotates the session.
  - **API keys:** scoped and revealed once, capped at 90 days and kept within the current
    membership. Rotation overlap is at most 24h; emergency revocation is immediate.
  - **Account actions:** committed against expected generations. Generations strictly advance,
    affected credentials are revoked and survivors are re-bound.
  - **Recovery:** password reset revokes sessions and never logs in. Compromise recovery never
    accepts mailbox-only proof, and a failed attempt changes no account state. Email change
    requires proof of the new mailbox.
- **`passwords`:** Django's maintained hashers and validators (15-128 characters, common-password
  list).
- **`browser`**
  - A fixed route+method table classifies requests (HTML GET, safe JSON, unsafe JSON, form POST,
    API key).
  - Strict Origin/Referer/Sec-Fetch-Site rules, with Django's session-bound CSRF token check
    applied to safe JSON GETs too.
  - Mixed session + API-key authentication is rejected. 405/HEAD/OPTIONS handling.
  - Every response gets `no-store, private`, the exact CSP with a per-response nonce, nosniff,
    `Referrer-Policy: same-origin`, and has CORS/ETag headers removed.
  - `BrowserSecurityMiddleware` and `DJANGO_SECURITY_SETTINGS` (`__Host-` session cookie).
- **`services`:** one credential per service function (no identity substitution), declared
  egress/database/secret envelopes, time-bounded support grants, and an allowlist of agent tool
  kinds.
- **`isolation`**
  - `administrator_statements` defines the runtime roles: NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS, no memberships, a fixed search_path.
  - `apply_isolation` (owner, one transaction) revokes PUBLIC USAGE on every J1/storage type,
    domain and row type (**F-001**) and revokes PUBLIC CONNECT/TEMP. It grants CONNECT only to the
    database functions, never to collector, parser or agent sandbox.
  - `verify_isolation` / `require_isolated_installation` prove isolation, and prove the storage
    installation is exact except for this delta.
  - `tenant_transaction` sets a transaction-local `app.tenant_id` only from a fresh sealed allowed
    decision, and discards stale or aborted connections.

### Verification
- `make lint`: clean.
- `make test`: 622 passed on PostgreSQL 18.6 / PostGIS 3.6.4 (disposable
  postgis/postgis:18-3.6 container). This is local only.
- **Real PG negatives:**
  - Parser, collector and agent-sandbox logins fail with "permission denied for database".
  - A logged-in gateway is denied: reading or writing storage, using J1 types, CREATE TEMP,
    CREATE FUNCTION/SCHEMA, `SET ROLE` to owner or writer, `SET SESSION AUTHORIZATION`.
  - A spoofed `app.tenant_id` exposes nothing (no grants).
  - Unsafe roles are refused: BYPASSRLS, pg_read_all_data membership, INHERIT, a wrong
    search_path, a cluster-wide setting, superuser or non-owner caller, a J1-only target.
  - Drift (a grant, PUBLIC type USAGE) is reported.
  - Pooled-connection checks: A→B, abort → anonymous, a stale SET is discarded.
- **Threat cases:** every G3-SEC-01..34 case is mapped either to a fixture test here or to a named
  later owner (`test_threat_coverage.py`).
- **Independent review:** fresh-context Claude Opus 5.5 subagent, effort high, security focus,
  with PoCs.
  - First pass: 6 major and 14 minor findings, plus nits. All fixed, or recorded as owed.
  - Recheck: 1 major regression (concurrent throttle bypass) and 4 minor, all fixed.
  - Final recheck: N1-N5, #6, #10, #16 resolved; one new minor (replay before mint check; rotation lookup before step-up) fixed in 527188e.
- **CI:** see the boundary `ci:` line in `docs/build/runs/FUND03.md` (hosted CI is read by ci-boundary.sh)

### AC → evidence
| AC | layer reached | evidence |
|---|---|---|
| AC1 | fixture-verified | `test_authorization.py`; witness default denies |
| AC2 | fixture-verified | `test_identity.py` (single-use, concurrency, expiry, purpose, replay, neutral links) |
| AC3 | fixture-verified (Django test client) | `test_browser.py` |
| AC4 | fixture-verified for credentials/DB; egress/OS sandbox declared only | `test_services.py`, `test_isolation_pg.py` |
| AC-DISABLED | fixture-verified | library/test/migration entrypoints only |
| AC-LAYERS | agentic | D-FUND03-1..4 |

### Deferrals
- **Opened:**
  - D-FUND03-1 (P, H101/H105): staging- and live-layer browser/role/pool/egress/sandbox/rotation/restore evidence.
  - D-FUND03-2 (H): durable J1-backed identity store, and the Django-session binding at mount (ADMIN01A).
  - D-FUND03-3 (P): MFA/recovery-code mechanism.
  - D-FUND03-4 (D): the operator decides the writer-only shared path and engine_p2 RLS (**F-003, F-007**).
- **Closed:** none. D-FUND01.1-2 stays OPEN: the closeout date is its opening date (F-005).

### ADRs and deviations
- ADR-008.
- New runtime dependency **Django 5.2.19** (the canonical candidate pin), with asgiref 3.13.0 and
  sqlparse 0.6.1. It uses three Django-private CSRF helpers that are pinned and tested.
- No canonical bytes changed.
- After `apply_isolation`, the FUND01.2/FUND02.1 verifiers report the revoked defaults by design.
  Consumers call `require_isolated_installation`.
- Relies on the pending transactional reading of "rollback" (ADR-003/005).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
