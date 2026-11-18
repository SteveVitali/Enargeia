**FAIL — ADMIN01A1 needs repair.** I reviewed the full product diff from `97cb4401` and tested `3f15f864f819beaf3bb2ab1550e9f5165a8ac377`. The operator merged PR24 during the review. The merged tree contains the same product bytes.

Five major findings remain:

- **Account eligibility.** Sign-in issued a session when verified mailbox evidence was missing. A disabled `tenant_reader` could complete an ordinary password reset and advance the account generation.
- **Metadata disclosure.** The mounted reader returned registration metadata for malformed policy epochs and accepted boolean or numeric values as proof of an independent actor.
- **Stale capability pages.** The typed client accepted an old page after another request had returned a newer policy epoch.
- **Visibility refresh.** Returning to a tab reused an in-flight request started while hidden and presented its result as freshly observed.
- **Reflow.** A real permitted operation ID expanded a 320-pixel viewport to 387 pixels. The repaired 200% text-enlargement and keyboard checks passed.

Three moderate findings cover cleanup after a Docker observation failure, missing account-error request IDs and acceptance of an undeclared Problem media type. A separate adjacent DATA00F0 test still loses child output under delayed-parent scheduling. The assigned capture correction passed its exact refusal and timeout checks.

**Verification:** 1,851 PostgreSQL-backed Python tests, 20 frontend unit tests, three Chromium journeys, lint and the real anonymous-volume teardown passed. All 1,434 HTTP operation projections matched the independently composed sources across the three stages. Hosted CI passed on both the exact tested SHA and the subsequently merged records-only head. These results establish isolated fixture behavior. Staging and human accessibility evidence remain owed.

[Full review and repair recommendations](/private/tmp/enargeia-admin01a1-review2-20261118T213341Z/review.md) · [Source and category coverage map](/private/tmp/enargeia-admin01a1-review2-20261118T213341Z/coverage.md) · [Original findings](/private/tmp/enargeia-admin01a1-review2-20261118T213341Z/original-findings.md)

Original findings SHA-256, frozen before author reconciliation: `1a1afa8aa8388bfba5777fa1c247c9eb07e1ba3adc787f9378ab17d00fdd7738`.

Requested and observed model was `gpt-6.2-astra`, configured high effort, with an effective 828,400-token window. Actual server effort was independently unverified. No compaction occurred. The tracked checkout is clean.