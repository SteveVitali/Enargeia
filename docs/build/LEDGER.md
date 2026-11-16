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

## OPEN FINDINGS

(none — carry cross-ticket findings here; not per-ticket blocks)

## GATE DECISIONS

<!-- Append rows at the END, newest last. date = `date -u +%FT%TZ` at receipt; answer = the operator's
     exact words in quotes + channel; consequence = the recorder's labelled reading; kind ∈ decision |
     pre-authorization | confirmation | waiver | correction. A decomposition never writes a decision row. -->
| date | ticket | gate | item | answer (verbatim) | consequence | kind |
|---|---|---|---|---|---|---|

## RETURN PASS

| ticket | gates | what the operator must do | re-run line |
|---|---|---|---|

## PHASE LOG — Round 1

<!-- The LAST region and the only append target: new entries go at EOF; a new round opens
     `## PHASE LOG — Round <n>`. One entry per event, <= 2 KiB, no markup before the kind:
     `<date -u +%F> — <ID> <kind> — branch · PR · base · summary · **Verify:** … · **Deferrals:** … · **Deviations:** … · chainTip → … · next → …`
     with optional `· ci: … · layer: … · harness: …`. kind ∈ done | blocked | inserted | split | gate |
     pause | round | correction | restored | repair | harness-switch | retroactive. A repair names its gap:
     `repair — close: <what> (<worker>, why)` / `repair — ci: #<n> read pass`; a second close repair in a
     round sets blockedOn. -->

- 2026-11-12 — ROUND1 round — Seeded from `docs/2_canonical_design_spec.md`; 27 engineering tickets (candidate count, subject to frozen review), full CAP/GATE/REC/DOC tail; plan revisable by scoped extend before execution. No branch, PR, implementation or external act. **Verify:** candidate review and tree validation pending. **Deferrals:** none opened by code. **Deviations:** none adopted. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator
- 2026-11-12 — ROUND1 correction — Final reviewed seed replaces the preliminary count:34 engineering,8 ordinary full-tail contracts,7 gates,5 human markers,5 future skeletons;59 chain rows. Independent Phase-4 PASS and affected R1/R2/R3/C1 closures; exact reviewed inventory and full report in planning handoff. **Verify:** final saved-tree validation recorded in `planning/2026-11-12_decomposition-handoff.md`; no runtime proof. **Deferrals:** all original conditional/source/human/observation duties retained in manifest/DEFERRALS. **Deviations:** none to specification; isolated validator boundary and parser warning disposition recorded. No branch, PR, implementation or external act. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator

- 2026-11-16 — ROUND1 correction — Reviewed v0.9.1 seed after O204/O205 and approved A3; predecessor59 contracts unchanged/inactive; 99 engineering tickets plus full tail/markers/skeletons. No branch, PR, implementation or source/external act. Verify: independent review and actual saved-tree check evidence in HANDOFF.md. Deferrals: full old duties preserved with successor routing. chainTip → (set at SETUP) · next → SETUP · harness: codex-desktop/model-not-exposed/coordinator
