# PR30–36 workflow retrospective

Recorded 2026-11-19T06:42:52Z. Harness: codex-desktop/model-not-exposed/coordinator. Operator B47 paused the build. The active planning reviewer was interrupted; no plan-review verdict is claimed. No new PR is created for this record.

| PR | Actual change | Product code changed? |
|---|---|---|
| [30](https://github.com/SteveVitali/Enargeia/pull/30) | Account-transition and registration/client repairs, tests and verification | Yes: seven implementation/test paths |
| [31](https://github.com/SteveVitali/Enargeia/pull/31) | Repair evidence, recheck preparation and runtime attestation | No |
| [32](https://github.com/SteveVitali/Enargeia/pull/32) | Interrupted-review evidence, hold and digest | No |
| [33](https://github.com/SteveVitali/Enargeia/pull/33) | Review retry preparation and runtime attestation | No |
| [34](https://github.com/SteveVitali/Enargeia/pull/34) | Recheck findings, evidence and next repair preparation | No |
| [35](https://github.com/SteveVitali/Enargeia/pull/35) | Failed sizing preflight and split-planning preparation | No |
| [36](https://github.com/SteveVitali/Enargeia/pull/36) | Unadopted repair contracts, sizing and next review preparation | No |

All seven use the ADMIN01A1 r2 branch. GitHub reports 38,595 added lines across PR31–36, all build-memory/planning/evidence paths. Those six PRs triggered ten workflow runs: six succeeded and four were cancelled after subsequent pushes. PR30 itself triggered two successful runs. These are workflow counts and line additions, not new requirements or a monetary-spend estimate. The product has not changed since PR30.

The recheck found two major and four moderate defects against existing obligations: pending mailbox/index agreement, historical verification time, complete grant shape, disposal of stalled response reads, replacement-session preparation and safe proof lookup. Their evidence and internal-state limits remain in reports/reviews/ADMIN01A1-r6/original-findings.md. Repairing genuine defects and preserving the rejected/incomplete review record are justified. The operator-requested retry and approved context ceiling also remain valid. None requires a separate coordinator PR for each checkpoint.

The coordinator's errors were treating author closure as publish-ready before independent quality closure, then treating each later evidence/dispatch/runtime checkpoint as another PR after an operator merge. Separate commits/pushes repeatedly restarted unchanged-product CI. Repeated large provenance and historical-read packages also inflated the working set, adding bookkeeping and planning cost. This became a feedback loop: more process records, more context pressure, more process work. The repeated adjacent findings also show that the repairs did not consistently close the underlying owner invariants across all affected callers. I additionally held read-only planning review waiting for a full CI rerun on coordinator-only records, although no new implementation was being stacked. The candidate split is not adopted and should be reassessed against a minimal complete source/dependency set before execution; shrinking process load must not discard substantive source or verification duties.

B47 correction: one draft PR per real ticket, updated through implementation, review, repairs and closeout; ready only after final independent quality checks and exact-head CI. Batch durable evidence in that PR; transient dispatch/runtime controls stay local until bundled. Read-only review need not wait for a CI rerun caused solely by coordinator paperwork. No invented ticket IDs or splits to bypass the one-PR rule. Preserve merged history. Build remains PAUSED, no successors released, awaiting operator direction.
