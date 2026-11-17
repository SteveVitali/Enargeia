# Run ledger — ADMIN01A-1 Authenticated Django shell, identity binding and closed capability registry

- **Spec:** `docs/tickets/115a_ADMIN01A-1__authenticated-django-shell-identity-and-closed-capability-registry.md` (incl. the 2026-11-17 clarification: aliases dispatch to their canonical operation; unavailable reasons name the owning ticket and producer where they differ; positive paths only via test-injected providers) and parent contract `docs/tickets/115_ADMIN01A__authenticated-shell-capability-registration-and-accessible-common-inspection.md`; packet `docs/build/planning/v09/packets/ADMIN01A/normative.json` (SHA-256 `b037b965c946f4a1c7c2fcb110d253b697da4604f81fd49e69fe9e9752d58359`, decoded in full — all 7 dictionary entries used, 11 roots); pinned source `docs/design/engine-phase2/E201-capabilities.json` (SHA-256 `e905a74714e54d9823a496b396f30a81bbd01fd0bc240a399ad886f8b23ca453`); owner index `docs/build/planning/v09/operation-owners.json` (SHA-256 `5925651b77e397a9e10131ebfbff71441d4eddfd995707cc7fe81b3221224472`, 478 rows).
- **Base:** `stevenvitali/enargeia-v09-data00f1` @ `114227c`.
- **Branch:** `stevenvitali/enargeia-v09-admin01a` (head recorded in the PR record).
- **Config:** implement-spec full preset, autonomous=true, committed build memory.
- **Harness:** devin-cli/swe-2-high (subagent ADMIN01A-1).
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills`.
- **Run date:** 2026-11-17 (`date -u`).
- **ci:** pending — recorded by the coordinator after push (the worker stops at PR creation).

## Deferrals read

Full `docs/tickets/DEFERRALS.md` read first (BM-DEFER-01).

- **D-FUND03-2 → PARTIAL:** the session/route-binding leg is discharged (Django session binds only `IdentityAuthority` session secrets; `cycle_key` + `rotate_token` on login/reauthenticate; `IdentityAuthority.logout` + `session.flush()` on logout; `authenticate_session` per request; closed registry `resolve()` binds routes to views). The durable-store leg stays OPEN for ADMIN02 (OPS03/FUND04 dependencies).
- **D-FUND03-1:** mounted-shell leg annotated (Django test client through `BrowserSecurityMiddleware`); probes 1-7, H101/H105 legs unchanged OPEN.
- **D-FUND03-3** unchanged OPEN (no `change_mfa`, no compromise recovery, no privileged operator/deployer mount).
- **D-FUND02-1** unchanged OPEN (mounted ONT-REG parity waits on FUND05 + ADMIN01).
- **D-AMEND01-2** unchanged OPEN — this ticket adds no writer grants or shared-row writes; per B22 the first writer ticket owns it.
- **Opened:** `D-ADMIN01A-1` — provider-injected positive paths stay engineered-only until the owner tickets (OPS01/FUND06/OPS02 and each row in `operation-owners.json`) land handlers; PROOF04 is the return pass; 115b owns HUMAN-H105/browser-probe legs.

## Requirements

Sole: `REQ-P2-EPI-0001`, `REQ-P2-ADMIN-0002`, `REQ-P2-ONT-0008`. Shared stamps (server legs only; component/UI legs stay with 115b): `REQ-UX-0501`, `REQ-P2-EPI-0005`, `REQ-P2-ELE-0007`, `REQ-P2-ADMIN-0001`, `REQ-P2-ADMIN-0004`, `REQ-P2-ADMIN-0020`, `REQ-P2-ADMIN-0021`.

## Acceptance criteria → evidence

1. **AC1 typed interface + exact registry** — `engine/admin/admin01a/contracts.py` (`Ref` union, `Progress`, `ActionAvailability`, `Operation` — closed shapes, exact enums incl. `precondition_operation_id ∈ {e201_precondition_read, null}`), `problems.py` (closed 14-code `urn:enargeia:engine:error` emitter; `problem_violations` conformance oracle), `capabilities.py` (SHA-256-pinned load; 84 entries, 478 unique operations, 478 canonical routes, 17 route aliases → canonical dispatch, 9 pruned as `unsupported`, 13 operation aliases, 28 inherited duties retained; fixed denominator; owner-named reasons). Tests: `test_packet_registry.py`, `test_contracts.py`.
2. **AC2 positive/adverse oracles** — mounted flows in `test_shell.py` (signup→MailSink→verify→login→bootstrap→reauthenticate→logout; CSRF/origin negatives; unauthenticated typed 401; 404/405 closed surface), `test_registry_http.py` (owner-named 503s on mounted GET/POST routes; alias dispatch; complete honest discovery; injected-provider positive paths; the three packet authorization negatives as typed 403s; decisive-removal mutants: owner-map removal and missing-owner construction refuse), `test_static.py` (manifest serving, undeclared/traversal refusal, honest empty manifest).
3. **AC3 evidence layers** — mounted API legs `met-engineered(D-ADMIN01A-1)`; browser parity and human/accessibility legs stay gated (D-FUND03-1, 115b). No staging/runtime/human claim is made anywhere.
4. **AC4 / phase gates** — owed where applicable; none claimed.

## Plan → what was built

- `packet.py`: pinned `readable-json-object-overrides/1` loader/decoder (shared convention with the test decoder).
- `contracts.py`, `problems.py`: the E201 typed models and Problem emitter.
- `capabilities.py`: the closed registry (`resolve`, `availability`, `capabilities_view`, `unavailable_reason`, owner pin).
- `identity_mount.py`: session binding + `MailSink`.
- `routes.py`, `views.py`, `project.py`: RouteTable construction, mounted views, single-process settings/URLconf assembly (`settings_problems == []` enforced by `check_settings`).
- `engine/admin/admin01a/assets/manifest.json`: honest empty manifest (115b fills it).
- `tests/engine/admin/admin01a/`: 36 tests (conftest coexists with FUND03's global Django config via per-test `override_settings`, always overriding MIDDLEWARE+ROOT_URLCONF so the handler stack re-reads `ENARGEIA_ROUTE_TABLE`).

## Recorded readings and defects

ADR-024: 5 vs 7 preauthentication flags; Problem default status/retryable table; `blocked` for unlanded vs `unsupported` for pruned; shared-operation single-producer rule; owner-index SHA-256 pin.

## Self-review

- Mechanical: `make lint` clean (ruff check + format + mypy strict, 80 source files).
- Gap analysis after implementation added: owner-name assertion per unavailable state across all 478 ops, alias/canonical dispatch equality, closed-surface 404/405, post-logout stale-CSRF 403 + fresh-token 401, traversal refusal.
- Coexistence verified: `tests/engine/foundation/fund03` passes unchanged in the same session (1409 total).

## Verify

- `make lint`: clean.
- `make test`: **1409 passed** in 221s on PostgreSQL 18 (`postgis/postgis:18-3.6` pinned image; Docker fixture). No skips.
- Build-memory validators: `check-build-memory.sh .` and `--range 114227c..HEAD` — results recorded at closeout.
- `uv run python` import check: `from engine.admin.admin01a import load_registry` constructs the 478-operation registry.

## Context

`docs/build/planning/v09/context-profiles/ADMIN01A-1.json` `actual` recorded ≈245000 (harness context at closeout; above the 230000 forecast band — a single-thread continuation after the ~190k parent preflight plus implementation. No compaction/truncation occurred; every load was verified complete).

## Boundaries held

No merge, no Node/React/toolchain work (115b), no producer handlers, no ORM domain mutation path, no model-admin route, no privileged SSR, no writer grants, no second identity authority/codec, no outbound mail (fixture `MailSink` only), no staging/browser/human/runtime claims, no secrets in ledgers.


## Independent review — 2026-11-17 findings → fixes (append-only)

- **F1 (AC2 mounted legs):** `test_mounted_authorization_negative_oracles` now drives the packet's own operation ids (`sem_c07_6` ×2 guards, `sem_c10_5`) through the real URLconf + BrowserSecurityMiddleware; `test_mounted_positive_provider_legs` mounts `e201_result_read`/`e201_delivery_read` injected providers and asserts 200 bodies + `available` discovery; `test_mounted_untypable_provider_outcome` covers the `outcome_unknown` branch; the dead `provided` fixture is removed; `remount(mounted, providers)` in conftest builds the provider registry through `build_route_table`/`build_urlpatterns`.
- **F2 (overstatements):** `inherited_manual_duties` (28 rows) is now retained registry data (`CapabilityRegistry.inherited_duties`, surfaced in the denominator view); `check_settings` accepts the `build_settings` mapping and is tested both ways (`test_project.py`) — weakened settings raise `ProjectError`.
- **Minors:** `urlconf` default removed; `$packet_object` sibling-key refusal (verified mechanically: zero stray-sibling nodes exist today — `test_normative_packet_has_no_stray_packet_object_siblings`); malformed manifest entries answer typed `absent`; `pruned ∩ operations == ∅` construction invariant + recorded prune reasons surfaced in `reason_code`; vacuous assertions replaced (`owners[op] == doc[op]`, owner ≠ ADMIN01A-1, ARCH-C01 → 200); route filling substitutes every `{x}` segment (`fill_route`); added mid-request revocation (suspend → next request 401), recovery-complete session revocation, `cycle_key` cookie-rotation, and `operation-owners.json` byte-mutation refusal tests.
- **Record note:** ADR-024 now records that middleware transport refusals carry FUND03's minimal `{"code":…}` bodies (unregistered surface cannot be typed) and that the contract's "14-code" wording was stale vs the adopted 15-member enum (implementation matched the schema, not the wording).
- New test count: 36 → 45.
