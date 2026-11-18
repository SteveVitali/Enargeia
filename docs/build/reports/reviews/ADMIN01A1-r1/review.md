# ADMIN01A1 independent review round 1

2026-11-18T20:00:26Z · **FAIL — withhold approval.** Three major findings and one medium test gap. Mandatory review coverage remains outstanding.

Reviewed commit `2d182d4077d30f29fe1e131af970d7db4466af41`. Product baseline `97cb4401`. Author baseline `7a93564340a9e956d27a6a0b019a75c1a7658b9d`.

| Priority | Finding | Repair scope |
| --- | --- | --- |
| Major | Password reset checks membership after consuming the challenge and changing the credential. | Validate eligibility under the commit lock before the first effect. Retain the separate acknowledgement check. |
| Major | Registration release rechecks grants and visible capability IDs while omitting the operation subjects used for its disclosure decision. | Bind the subject-dependent decisions to an authoritative revision or revalidate them before response and chunk release. |
| Major | The browser accepts an unrelated registration version and an empty policy epoch as current. | Bind the client to the expected version, validate the epoch and clear stale results. |
| Medium | The 200% browser check observes pinch scale alone. | Measure shell layout and keyboard access under content enlargement. |

[Original findings with paths, lines, and source and probe evidence](original-findings.md). SHA-256 `a5b15fde7d7e2e9a19c144a1589f57d01833c6466c518616c4cb7313344ee451`. The five original study guard bodies also warrant reconciliation against the generic projector contract. Their HTTP references survived.

**Verification.** Independent runs of make lint, make test and make test-pg-teardown all exited 0. The normal test path ran 1,824 Python tests with PostgreSQL, 13 frontend unit tests and three Chromium journeys. The largest mounted shell measurement was 87,019 gzip bytes against a 153,600-byte target. The default harness removed its own observed volume. The command regression failed when --volumes was removed in an isolated copy. Across original, O207 and O208, the independent catalog comparison matched 84 descriptors, 70 resources, 772 membership bindings, 478 complete HTTP operations and 28 duties per stage. Positive call traces and an empty-page client probe support the three major findings. Scripts and results accompany the original record.

**Scope limit.** I stopped at the obligation to produce runnable adverse probes of the two authorization failures. The report preserves positive-path instrumentation and repair evidence. Full source and diff inspection, remaining sensitivity checks, package provenance, current hosted CI and author-rationale reconciliation remain outstanding. The original record lists the coverage limits. No human, production, real-source or staging qualification was obtained.

**Runtime.** Requested gpt-6.2-astra, high. Coordinator telemetry attested gpt-6.2-astra, configured high, effective context 828,400. Server-side reasoning effort was independently unverified. The admitted forecast was 610,227 against the 700,000 ceiling. The review stopped below that ceiling without compaction. The tracked checkout was clean on final verification. After environment work the original import resolved to /Users/stevenvitali/Enargeia/engine/__init__.py.
