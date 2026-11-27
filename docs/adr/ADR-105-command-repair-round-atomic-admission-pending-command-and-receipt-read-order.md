# ADR-105: Command repair round — atomic key admission, the pending command, receipt-read order and the full-request preview

- **Status:** Proposed
- **Date:** 2026-11-27
- **Ticket:** ADMIN01B (116)
- **Requirement ids:** REQ-P2-ADMIN-0003, REQ-P2-ADMIN-0016, REQ-P2-ADMIN-0017
- **Amends:** ADR-104 §3, §5, §8, §10 and its Consequences (ETag attribution); ADR-103 §5 for sent commands

## Context

Two independent passes over ADR-104's pushed head (b053c716, draft PR #59) found two major and
seven minor defects. (1) `submit` asked the ledger "is this key known?" (`outcome()`) and
reserved it (`reserve()`) in two critical sections. When the first command's owner refused
between them (`release()` frees the key), the second request was treated as a known key, skipped
the admission `If-Match`, the guard and the budget root, and `reserve()` then created a fresh
entry: the owner ran a smuggled body under a forged `If-Match`, a moved control generation and an
exhausted budget. (2) The shell remounts the authoring panel at every client authority change,
which A1's client signals at every failed registration read, a lost connection included. The
remount discarded a sent command whose outcome was unknown (key, `If-Match`, body, fingerprint),
and the fingerprint a lookup needs was never shown, although the packet requires clients to
"preserve original body/If-Match/key until outcome resolves". The minor findings: the receipt read
consulted the ledger before current authority and skipped the lookup's kind recheck; the ledger
had no per-principal quota; the preview claimed "exactly what will be sent" while omitting most
of the request, stayed editable and let `JSON.parse` collapse duplicate members; six mutants
survived; the TypeScript fingerprint test read its design sources unpinned; the F039 test did not
assert the 403's status mapping; and ADR-104 attributed the ETag strip to the browser-security rule.

## Decision

1. **Known and new are decided atomically.** `CommandLedger.reserve(..., create=False)` answers
   a known key (the original, 409 for another fingerprint, 410 after retention) in the same
   critical section that would create it, and returns `None` for an unknown key without recording
   anything. `submit` runs the new-key checks (admission `If-Match`, guard epoch and generation,
   budget root) only on `None` and then calls `reserve(create=True)`; no key is ever created
   unchecked, and a key released in between is checked like any new key. If another request
   created the same key meanwhile, the second `reserve` returns it as a replay (409 for another
   fingerprint). **Correction to ADR-104 §3/§5:** "linearizable (one lock each)" held for each
   ledger method, not for the submission, which composed two critical sections; the submission's
   key decision is linearizable only from this repair. Pinned by
   `tests/engine/workbench/commands/test_submission_race.py` (a ledger seam forces the release
   right after the submission's first ledger read; on the old code it returned 202 and ran the
   owner).
2. **The pending command (amends ADR-103 §5 for sent commands).** ADR-103 §5's rule stands for
   drafts and previews: every authority change discards them. A *sent* command whose outcome is
   unresolved is not a draft. `CommandClient` (one per page, beside the read client) keeps the
   page's one pending command (`pending()`, `subscribe`, `send`, `lookUpPending`, `stopWaiting`,
   `setAside`), bound to the read client's session generation, a new transport member that
   changes at sign-out, session replacement and every scope loss (401/403), never at a transient
   read failure:
   - *Retained* through a failed read and a changed policy epoch under the same session: the
     complete identity (target, principal, `Idempotency-Key`, `If-Match`, exact body text,
     fingerprint). The remounted panel shows it again with the full lookup identity.
   - *Not shown under a new authority:* any answer read under the earlier one. At each authority
     change a lookup result or lookup refusal is dropped (and with it the resend licence of an
     `authoritative_absent`), a shown receipt or refusal is dropped, and a lookup in flight across
     the change is not recorded; the user looks up again under the current authority.
   - *Discarded* at a session change or a stopped client: nothing of it is shown or looked up, and
     a send in flight stops being waited for. A lookup always runs over the page's session, so
     only the same principal can look it up; after signing in again the principal can enter the
     identity it was shown into the recovery panel.
   - While one is unknown, another submit is blocked until the user looks it up or sets it aside
     explicitly; no key is generated or replaced automatically.
   Pinned by the reviewers' probe as a browser test ("a lost connection keeps the outcome-unknown
   command and its full lookup identity"; on the pre-repair frontend the region was gone), "a
   session end discards the pending command" and the client unit tests.
3. **Receipt read.** `GET /v1/engine/operations/{id}` checks the identity, the current-control
   witness and the provider before reading the ledger, so an own and an absent receipt answer the
   same while authority is not current; another principal's or tenant's receipt is the same 404;
   then the status permission for its purpose and, for an authoring command, its kind's current
   author permission, exactly as the lookup (`e201_ops_2`) does, so a lookup denial cannot be
   bypassed by a receipt read (403).
4. **Per-principal quotas.** The ledger refuses a principal holding `LEDGER_PER_PRINCIPAL` = 1,000
   entries and tombstones (unknown outcomes included: they never age) with 429 `ledger_quota`;
   a release returns its share. The admission book already bounded a principal at
   `ADMISSION_PER_PRINCIPAL` = 256 of 4,096 (ADR-104 §10; it expires within 300 s). The packet
   names no values; one tenth of the process-memory capacity bounds one principal's share, while
   ten principals at quota can still fill the in-process ledger: sizing the durable successor's
   quotas is a D-ADMIN01B-2 duty.
5. **The preview is the prepared command.** Reading the precondition parses the body with the
   client's strict parser (`strictJSON`: duplicate members, lone surrogates and malformed text are
   refused, never collapsed), computes the fingerprint and fixes the key; the preview shows the
   method, route, content type, `Idempotency-Key`, `If-Match`, exact body text, fingerprint and
   the identity, and says only the session's CSRF token is added. Any edit discards the preview
   ("its preview was discarded"); the precondition button now needs purpose, reason and budget
   root, which the prepared body carries. Single flight is two layers: the panel removes the
   submit control before the request starts, and `CommandClient.send` sends one pending command
   at a time; the combined removal is the decisive control.
6. **Any 5xx after sending is outcome unknown** (amends ADR-104 §8 "non-Problem 5xx"): a Problem
   still passes through as a typed refusal (except `outcome_unknown`), but a 5xx is never an
   admission, even with a well-formed receipt body.
7. **Pinned sources and a cross-runtime corpus.** The TypeScript fingerprint test verifies the
   SHA-256 of `E201-journeys.json` and `D201-contracts.json` (the Python twin's pins) before
   use. `frontend/tests/unit/api/fingerprint-corpus.json` (seven cases: scalar versus UTF-16 key
   order, control and line-separator escapes, astral strings, nested arrays, sorted path
   parameters, a null tenant, the authoring shape) was generated once from `engine.codec`;
   `tests/engine/workbench/commands/test_fingerprint_corpus.py` recomputes each case with the
   codec and the unit test with the browser encoder, so both runtimes agree case by case.
   D-FUND02-2 stays OPEN (arbitrary precision is outside the browser domain).
8. **F039.** The forced pre-header-abort test also asserts the delivered 403 maps to
   `sessionCheck`, whose message is "Reload this page…".
9. **D-ADMIN01B-5 attribution (corrects ADR-104 Consequences).** browser-security.md §response
   policy says only "No public cache key or ETag reveals another tenant's existence". Stripping
   every response `ETag` is FUND03's middleware choice (`engine/security/middleware.py`,
   `BrowserSecurityMiddleware.__call__`), not the rule; FUND03/security co-owns the row's
   decision (dated note on D-ADMIN01B-5).
10. **Header grammar.** An `Idempotency-Key` or `If-Match` holding a control character (C0 or DEL,
    HTAB included) is refused (400 for the key, 428 for `If-Match`): such a value is never a
    valid HTTP field value (RFC 9110 §5.5). The packet bounds the key only by length; the
    lookup body's key is not narrowed (it can never name an admitted command).
11. **Killing tests for the surviving mutants:** CSRF on every unsafe command route with a
    connected provider; another principal's receipt in the same tenant; the guard's expected
    epoch and generation under a current admission (also the requested 412 test); a 5xx with a
    JSON or receipt body; the client's single flight; retry under another principal.

## Consequences

- Removal controls on isolated copies (import identity inside the copy): 10/10 Python and 12/12
  TypeScript mutants killed; one layer of a two-layer guard (the pending command's session check
  and `#set`'s stopped check) is unobservable alone in the browser and is killed by the unit test.
- Changed behaviour: the precondition read needs reason and budget root; a 5xx with a receipt body
  is `outcome_unknown`; control characters in the two headers are refused. No existing expected
  value was changed; `racingRegistrationPoll` gains an `errors` list and the test transports two
  members.
- Not done, with reasons. The command client does not force the read client closed on its own
  `csrf_rejected` 403: both share one token, so the read client's next poll sees the same 403 and
  moves to `sessionCheck` ("Reload this page"); closing from the command client would show "Sign
  in again", which ADR-104 §6 holds inaccurate. The codec sole-owner guard is not extended:
  `engine/workbench/commands/fingerprint.py` serializes only through `engine.codec.encode`, so
  the guard has no second-serializer site to name, and it scans Python only; the TypeScript
  encoder is a recorded second runtime (ADR-104 §7, D-FUND02-2) pinned by the vectors and the
  corpus above.

## Alternatives

- Run every new-key check inside the ledger lock (a callback): rejected; it would call providers
  under the ledger lock. Re-running the checks when `reserve` creates is equivalent and keeps
  provider calls outside it.
- Keep the panel mounted across failed reads: rejected; ADR-103 §5's draft discard stays right
  for unsent state, and only the sent command needs to survive.
- Persist the pending command in browser storage: rejected; it would outlive the session and
  could be shown under another principal.

## Revisit trigger

The durable ledger (D-ADMIN01B-2): quotas sized per principal and tenant, and the atomic key
decision inside one database transaction. Any change to A1's authority-change or session
semantics. The first second runtime that needs fractions or unbounded numbers in a fingerprint.
