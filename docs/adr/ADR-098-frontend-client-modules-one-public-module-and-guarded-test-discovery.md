# ADR-098 — Frontend client modules, one public module and guarded test discovery

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG13A (115q), B45
- **Requirement ids:** B45; CODEORG13A AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115q_CODEORG13A__frontend-client-modules-and-test-layout.md (incl. its
  coordinator admission of 2026-11-26T06:27:26Z); findings APP-07, APP-18, APP-19, APP-28,
  APP-TESTS-12, APP-TESTS-16; ADR-069 §7, §8; conventions rules 10, 28–31
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

`frontend/src/client.ts` (1459 lines) held strict JSON parsing, registration validation, retry
timing, read pooling, the visibility bus, `WorkbenchClient` and the `poll` loop; `index.tsx` was one
220-line `Shell` plus bootstrap and showed build-ticket IDs in four copy strings. The frontend tests
were flat in `frontend/tests/`; `node --test tests/*.test.ts` and Playwright `testMatch: "*.spec.ts"`
did not recurse, so a moved file would silently drop tests, and `node --test` passes a glob that
matches nothing. ESLint had no floating-promise rule. The contract fixes the target files
(`api/{json,registration,client,errors}.ts`, `polling/{schedule,visibility,pool,poll}.ts`,
`shell/`), keeps every client behaviour, the entry points and the exported API, and requires the
type named `Evidence` like the server.

## Decision

1. **Module contents (moved verbatim by line range).** `api/errors.ts`: `ReadError`,
   `copyFailure`, `superseded`. `api/json.ts`: `Immutable`, `freezePage`, `scalarString`,
   `strictJSON`, `isObject` (was the private `object`), the bounded `readJSON` and `mediaType`.
   `api/registration.ts`: `Evidence` (was `Maturity`), `Registration`, `CatalogBinding`,
   `isRegistration`. `api/client.ts`: `WorkbenchClient`, `ReadObservation`, the scope-losing
   `refusal` decode (it reads bodies through `json.ts`, which throws `ReadError`, so it cannot sit in
   `errors.ts` without a cycle). `polling/schedule.ts`: `RetrySchedule`, `retryDelay`.
   `polling/visibility.ts`: `subscribeVisibility`, `Visibility`, `Refresh` and the dispatch counter.
   `polling/pool.ts`: `ReadPool`, `SharedRead`, `ReadDelivery`, `Ownership`, `PollRequest`,
   `Invocation` and the request→invocation registry. `polling/poll.ts`: `poll`, `pollDelay`,
   `Observation`. `capabilities()` is documented as pending FUND05 at the module head and the
   method (APP-28).
2. **One owner per piece of state.** The visibility counter is owned by `visibility.ts`; the client
   reads it through `latestRefresh()` instead of the shared module variable. The invocation registry
   (`invocations`) is owned by `pool.ts`; the poll writes it and the client reads it. Each exists
   once.
3. **Dependency direction.** `polling/schedule.ts` and `visibility.ts` import nothing; `pool.ts`
   imports them and `api/errors.ts` (type only); `poll.ts` imports `api/errors.ts` and the polling
   primitives, never `api/client.ts`; `api/client.ts` imports the primitives it pools and schedules
   with. No module cycle. `ReadDelivery.client` is typed `object` (it is compared by identity only)
   so `pool.ts` needs no type import of `WorkbenchClient`. This refines architecture.md's "api ←
   polling (polling uses the client's read API)": the poll loop depends on the read API's errors and
   on the pooling primitives, and the client depends on those primitives.
4. **One public module.** `frontend/src/workbench-client.ts` re-exports the unchanged public API
   (`WorkbenchClient`, `ReadObservation`, `ReadError`, `strictJSON`, `Registration`, `Evidence`,
   `poll`, `pollDelay`, `Observation`, `PollRequest`, `retryDelay`). The shell and the unit tests
   import only from it; modules under `api/` and `polling/` import one another directly. Only the
   contract's rename changes an exported name (`Maturity` → `Evidence`, used by no consumer).
5. **Shell components.** `shell/shell.tsx` `Shell` (state, effects, layout), `status.ts`
   (`statusMessages`, `refusalStatus`), `modules.ts` (`workbenchModules`), `operation-results.tsx`,
   `command-palette.tsx`, `unavailable-panels.tsx`. `index.tsx` and `account.ts` stay the esbuild
   entry points with the same output names. The four copy strings change to the contract's exact
   words (APP-19); the four browser assertions on the old copy change in the same commit (below).
6. **Test layout and discovery.** `tests/unit/` (node:test; `client.test.ts` moved whole,
   `api/response-lifetime.test.ts`, `api/transport-refusal.test.ts`), `tests/browser/` (specs),
   `tests/browser/support/` (the six helpers, same names). `npm run test:unit` runs
   `tests/run-unit-tests.ts`: `node --test` over `tests/unit/**/*.test.ts` with the usual spec
   output plus a TAP report, propagating a failure and failing when the report counts no test.
   Playwright uses `testDir: "tests/browser"`, `testMatch: "**/*.spec.ts"` and its own refusal of a
   run that finds no test; nothing passes `--pass-with-no-tests`. Both are shown by seeded controls.
7. **Floating promises.** ESLint enables type-aware `@typescript-eslint/no-floating-promises` for
   `tests/**/*.ts` (`projectService`). Registrations from `node:test` (`test`, `describe`, `it`,
   `suite`) are known-safe calls (the runner awaits them); `void` stays the explicit way to drop a
   promise. The tree had no other violation, so no test changed.

## Changed assertions (intent kept)

- `tests/browser/shell.spec.ts` three `toContainText("OPS01")` → `toContainText("the
  current-control service is not connected")`, and one exact-string expectation; and
  `tests/browser/support/registration-presentation.ts` one exact-string expectation: the
  current-authority-unknown status still shows the unavailable message, now in the contract's words.
  Fail-before: with the old copy the "holder changes browser" journey fails at that assertion.
- Moved unit tests change only their import path (and `client.test.ts` its relative path to
  `E201-journeys.json`); the specs change only their helper imports.

## Consequences

- A reader finds retry timing in `polling/schedule.ts`, the poll loop in `polling/poll.ts`, strict
  decoding in `api/json.ts` and the shell's copy in `shell/status.ts` and `unavailable-panels.tsx`.
- A bundled differential (docs/build/reports/CODEORG13A-proof/differential.py) shows the client
  code identical to the base except the `latestRefresh()` accessor, the two private renames and the
  `capabilities()` doc comment. The workbench bundle grows 391 bytes raw (132 gzip) from component
  and module boundaries and the copy.
- An empty or misplaced unit discovery now fails; a nested test file anywhere under `tests/unit/` or
  `tests/browser/` is found.
- The operation rows still show each registration item's `handler_owner` as served (wire data);
  that is not frontend copy.

## Alternatives considered

- Re-exporting from `api/index.ts` and `polling/index.ts`: two public modules; the contract asks for
  one.
- Keeping `refusal` in `errors.ts`: needs `json.ts`, which needs `errors.ts` (a cycle).
- `void` before every `test(...)`: 92 edits to a file CODEORG13B splits, with no safety gain.
- A wrapper for Playwright's discovery: duplicates its built-in "No tests found" failure.

## Revisit trigger

A new frontend runner or test directory; a server-served module list (ADMIN01A2, APP-18) replacing
`shell/modules.ts`; FUND05 mounting the capability GET (the `capabilities()` note).
