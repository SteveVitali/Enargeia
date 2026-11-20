# REPAIR01D affected recheck

**Verdict: changes required.** I found two major account usability defects and two minor presentation defects at 071489fbb8002f6e433c18f0195fb787ca8228c0. The first uses ordinary holder actions with intact session rotation. The second compares the supported credential domain across the owner and the browser. Both matter even though all the committed affected tests passed.

| Severity | Location | Finding |
|---|---|---|
| Major | frontend/src/index.tsx:39 and :165, engine/admin/admin01a1/accounts.py:110, urls.py:88 | A valid rotated session is directed to a sign-in form it cannot submit. |
| Major | engine/admin/admin01a1/templates/account.html:12 and :18, engine/foundation/fund03/passwords.py:28 and :46 | The password controls silently change credentials containing a carriage return or line feed. |
| Minor | frontend/src/index.tsx:29 and :37 | A completed 404 registration response is described as a lost connection. |
| Minor | engine/admin/admin01a1/templates/account.html:12 | Signup omits the password reveal control shown in H2 W04. |

## 1. A valid rotated session reaches a dead end

Open the same permitted module in two tabs as the legitimate fixture holder. Confirm the password in one. The other tab retains its previous page token and receives the expected JSON 403 on its next registration read. Its banner offers **Sign in again**. Following that link preserves the module as the validated return path. Submitting the correct holder credential returns 403 `proof_required`. The sign-in GET has correctly retained the current owner session, and the POST correctly requires a preauthentication session. A fresh GET of the same module immediately restores current registration. The product should offer an explicit fresh navigation that re-establishes the appropriate bootstrap for this ambiguous CSRF state. Keep ordinary sign-in for known identity loss and preserve the fixed preauth guard.

Original rules: 115a deliverables 1, 2 and 4, 115 AC3, browser-security.md “HTML bootstrap and browser behavior”, account-flow.md “Ordinary signup through first sign-in” item 5, and H2 W04. The committed browser suite exercises actual account reset and sibling logout. Those sessions are genuinely lost and their sign-in continuation succeeds. It opens its sibling after step-up, so that journey misses the still-signed-in sibling. The observed failure and positive fresh navigation are in `sibling-v2.log`.

## 2. Credentials accepted by FUND03 can be impossible to enter unchanged

G3 §4 sets a 15–128 character policy with paste, password managers and no arbitrary composition rule. H2 W04 and the adopted account-flow.md items 1, 4 and 5 require a usable holder-selected password across setup, recovery and sign-in. FUND03 accepts, hashes and verifies embedded CR, LF and CRLF in an otherwise valid string. Each ordinary restricted holder created with one of those strings could sign in through the mounted Django form POST with the exact value (200). Posting the value representable in the browser yielded 401 for those same holders. The U+2028 neighbor returned 200 in both comparisons.

In pinned Chromium, assigning the proposed credential to the mounted password field changes its value on signup, recovery completion, sign-in and reauthentication. The single-line field strips CR and LF before the Unicode-aware pattern sees it. The resulting shorter value can still satisfy the pattern. This predates the change of length constraint and affects the corrected forms' claimed character domain. Do not silently normalize an existing verifier or its input. Reconcile exact entry with the original owner contract and include this distinction in the form tests. `ui.log`, `holder.log` and `data.log` separate browser representation, mounted HTTP and owner validation. This is evidence about the field value and authentication result. Actual third-party password-manager operation was not exercised.

## 3. A known inaccessible registration is reported as a network failure

A legitimate signed-in holder with an injected provider first obtained current registration. On the next read the fixture returned a well-formed scope expiring exactly at the check time. The intact reader and Django view returned a closed, private/no-store HTTP 404 `absent` Problem. The mounted shell cleared its prior observation, then announced **Connection lost. Current registration is unknown.** Restoring the provider and doing a fresh read succeeded. Aborting a subsequent fetch produced the identical banner. Preserve the uniform inaccessible-or-absent meaning in the 404 presentation without exposing existence or scope detail. Original rules: canonical §16.4, E201 §§2–4 and 7, 115a deliverable 4 and 115d AC5–6. The incorrect fallback existed before this refactor. The HTTP and display comparison is in `status.log`.

## 4. Signup has no explicit password reveal control

H2 §2 says square brackets denote controls or evidence-bound values. W04 line 132 places **Show** next to the signup password. At the pinned Chromium signup page, the input starts masked and the accessible button count for Show/Reveal is zero. The template includes no corresponding interaction. Preserve masking by default and provide the specified user-initiated control on the signup form. This is an inherited W04 presentation gap. The accessible-name observation is in `status.log`; no human accessibility claim is made.

Independent freeze UTC 2026-11-20T13:29:08Z.
