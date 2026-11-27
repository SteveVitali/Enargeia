# ADR-099: Frontend client unit tests by behaviour, shared client fakes and a stricter unit runner

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** CODEORG13B (115q), B45
- **Requirement ids:** B45; CODEORG13B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115q_CODEORG13B__frontend-client-unit-tests-by-behaviour.md (incl. its
  coordinator notes of 2026-11-26T06:27:26Z and 2026-11-27T10:23:42Z); findings APP-TESTS-01, -05,
  -11, -14, -15, -19, -21; conventions rules 22, 25, 27, 28, 30; ADR-098 §6, §7
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

`frontend/tests/unit/client.test.ts` (4,301 lines, moved whole by CODEORG13A) held 89 test sites
(105 runtime tests) in accretion order with no grouping, helpers defined mid-file at first use,
`settle` with two meanings, 13 hand-built visibility documents, mutable module-level fixtures and
wire literals (`"arch_c01_4"` 14 times, `"/workbench/registration"` 18 times). The contract fixes
`client-fakes.ts` first, then `api/client`, `api/registration`, `polling/schedule` and
`polling/poll` test files, "and further files by behaviour as the map requires", with no change to
any expected value or timing. The CODEORG13A review routed three minors here: the unit runner
silently skips a misplaced `*.test.ts`, two stale architecture.md rows, and an ESLint exemption that
also covers an un-awaited subtest.

## Decision

1. **Files by behaviour, mirroring `src/api` and `src/polling`.** Each test statement moved verbatim
   (docs/build/reports/CODEORG13B-proof/split.mjs, assignment `assign.json`):
   `api/json.test.ts` (strict, bounded decoding: 4), `api/registration.test.ts` (registration
   evidence, binding and epoch limit: 8), `api/client.test.ts` (requests, capability-page decoding,
   refusal mapping: 8), `api/client-authority.test.ts` (one current epoch, reset, session loss,
   retired reads: 12), `api/body-disposal.test.ts` (bodies cancelled once: 6),
   `polling/schedule.test.ts` (cadence, Retry-After parsing, backoff: 4), `polling/poll.test.ts`
   (terminal refusals, failure reasons, callbacks: 5 sites, 7 tests), `polling/poll-requests.test.ts`
   (a request owns its read: 10), `polling/retry-after.test.ts` (wait ownership in compound polls:
   9 sites, 15 tests), `polling/pool.test.ts` (coalesced callers: 6) and
   `polling/visible-refresh.test.ts` (fresh reads shared on visibility: 17 sites, 25 tests). The
   assignment follows the CODEORG01 behaviour map; the two map rows the contract did not name
   (body disposal, visible-refresh sharing) and the split of request ownership and Retry-After get
   their own files because each is a statable behaviour with 6–17 sites. Every file passes alone.
2. **`client-fakes.ts`** holds the shared fakes, each named by what it does and documented:
   `emptyCapabilityPage` (was `wire`), `jsonResponse` (`json`), `flushMicrotasks` (the local
   two-microtask `settle`), `nextMacrotask` (`turn`; also the seven inline one-turn
   `setImmediate` awaits), `flushMacrotasks` (the five-turn `settle`), `visibleDocument`
   (`pollDocument`; also 10 inline `{ hidden: false }` documents), `dispatchVisibilityChange`
   (`visibleAgain`), `deferred` (`barrier`), `racingRegistrationPoll` (`racing`),
   `staleTokenRefusal` (`staleToken`), `registrationResponse` (`pollPage`),
   `terminalObservation` (`summary`), `responseWithRetryAfter` (`delayedResponse`), and unchanged
   `observeFailure`, `failureDetails`, `dependencyProblem`, `dependencyRefusal`, `pollBinding`,
   `capacityProblem`, `requestLimited`, `unexpected`. Renames were applied by symbol (TypeScript
   checker), so shadowing locals were untouched. Module-level fixtures (`emptyCapabilityPage`,
   `pollBinding`, `dependencyProblem`, `capacityProblem`) are deep-frozen.
3. **Wire literals** come from `wire.generated.ts`: `capabilityRead.operation` for `"arch_c01_4"`
   and `capabilityRead.path` in the request-URL expectation. `"/workbench/registration"` is the
   workbench's own route, not a generated wire read, so it is one exported constant,
   `REGISTRATION_PATH`. The poll cadence values (2 s, 10 s, 30 s, 60 s) stay literal: production
   exports no constant for them and exporting one is a production change the contract excludes;
   the test states them as an independent oracle, said in a comment (conventions rule 27).
4. **Named cases.** The four loops APP-TESTS-19 cites run each case as an awaited `t.test`
   subtest named by its case (30 cases): the streamed byte bounds (12), registration binding
   changes (6), Problem media by status (8) and registration 404 bodies (4). Assertions inside are
   unchanged; a failing case is reported by name. Other loops keep their bodies; several already
   pass the case as the assertion message.
5. **Teardown.** The three poll tests that called `stop()` after their last assertion now call it
   in `finally`, so a failing assertion cannot leave a poll scheduled; the success path is
   unchanged. Patched globals already use `t.mock` (restored per test).
6. **Titles without ticket ids.** "only the closed FUND03 JSON 403 supplies browser or session
   guidance" → "only the closed security JSON 403 codes supply browser or session guidance", and
   "both original E201 descriptor examples and their nested negatives use the typed GET" → "the
   design's capability-discovery examples and their nested negatives use the typed GET"; the ids
   move to the comment above each test.
7. **Misplaced unit tests are refused.** `tests/run-unit-tests.ts` walks `tests/` recursively and
   exits 1, naming the files, when any `*.test.ts` lies outside `tests/unit/`. **Correction of
   ADR-098 Consequences** ("An empty or misplaced unit discovery now fails"): under ADR-098 only a
   discovery that found no test failed; one misplaced file beside a non-empty `tests/unit/` was
   skipped silently. It now fails.
8. **Subtests must be awaited.** The `no-floating-promises` known-safe exemption for `node:test`
   names also matched `TestContext.test`, so an un-awaited subtest passed lint. Type specifiers
   cannot tell the module function from the method of the same name, so a `no-restricted-syntax`
   rule in the tests config rejects a bare `x.test(...)`/`describe`/`it`/`suite` member-call
   statement; module-level registrations, awaited and explicitly `void`ed subtests stay allowed.

## Changed assertions

None. All 410 `assert.*` calls of the 92 test sites are found in the new tree with equal text after
the renames above (docs/build/reports/CODEORG13B-proof/assertion-inventory.json); none merged.
`failureDetails`' `assert.ok` and `unexpected`'s `assert.fail` moved unchanged into
`client-fakes.ts`.

## Consequences

- 108 → 108 top-level tests, 2 renamed, 0 lost; 30 named subtests make the runtime count 138
  (test-id-map.json). Seven seeded controls are decisive (controls.json).
- A reader finds a behaviour's tests next to the module that owns it; the fakes are named once.
- The dependency rule for tests is unchanged: unit tests import only `src/workbench-client.ts`
  and `src/wire.generated.ts`.

## Alternatives considered

- `describe` blocks in one file: keeps a 4,300-line file; the contract asks for files.
- Exporting the cadence constants from `polling/poll.ts`: a production change, out of scope.
- Converting every case loop to subtests: changes structure of tests whose cases already carry
  messages, for no new information; the cited loops were the unlabelled ones.
- Narrowing the exemption through type specifiers: they match by declaration name and package, so
  the method and the function are indistinguishable.

## Revisit trigger

Production exporting the poll cadence or the registration route; a new frontend test directory or
runner; typescript-eslint gaining a specifier that distinguishes `TestContext.test`.
