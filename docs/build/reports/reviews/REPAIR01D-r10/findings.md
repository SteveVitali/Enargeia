# Independent affected recheck of REPAIR01D

**Verdict.** No major or minor defect identified in the two-file frontend correction from 0dd9d7b58f67c7d97b6b4c6a4d4dada7428a5d96 to 405cfd63f584b6ff3e2205afa651eecdf77d898d. AC6 has scoped fixture-layer evidence. Full ticket disposition remains with the coordinator.

The changed resource lookup at frontend/src/client.ts:752 and :765 preserves the outbound URL while grouping validated name/value pairs independently of argument order. The admission-time resource deadline at :835 and the eligibility test at :134 distinguish an early direct reader from an eligible poll. The same decision is used during first binding and later visibility scheduling at :783 and :823. A valid pending read at the deadline can be shared. A later subscriber to a held visibility delivery can consume its typed result without restarting either the GET or its backoff.

On the unmodified head, six independent cases passed. Against the prior client, equivalent pending reads returned different promises, a matching-order poll received a direct page seven seconds early, an eligible reordered subscriber sent an extra GET, and a delayed visibility peer missed the held 429. The reordered, already-completed direct-read case passed on the predecessor too. Each of three isolated one-decision changes to frontend scheduling or query identity failed an intended behavioral comparison. No control substituted an import error or timeout for a failed assertion. See control-changes.json, independent.test.mjs and the check-*.log files.

The standard run passed all 101 Node tests and all four Chromium tests. The browser established equality of the successful mounted/direct registration bodies, status-specific UI behavior and peer closure on explicit disposal. Exact 503 Problem fields and Retry-After at the callback are proved separately by Node probes. The CSS round trip after settlement bounds the browser observation interval. No inference is made about the cause of an older hosted CDP failure.

The original acquisition, database, authentication, release and human obligations retain their owners. B51 authentication pre-fix and guard-removal demonstrations remain UNVERIFIED. F037, full-ticket independent review, whole-repair primitive audit, separate blind whole-A1 audit and final integration remain open. This is an affected recheck at one head on local synthetic fixtures.

Frozen 2026-11-20T06:32:41Z · HEAD 405cfd63f584b6ff3e2205afa651eecdf77d898d

- 7780e548e4644138ab9f1d093c918df5d8b7ca7ef1bd3a2990c74d63d96e5296  frontend/src/client.ts
- 5962b34c87fd34ca78434b93467795405a89ae01bcfc1ab852dd4b70d327c5d3  frontend/tests/client.test.ts
