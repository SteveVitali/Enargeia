**FAIL** at `4fa511c31c504f6ebbecacd1e18a6bc725daf16a`. The independent recheck found four major issues and two moderate issues.

| Severity | Finding |
|---|---|
| Major | Ordinary reset now prepares generation changes before consumption. An adjacent FUND03 suspension path still reaches its first state write before the same preparation can refuse. |
| Major | Generation preparation schedules an already-stale credential for rebinding to current generations. The probe inspected the plan without applying it. |
| Major | The mailbox resolver accepts evidence with a missing or incorrect verification method, or an unresolved proof reference. |
| Moderate | Three missing policy fields independently produced HTML 500 responses where the reader owes a typed 503. Metadata lookup was never reached. |
| Major | Registration refusal headers leave subscribers holding an earlier observation while the Problem body is pending. An invalid epoch also clears internal observations without notifying subscribers. |
| Moderate | The bootstrap enforces its 2 MiB limit, but increasing it to 3 MiB left all 29 committed client tests green. |

R3-02 exact proof lookup, R3-04 inclusive idle expiry and R3-08 stylesheet readiness passed their affected checks. All three catalog snapshots reproduced the required denominators and all 1,434 HTTP associations. The default teardown removed its exact container and anonymous volume.

**Local verification:** Lint, all 334 PostgreSQL tests, all 29 Node tests and all four pinned Chromium tests passed. Full `make test` remained red with **1,976 Python passes and one failure**, zero skips. The unchanged 128-level validator test also exceeded its five-second deadline in isolation. The disposable full-suite PostgreSQL service used tmpfs, explicit WAL sizing and `fsync=off`. Hosted CI passed on the exact product head.

Requested and session-reported model was `gpt-6.2-astra`, with `high` configured. Server-side effort was independently unverified. Effective context was 828,400, with zero observed compactions.

[Original findings](/tmp/enargeia-admin01a1-recheck4-20261119T012633Z/original-findings.md) froze before author reconciliation at SHA-256 `fc98ea958540bb8b0e9f8e40cfee1c8aac4dd26073a16d69a8e1d965c1875dc9`. Root retains repair and the separate blind whole-diff audit before ADMIN01A2. [Eight-item coverage](/tmp/enargeia-admin01a1-recheck4-20261119T012633Z/coverage.md) · [Verification report](/tmp/enargeia-admin01a1-recheck4-20261119T012633Z/review.md) · [Reconciliation](/tmp/enargeia-admin01a1-recheck4-20261119T012633Z/reconciliation.md) · [Evidence inventory](/tmp/enargeia-admin01a1-recheck4-20261119T012633Z/artifacts.json)