# ADMIN01A-1 — authenticated Django shell, identity binding and closed E201 capability registry

Implements `docs/tickets/115a_ADMIN01A-1__authenticated-django-shell-identity-and-closed-capability-registry.md` (row 115a — first half of the ADMIN01A split, `superseded-by-split` on row 115). Stacked on `stevenvitali/enargeia-v09-data00f1` (PR #16 open).

**Requirement ids:** REQ-P2-EPI-0001, REQ-P2-ADMIN-0002, REQ-P2-ONT-0008 (sole); REQ-UX-0501, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ADMIN-0001/0004/0020/0021 (shared-stamp — each half stamps its leg; not MET until both land).

**Layer:** engineered + fixture-verified (met-engineered(D-ADMIN01A-1)). No staging/browser-parity/human/assistive claims; provider positives engineered-only until producers land (PROOF04 return pass).

## Summary

New package `engine/admin/admin01a/` (no second security/authority/codec/registry):

- **Packet decoder** (`packet.py`) — SHA-256-pinned normative packet (`b037b965…`), `$packet_value`/`$packet_object` decode, stray-sibling keys refused.
- **Contract types** (`contracts.py`) — E201 `Ref` union, `Progress`, `ActionAvailability` (available/disabled/blocked/unsupported), `Operation` — closed shapes matching `E201-contracts.json` field-for-field.
- **Problems** (`problems.py`) — typed `urn:enargeia:engine:error` emitter over the closed enum (15 codes in the adopted schema; the ticket's "14" wording is stale, ADR-024), statuses bounded to 400–599.
- **Closed registry** (`capabilities.py`) — pinned `E201-capabilities.json` (`e905a747…`) + `operation-owners.json` (`5925651b…`): exactly 84 entries / 478 ops / 478 canonical routes / 17 aliases → canonical dispatch / 9 pruned as `unsupported`; fixed-denominator rule enforced; `pruned ∩ operations == ∅`; owner-named unavailable reasons (ticket id + producer id: `e201_ops_*` → ADMIN01B/E201-OPS, `e201_access_*`/`e201_filters_*`/`e201_bulk_*` → ADMIN02); `inherited_manual_duties` retained as registry data (28 rows).
- **Shell/identity** (`identity_mount.py`, `project.py`, `routes.py`, `views.py`, `assets/manifest.json`) — same-origin Django bootstrap; FUND03 `IdentityAuthority` session binding + `BrowserSecurityMiddleware` + `MailSink`; `check_settings` asserts the pinned security settings; honest empty asset manifest (UI is ADMIN01A-2's).
- All 478 unlanded ops answer owner-named `dependency_unavailable`/503; authz negatives → typed 403 Problems; `available` only via construction-injected providers (never the real registry — fail-closed). No placeholder `budget_root_id`.

## Acceptance criteria → evidence

| AC | status | evidence |
|---|---|---|
| AC1 typed interface + closed registry + honest unavailable states | met-engineered | test_packet_registry.py (84/478/478/17/9 counts, denominator, owner names, inherited duties), test_shell.py |
| AC2 positive/adverse oracles through mounted routes; decisive-removal mutants fail | met-engineered(D-ADMIN01A-1) | test_registry_http.py — mounted authz negatives on packet op ids (sem_c07_6/sem_c10_5 → typed 403s over real HTTP), mounted positive legs, untypable outcome, byte-mutation/pin refusals, revocation/key-rotation |
| AC3 mounted parity legs | met-engineered(D-ADMIN01A-1) | mounted API legs only; browser/human/a11y legs gated (D-FUND03-1, 115b) |
| AC4 human/assistive/source gates | owed, none claimed | D-ADMIN01A-1, D-FUND03-1 (OPEN) |

## Verification

- `make lint`: clean (ruff + format + mypy strict, 79 files)
- `make test`: **1418 passed** (248s, PostgreSQL 18 Docker, no skips); 45 ticket tests
- `check-build-memory.sh .` and `--range 114227c..HEAD`: **0 violations** (19 expected shared-stamp reqindex warnings)
- Independent fresh-context review (devin-cli Explore): **CHANGES REQUIRED** → 2 required (mounted AC2 legs; 3 overclaimed records) + minors, all fixed `5a24ffc`; recheck **APPROVE**, no new defects
- Coordinator re-verified: ticket pytest 45, lint, both validators

## Deferrals

- `D-FUND03-2` → **PARTIAL** (session/route-binding leg discharged) · `D-ADMIN01A-1` **opened** (provider positives engineered-only → PROOF04) · `D-FUND03-1` annotated OPEN · `D-FUND02-1`/`D-FUND03-3`/`D-AMEND01-2` unchanged.

## Deviations (ADR-024)

5-vs-7 preauthentication flags reading; Problem default status/retryable table (schema bounds only); `blocked` (unlanded) vs `unsupported` (pruned); single-producer rule for shared ops; owner-index SHA-256 pin; transport refusals emit FUND03 minimal bodies (unregistered surface untypable); "14 codes" stale vs adopted 15-member enum.

## Context

Worker peak ~245k/262k, no compaction (parent ADMIN01A preflight stopped at ~190k — the split worked). Profile: `context-profiles/ADMIN01A-1.json`.
