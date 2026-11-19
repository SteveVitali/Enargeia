All eight ADMIN01A1 round-three findings have authored repairs in [PR #26](https://github.com/SteveVitali/Enargeia/pull/26), open against `main`. Hosted CI passed on both exact pushed heads.

| Head | SHA | Hosted check |
|---|---|---|
| Repair code | `e7e43d07c428ad219fa1acbb422be5413f36c127` | [44436954520 passed](https://github.com/SteveVitali/Enargeia/actions/runs/44436954520/job/135268100181) |
| Records-only closeout | `4fa511c31c504f6ebbecacd1e18a6bc725daf16a` | [44437733990 passed](https://github.com/SteveVitali/Enargeia/actions/runs/44437733990/job/135270699469) |

| Finding | Verified repair |
|---|---|
| R3-01 | Ordinary reset prepares all generation updates under the lock before consuming proof. A valid reset advanced current and former tenants once and preserved a neighboring session. |
| R3-02 | Fresh redemption and historical acknowledgement share exact proof-to-row verification. Genuine exact-key acknowledgement still works after expiry. |
| R3-03 | Missing redemption principals return 403. Malformed mailbox evidence preserves generic 202 initiation with zero deliveries. |
| R3-04 | Authentication and current authorization agree immediately before, at and after the 1,800-second idle deadline. |
| R3-05 | Unknown policy on a bound subject returns 503. An inaccessible subject retains 404. Lookup and release checks remain in place. |
| R3-06 | Registration 404 clears subscribed views and stops polling, including for malformed or wrong-media responses. An absent individual resource preserves the shared scope. |
| R3-07 | Both readers enforce the 256-Unicode-scalar epoch bound. The capability list enforces 1 MiB while streaming, including with absent or incorrect Content-Length. |
| R3-08 | Target measurement waits for the linked stylesheet. Delayed delivery passed. Restoring the old measurement reproduced the 18px failure against the 44px requirement. |

**Final verification** passed locally and on both hosted checks with **1,977 Python tests, including 334 PostgreSQL cases, 29 Node tests and four Chromium tests**. Clean detached lint passed. The real default teardown confirmed removal of its owned container and anonymous volume. All 43 targeted control runs produced their expected outcomes. All 1,434 source associations matched, and all 44 source substitutions were detected. Final tree validation retained the 11 known warnings. Both requested history ranges passed with zero violations or warnings.

For R3-01/02, I used the accepted pure-owner removals, fixed-path no-effect sentinels and valid positives. The full defective redemption and receipt-release demonstrations were left unexecuted. ADR-039 records that limitation, the corrected epoch-status assertions and the stylesheet setup change. Source, fixture and dependency pins matched baseline. [ADR-039](/Users/stevenvitali/Enargeia/docs/adr/ADR-039-admin01a1-reset-atomicity-and-registration-refusal.md) · [Run ledger](/Users/stevenvitali/Enargeia/docs/build/runs/ADMIN01A1.md)

Runtime was `codex-cli/gpt-6.2-astra/headless`, high configured, on the same thread with an observed 828,400-token window and zero compactions. Server-side effort remains independently unverified.

**ADMIN01A2 remains held** for root’s fresh affected recheck and separate blind whole-diff audit. The existing durable-identity, staging and human evidence duties retain their owners. [Handoff evidence](/tmp/enargeia-admin01a1-repair3-20261119T002757Z/repair3-handoff.json)