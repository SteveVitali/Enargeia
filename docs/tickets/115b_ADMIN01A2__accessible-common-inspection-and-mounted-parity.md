# ADMIN01A2 — Accessible common inspection and mounted parity

- **Sequence:** 115b · **Phase:** admin · **Kind:** ticket
- **base_branch:** stevenvitali/enargeia-v09-admin01a-r2
- **Branch:** stevenvitali/enargeia-v09-admin01a2
- **PR base:** stevenvitali/enargeia-v09-admin01a-r2
- **Depends on:** ADMIN01A1, FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01
- **Run:** `implement-spec spec=docs/tickets/115b_ADMIN01A2__accessible-common-inspection-and-mounted-parity.md`
- **Gate status:** B42/B43 authorized isolated implementation; independent plan semantics PASS. Human/source/actual-runtime evidence remains gated at its original trigger.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43:700,000 full-run token ceiling, actual available context binds; fresh noncompacted Codex worker and reviewer, complete current preflight required. Selected generic reading in planning/v09/admin01a-split/reference-fit.json and review3.md; current runtime evidence in runtime-context-20261118.json.

## Goal

Mount one reusable inspection library inside the A1 shell so an engineering user can inspect typed state, evidence, differences and history, see why an action is unavailable and perform each supported inspection by keyboard.

## Load (read these — do not re-read others)

- Follow current worker-context and complete assigned recovery sequence. Read original 115 and both final dated corrections, B22/B35/B42, current A1 implementation/ADR/fixtures/browser tests and A1's actual outstanding D-rows. Read this entire ticket again at gap analysis.
- Read full normative.json and prose.md in docs/build/planning/v09/packets/ADMIN01A/ and both full outputs of `python3 -B docs/build/planning/v09/admin01a-split/inputs.py A2 requirements.json` and `... A2 requirements-owner.json`. Page without truncation. Run `... check`. coverage.md names the consumers and upstream evidence.
- Read docs/design/H6_design-system-accessibility-and-prototypes.md §§2, 4 and 5 for the inherited token/interaction/evidence conditions. Consume A1’s published shell CSS tokens. Reconfirm current A1 paths from its landed run and ADR before dispatch. Use its existing Django shell, six-module manifest, declared availability, safe fetch/typed state and polling interface, node/lock/build/CI suite and tests. Reconfirm existing FUND03 browser.py:89, :325, :334, authorization.py:47, ADR-008 and AMEND01 installer.py:149 under engine/foundation. Read headless browser/reflow/a11y fixtures and Makefile integration from A1. Any database consumer calls require_amended_installation. There is no shared table writer in this slice.

## In scope — deliverables

1. Implement common typed resource/header/evidence/permission-aware controls, effective status/age, history/version diff, typed editing/inspection primitives, table/graph equivalents, progress/ledger and obligation displays specified in E201 prose §§5/7 and §17.7. Mount them in the one A1 React tree with that tree's realm-bound client, registry and state. Include usable empty-first-use pages and honest typed blocked receipt/job drawers. A1 owns availability/registration and transport. A2 owns generic evidence/state/history presentation and component APIs. ADMIN01B composes those primitives into its command preview, durable receipt/lookup, conflict/diff and reconciliation panels. Every later domain handler and permission/writer remains with its primary owner.
2. Present all loading, empty/no safe answer, unknown/missing evidence, stale, partial/omitted, conflict, blocked, outcome-unknown and completed/remaining-duty states from authoritative observations. Show version/base, exact observation time, support/contrary evidence, omissions, authority, original root/actual effect when present and outstanding obligations. Never assert resolution of an unknown effect. Retain draft through ordinary conflict and discard sensitive data at session/realm change. No new server authority, invented root, write, retry, privilege or client cache. Before current-control, job/budget and receipt owners land, map actual typed refusal to a safe reason and owner. Domain-specific details and controls arrive with that owner's implementation.
3. Apply complete E201 §7 and inherited H6 accessibility/interaction contract at actual mounted entry points. Cover labels, currentness/non-colour cues, busy regions, status announcements only on meaningful transitions, accessible focus, error links/modal restore, 44×44 targets/3px focus, reduced motion, paging/alternative record views and native tables; interactive grids follow keyboard/editing rules. Graph and paged table support the same selections/actions within bounded neighborhoods, 3 depth/20 roots/200 nodes/500 edges or stricter producer limits. Test 200% zoom and 320 CSS-pixel reflow. Default 50/max 200 rendered result rows per page and lazy heavy modules. Respect native/association/identity, clock, evidence and omission distinctions in the complete source sections, including all seven temporal modes where applicable. No drag/canvas-only inspection.
4. Re-measure shell and selected route payloads and component render/local feedback under recorded browser, device/network or isolated fixture conditions. Preserve failed, unknown and adverse attempts. Distinguish the 153,600 compressed-byte shell design target and 100 ms local feedback target from actual backend completion, representative staged proof and separately admitted production observations.

## Out of scope

A1 owns the identity, shell, toolchain, polling schedule and B35 change. B owns commands and receipts. FUND05 owns mounted ontology parity, FUND06/OPS02 jobs/budgets, OPS03 retention/lineage and OPS01 the positive current-authority path. Keep every mounted engine mutation typed 503/blocked until those required producers exist, without placeholder budget_root_id. Keep B22 single-process identity, fixture-only Delivery and no privileged/MFA compromise recovery. No independent domain handlers, second tree/client/registry or DB writer grants. Retain the original per-act source, rights, human, public, commercial and runtime gates.

## Tests to write and run

Use A1's mounted shell/real headless browser and shared HTTP interface. Drive every common state with positive/adverse cases, version/ref/permission mismatches, refusal and session loss, cross-tenant/history/count non-disclosure, DOM/direct-HTTP guard parity, realm reset mid-request and current revocation. Compare the same principal/scope/version and actual HEAD. Inject providers only inside tests for positive current-control examples. Run keyboard, axe, zoom, reflow, reduced motion, graph/table action parity, focus, alert and timing tests with decisive checks. Assert status rendering follows A1's 2/10/30s polling, larger Retry-After and stopped terminal/refused reads; a vanished session cannot display old results. Record achieved layers and actual metrics. Actual independent AT, runtime transactions and representative staged device/network work remain due. Run full inherited suites and CI along with self-review, fresh independent review, repairs and closeout.

## Acceptance criteria

- [ ] Shared typed components and the shell mounts implement every applicable state in the full cited sections and selected schemas/descriptors. A1's single authority, client, domain-owner/alias bindings and immutable identities are preserved. Offer only supported actions or an exact safe prerequisite. Record component APIs for B. *(deterministic · layer: engineered)*
- [ ] The actual mounted browser exercises the component/keyboard/failure/partial/unknown/stale/retry, resource and performance tests above. Removing decisive handling makes the tests fail. No assumed source truth, H105 observation, service completion or accessibility conformance. *(deterministic · layer: fixture-verified)*
- [ ] Verify browser/API parity, keyboard evidence/history/control/error/recovery, current-control adverse checks and original transaction/effect/job/budget roots in the approved environment. Annotate the A1 D-row for remaining OPS01/FUND06/OPS02 then PROOF04 composed proofs. Any injected positive here remains MET-ENGINEERED. Preserve H101 runtime and actual reached layer. *(deterministic · layer: staging-verified)*
- [ ] Update the A1 H105 D-row with this mounted component suite, exact original required independent keyboard/assistive tasks, representative actual observations and G103/PROOF04 return. Keep original REQ-UX-0500 human and REQ-UX-0501 live-performance/conditional customer legs separate. Run all three original workflow/operation readout duties at their actual downstream triggers. *(deterministic · layer: engineered)*
- [ ] Verification green, removal-sensitive tests, requirement IDs in PR, named D-rows and controls for unverified legs, ADRs for decisions/deviations, BUILD_INDEX/LEDGER closeout, clock dates, current stack CI, achieved/required layers, living-record and append-only rules, verbatim gates and actual harness identity. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020. A2 supplies mounted inspection evidence to A1's producer parity coverage. Neither successor claims downstream composed or independent legs.

## Cross-cutting invariants

Apply current manifest Cross-cutting invariants in full, including O203/O207/O208, current authority, single writers, preserved versioned history and original scoped evidence layers.

## Operating clauses

Read current manifest Operating rules, with a gap row for each. Independent implementation review explicitly covers original 115's corrected root notes and integration with A1.

## Reviewed input corrections

Read `inputs.py contribution-A2` alongside the two owned requirement views. These are the other owner's exact contributing duties and acceptance layers. Recover actual A1 interfaces and test/ADR at the landed head, with real costs replacing every projected byte allowance before dispatch. Show independently sourced registration maturity on the same ID through the mounted library and read client. All protected data uses current permissions and controls, including counts, history, cursor and exists signals. A1's mounted synthetic reader never establishes FUND05's GET as an available handler. Run complete implement-spec and current quality policy, fresh independent first review, substantive repair, separate second primitive audit and final-head recheck. Use the next free ADR after ADR-034, append to protected histories, and never change expected values, fixtures or digests to force a pass.

> Planning clarification, 2026-11-18T17:28:32Z. This file belongs to the historical two-ticket reference variant and is withheld. reference-variants.md records the repaired full HTTP binding and the separately priced generic-projector option. The distinct seven-concern proposal lives in smaller/. Neither variant has implementation admission.

> Amended 2026-11-18 after review2. A1 owns all account forms and their sole reauthentication decision in both two-ticket readings. This A2 consumes the actual A1 port/tests/ADR for accessible mounted integration and verifies its neutral account/error states against account-flow.md.

## 2026-11-18T18:10:07Z — adopted live successor, B42/B43

This live ticket adopts the reviewed **two-ticket generic source-directed projector** alternative, not the separate seven-ticket experiment. This dated adoption supersedes historical “proposed”, “withheld”, missing-review and old256k sizing notes copied above. Full input semantics and acceptance obligations are unchanged. For A1, the earlier requirement to read the literal full registry table is replaced ONLY by the exact generic reading in docs/build/planning/v09/admin01a-split/reference-variants.md: consume the complete interpreted semantic and reader-rule views, original packet/requirement/contribution clauses, account-flow.md, typed bootstrap and all named authority/code ports. Mechanically verify every complete source-associated operation; opaque values may not acquire interpreted behavior. Read new source bodies and reprice before any new interpretation. Account-flow.md and the latest dated account amendment govern both variants. The original115 remains the historical parent.

Execution remains one fresh worker per ticket with full implement-spec, no compaction, the700k ceiling and mandatory actual-capacity check. Root independently reviews, assigns fresh repair, runs a second primitive audit and affected rechecks. Workers never edit GATE DECISIONS, OPEN FINDINGS, RETURN PASS or the coordinator harness line. Preserve every user workspace, held-data, sole-owner, mutation, ADR, deferral-date and CI-SHA rule. The appropriate user-visible evidence stays engineered/fixture-only until its original real gate is met. A1 must append the consumer-routing note to AGENTS when it updates engineering commands.

> Amended 2026-11-19T02:41:50Z (B45; manifest Plan extensions): CODEORG01 (115c) now lands after ADMIN01A1 and before this ticket. This ticket additionally depends on CODEORG01 and every accepted major corrective ticket it places before A2. Effective base_branch and PR base are the immediately preceding verified corrective chainTip (or CODEORG01 if no correction exists), resolved at dispatch after operator-merge reconciliation; the original header remains historical. Read the published architecture/conventions guides and exact old-to-new owner/import map, follow semantic package naming, and consume the current A1 interfaces at their mapped locations. Preserve this ticket's original scope/requirements, ownership, tests and evidence layers. Do not dispatch while A1 quality or accepted major organization corrections remain open.
