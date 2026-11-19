**FAIL** at `28c5fdad1b9e39c798ced8efe8aa692602dc7166`. Repair4 fixes all six originally demonstrated cases. The affected recheck found **two major and four moderate residual defects**.

| Item | Disposition |
|---|---|
| R4-01 | **Partial.** Generation checks now precede the tested writes. Pending verification can still reach its first write with a missing mailbox index (**major**). Restricted password change prepares its replacement session after changing account state (**moderate**). |
| R4-02 | **Pass.** Stale and future generation counters refused before consumption. Valid owner and neighboring credentials survived with the correct bindings. |
| R4-03 | **Partial.** Method and proof-reference checks work. Impossible historical consumption times still support owner eligibility (**major**). Malformed indexed proof rows raise `AttributeError` (**moderate**). |
| R4-04 | **Partial.** All four named policy fields now give typed refusals. Eight other absent grant fields produce HTML 500, and late loss can raise during streaming (**moderate**). |
| R4-05 | **Partial.** Refusal headers immediately retire display. Explicit page disposal still leaves a stalled diagnostic read and its connection open (**moderate**). |
| R4-06 | **Pass.** Both exact byte boundaries and cancellation passed. Raising only the bootstrap cap failed the committed test. |

**Verification:** `make lint` and `make test` exited 0. All 2,047 Python tests passed, including 334 PostgreSQL cases, alongside 34 Node and four Chromium tests. Zero skips. The default teardown removed its observed anonymous volume and container. The unchanged depth-128 test passed independently in 2.65 seconds. The earlier timeouts remain unexplained.

**Independence limitation:** A coordinator-ledger query exposed part of the author’s closeout before the written freeze. Three residual observations already had timestamped probe evidence. I disclosed the exposure and continued under the coordinator’s direction. The separate blind whole-diff audit remains required before CODEORG01.

Requested and CLI-reported model `gpt-6.2-astra`, effort `high`, effective window 828,400. Server-side effort was independently unverified. No compaction was observed.

Frozen findings SHA-256 `71bfda1125fcffdaafd16e92928d97d0a683829031e14178d34392ac12f203cb`.

[Original findings](/tmp/enargeia-admin01a1-recheck6-20261119T042648Z/original-findings.md) · [Coverage](/tmp/enargeia-admin01a1-recheck6-20261119T042648Z/coverage.md) · [Verification report](/tmp/enargeia-admin01a1-recheck6-20261119T042648Z/review.md) · [Reconciliation](/tmp/enargeia-admin01a1-recheck6-20261119T042648Z/reconciliation.md) · [Evidence inventory](/tmp/enargeia-admin01a1-recheck6-20261119T042648Z/artifacts.json)