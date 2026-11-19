ADMIN01A1 round-four repair is complete on [PR #30](https://github.com/SteveVitali/Enargeia/pull/30), open to `main`. All six findings have authored fixes and regression evidence. Both hosted runs passed, with each workflow’s `headSha` matching the pushed commit and PR head.

| Head | Exact commit | Hosted CI |
|---|---|---|
| Repair code | `c48558857009d4339e5e374c25422996d45cf986` | [Passed · 44451669304](https://github.com/SteveVitali/Enargeia/actions/runs/44451669304) |
| Records-only close | `28c5fdad1b9e39c798ced8efe8aa692602dc7166` | [Passed · 44452437984](https://github.com/SteveVitali/Enargeia/actions/runs/44452437984) |

| Finding | Disposition |
|---|---|
| R4-01 | All nine affected FUND03 transition paths prepare generation changes before their first shared write. First-write sentinels caught all nine on the baseline. Valid transitions committed with the expected counters and revocations. |
| R4-02 | The planner refuses inconsistent pre-transition credential generations before effects. Valid API keys and neighboring sessions survived a genuine reset. Stale and future-counter probes inspected plans without applying them. |
| R4-03 | Mailbox evidence now resolves the owner-produced method and consumed verification or email-change proof against the principal and mailbox. Genuine historical verification remained usable after password changes and expiry. |
| R4-04 | Missing policy, lineage or retention proof produces the typed 503 before lookup or buffered release and stops the next stream chunk. An inaccessible subject still receives 404. |
| R4-05 | Subscribers clear prior observations when refusal headers arrive. A loopback test held back the first Problem byte and observed the display clear before delivery resumed. A separate regression covers a subscriber replacing the session during notification. |
| R4-06 | The committed stream matrix enforces both byte limits. Raising the bootstrap cap to 3 MiB passed all 29 original tests and failed the new boundary test on the same copied client. |

**Final verification passed:** 2,047 Python tests, including all 334 PostgreSQL cases, 34 Node tests and four Chromium journeys, with zero skips. Clean detached-worktree lint passed. The real default teardown confirmed removal of its exact container and anonymous volume. All 44 targeted copy controls matched their expected outcomes. All 1,434 HTTP associations matched across the three source stages, preserving 478 operations, 84 capabilities, 70 resources, 772 memberships and 28 duties.

**F-034:** The unchanged depth-128 test passed in 0.24 seconds on the starting checkout and 0.30 seconds in a fresh detached checkout of `4fa511c3`. Both full author runs passed the original five-second oracle. The cause of the earlier independent timeouts remains undetermined.

ADR-040 records the implementation decisions and the two extended client tests. Existing debt owners and statuses remain in place. Tree validation reported zero violations and the 11 known superseded-115 warnings. Both requested history ranges passed with zero warnings. [ADR-040](https://github.com/SteveVitali/Enargeia/blob/28c5fdad1b9e39c798ced8efe8aa692602dc7166/docs/adr/ADR-040-admin01a1-generation-preflight-and-registration-invalidation.md) · [Run ledger](https://github.com/SteveVitali/Enargeia/blob/28c5fdad1b9e39c798ced8efe8aa692602dc7166/docs/build/runs/ADMIN01A1.md)

The seven-file frozen manifest SHA-256 is `8caafc9ac6193c575dd34341b707d89a8bbeb0ac3d1ca7df30195ee9fdc1a773`. The evidence bundle contains 111 verified files, including probe sources, copy-import checks, full test logs and CI provenance. [Frozen manifest](/tmp/enargeia-admin01a1-repair4-20261119T024433Z/product-freeze.sha256) · [Evidence bundle](/tmp/enargeia-admin01a1-repair4-20261119T024433Z/repair4-evidence.tar.gz) · [Coordinator handoff](/tmp/enargeia-admin01a1-repair4-20261119T024433Z/repair4-handoff.json)

The worker reported `codex-cli/gpt-6.2-astra/headless` with high effort configured. Server-side effort was independently unverified. The observed effective window was 828,400, the pre-handoff peak was 661,721, and no compaction was observed. **CODEORG01 remains held** for the coordinator’s fresh affected recheck and separate blind audit of `97cb4401..28c5fdad`.