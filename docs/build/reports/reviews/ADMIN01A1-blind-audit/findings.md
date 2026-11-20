# Independent ADMIN01A1 findings

At head `52d1128498cb6748feb27ace747888e1ca0704fd` I found three user-facing defects in the delta from `97cb4401fb99e134b210343126d8c14946e0d92b`. The primary contracts are 115 and its adopted 115a successor. Findings apply to the isolated workbench. The test suite passed on this head. The observed defects still require repair.

## 1. Major — password entry silently changes a valid credential

115a deliverables 1–2 adopt the account-flow contract and FUND03 password policy. G3 §4, line 80, and ADR-008 require character-bounded password entry with paste and password managers. FUND03 enforces 15–128 characters using Python string length. The sign-up screen likewise tells the holder to use 15–128 characters.

The password inputs in `engine/admin/admin01a1/templates/account.html:12` and `:18` use HTML `maxlength="128"`. Chromium enforces this limit in UTF-16 code units. The synthetic holder successfully set a 90-code-point password containing 80 supplementary characters and ten ASCII characters through the ordinary protected reset POST. Entering the very same value in the mounted sign-in field retained only the first 64 characters. Submitting that field returned 401. Submitting the complete holder-selected password to the same fixed sign-in POST returned 200. The signup, reset and sign-in inputs all accepted the 128-ASCII-character positive control intact. The same template renders step-up. Its markup was checked, its Unicode entry was not separately exercised.

This prevents normal browser sign-in with some valid owner credentials. It can also silently shorten what a holder intends to set during reset. Preserve the server's existing policy and make the browser accept the same complete input or explicitly reject it without truncation. Cover a supplementary-character password through reset, sign-in and step-up.

Evidence is in `diagnostics/locked/password-entry.log` and `diagnostics/locked/entry-and-fallback-final.{mjs,log}`. The logs contain counts and classifications only.

## 2. Moderate — transport refusal omits the supported-browser instruction

115a deliverables 1 and 4 inherit the browser bootstrap policy. The original 115 prose packet includes `docs/design/platform_v0_5/browser-security.md:24`, which explicitly requires a supported-browser instruction when a privacy setting strips the safe-GET fallback proof.

With a valid owner and injected test provider, ordinary Chromium registration returned 200. Suppressing the Referer on the same-origin fetch produced 403 and the maintained transport code `fetch_metadata_required`. The server denied disclosure. The mounted shell displayed only “Current access is restricted.” It offered no browser or referrer guidance. `frontend/src/client.ts:438` reads typed engine Problems and discards undeclared error media. FUND03's transport refusal has its own JSON shape. `frontend/src/index.tsx:67` consequently treats this response like an act-permission denial.

Give the holder a safe compatibility instruction that preserves all existing transport and permission checks. A real missing grant should still have a safe permission message. The two cases need distinct mounted assertions. Evidence is in `diagnostics/locked/entry-and-fallback-final.{mjs,log}`.

## 3. Moderate — the open shell gives a signed-out user no direct way back to sign-in

H2 W04, line 144, requires return to sign-in and rechecking the intended safe local destination after session loss. 115a owns the shell, account forms and session-loss handling. The React error branch at `frontend/src/index.tsx:65` sets status text and clears current data. It renders neither a sign-in link nor navigation to sign-in.

After the legitimate holder completed a password reset in a second browser context, the open knowledge tab remained at `/workbench/knowledge`, showed “Session ended. Sign in again.” and had zero links to sign-in. After ordinary logout in another tab in the same browser context, it instead showed “Current access is restricted.” with the same absence of a sign-in link. In both cases a fresh GET of the same deep link correctly returned 302 to `/signin?next=/workbench/knowledge`. A user can recover by reloading or navigating again. The recovery action the shell describes is missing. The existing browser journey navigates to `/signin` explicitly at `frontend/tests/shell.spec.ts:493`, so it does not exercise finding that destination from the signed-out screen.

Reuse the existing server-validated return route from the session-loss state. Keep all previous content cleared and require explicit action for any subsequent effect. Evidence is in `diagnostics/locked/revoked-return.{mjs,log}` and `diagnostics/locked/session-return-context.{mjs,log}`.

## Scope and proof boundary

These findings were formed from screened original sources, final code, the product patch and intact synthetic account journeys before release of any author or previous ADMIN01A1 review evidence. Code comments and fixture success were checked against actual output. No authentication, authorization, replay, eligibility, generation or commit guard was removed, and no invalid identity performed a protected operation. B51/F037 pre-fix and guard-removal proof receipts remain **UNVERIFIED**. This review supplies no universal acceptance, merge decision, human evidence or production qualification.

Independent record prepared 2026-11-20T12:01:28Z.
