# Independent Phase 4 recheck of the ADMIN01A account repair

Recorded 2026-11-18T17:56:13Z on 68766840. **PLAN SEMANTICS PASS / EXECUTION HOLD.** The two account findings in review2.md are closed for the seven-ticket proposal and both two-ticket readings. The mounted behavior and evidence remain implementation duties. B42 authorizes this planning work. A change of execution resource requires an operator decision and current author and reviewer preflights.

Fresh Codex reviewer, GPT-6 family. The assignment requested gpt-6.2-astra at high effort. Exact runtime model, effort, usable context and metered usage are unverified. I read the complete decompose-spec skill at e981ec57, checked its bytes against that commit and applied the affected Phase 4 procedure. The assessment uses original 115 and its dated corrections, B22, review2, the original sources below, the landed identity code and tests, and the changed contracts. The earlier independent R1a and non-account findings retain their recorded coverage.

## Account flow and compatibility

The four HTML navigation routes in platform_v0_5/browser-permission-bindings.json are /signup, /verify, /signin and /recover. Each has a neutral GET and a separate same-path protected POST. The original form rule requires a server-selected closed recovery action. In account-flow.md the two ordinary recovery intents bind to the issuing preauthentication session and a fixed form branch. The server supplies the request purpose. Each branch requires its own closed fields, transport and proof. This preserves the source distinction between HTML /signin and JSON /console/platform/v0.1/account/login, and between a logout form POST and JSON endSession DELETE. The seven owner rows retain their methods, success statuses, error envelopes and credential alternatives. Browser form evidence reaches a public JSON route only when that route is actually mounted and driven.

Inherited v0.5 §§15.1–15.2 and 19.2, G3 §4 and H2 W04 support the following transitions.

1. Signup validates the supplied password and the complete current declared privacy-terms reference before the authority issues a challenge. The initiating password leaves no usable verifier. A valid initiation returns a generic 202. The accepted terms identify the signup effect. They confer no commercial assent, marketing consent or buying authority on the mailbox holder.
2. The mailbox holder can enter the verification code in either browser with its own valid preauthentication session and CSRF. The original browser-security.md line 26 explicitly allows a neutral HTTPS link alongside a separately delivered code. Its ban on codes in URLs is consistent with H2's link journey. One successful token-only verification returns the original closed 200 AccountResult. Actual mailbox evidence binds the active principal to the verified mailbox. The single in-process authority creates one pending tenant and one active owner membership. No usable password, session or entitlement follows. This matches the state distinctions in FUND03 identity.py's verification commit.
3. The holder uses the distinct ordinary reset challenge to choose a password and then explicitly signs in. The plan discloses this extra interaction before signup and again at verification success. The original wire requires a password input at signup and a token plus request key at verification. The cited clauses contain no guarantee that the initiating password becomes usable on verification. FUND03 login and passwords.verify_password refuse a missing verifier through the bounded unknown-account path. request_password_reset accepts an active principal independently of a prior password. Its completion revokes old sessions and outstanding challenges, advances the affected generations and creates no session. A normal credential proof is still required to sign in. This also preserves settings access for an authenticated owner before purchase.
4. The existing restricted verify_mailbox(code,password,request_key,now) keeps its redemption-time credential behavior. ADR-008, the original independent FUND03 review and test_signup_cannot_be_pre_claimed_or_squatted establish the invariant. Neither same-browser continuity nor a different party's signup becomes evidence of the holder's password choice. The plan covers distinct people, one person using two browsers, same-browser verification, a compatibility-call race, replacement and expiry, committed-code/key replay after generation changes, conflicting keys, changed reset password on replay and current denial before releasing a historical response. The shared commit preserves one effect. An invalid reset password leaves its code usable. Replay cannot upgrade the credential or issue a session. These are requirements for future mounted positive and adverse tests.

In the seven-ticket plan A1 alone owns sign-in, step-up, logout, session and CSRF rotation. A2 owns signup, verification, both ordinary recovery forms and the additive authority adaptation. A2 consumes A1's actual interface. In both two-ticket readings A1 owns the whole account contribution. The acceptance matrix compares actual resolved route, method, request class, operations, guards, status and effect to the original values. It preserves the single-process boundary, fixture delivery and B22's limited session/route proof. Durable identity, writer grants, privileged recovery and actual H101/H105 observation retain their previous owners and gates.

## Independent documentary checks

I hashed the original account-operations, account.openapi, activation.schema and browser-permission-bindings files and compared to the pinned values in check_accounts.py. The browser binding digest is 2d8977bb73d49e1cf09bb285dedd248c4606ca870ab986e6a081af4ef9914f68. I inspected the raw seven catalog/OpenAPI entries, their success and error statuses and error schema, browser proof rows 18–24, HTML rows 3–6, form rule and ten selected definitions. The check reconstructs the expected rows from those original files and compares whole returned values and original lifecycle passages. The exact landed preclaim regression body, independently selected from its Python syntax tree, and the selected authority, challenge, password and original review inputs appear in both affected seven-ticket portfolios.

All four scripts passed in the original checkout. check_accounts rejected 21 substitutions, check_repair 33, check_envelopes 23 and check_smaller 3. Three further changes to copies of the emitted data were separately rejected against the raw oracle. These changed the verifyMailbox preauth security alternative, completeRecovery current checks and an AccountError enum value without changing the operation IDs or counts. Prior acceptance of the 11 requirement assignments, 478 handler owners, seven downstream bindings, three HTTP eras and non-account seams stands. B35 is still owed once. The proposed account contract adds no production handler ownership or external action.

## Full-run capacity at the reviewed head

I reran both costing scripts with offline tiktoken 0.12.0. I verified the larger of the two tokenizers per item, summed the separate prospective allowances and recomputed the 8% ceiling-rounded margin for every role. The frozen records use the pre-commit ledger at 0fb18bf8. The following totals use the committed ledger at 68766840.

| Plan | Author | Independent reviewer |
|---|---:|---:|
| Seven A1, session and binding | 194,607 | 174,607 |
| Seven A2, ordinary forms | 193,384 | 172,718 |
| Seven A3, catalog | 172,914 | 156,086 |
| Seven A4, shell and tools | 184,805 | 162,102 |
| Seven A5, client and lifetime | 161,835 | 143,412 |
| Seven A6, safe disclosure | 222,544 | 203,425 |
| Seven A7, mounted inspection | 222,131 | 199,033 |
| Two generic A1 | 292,332 | 256,923 |
| Two literal A1 | 375,211 | 339,802 |
| Two A2, both readings | 224,977 | 202,626 |

Both seven-ticket account roles charge the actual landed preclaim/race/policy tests at 1,933 tokens and the challenge/effect/generation mechanisms at 2,907, plus the password module, original review, ADR, current mounted methods and independently checked source bodies. Both reference A1 roles charge those first two source groups at 1,913 and 2,893 before presentation headings. The seven A1 and A2 estimates add explicit form/proof and verification/reset/replay work in both roles. Seven A2 also charges the enlarged A1 handoff. Seven A7 and reference A2 carry 1,500 additional prospective tokens each for the changed predecessor's port, tests and ADR. Prospective costs and the 8% allowance are estimates. Landed predecessor diffs, actual runtime instructions, separate repairers and future model capacity require current measurement.

Every author is above the 153,600 outer figure. Every reviewer exceeds 128,000. The 256,000 baseline targets 89,600, screens exceptions at 115,200 and requires the full run well below half. The frozen peaks of 222,540 / 203,421, 292,327 / 256,918 and 375,207 / 339,798 have risen by four or five tokens per role on the committed ledger.

| Partition | Usable author capacity at 35% target | Usable reviewer capacity at 35% target |
|---|---:|---:|
| Seven tickets | 635,840 | 581,215 |
| Two tickets, generic projector | 835,235 | 734,066 |
| Two tickets, literal table | 1,072,032 | 970,863 |

I recommend the cohesive two-ticket generic plan if authorized resources demonstrably accommodate both target-band envelopes. It keeps the account forms and authority in one PR and uses the previously reviewed immutable source join. Seven tickets give the lower peak when only their two role capacities can be established. No candidate is admitted on the current baseline. No additional operator decision about the ordinary account semantics is needed.

The coordinator supplied the unchanged 1,727-pass PostgreSQL baseline, clean-worktree lint and validation, merged PRs 20–22, equal main and tested product trees, and PR 22's successful hosted check. This review performed only documentary checks and wrote this report. Mounted evidence, final-head preflight and actual stack-base reconciliation remain with their assigned owners.
