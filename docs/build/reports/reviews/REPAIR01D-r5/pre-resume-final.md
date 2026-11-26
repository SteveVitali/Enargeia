**The affected recheck stopped before freeze. PR37 has no scoped verdict** at `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58`.

Lines 163–175 of the admitted `early/017.txt` exposed an earlier AMEND01/SEC01 reviewer’s verdict, findings, and fixes during the ordered read. I recorded the exposure and stopped before the next page. No prior REPAIR01D review, probe, or author rationale was opened. Continuing requires root’s screened continuation or a ruling on those historical passages. [Evidence-boundary record](/tmp/enargeia-repair01d-r5-recheck-20261120T015813Z/evidence-boundary.json)

| Independent detached check | Result |
|---|---|
| Admission integrity | All 57 inputs matched their recorded sizes and SHA-256 hashes. The five changed files and combined patch matched the pinned Git objects. |
| Node v26.13.0 | 59 passed, zero skipped |
| Chromium 156.0.8078.4 | 4 passed, zero skipped, no retries |
| `make lint` and affected `git diff --check` | Passed |

Local session metadata reported `gpt-6.2-astra`, high effort, and an effective window of 828,400 tokens. Server identity and effort remain independently unverified. I removed the detached worktree and confirmed the original editable import resolves to `/Users/stevenvitali/Enargeia/engine/__init__.py`.

The interleaving analysis, independent probes, removal-sensitive controls, freeze, and late reconciliation remain outstanding. B51’s refused demonstrations remain **UNVERIFIED**. F037, full-ticket review, both broader audits, and integration remain open. [Command results, evidence hashes, and cleanup](/tmp/enargeia-repair01d-r5-recheck-20261120T015813Z/handback.json)