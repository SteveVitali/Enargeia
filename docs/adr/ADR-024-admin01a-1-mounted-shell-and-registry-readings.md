# ADR-024: ADMIN01A-1 mounted shell and registry readings

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** ADMIN01A-1 (ticket 115a, the server-side half of the ADMIN01A split)
- **Requirement ids:** REQ-P2-EPI-0001, REQ-P2-ADMIN-0002, REQ-P2-ONT-0008 (sole);
  REQ-UX-0501, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004,
  REQ-P2-ADMIN-0020, REQ-P2-ADMIN-0021 (shared stamps, server legs only)
- **Spec:** tickets 115a/115; packet `docs/build/planning/v09/packets/ADMIN01A/normative.json`
  (SHA-256 `b037b965…`); `docs/design/engine-phase2/E201-capabilities.json`
  (SHA-256 `e905a747…`).

## Context

Ticket 115a mounts the authenticated Django shell, binds the FUND03 identity/session
surface, and registers the closed E201 capability/operation surface. Four readings
needed a recorded decision; none changes canonical bytes.

## Decisions

1. **Pre-authentication flags apply to the five genuinely pre-login form posts.**
   The packet says "preauthentication `FORM_POST`s
   (signup/verify/login/reauthenticate/logout/recovery-request/recovery-complete)".
   FUND03's `Route.preauthentication` marks routes reachable *before* login; a logout
   or reauthenticate posted without a session is meaningless and the flag has no
   behavioural effect beyond `RouteTable` validation (HTML_GET/FORM_POST only).
   Reading: `signup`, `verify`, `login`, `recovery-request`, `recovery-complete`
   carry the flag; `reauthenticate` and `logout` are session-bound `FORM_POST`s.
2. **Problem default statuses are chosen inside the schema's 400–599 bound.** The
   packet `Problem` schema pins `type`, the 14-code enum and the status range, but no
   code→status map. Defaults: `invalid_request` 400, `unauthenticated` 401,
   `forbidden` 403, `absent` 404, `method_not_allowed` 405, `conflict`/`stale_version`
   409, `expired` 410, `invalid_semantics` 422, `budget_exhausted` 402, `capacity` 503,
   `precondition_required` 428, `current_authority_unknown`/`dependency_unavailable`
   503, `outcome_unknown` 500. `retryable` is true only for the transient set
   (`capacity`, `current_authority_unknown`, `dependency_unavailable`,
   `outcome_unknown`). A later E201 ratification that fixes different statuses amends
   this ADR's single `DEFAULT_STATUS` table; the emitter refuses out-of-schema output
   regardless.
3. **Unlanded operations report `blocked`; pruned operations report `unsupported`.**
   The ticket requires "blocked/unsupported disposition" with the owner named. An
   operation whose owning ticket (per the pinned `operation-owners.json`, SHA-256
   `5925651b…`) has not landed has an absent prerequisite → `blocked`, `reason_code`
   naming the owning ticket and the producer capability where the two differ
   (e.g. `e201_ops_*` → ADMIN01B/E201-OPS, `e201_access_*` → ADMIN02/E201-ACCESS).
   The 9 `pruned_operations` are deliberately not engine operations → `unsupported`
   with the recorded prune reason. `available` is reachable only through a
   construction-time injected `OperationProvider` — the mounted registry cannot
   self-declare support, so the positive legs in tests are `met-engineered` with the
   PROOF04 deferral row owed, exactly as the ticket requires.
4. **Shared operations keep a single producer.** `sem_review_decisions_create` (and
   similar) is listed under more than one capability; the registry records one
   `OperationDeclaration` and the first declaring capability as `producer`, refusing
   inconsistent re-declarations. The 478 denominator counts unique operations.
5. **`operation-owners.json` is pinned by recorded SHA-256.** It is a planning index,
   not a canonical source, but the registry's owner naming must not drift silently:
   the loader refuses changed bytes and the constant is updated only with a recorded
   amendment.

## Consequences

- `engine/admin/admin01a/` is the sole mount point: `packet.py`, `contracts.py`,
  `problems.py`, `capabilities.py`, `identity_mount.py`, `routes.py`, `views.py`,
  `project.py`; tests live in `tests/engine/admin/admin01a/`.
- All unavailable-state reasons name the owning ticket (and producer where different);
  the denominator never shrinks (84 entries, 478 operations, 478 canonical routes,
  17 route aliases dispatching to their canonical operation, 9 pruned operations
  visible as `unsupported`, 13 operation aliases, 28 inherited manual duties retained
  as registry data).
- No Django ORM mutation path, no model-admin route, no privileged SSR domain loader,
  no second identity authority or codec, no writer grants (D-AMEND01-2 stays with its
  first-writer owner), no React/Node work (115b).

## Recorded notes (2026-11-17, independent review)

- Middleware transport refusals (404/405/415/400/403) emit FUND03's minimal
  `{"code": …}` bodies, not `urn:enargeia:engine:error` Problems — an unregistered
  or transport-rejected surface cannot carry a typed operation problem. Typed
  `Problem` bodies begin at the dispatched view.
- §2's phrase "the 14-code enum" is stale contract wording: the adopted
  `E201-contracts.json` `Problem.code` enum has 15 members
  (`E201-contracts.json:138-155`); the implementation's `PROBLEM_CODES` matches the
  schema exactly. The wording, not the code, was stale.
- The mounted authorization-negative legs now exercise `sem_c07_6`
  (exact_permission_denied, independent_actor_required) and `sem_c10_5`
  (original_operation_current_permission_denied) over real HTTP through the URLconf
  + middleware, per the packet's own operation ids.

## Revisit trigger

- An adopted E201 revision pins a different code→status mapping, a different
  `available`/`blocked`/`unsupported` disposition rule, or a different
  preauthentication set — then §1–§3 are revisited with a new ADR.
- `operation-owners.json` is regenerated — the SHA-256 constant in
  `capabilities.py` is updated and the change recorded.
- 115b or a later ticket needs the `preauthentication` flag on
  reauthenticate/logout — §1 is revisited.
