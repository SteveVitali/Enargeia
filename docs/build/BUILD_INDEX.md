<!--
  Template: docs/build/BUILD_INDEX.md (BM-INDEX-01). Header written by build-memory init;
  one row appended by implement-spec at each ticket close (D4) — never reconstructed later.
  landed = `date -u +%F` (BM-CLOCK-01). evidence points at runs/<ID>.md#evidence or pr/<ID>.md.
  live verification = the BM-STATUS-01 layer reached: live-executed | staging | fixture-only |
  engineered | n-a | gate-pending. Exactly the header's cells; a `|` inside a cell is `\|`.
  harness = <harness>/<model-id> (BM-HARNESS-01) — new tables only; an existing table is never
  re-headed (a new round may open `## Round <n>` with this header).
-->
# BUILD_INDEX — one row per landed chain row

| seq | ticket | kind | branch | PR | base | landed | ADRs | deferrals opened → closed | live verification (live-executed / staging / fixture-only / engineered / n-a / gate-pending) | evidence | harness |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 105 | FUND01.1 | ticket | stevenvitali/enargeia-v09-fund01.1 | #3 | stevenvitali/enargeia-v09 | 2026-11-16 | ADR-001, ADR-002 | D-FUND01.1-1, D-FUND01.1-2 → none | fixture-only | runs/FUND01.1.md#evidence | claude-code/claude-opus-5-5 |
| 106 | FUND01.2 | ticket | stevenvitali/enargeia-v09-fund01.2 | #4 | stevenvitali/enargeia-v09-fund01.1 | 2026-11-16 | ADR-003, ADR-004 | D-FUND01.2-1 → none (D-FUND01.1-2 verified, flip pending) | fixture-only | runs/FUND01.2.md#evidence | claude-code/claude-opus-5-5 |
| 107 | FUND02.1 | ticket | stevenvitali/enargeia-v09-fund02.1 | #5 | stevenvitali/enargeia-v09-fund01.2 | 2026-11-16 | ADR-005, ADR-006 | D-FUND02.1-1, D-FUND02.1-2 → none (D-FUND01.1-2 flip still blocked same-day) | fixture-only | runs/FUND02.1.md#evidence | claude-code/claude-opus-5-5 |
| 108 | FUND02 | ticket | stevenvitali/enargeia-v09-fund02 | #6 | stevenvitali/enargeia-v09-fund02.1 | 2026-11-16 | ADR-007 | D-FUND02-1, D-FUND02-2 → none (D-FUND01.1-2 flip still blocked same-day) | fixture-only | runs/FUND02.md#evidence | claude-code/claude-opus-5-5 |
| 109 | FUND03 | ticket | stevenvitali/enargeia-v09-fund03 | #7 | stevenvitali/enargeia-v09-fund02 | 2026-11-16 | ADR-008 | D-FUND03-1, D-FUND03-2, D-FUND03-3, D-FUND03-4 → none (D-FUND01.1-2 flip still blocked same-day) | fixture-only | runs/FUND03.md#evidence | claude-code/claude-opus-5-5 |
| 110 | FUND04 | ticket | stevenvitali/enargeia-v09-fund04 | #8 | stevenvitali/enargeia-v09-fund03 | 2026-11-16 | ADR-009, ADR-010, ADR-011, ADR-012 | D-FUND04-1, D-FUND04-2, D-FUND04-3, D-FUND04-4, D-FUND04-5 → none (D-FUND01.1-2 flip still blocked same-day) | fixture-only | runs/FUND04.md#evidence-log | claude-code/claude-opus-5-5 |
| 110a | AMEND01 | ticket | stevenvitali/enargeia-v09-amend01 | #11 | stevenvitali/enargeia-v09-fund04 | 2026-11-17 | ADR-014, ADR-015 | D-AMEND01-1, D-AMEND01-2, D-AMEND01-3 → D-FUND02.1-2, D-FUND03-4 | fixture-only | runs/AMEND01.md#evidence-report | claude-code/claude-opus-5-5 |
| 111 | SEM00F | ticket | stevenvitali/enargeia-v09-sem00f | #12 | stevenvitali/enargeia-v09-amend01 | 2026-11-17 | ADR-016 | D-SEM00F-1, D-SEM00F-2 → none | fixture-only | runs/SEM00F.md#evidence-report | claude-code/claude-opus-5-5 |
| 112 | DATA00J0 | ticket | stevenvitali/enargeia-v09-data00j0 | #13 | stevenvitali/enargeia-v09-sem00f | 2026-11-17 | ADR-017, ADR-018 | D-DATA00J0-1, D-DATA00J0-2 → none | fixture-only | runs/DATA00J0.md#evidence-report | claude-code/claude-opus-5-5 |
| 113 | DATA00F0 | ticket | stevenvitali/enargeia-v09-data00f0 | #14 | stevenvitali/enargeia-v09-data00j0 | 2026-11-17 | ADR-019, ADR-020 | none → none (D-SEM00F-2 DATA00F0 leg discharged, row stays OPEN for SEM04E/SEM05; D-DATA00J0-2 verified, flip blocked same-day, F-005) | fixture-only | runs/DATA00F0.md#evidence-report | claude-code/claude-opus-5-5 |
| 113a | REPAIR01B | ticket | stevenvitali/enargeia-v09-repair01b | #19 | main | 2026-11-18 | ADR-022 | none → none (noted D-FUND02-2, D-REPAIR01B-1) | fixture-only | runs/REPAIR01B.md#evidence-report | devin-cli/claude-opus-5-5 |
| 113b | REPAIR01C | ticket | stevenvitali/enargeia-v09-repair01c | #21 | stevenvitali/enargeia-v09-repair01b | 2026-11-18 | ADR-026 | none → D-DATA00J0-2 | fixture-only | runs/REPAIR01C.md#evidence-report | devin-cli/claude-opus-5-5 |
| 114 | DATA00F1 | ticket | stevenvitali/enargeia-v09-data00f1-r2 | #22 | stevenvitali/enargeia-v09-repair01c | 2026-11-18 | ADR-031 | D-DATA00F1-1, D-DATA00F1-2, D-DATA00F1-3, D-DATA00F1-4 → none | fixture-only | runs/DATA00F1.md#evidence-report | devin-cli/claude-opus-5-5 |
| 115a | ADMIN01A1 | ticket | stevenvitali/enargeia-v09-admin01a-r2 | #23 | main | 2026-11-18 | ADR-035, ADR-036 | D-ADMIN01A1-1, D-ADMIN01A1-2 → none (D-FUND03-2 PARTIAL; D-FUND03-1 OPEN) | fixture-only | runs/ADMIN01A1.md#evidence-report | codex-cli/gpt-6.2-astra/headless |

2026-11-18T21:39:55Z — ADMIN01A1 round-one review corrections follow the original 115a/#23 entry via [PR #24](https://github.com/SteveVitali/Enargeia/pull/24) to main, code 88c3ea0bcfa1f4062acd10dbb4f9d15758b1cf50, ADR-037, fixture-verified. ci: pass #24@88c3ea0 (check 44402618654). Complete independent recheck and separate primitive audit pending. [Repair evidence](runs/ADMIN01A1.md).

2026-11-18T23:37:20Z — Round-two follow-up to ADMIN01A1 115a/#23 and its #24 annotation. [PR #25](https://github.com/SteveVitali/Enargeia/pull/25) to main carries 04fca6ffeb9063e0d106669478f5ff8bacbea591, ADR-038 and the nine review repairs. The original 115a row remains the sole landing. Local 1940 Python including PG, 25 Node and three Chromium journeys passed. ci: pass #25@04fca6f (check 44421328497). Layer fixture-verified for A1, composed positives engineered only. Fresh recheck and blind whole-diff audit remain pending. [Repair evidence](runs/ADMIN01A1.md). · harness: codex-cli/gpt-6.2-astra/headless

2026-11-19T01:31:53Z — Round-three repair annotation to the existing 115a/#23 ADMIN01A1 landing and its #24/#25 follow-ups. [PR #26](https://github.com/SteveVitali/Enargeia/pull/26) to main carries e7e43d07c428ad219fa1acbb422be5413f36c127 and ADR-039. R3-01–08 authored repairs. Full local 1977 Python including 334 PG, 29 Node, four Chromium, clean lint and real default teardown passed. ci: pass #26@e7e43d0 (check 44436954520). Layer fixture-verified for A1, injected composed positives engineered only. Fresh recheck and blind whole-diff audit remain pending. [Repair evidence](runs/ADMIN01A1.md). · harness: codex-cli/gpt-6.2-astra/headless
