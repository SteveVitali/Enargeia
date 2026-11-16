# Build ledger — the machine-state file
<!-- Archived exact pre-v09 ledger → docs/build/reports/ledger-archive/pre-v09-1fae47e7059eb823.md, sha256 1fae47e7059eb8239d35d72c223cf23ad1642cf53d410f4264d4c546a31ccd3e -->

> **OPERATING MODE.** Planning seed only. The user authorized decomposition, not build execution.
> Stop at the reviewed decomposition handoff; a future explicit build invocation is required.
> Recover from `AGENTS.md`, then `docs/build/planning/v09/HANDOFF.md`
> and the relevant manifest/contract. Research Q3/Q4/Q5/O6 remain accepted.
> - **Orient:** read the ledger head through OPEN FINDINGS, current RETURN PASS rows, last three PHASE LOG entries, and next manifest row/contract; never read growing run ledgers wholesale.
> - **Clock:** every new record uses actual `date -u`; source permissions and observation horizons are not advanced by a planning clock.
> - **CI:** after separately authorized build activation, record current pushed-head checks and every open stack ancestor at each boundary; no stacking on red/pending/unknown.
> - **Records:** preserve append-only history, exact gate words and per-AC evidence layers; no living-record count/status pins.
> - **Boundary:** validators, CI and documentation tools require an established safe allowlist that excludes held payloads and metadata; use the handoff's isolated planning projection for seed validation only.
> - **Harness:** this root session's exact model is not exposed. Substantive drafting/review uses explicitly dispatched GPT-6 Astra High; record actual future writer harness at SETUP.
> - **Digest:** future build boundaries preserve current CI, source/rights/human owed work and achieved layers. No live account, source, probe or production authority follows from a template.

## CURRENT STATE

```
projectStatus:   NOT_STARTED        # NOT_STARTED | IN_PROGRESS | BLOCKED | PAUSED | DONE
nextTicket:      SETUP
lastCompleted:   (none)
blockedOn:       (nothing)          # REAL blocks only; a pending gate is a RETURN PASS row
pauseRequested:  false
returnPass:      (none)             # comma-separated ticket ids only
manifest:        docs/tickets/00_MANIFEST.md
canonicalSpec:   docs/2_canonical_design_spec_v0.9.1.md
memoryRoot:      docs/build
dispatchTarget:  subagent
buildWorktree:   (set at SETUP)
buildBranchBase: (set at SETUP)
pinnedBaseSha:   (set at SETUP)
chainTip:        (set at SETUP; advances per completed chained ticket)
benchmarkSet:    PENDING_CREATE
autonomy:        (set at SETUP)
mergePolicy:     OPERATOR           # NONE | OPERATOR | AUTO-BOTTOM-UP
round:           1
harness:         codex-desktop/model-not-exposed/coordinator   # optional: <harness>/<model-id>/<tier>
updatedAt:       2026-11-16T08:47:20Z
```
