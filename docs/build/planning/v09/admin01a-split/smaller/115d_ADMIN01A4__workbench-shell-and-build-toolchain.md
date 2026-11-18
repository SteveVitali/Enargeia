# ADMIN01A4 — Workbench shell and build toolchain

- **Sequence:** 115d · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01, ADMIN01A1, ADMIN01A3
- **Run:** `implement-spec spec=docs/tickets/115d_ADMIN01A4__workbench-shell-and-build-toolchain.md`
- **Gate status:** proposed and held for fresh Phase 4, resource admission and adoption
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** full author and independent-review envelopes in smaller/fit.json. Remeasure current inputs before dispatch.

## Load (read these — do not re-read others)

Read smaller/shared.md in full with current worker-context recovery, original 115 and both dated clarifications. Read the complete `smaller_inputs.py ADMIN01A4 packet` and `smaller_inputs.py ADMIN01A4 ports` outputs from docs/build/planning/v09/admin01a-split (run python3 -B from the repository root). They select original prose, normative roots/bases, owned obligations, contributing clauses and current source ports. Reconfirm anchors before work. Makefile:1, .github/workflows/ci.yml:1, tests/conftest.py:141 and :180, tests/test_harness_config.py and H6 §§2/4/5. Read A1’s mounted shell/route and A3’s catalog identity, plus their tests and ADRs. This PR forks from and targets ADMIN01A3’s landed branch.

## Goal

Mount one TypeScript/React engineering workbench inside A1's authenticated server shell and make the build, keyboard checks and mounted asset measurement reproducible.

## In scope — deliverables

1. Pin Node (version file), React/TypeScript, TanStack Query v5, ESLint and the headless-browser/axe tooling to exact releases at least two weeks old. Document age, licenses and G5/G7 basis, lockfile and whether assets are committed or built in CI in an ADR. Use Node for build/test only, one React tree, no React SSR, separate server, model-admin or privileged ORM preview. Use a commit-SHA-pinned setup-node action. make setup runs npm ci --ignore-scripts, make lint runs tsc --noEmit and ESLint, make test and CI run the unit and pinned headless keyboard/axe/reflow suites offline after dependencies are installed. Document Engineering commands. If browser CI truly cannot run, append a D-row with compensating evidence and an owner/trigger.
2. Serve same-origin static assets below /workbench under strict CSP without inline script/eval. Apply H6 shared tokens. Provide six named navigable modules, server-rendered navigation fallback, opaque-ID deep links, tenant/realm selector, scoped search, keyboard palette, current-control banner, landing health/owed-work and durable activity drawer mount. A3 supplies static structural identities. Establish the UI port for A6's permission-filtered presentation. Before A6/FUND05 it renders safe unavailable slots only, without a domain fetch/private catalog dump. Suppress unsupported commands, expose the safe owner and reason only when disclosure is allowed. A5 owns the single transport and realm-reset mechanism. No shell-local cache, scheduler or independent permission decision.
3. Apply the B35/F-031 fix exactly once. Add --volumes to the existing docker rm --force session-end path. Preserve externally supplied DSN semantics, isolate only the fixture's own container and discover its actual anonymous volume before teardown. Test the production command path for the option independently of docker run --rm. Test actual owned mount/container absence after teardown, distinguishing genuine not-found from daemon/error returns. Include a removal-sensitive case without automatic --rm masking behavior. Protect named/foreign volumes and sig-web-nm. Record a separate ADR line and the measured behavior. No host-volume cleanup.

## Tests to write and run

Exercise real authenticated Django, one mounted React root and no-JS fallback. Assert CSP, header policy, URLs, guarded buttons and keyboard deep links across all six modules. Inspect built assets and network traffic for privileged/data bypasses. Test focus, visible realm, missing owner data, 200%/320 CSS px and axe in the pinned headless suite. Measure the compressed mounted initial payload against 153,600 bytes and record conditions, raw values and failures. Test exact teardown arguments, real anonymous volume removal and the control isolating Docker's --rm behavior. Recheck disk before the default harness run.

## Acceptance criteria

- [ ] A4.1 Authenticated navigation, fallback and unavailable displays work through normal entry points. Real shell assets and bundle measurements are recorded and independently reproducible. *(deterministic · layer: fixture-verified)*
- [ ] A4.2 Exact release/age/license proof, action SHA, lock, build policy and setup/lint/test/CI wiring are present. Keyboard/axe/reflow run at the actual mounted URL. *(deterministic · layer: engineered)*
- [ ] A4.3 Option-removal test fails without --volumes even where --rm would otherwise mask the regression. Capture actual owned volume disappearance, DSN path exclusion and separate F-031 evidence. *(deterministic · layer: fixture-verified)*
- [ ] A4.4 Annotate D-FUND03-1 and A1's H105 D-row with actual mounted browser probes, retaining actual H101/H105 observations. Pass the measured baseline and tokens to A7. *(deterministic · layer: engineered)*

- [ ] A4.U Complete the shared verification and closeout contract, with decisive tests, requirement stamps, achieved/required layers, dated debt, ADR/index, final-head full tests and tree/history/CI. *(agentic — the universal phase-gate AC)*

## Out of scope

A5 owns the fetch/poll adapter and realm lifetime. A6 mounts permitted catalog data. A7 supplies common inspection components. ADMIN01B owns durable receipts/status/commands, FUND06/OPS02 jobs/budgets and OPS03 retention/lineage.

## Requirement IDs to satisfy and stamp in the PR

REQ-P2-ADMIN-0021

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

## Cross-cutting invariants

Apply every current manifest Cross-cutting invariant and smaller/shared.md. Preserve source and owner identity, fixed denominators, fresh current authorization and native evidence distinctions.

## Operating clauses

Apply the complete current manifest Operating rules and smaller/shared.md. Record a gap row for every clause, including the separately verified final-head and deferred human legs.
