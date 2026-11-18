# ADMIN01A5 — Typed read client and realm lifetime

- **Sequence:** 115e · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01, ADMIN01A1, ADMIN01A4
- **Run:** `implement-spec spec=docs/tickets/115e_ADMIN01A5__typed-read-client-and-realm-lifetime.md`
- **Gate status:** proposed and held for fresh Phase 4, resource admission and adoption
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** full author and independent-review envelopes in smaller/fit.json. Remeasure current inputs before dispatch.

## Load (read these — do not re-read others)

Read smaller/shared.md in full with current worker-context recovery, original 115 and both dated clarifications. Read the complete `smaller_inputs.py ADMIN01A5 packet` and `smaller_inputs.py ADMIN01A5 ports` outputs from docs/build/planning/v09/admin01a-split (run python3 -B from the repository root). They select original prose, normative roots/bases, owned obligations, contributing clauses and current source ports. Reconfirm anchors before work. engine/foundation/fund03/browser.py:224 and :334, effective arch_c01_4 and its seven-schema closure, H6 §5. Read A1’s auth/CSRF contract, A4’s actual tools, shell, events and browser suite. This PR forks from and targets ADMIN01A4’s landed branch.

## Goal

Give the mounted workbench one typed transport, bounded polling schedule and owner of read lifetime across session, tenant and realm changes.

## In scope — deliverables

1. Generate the typed read signature from the effective OpenAPI operation arch_c01_4 (FUND05), including parameters, security modes, exact success/default status/media, registry and seven reachable E201 definitions. Consume its declared capability descriptor, ActionAvailability, typed refs and Problem. Other domain operations and their binary or queued responses remain with their handlers. Generate only type-correct registered reads. A binary response cannot be parsed as a JSON success. Unmounted GET remains unavailable on the production route. Use an injected isolated reader for successful contract checks.
2. With the production build, consume A1's masked CSRF meta and call only the declared same-origin path with the header, credentials 'same-origin', redirect 'error', strict JSON/media/shape checks and safe errors. Let the browser supply Origin, Referer and Fetch Metadata. A missing fallback produces a safe error. No alternate fetch path, sensitive persistence, service worker, privileged loader, automatic command retry or optimistic authoritative update. ADMIN01B extends this same adapter for commands/Problems.
3. Publish the sole read/poll/cache lifecycle and realm transition to A4/A6/A7. Poll at 2s visible/running, 10s after one minute without a transition and 30s hidden. A larger Retry-After takes precedence. Stop on terminal or authority failure. Resume visibility with a fresh authorized read. Keep actual observed time and connection loss distinct from job completion. Clear prior principal/tenant/realm cache, drafts, selection and in-flight completions before new results are exposed. Aborting a read never cancels a durable job. Define which mounted view observes state without creating its own scheduler.

## Tests to write and run

Use the real browser shell, controlled clock and independently generated source fixtures for typed success/Problem. Deny stale/aborted results after logout, realm switch and generation change, including a response resolving after the new request. Exercise current authority loss immediately before display, malformed JSON/media, redirects, origins, CSRF loss and missing required fields. Verify same-origin network evidence, terminal/Retry-After/visibility and 2/10/30 timing individually. Confirm one subscription cannot keep stale polling alive and command failure never causes an automatic write/retry. Test absence of sensitive persisted data. Use a real installed Django refusal as well as the injected positive.

## Acceptance criteria

- [ ] A5.1 The mounted shell uses the sole client whose actual contract matches the effective GET and schemas. Positive tests preserve original field types and exact versions. No route is assigned to this ticket. *(deterministic · layer: engineered)*
- [ ] A5.2 Controlled-clock network and mounted browser tests prove all polling transitions, stale-generation discard, safe stop and fresh resume, with safe responses on real default denial. *(deterministic · layer: fixture-verified)*
- [ ] A5.3 Record the read adapter and lifetime handoff to ADMIN01B/A6/A7, with D-FUND02-2 conditional only on actual second-runtime digest computation/verification. Update A1's composition debt with observed paths. *(deterministic · layer: engineered)*

- [ ] A5.U Complete the shared verification and closeout contract, with decisive tests, requirement stamps, achieved/required layers, dated debt, ADR/index, final-head full tests and tree/history/CI. *(agentic — the universal phase-gate AC)*

## Out of scope

No engine GET producer, command/receipt/reconciliation execution, durable scheduler, schema owner, digest implementation or direct domain authorization. A6 owns safe server-side projection and A7 its common accessible presentation.

## Requirement IDs to satisfy and stamp in the PR

No sole ownership. Stamp the contribution IDs below with their original accountable owners and achieved layer.

## Contributing requirement IDs

REQ-UX-0500
REQ-UX-0501
REQ-P2-EPI-0001
REQ-P2-EPI-0005
REQ-P2-ELE-0007
REQ-P2-ONT-0008
REQ-P2-ADMIN-0001
REQ-P2-ADMIN-0002
REQ-P2-ADMIN-0004
REQ-P2-ADMIN-0020
REQ-P2-ADMIN-0021

## Cross-cutting invariants

Apply every current manifest Cross-cutting invariant and smaller/shared.md. Preserve source and owner identity, fixed denominators, fresh current authorization and native evidence distinctions.

## Operating clauses

Apply the complete current manifest Operating rules and smaller/shared.md. Record a gap row for every clause, including the separately verified final-head and deferred human legs.
