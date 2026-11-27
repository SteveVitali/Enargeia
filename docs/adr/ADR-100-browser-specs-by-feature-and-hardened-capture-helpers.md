# ADR-100: Browser specs by feature, one owner per browser support concern, and hardened capture helpers

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** CODEORG14 (115r)
- **Requirement ids:** B45; CODEORG14 AC1–AC4; findings APP-TESTS-08, -09, -10, -13, -18, -21, INT-02; D-REPAIR01D-2
- **Spec:** docs/tickets/115r_CODEORG14__browser-test-architecture.md; amends ADR-068 (one sentence and its acceptance rule); corrects ADR-099 §8's rationale; ADR-061–067 unchanged

## Context

`frontend/tests/browser/shell.spec.ts` ran one ~905-line body for four journeys through two
booleans, so its first failure hid about thirty behaviours. Two support files were scenarios
with assertions, the registration-GET predicate was copied six times, DevTools plumbing three
times, and `withResponseBody` was one 320-line function for two capture strategies. The test
server was launched by a hard-coded `.venv/bin/python` path with an untyped ten-command
protocol. D-REPAIR01D-2 recorded five latent gaps in the capture helpers, and the CODEORG13B
review routed the ESLint subtest rule here: it rejected Playwright's `test.describe`, and its
rationale ("the runner does not await") is wrong on Node 26.13.

## Decision

1. **Specs by feature over one signed-in-owner fixture.** `support/fixtures.ts` extends
   Playwright's `test` with `server` (the workbench test server), `accountFlows`, the options
   `credential` (`ascii` | `supplementary`) and `originGuard`, and `owner`. The owner fixture
   signs a fresh account up, verifies it, sets its password, signs in, enables current control,
   reloads to "Current registration checked." and yields the context, page, a read tracker
   installed at page creation, the permitted registration body and its capability-read
   operation. By default it routes every request of its context and fails the test if any left
   the origin, as the journeys did. The specs are `account-lifecycle` (the two same-browser
   journeys, the form tests and the escaped entries), `holder-journeys` (the two cross-browser
   journeys), `registration-status`, `poll-refresh-races` (with the previous-document race),
   `session-end` (reset, step-up, sign-out; F-039), `layout-accessibility` and
   `no-js-fallback`. `shell.spec.ts` is gone; the old → new map is
   `docs/build/reports/CODEORG14-proof/test-id-map.json` and every old journey `expect` is
   located in `assertion-inventory.json` there.
   - The four journey names survive as tests. Each keeps its account sequence, account
     targets, cookie, refusal-then-permitted read, shell listing, disabled control, step-up and
     sign-out. The same-browser-only middle moved to the feature specs and runs there once.
     The supplementary-character journey's later credential entries (reset from another
     context, renewed sign-in, step-up, sibling sign-in) run in `session-end.spec.ts` under
     both credentials. Its other steps never depended on the credential and run once.
   - Ordering preconditions are kept: each quiesce, reveal, hidden-new-documents window and
     restoring reload precedes the same assertions it preceded. One reload quiesces first that
     did not before: the shell capture reload in `registration-status`. ADR-067 already states
     that precondition for `withReloadedRegistration`, and §4 makes it necessary.
   - The F-039 pair keeps its no-routing condition (`originGuard: false`). Its fetch trigger
     is an init script, so it takes effect at one reload after the owner fixture signs in,
     before the reset.
2. **One owner per support concern.** `support/registration.ts` owns the registration-GET
   predicate (`isRegistrationRead`), the read tracker (`trackRegistrationReads` over the pure
   `PendingReads`), the hidden-document control (`DocumentVisibility`, an explicit
   `shown`/`hidden` state machine; `reveal` refuses a document that is not quiesced, a commit
   resets it, and `hideNewDocuments` replaces the presentation helper's init script) and reload
   selection (`withReloadedRegistration`). It absorbs `registration-quiescence.ts` and
   `reload-registration.ts`. `support/cdp.ts` owns the DevTools session, its main frame, the
   drain round trip, the per-request records and the loader-ID binding (`bindReloadedRead`).
   `support/response-body/` holds `observe.ts` (selection, terminal outcome, ADR-063
   provenance, ordering record; `observeResponseBody`), `streamed.ts` (`withStreamedBody`) and
   `paused.ts` (`withPausedBody`). `support/account-flows.ts`, `routes.ts`,
   `workbench-server.ts` and `sign-in-layout.ts` (byte-identical move of `signin-reflow.ts`)
   are named after their exports. The two scenario helpers are tests now.
3. **Typed server protocol and launcher.** `ServerCommand` in `support/workbench-server.ts` is
   a TypeScript union of the ten commands, with each reply type. `Op` (a `StrEnum`) in
   `tests/support/workbench_server.py` names the same set, and the server dispatches on it.
   `test_workbench_server.py` checks that the union and the enum agree, with a control for a
   dropped or added member. The launcher resolves the repository from its own location (not
   the working directory) and the interpreter from uv's `UV_PROJECT_ENVIRONMENT` or `.venv`.
   It fails clearly when that interpreter is missing.
4. **D-REPAIR01D-2, all five gaps.**
   1. *Acceptance.* A locally cancelled fetch passes only when its caller states the explicit
      contract `"single-json-value"` (`withStreamedBody(…, contract)`), and then only under
      every ADR-068 condition. Without the contract, any cancellation fails the transfer
      check. The four current fetch callers (empty, denied, expiry, stale token) state it.
      Page-side EOF is not observed. The contract makes the stronger claim explicit instead.
   2. *Framing.* The test server's `DeclaredLength` wrapper declares `Content-Length` on every
      buffered Django response. Chromium now fails a short body, and the helpers can compare
      bytes. `StalledRefusal` still strips the length of its one stalled 503 on purpose. A
      streaming response stays close-delimited: its length is unknown before its last chunk.
      The fixture's registration bodies fit one release chunk.
   3. *Controls.* The decisions are pure functions: `cancelledStreamBody`, `completeJSON`,
      `finishedStreamBody`, `bindReloadedRead`, `PendingReads` and `DocumentVisibility`. Each
      has cases that flip one condition of an accepted neighbour: the contract; `canceled`;
      `ERR_ABORTED`; a stream that DevTools saw finish rather than cancel (the old
      `cancelled.has`); streaming before the end; object or array; strict UTF-8; content coding;
      JSON media type; declared length; the loader ID and the one document; tracker clearing;
      and the reveal guard. Each seeded removal fails its control: 18 in the
      decisions, 3 end to end (the paused strategy's finished requirement, the contract's
      wiring, a chunk dropped from the capture) and 3 in the server
      (`docs/build/reports/CODEORG14-proof/controls.log`). A loopback test adds a complete
      cancelled body without the contract.
   4. *Pairing.* `recordFrameRequests` keys every main-frame request by its DevTools request ID:
      the document comes from that request's `requestWillBeSent`, the status from its
      `responseReceived`. `bindReloadedRead` requires one document request, that it is the
      frame's document after the reload, and one read of the endpoint with the selected status
      in the whole observation, issued by that document. Playwright exposes no DevTools request
      ID: its `timing().startTime` is not derived from the shared fields (probe, run ledger). So
      the Playwright request is joined to that record by ADR-063's rule instead: it is the only
      observed read with that status. An ambiguous window fails. It never falls back to list
      position. The previous-document race takes the outgoing document from the wake request's
      own record and the incoming one from the next document request in the same stream.
   5. *Byte count (done, not declined).* `finishedStreamBody` compares the streamed byte count
      with an identity-coded response's declared `Content-Length` and fails on a mismatch. A
      content-coded body streams decoded bytes, so it is not compared. Controls: a correct
      length across two chunks passes end to end. A capture seeded to drop a chunk under that
      correct length fails with "Captured 9 streamed bytes, but the response declares
      Content-Length 19", and so does the pure case.
5. **ADR-068 amended.** Its sentence "Truncation and transfer failures still fail the selected
   request's terminal check" overstated what was proved. Under close-delimited framing a
   cleanly closed short body read as finished, and a cancellation proved neither page EOF nor
   a whole body. Read it now as: a streamed body must equal its declared length when one is
   declared. The fixture server declares one for every buffered response. A cancellation
   passes only under the caller's single-value JSON contract.
6. **ESLint subtest rule.** The `no-restricted-syntax` rule now applies to `tests/unit/**`
   only. Playwright's `test.describe(...)` and `test.use(...)` are synchronous registrations
   (seeded: a browser spec with both passes lint; at 320bcbba both failed). Correction to ADR-099
   §8 and the old rule comment: on Node 26.13 an un-awaited subtest still runs, and its parent
   waits for it before the parent ends. But the parent's code after the call runs before the
   subtest finishes (probe: `["parent code after the call","child done"]`), so `void` is not
   safe either. The rule now also rejects `void t.test(...)`. A subtest is awaited, as the
   CODEORG13B AGENTS note says. Seeded: an un-awaited and a `void`ed unit subtest each fail;
   an awaited one passes.
7. **Wire literals.** Browser specs take the CSRF header, the Problem media type and the
   capability-read operation from `capabilityRead` (APP-TESTS-21). Unit fakes and response
   inputs in seven unit files now use `capabilityRead.problem`, `.response` and `.csrf`.
   `api/client.test.ts` and `api/transport-refusal.test.ts` keep their literals as an
   independent oracle. They decide which media types and header names the client accepts or
   sends, and a generated constant there would move with the code it checks.

## Consequences

The browser suite grows from 31 to 59 tests (the moved 31 plus focused splits, credential
variants and controls), and a failure names its behaviour. One cancellation that the old
helper accepted silently now needs the caller's explicit contract. A new fetch caller without
one fails visibly on Chromium's local cancellation. Declared lengths make Chromium, not only
the callers' `JSON.parse`, fail a truncated fixture body. The wiring of each pure decision into
its helper is a single call. Removing it is not caught by a browser test, because every
current journey is correct. That limit stands as ADR-068 recorded it for the earlier
conditions.

## Alternatives considered

- Observing page-side EOF with an instrumented reader: invasive to the client's own body
  consumption, which ADR-068 showed to be timing-sensitive; the explicit contract is checkable.
- Pairing by a test-added request header or by Playwright's `startTime`: the header changes
  the product exchange through a third Fetch interceptor, and `startTime` did not equal any
  value computed from the shared DevTools fields.
- Keeping the journeys whole with smaller helpers: the first failure would still hide the rest.

## Revisit trigger

Any Chromium or Playwright update (Playwright exposing a request's DevTools ID would allow a
direct join). A streaming registration body in the fixture. Any new fetch caller of
`withStreamedBody`. A Node release that changes how `node:test` orders subtests.
