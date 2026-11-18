**All nine ADMIN01A1 round-two findings are repaired.** [PR #25](https://github.com/SteveVitali/Enargeia/pull/25) is open against `main`. Hosted CI passed on both the repair commit and the final records-only head.

| Verified revision | Exact SHA | Hosted CI |
|---|---|---|
| Repair code | `04fca6ffeb9063e0d106669478f5ff8bacbea591` | [Passed](https://github.com/SteveVitali/Enargeia/actions/runs/44421328497) |
| Final PR head | `2027ee24bc8181620d106de97370ee98964fe2c6` | [Passed](https://github.com/SteveVitali/Enargeia/actions/runs/44422415854) |

| Finding | Verified disposition |
|---|---|
| R2-01 | FUND03 rechecks current owner, mailbox, membership and tenant before account effects, credential use and replay. Fail-fast sentinels caught forbidden effects before mutation. |
| R2-02 | The reader rejects malformed authority facts before metadata lookup, buffered release and each affected chunk. |
| R2-03 | Registration and capability pages share one policy-epoch lifetime. Both completion orders and both cross-surface directions passed. |
| R2-04 | Returning to visible starts a fresh physical read and honors the known `Retry-After` deadline. |
| R2-05 | The long registered identifier wraps intact at 320 CSS pixels. With doubled text, the measured continuation link grew from 44 to 112 pixels high. |
| R2-06 | Inspect and evidence-write faults both triggered cleanup of the exact owned container. A real default session confirmed its container and anonymous volume disappeared. |
| R2-07 | All seven account adapters expose the safe request ID and code. The focused summary links to the applicable form or sign-in control. |
| R2-08 | A typed Problem requires the declared error media, valid schema and matching HTTP status. Malformed authority refusals still stop further reads. |
| R2-09 | Both subprocess probes use one reader and a five-second post-readiness deadline. Their original child programs and result assertions remain byte-identical. |

**Final verification:** 1,940 Python tests passed, including 334 PostgreSQL cases, plus 25 Node tests and three pinned Chromium journeys, with no skips. Clean detached lint passed. All 72 targeted removal or substitution runs reached their intended check and failed the regression. All 1,434 HTTP associations matched the original three-stage source comparison. Both required history ranges passed with zero warnings. Tree validation retained the 11 known parent-ticket warnings.

The browser fixture gained the long permitted ID and explicitly selects its original operation for the earlier parity assertion. ADR-038 records that change and the subprocess helper change. The run ledger distinguishes the interrupted and superseded suite attempts from the final pass. [ADR-038](/Users/stevenvitali/Enargeia/docs/adr/ADR-038-admin01a1-current-owner-and-read-lifetime.md) · [Run ledger](/Users/stevenvitali/Enargeia/docs/build/runs/ADMIN01A1.md)

The coordinator’s fresh affected recheck and separate blind audit remain pending. **ADMIN01A2 remains held.** Durable identity, composed staging proof and human accessibility evidence retain their existing owners and gates.

Runtime was `codex-cli/gpt-6.2-astra/headless`, with high effort configured and reported. The last observed pre-handoff peak was 590,488 tokens against the 700,000 ceiling, with an effective window of 828,400 and zero compactions. Server-side effort was independently unverified.