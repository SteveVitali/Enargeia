# ADR-008: FUND03 security primitives, Django browser transport and database privilege isolation

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND03
- **Requirement ids:** REQ-SEC-0001, REQ-SEC-0002
- **Spec:** G3 §§2-8 and `browser-security.md` (packet `docs/build/planning/v09/packets/FUND03/prose.md`);
  G3 `P01_contract.json` and J1 effective security (packet `contracts.json`); E201 `/x-authoring-kind-permissions`;
  canonical v0.9.1 §10 (Python 3.13 / Django 5.2) and the J1 candidate pins (Django 5.2.19)

## Context
FUND03 is the sole owner of principal/membership/credential generation, verification/recovery,
permission primitives, browser request security and the isolation configuration. Its live stage is
offline-only and every operational surface stays disabled (AC-DISABLED). Four forces needed
decisions:

1. G3 and `browser-security.md` require Django's maintained password hashing, session and CSRF
   machinery, but no framework was installed (ADR-001: "No Django ... until a ticket uses it").
2. The J1 tables `j1_contract.principal/membership/credential` need `j1_contract.document` rows
   that reference typed F1/F6 records, and a principal document is tenantless. The canonical
   tenant policy blocks every non-BYPASSRLS role from tenantless rows (finding F-003); the shared
   `platform_contract` tables have the same gap and `engine_p2` tenant tables have no RLS (F-007).
   There is no writer path for these rows yet, and creating one needs new policy objects in
   canonical schemas.
3. PostgreSQL's default PUBLIC USAGE on every J1/storage type was left open (F-001), and the
   FUND01.2/FUND02.1 verifiers pin the exact ACL inside their definition digests.
4. The ReleaseCheck lists `issueCredential`, `changeAccount` and `requestPrivacy` without an
   endpoint row, and G3 §4 says sensitive changes "atomically increment" generations, which taken
   literally would kill the acting session and every unrelated credential.

## Decision
- **Django 5.2.19** (the canonical candidate pin) is a runtime dependency, pinned in `uv.lock`.
  mypy ignores Django's missing stubs (`[[tool.mypy.overrides]]`); Django is used only behind typed
  wrappers. The middleware uses Django's CSRF token comparison through three private helpers
  (`CsrfViewMiddleware._get_secret`, `_check_token_format`, `_does_token_match`) so that safe JSON
  GETs are checked too; this is tied to the exact pin and covered by tests. Passwords use Django's
  `make_password`/`check_password` with the configured hasher and automatic upgrade (no custom
  cryptography); length is bounded (15-128) before hashing; Django's bundled common-password list
  is the local breach check. Tests use the MD5 hasher for speed, and one test runs the production
  PBKDF2 path.
- **Identity authority is in-process.** `IdentityAuthority` holds principals, memberships,
  credentials and challenges in a restricted in-process store under one lock (atomic single-use,
  revocation visible on the next check). Secrets are returned once; only HMAC-SHA-256 verifier
  digests (separate `DigestKey`, purpose-separated) are stored. This is the fixture-level authority.
  The durable J1-backed store is deferred (D-FUND03-2) until a writer path exists (D-FUND03-4).
- **Generations advance and survivors are re-bound.** An advancing account action (revoke_key,
  change_password, change_email, suspend, close, request_erasure; also password reset and compromise
  recovery) strictly increments the principal generation and the tenant `auth_generation`, revokes
  exactly the affected credentials and outstanding codes, and atomically re-binds the still-active
  credentials to the new generations. Every context minted before the advance fails
  (`authority_changed`, a safe reset); a credential still carrying an old generation never
  authenticates.
- **Operations without endpoint rows** (`issueCredential`, `changeAccount`, `requestPrivacy`) are
  session-only (their permissions are outside the api_key scope enum) and need reauthentication
  within 300 seconds (G3 §4). `createSubscription` follows the J1 `operation_map`.
- **Current control fails closed.** `UNAVAILABLE_UNTIL_OPS01` is the only shipped current-control
  witness; every ReleaseCheck and NoticeReleaseCheck denies with `unavailable` (503) until OPS01
  supplies the witness. Policy/lineage/retention facts default to unknown (deny).
- **Database isolation is an additive ACL step, not a schema change.** One NOLOGIN role per runtime
  function (NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS, no memberships,
  `search_path=pg_catalog, pg_temp`) is created by the actual administrator
  (`administrator_statements`). `apply_isolation`, run by the non-superuser schema owner in one
  transaction under the shared migration lock, revokes PUBLIC USAGE on every J1/storage type,
  domain and row type (resolves F-001), revokes PUBLIC CONNECT/TEMP on the database and grants
  CONNECT only to serving gateway, validated writer, policy controller, billing/notice worker,
  support operator and audit reader (never collector, parser or agent sandbox). No object
  privilege is granted to any runtime role: fixed serving functions belong to their owners.
  `verify_isolation` proves every isolation property and re-runs the FUND02.1 verifier inside a
  rolled-back savepoint with the revoked defaults restored, so the storage installation is proven
  exact except for this declared delta. After isolation, the FUND01.2/FUND02.1 verifiers report
  the changed ACL by design; consumers of an isolated database call
  `fund03.isolation.require_isolated_installation`.
- **No writer-only shared path is created (F-003, F-007).** It needs new canonical policy objects
  (or an owner/BYPASSRLS bypass, which G3 forbids), so shared/tenantless rows stay unwritable by
  every non-BYPASSRLS role (fail closed). `engine_p2` stays privilege-isolated: no runtime role holds
  any privilege on it. Both are routed to the operator (D-FUND03-4).
- **Rollback reading.** `apply_isolation` is all-or-nothing in one transaction. Like ADR-003/ADR-005
  there is no post-commit undo. This relies on the transactional reading of "rollback", which is
  still a pending operator question; if the operator reads it as a post-commit uninstall, a revert
  step (re-grant the PUBLIC defaults, restore database ACL) is owed.

## Consequences
- Later tickets reuse one implementation: ADMIN01A mounts `BrowserSecurityMiddleware` with its route
  table and `DJANGO_SECURITY_SETTINGS`; ADMIN02 builds access workflows on `IdentityAuthority`;
  OPS01 supplies the `CurrentControl` witness; operation owners grant EXECUTE on their fixed
  functions to the serving gateway role and must keep `verify_isolation` green.
- The context is request evidence, not a trust anchor: only authenticator-minted contexts are
  accepted (a constructed or `dataclasses.replace`d one is unminted), and every check compares its
  scopes, role, authentication/reauthentication times, delegation, scope handle and expiry with
  the current credential (incl. the session idle deadline). `Decision` and `ServicePrincipal` are
  sealed the same way, and `tenant_transaction` accepts only a sealed allowed decision at most 5
  seconds old (independent review findings). Failed password attempts are reserved before hashing,
  so concurrent guesses cannot exceed the throttle. The password is set only at
  mailbox verification, so a pending signup cannot be pre-claimed; a failed recovery proof changes
  no account state; step-up password checks share the login throttle.
- The mounting ticket (ADMIN01A) must bind Django sessions to `IdentityAuthority` sessions and check
  route-to-view bindings; later schema migrations must revoke PUBLIC USAGE on their own new types
  and extend `verify_isolation`; other databases in the cluster are the administrator's (OPS04).
- Support grants are value objects without a revocation store; the support workflow owner
  (ADMIN02) supplies the grant store.
- Restarting the process loses identity state until D-FUND03-2 lands; nothing operational may rely
  on it.
- MFA, enrolled recovery codes and operator second factors are not implemented (no mechanism chosen
  yet, G5); `change_mfa` is refused and compromise recovery rejects all proof by default (D-FUND03-3).
- Fixture results (Django test client, disposable PostgreSQL) are not browser, proxy, TLS, deployed
  role/pool/egress/sandbox or human evidence (D-FUND03-1).

## Alternatives considered
- *No Django; hand-written session/CSRF/password code.* Rejected: G3 requires the maintained Django
  workflow and forbids custom cryptography.
- *Django's stock `CsrfViewMiddleware` only.* Rejected: it skips safe methods, and safe JSON GETs must
  carry a valid token.
- *Write principals/memberships/credentials to the J1 tables now.* Rejected: tenantless principal
  documents are unwritable without a canonical policy change (F-003), and documents need F1/F6
  typed records owned by FUND04/OPS03.
- *Add a writer-only policy to `j1_contract.document` here.* Rejected: it changes canonical schema
  bytes and pinned definitions, which this contract does not own.
- *Bump generations without re-binding survivors.* Rejected: revoking one API key would kill the
  owner's own session and every other credential, which makes rotation overlap impossible.
- *Grant CONNECT to every runtime role.* Rejected: collector, parser and agent sandbox must have no
  production database path.

## Revisit trigger
The operator rules on the writer-only shared path or `engine_p2` RLS (D-FUND03-4); a durable identity
store lands (D-FUND03-2); an MFA/recovery-code mechanism is selected (D-FUND03-3); the Django pin
changes (re-verify the private CSRF helpers); OPS04 qualifies actual roles/pool/egress and finds a
gap; or the operator reads "rollback" as a post-commit uninstall.
