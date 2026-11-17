# v0.9.1 build SETUP — recovery record

Recorded 2026-11-16T17:05:12Z by claude-code/claude-opus-5-5/coordinator. Authorization: verbatim in
[build-authorization-2026-11-16.md](build-authorization-2026-11-16.md); readings in `docs/build/LEDGER.md`
GATE DECISIONS B1–B4. Live state is the ledger CURRENT STATE, not this file.

## Base and checkouts

| item | value |
|---|---|
| origin | `https://github.com/SteveVitali/Enargeia.git` (private) |
| pinned base | `8dc9d694e060a2031e3e330ce6895392a10b14c8` (origin/main after PR #2), tree `6f77d2d09eea5eb620a3e93ddfa44fae353c68d5` |
| verified at SETUP | origin/main == expected; 1877 tracked files; canonical `9d8fa002…f4f9`, packet `4f0627b2…90d8`, decomposition prompt `a63dabc8…b32a` SHA256 all equal the handoff |
| local source clone | `/Users/stevenvitali/Enargeia-v09` (fresh clone, kept on `main`, never edited) |
| build worktree | `/Users/stevenvitali/Enargeia-v09-build`, branch `stevenvitali/enargeia-v09` |
| not used | the temp checkout under `/var/folders/.../Enargeia-main-handoff-dd3i0l13/main-ready` (verified identical, but macOS sweeps that directory); the original `/Users/stevenvitali/Enargeia`; `/Users/stevenvitali/CommercialEventsGraph` |

## Isolated read / validation boundary

The held C11 and D2-P31 files (and their metadata) exist only as untracked content in the original
`/Users/stevenvitali/Enargeia` checkout. The build boundary is **a fresh clone of the published,
publication-reviewed `origin/main`** plus files the build itself creates. Consequences:

- Inside a build clone/worktree, ordinary engineering reads are allowed: `git status`, `git log`, `rg`,
  `ls`, test runners, linters, the build-memory validator and history checker, and hosted CI (which runs on
  the same published tree). AGENTS.md's no-enumeration rule exists to protect held metadata and stays
  absolute for the original checkout.
- Never read, stat, enumerate or copy anything from `/Users/stevenvitali/Enargeia`, and never add held,
  private-source or credential material to the build tree.
- The boundary grants code and isolated testing only. Synthetic or fixture success is never
  source, runtime, human, commercial or production evidence.
- Remote workers (Devin) satisfy the same boundary by cloning `origin` fresh; their environment never
  contains the original checkout.

## Harness, models and dispatch

- Coordinator: Claude Code, Claude Opus 5.5 (`claude-opus-5-5`; operator-stated 1M window, high effort).
- Workers for FUND01.1 and FUND01.2: fresh Claude Code subagents on Claude Opus 5.5, effort `high`, one
  ticket per fresh context, running the installed `implement-spec` skill in full. `parallel: false`.
- Then the bulk of the chain moves to Devin (SWE-2 High, 256k). Record each move as a PHASE LOG
  `harness-switch` at a ticket boundary on the operator's words.
- The GPT-6 Astra/Sol allocation in the pasted resume prompt is unavailable in these harnesses and is not
  claimed. Independent review inside a ticket uses a separate fresh context on the actual harness model.
- Context contract: tickets were sized for a fresh noncompacted 256k run. An Opus 1M worker has headroom,
  but what it leaves behind (agent docs, conventions, test scaffolding) must keep later 256k workers'
  common input pool small.

## Skills

Installed at `/Users/stevenvitali/agent-skills` (`https://github.com/SteveVitali/agent-skills.git`, commit
`e981ec57d487a2c41d416672483b5a4df15b1233` at SETUP). Remote workers need a clone at a recorded commit.

## Chain mechanics

- Ticket branches: `stevenvitali/enargeia-v09-<ticket-id-lowercase>` (for example
  `stevenvitali/enargeia-v09-fund01.1`). Each forks from the current `chainTip`; its PR targets the previous
  ticket's branch (FUND01.1 targets `stevenvitali/enargeia-v09`), so the PRs stack. Never merge
  (mergePolicy OPERATOR).
- Hosted CI: FUND01.1 adds the first GitHub Actions workflow (decision B3). Until a workflow exists a
  boundary records `ci: none-declared (locally-green)`.
- Human markers H101–H105 have PENDING readouts in `docs/build/readouts/`. Code tickets proceed under each
  marker's DEFERRALS rule wherever their claims depend on that marker.
- The Opus portion stops after FUND01.2 (decision B4). The coordinator then prepares the Devin handoff and
  pauses.

## 2026-11-16T18:51:55Z — Opus portion complete

FUND01.1 and FUND01.2 landed as PRs #3 and #4 (unmerged). The build is paused for the move to Devin; the
handoff record is [DEVIN_HANDOFF.md](DEVIN_HANDOFF.md).

## 2026-11-17T22:41:57Z — read boundary lifted (operator decision)

The operator lifted the scan and isolated-read-boundary rules above. The build may run in the original
`/Users/stevenvitali/Enargeia` checkout as well as in fresh clones. Ordinary engineering reads, validators
and history checks run directly. What still holds: never read, use, copy, commit or delete the contents of
the held C11 and D2-P31 files, which are gitignored, and no source acquisition or held-data use in the build.

