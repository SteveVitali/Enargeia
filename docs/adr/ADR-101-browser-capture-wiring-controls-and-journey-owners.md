# ADR-101: Browser capture wiring controls, the shell checks per journey owner, and the D-REPAIR01D-2 row shape

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** CODEORG14 (115r), repair round after the independent review of PR #57
- **Requirement ids:** B45; CODEORG14 AC2–AC4; D-REPAIR01D-2 (gap 3)
- **Spec:** docs/tickets/115r_CODEORG14__browser-test-architecture.md; amends ADR-100 §1, §4.3 and its Consequences (ADR-100 is pushed and unchanged)

## Context

An independent review of PR #57 (head 7df787ca) found the ADR-100 oracles sound but three
gaps. (1) Three decision call sites were not removal-sensitive. With `settle` skipping
`finishedStreamBody` (S1), 32/32 support tests still passed. Removing the `bindReloadedRead`
call (S5) or the tracker's `reads.commit()` (S6) left the full suite at 59/59. ADR-100's
Consequences accepted this limit, but D-REPAIR01D-2 asked for controls on the loader-ID
binding and on tracker clearing. (2) The D-REPAIR01D-2 closeout put its DONE text in an extra
eighth cell and left the status cell at `OPEN 2026-11-26`. (3) ADR-100 §1 and test-id-map.json
said the shell checks were "same-browser-only". At 2eb54a40, `shell.spec.ts` lines 283–443
ran outside every `if (same)` for all four journeys. Those lines are the reloaded-shell
capture with its no-store and CSP headers, the palette, 320 px, axe, the transfer budget,
200% reflow and script-free navigation. The split ran them once, for one ASCII
same-browser owner, so the two other-browser journeys and the supplementary credential lost
them without notice.

## Decision

1. **Wiring controls, one per call site.**
   - *S1, settle.* `streamed.ts` exports `streamedStrategy(contract)`, the whole strategy;
     `withStreamedBody` only passes it to `observeResponseBody`. `response-body.spec.ts › the
     streamed strategy settles a capture through both decisions` calls its `settle` with fake
     captures. A finished capture returns its bytes at the declared length. A truncated chunk
     list or a stream without streaming fails. A cancelled capture is accepted only with the
     contract. A failed stream command fails a finished request. `accepts` admits only
     `ERR_ABORTED`. Seeded: `settle` returning the concatenated chunks without
     `finishedStreamBody` fails it ("Received: origin_rejected\"}").
   - *S6, tracker commit.* `registration.spec.ts › a reload releases the replaced document's
     unreported read` uses a loopback origin. Its first registration GET is held by a route
     that never answers. A probe on Playwright 1.64.1 (Chromium) showed such a read reports neither
     `requestfinished` nor `requestfailed` after the document is replaced, with a held route
     or a held server. The test reloads, waits for the new document's read to finish and
     calls `reads.quiesce()`. That resolves only because the main-frame commit cleared the
     held read. Seeded: removing `reads.commit()` fails it with "registration reads settle
     while the document is hidden" (the quiesce poll's timeout).
   - *S5, reload binding.* A cheap control exists. `registration.spec.ts › a reload binds its
     read to the one reloaded document` first checks that a plain reload is accepted (status
     200). It then runs a reload whose first navigation (to a held `/stall`) is superseded by
     a second one. Playwright still sees one main-frame commit and one registration read with
     that status, so the Playwright-side checks pass. DevTools saw two document requests, so
     only `bindReloadedRead` refuses it. Seeded: removing the call makes the rejection
     expectation fail.
   - Receipts are in the run ledger and `CODEORG14-proof/controls-repair.log`. Each seed
     ran on its own copy of `frontend/` with only that edit; the other cases in each file
     passed.
2. **ADR-100's Consequences, corrected.** "The wiring of each pure decision into its helper is
   a single call. Removing it is not caught by a browser test" no longer holds for these three
   call sites. The paused strategy's finished requirement and the contract's wiring were
   already covered end to end (ADR-100 §4.3).
3. **The shell checks run for every journey owner.** `support/fixtures.ts` adds the owner
   option `startBrowser` (`same` | `other`) and the table `JOURNEY_OWNERS`. The table holds
   the four former journeys with their credential and start browser. With `other`, the owner
   fixture signs the account up in a separate guarded context, which must make no request
   outside the origin and then closes. The owner's own context verifies, sets the password,
   signs in and uses the workbench, as the holder did. Five tests now run in a
   `test.describe(<journey>)` per table row:
   - `registration-status › the reloaded shell lists the operation its own registration read
     permits`;
   - the three owner tests of `layout-accessibility` (palette, 320 px and axe; the transfer
     budget; 200% reflow);
   - `no-js-fallback › script-free navigation consumes the same server-held session`.

   The five first-round titles gain the journey prefix, and 15 variants are added. The two
   other-browser journeys had identical code at 2eb54a40 and differ only in name here too.
   Both run, to match the base. Two differences from the base are deliberate. The
   other-browser owner's reads are tracked, and it quiesces before the shell capture: ADR-100
   §1 made that precondition unconditional, and ADR-067 states it. The start context closes
   after signup instead of at the end: none of these checks uses it. `holder-journeys` keeps
   the start browser's refused sign-in. No check was left out for any journey.
4. **D-REPAIR01D-2 row shape.** The status cell now leads with the same DONE text, adds
   `(as-of #57)` and keeps `· history: OPEN 2026-11-26`. The row has the table's seven
   cells. The malformed row was pushed on the PR branch only, not on `main`. So it was
   corrected in place, and a dated correction note was appended to DEFERRALS.md. Against
   the hosted range (PR base `main` 2eb54a40 to the head), the history check sees OPEN → DONE
   with the new date 2026-11-27, which it accepts. Against the incremental range from the
   pushed head 7df787ca, the old row already contained 2026-11-27 (in its eighth cell). The
   validator therefore reports `status-date` there (run ledger). That range is not the one CI
   checks, and adding an invented date would be false.
5. **Server protocol and framing nits.** `OP_FIELDS` in `tests/support/workbench_server.py`
   names each command's request fields. The server refuses a line carrying any other set.
   `test_workbench_server.py` checks that each `ServerCommand` member carries exactly those
   fields, with a control for a dropped, renamed or added field. `DeclaredLength` no longer
   declares a length on a 1xx, 204 or 304 response (RFC 9110 §8.6). Each has a seeded removal
   that fails its test.

## Consequences

The browser suite grows from 59 to 77 tests (3 controls, 15 journey variants), adding about
30–45 s per run on this host (2.0–2.5 min, from 1.5–1.8). Python gains 4 server tests. Each of the three call sites now has
a control that fails when the call is removed. The shell checks again cover the
other-browser holder and the supplementary credential. The first-round titles of five tests
change, and the test-id map records the renames in a dated correction.

## Alternatives considered

- One combined shell test per journey, as in the base: it would undo the per-feature split
  that ADR-100 §1 decided.
- Running only the "credential-relevant" checks per journey: no check in the block depends on
  the credential alone. The other-browser difference is the context holding the session.
  Picking a subset would need an argument per check, and all five are cheap (≈ 2–7 s each).
- An instrumented `bindReloadedRead` spy for S5: the superseded-navigation reload exercises
  the real binding with no test-only hook.

## Revisit trigger

A Playwright release that reports a replaced document's in-flight requests as failed, which
makes `reads.commit()` redundant and changes what the S6 control proves. A change to how
Chromium reports a superseded navigation's document request. A new journey added to
`JOURNEY_OWNERS`.
