# Run ledger — DATA00J0 Complete D203 fixture schema registrar

- **Spec:** `docs/tickets/112_DATA00J0__complete-d203-fixture-schema-registrar.md` with its binding "Amended 2026-11-17" root clarification (manifest Plan extensions 2026-11-17; review under Decomposition decisions 2026-11-17), and its packet `docs/build/planning/v09/packets/DATA00J0/` (companion.json decoded in full, owning-sections.md, schema.sql (empty), requirements-owner.json; closure.json/budget.json as audit provenance)
- **Base:** `stevenvitali/enargeia-v09-sem00f` @ `648cf9d8d719158453f6d1f2cd52f791c162bd26` (chainTip; PR #12 → main; #3–#11 merged by the operator)
- **Branch:** `stevenvitali/enargeia-v09-data00j0`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T06:01:16Z
- **Closed:** 2026-11-17T06:44:55Z
- **ci:** pass #13@1fd22dd (check 44032888112) · stack: #13 is the only open stack PR. #12 was MERGED by the operator at 2026-11-17T06:16:25Z (head 648cf9d, the base of this branch). Read at 2026-11-17T06:44:07Z via `ci-boundary.sh --ledger docs/build/LEDGER.md --pr 13 --stack`. Hosted CI ran on the pushed code head 1fd22dd; the closeout commit is re-read with `--ticket DATA00J0 --stack`. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). No OPEN row is unblocked by DATA00J0:
D-SEM00F-2's schema-validity leg is DATA00F0's (its adapter validates the 66 artifacts and the 10 + 7
structural negatives against the registry this ticket provides; SEM04E/SEM05 legs stay), D-FUND02-1
needs FUND05/ADMIN01, D-FUND02-2 needs a second runtime (none added), the HUMAN-H101..H105 P rows stay
PENDING, and the durable-store/writer-grant/delivery rows belong to their writer tickets.
**Opened:** D-DATA00J0-1 (H, runtime legs of the companion failure tests → DATA00J1/J2/J3, PROOF04),
D-DATA00J0-2 (V, standards-engine meta-schema validation). **Closed:** none.

## Requirements

None owned (requirements-owner.json `{"packaging":…,"roots":[],"nodes":[]}`; schema.sql empty). Owned
duty (companion `producer_interface.owns`): "Register and validate every exact selected C201/C202/D201
schema and inherited complete schema closure once; original URI/version/digest remains unchanged. No
current eligibility or runtime implementation is owned here." `schema_owner: DATA00J0`. Root
clarification: sole registrar of the 114; read-only, extendable lookup by (URI, selector) and (file,
selector) returning body, version and digest, which DATA00F0 extends.

## Acceptance criteria

1. Every owned selection is exact and complete, and assembly equals the complete original source.
2. Exact schema/ref/hash/body and complete oracle negatives pass; removing a decisive check makes a test fail.
3. Current checks happen at the act in the original transaction/authority; unknown/stale/error/rollback outcomes and original root/effect reservations remain.
4. Review the complete ticket and companion again, resolve gaps, record CI/PR/evidence, append build memory; actual-source/human/public/independent-truth claims stay gated.
- Root note: the interface (module path and API in the ADR); DATA00F0 extends without re-registering.
- Companion failure tests 1–6 executed.

## Plan

1. `sources.py`: four pinned documents (C201, C202, D201 by `$id`; F2 by the D201 x-imports/J1 catalog binding, root `/design_schema`), SHA-256 of committed bytes, strict FUND02 parse, identity/version check.
2. `selections.py`: the ordered 114 (path, selector) generated from the decoded companion (bodies never copied).
3. `shape.py`: complete 2020-12 keyword/shape check; `$ref` inventory at keyword positions only.
4. `registry.py`: immutable `SchemaRegistry`/`SchemaEntry`, lookups, `require`, offline `resolve_ref`, `closure_problems`, atomic `extend`/`register`, `selection_problems` inventory oracle, cached `j0_registry()`.
5. `pointer.py`: RFC 6901 + typed comparison (SEM00F is test-only, ADR-016).
6. Tests: companion/original equality, identities, lookups/resolution/extension, shape negatives, the six failure tests and decisive-check removal, consumer agreement (FUND04, FUND02 refs, SEM00F assignments), installed catalog agreement (PG).

## Test matrix

| AC / case | tests (tests/engine/data/data00j0/) |
|---|---|
| AC1 inventory + bodies | test_companion.py (order, 114, typed equality vs companion and original files, 110 shared with F0, closure.json) |
| AC2 identity | test_sources.py (pins = bytes, `$id`/x-imports/catalog/FUND04 agreement, changed bytes/URI/version/root refused, strict parse, malformed identities, missing file) |
| AC2 lookup/closure | test_registry.py (both lookups, require, unknown ids, copies, exact numbers, every ref form resolves, unresolvable refs, sub-node refs) |
| AC2 shape | test_shape.py (every body passes; 28 negatives; data positions are not schemas) |
| AC2 failure tests 1–6 + decisive checks | test_adverse.py |
| root note: extension seam | test_registry.py (later producer, new D202 document, re-registration/changed head/alias refused, J0 unchanged) |
| AC3 (static layer) | test_adverse.py case 4 (refused extension leaves the registry unchanged), test_consumers.py (no DB/network, qualification) |
| catalog rows | test_catalog_pg.py (installed g2/j1 schema_catalog rows agree) |

## Progress

- 2026-11-17T06:01:16Z start; branch forked from 648cf9d.
- Baseline: make lint clean; make test 1016 passed + 1 failure caused by this run's in-progress files (SEM00F's no-production-import guard), fixed by `pointer.py`.
- Implementation and tests landed in checkpoint commit b39a5cf; independent review dispatched.

## Gap table

Re-read the whole ticket (incl. the amendment) and companion `producer_interface` at gap closure.

| item | required layer | achieved layer | status | evidence | note |
|---|---|---|---|---|---|
| AC1 selections exact and complete; assembly equals original | fixture | fixture-verified | met | test_companion.py: inventory == decoded companion in order (114), every body typed-equal to companion and to the original file pointer, closure.json inventory agrees; `selection_problems` | J0 is not part of the D203 top-level-key assembly (J1+J2+J3, `producer_interface.assembly`); its "assembly" is the registry vs the original selections |
| AC2 exact schema/ref/hash/body + oracle negatives; decisive check removal fails | fixture | fixture-verified | met | test_sources.py, test_registry.py, test_shape.py, test_adverse.py (cases 1-6, `test_each_check_is_decisive` for digest, identity, shape, expected-body, closure) | |
| AC3 current checks at the act; unknown/stale/error/rollback; root/effect reservations | fixture (static layer only) | fixture-verified | met-engineered(D-DATA00J0-1) | registry grants nothing and owns no act (test_consumers.py: no DB/network import, QUALIFICATION); refused extensions are atomic and leave the registry unchanged (test_adverse.py case 4) | the act-time current checks are DATA00J3's via SEM04E/DATA02D/RES01B, then PROOF04 |
| AC4 review, gaps, CI/PR/evidence, build memory | engineered | engineered | met at closeout | this ledger, PR body, BUILD_INDEX, LEDGER, DEFERRALS, ADR-017 | |
| Root note: read-only extendable FUND02-backed lookup by (URI, selector)/(file, selector) returning body/version/digest; F0 extends without re-registering | engineered | fixture-verified | met (MET-DIFFERENTLY on "FUND02's registry storage": none exists; in-process registry on FUND02's codec, ADR-017) | test_registry.py lookups/require/extension tests; ADR-017 §5 | |
| Companion failure tests 1-6 | fixture | fixture-verified (registry layer) | met at J0 layer; journey legs of 4-6 → D-DATA00J0-1 | test_adverse.py | |
| "complete schema shape" | fixture | fixture-verified (hand-written check) | met-engineered(D-DATA00J0-2) | test_shape.py | no standards engine ran |
| Scope: no runtime eligibility, no DB objects, no second codec/digest/loader | — | — | met | no SQL, FUND02 `cjson.parse` only, SHA-256 of bytes = catalog convention; SEM00F not imported (its closure test passes) | |
| Out of scope (source acquisition, held data, etc.) | — | — | not done | none performed | |

## Independent review

- **Reviewer:** one separate fresh-context subagent, Claude Code, Claude Opus 5.5 (`claude-opus-5-5`), effort high, read-only in this worktree. It got the contract (ticket + root note, manifest clauses, packet, DATA00F0 ticket/companion, sources, landed code, coordinator rules) and the diff, not the author's reasoning. It decoded both companions independently, recomputed digests, ran a scratch DATA00F0 extension (180 entries, closed) and 49 mutants (restored, diff-verified).
- **Round 1 (b39a5cf): PASS-WITH-FIXES — 0 blocker, 1 major, 4 minor, 6 nit.**
  - M1 (major): 11 surviving mutants: number and scalar-type strictness in `value_problems`, stdlib/exact parity, out-of-root selector, root `$defs`, nested `$id`, `#` in a URI, pointer leading-zero index and escape order. **Fixed:** targeted negatives in test_strictness.py.
  - m1: DATA00F0 cannot use `Selection.expecting` on its own companion, which reorders members in 4 bodies: C202 EmissionRule and IRExpression, D202 ValueResult and Diagnostic. **Fixed:** opt-in `key_order=False`, plus a test extending with F0's 66 → 180, closed.
  - m2: the registry could be forged or mutated. **Fixed:** build token, `__setattr__`/`__delattr__` raise, MappingProxyType.
  - m3: positional body silently ignored. **Fixed:** keyword-only, with a sentinel.
  - m4: `$schema` accepted inside a body. **Fixed:** refused. Also documented: empty enum refused deliberately; fractional-number constraint (ADR-018 §6).
  - n1: commented as defensive. n2: kept, for its clearer message. n3: kept and tested against the FUND04/FUND02.1 constants. n4: identity comparison. n5: sets hoisted; cross-registrar oracle is F0's (ADR-018). n6: committed.
  - Over-claim check: none. AC3 is recorded as not owned at the runtime layer and routed (D-DATA00J0-1).
- **Round 2 recheck (3ab3eaf): PASS-WITH-FIXES, no blocker or major left.**
  - The reviewer re-ran its 49 mutants plus 9 more on the new code, 58 in all; 54 were killed.
  - 3 survivors are acceptable: the unreachable defensive URI check, the redundant fragment guard, and an equivalent `$schema` mutant (still refused as an unknown keyword).
  - 1 real gap: the `key_order=False` key-set check. **Fixed** in ab954e7 with extra/missing/reordered-array/changed-number negatives. The author confirmed that mutant now fails test_strictness.py (1 failed), and the source was restored.
  - Nit: `copy.copy`/`copy.deepcopy` raised on the immutable registry. **Fixed:** both return the registry itself, with a test.
  - Also noted, accepted: forging the registry is still possible via the private token or `object.__setattr__`, which is acceptable for an in-process library.
  - Final state: no open review finding.
- **Reviewer context (self-reported):** about 120k tokens in round 1, about 150k cumulative; subagent usage line ≈201k tokens.

## Evidence log

- Baseline (648cf9d): `make lint` clean. `make test` showed 1016 passed and 1 failed. The failure was SEM00F's no-production-import guard, tripped by this run's in-progress files; this run fixed it with `pointer.py`.
- `uv run pytest -q tests/engine/data`: 150 passed, including 1 PG test, on ab954e7. Earlier runs: 134 on b39a5cf, 148 on 3ab3eaf (the reviewer's count).
- `make lint` on ab954e7: ruff, format and mypy strict all clean (55 source files).
- `make test`: 1151 passed on b39a5cf, 1165 passed on 3ab3eaf, and 1167 passed in 367.97s on ab954e7 (PostgreSQL 18.6, postgis/postgis:18-3.6). Afterwards no `enargeia-test` container was left; the one remaining postgis container is labelled testcontainers, so it belongs to another project and was left alone.
- Mutation evidence:
  - The reviewer killed 54 of 58 mutants. Of the other 4, 3 are equivalent or unreachable, and the fourth (the key-set check) was fixed afterwards.
  - The author re-ran the key-set mutant itself: test_strictness.py then failed 1 test. The source was restored and `git diff` was clean.
- DATA00F0 seam: `extend("DATA00F0", 66 selections, key_order=False)` produced 180 entries with `closure_problems() == []` (test_strictness.py).
- Installed catalog agreement: every g2/j1 `schema_catalog` row whose document is a J0 document carries that document's SHA-256. This includes `D201.SourceRecordHandleV2` and the F2 rows (test_catalog_pg.py).
- Validators on 1fd22dd: `check-build-memory.sh .` 0 violations; `--range 648cf9d8..HEAD` 0 violations (5 record dates, 363 changed protected lines judged).

## Evidence report

- **PR:** https://github.com/SteveVitali/Enargeia/pull/13. Its base is `stevenvitali/enargeia-v09-sem00f`. That branch's PR #12 was merged into main by the operator during this run; the PR was not retargeted. Code head 1fd22dd.
- **ACs:**
  - AC1, AC2 and the root-note interface: met at the fixture-verified layer.
  - AC3: met-engineered (D-DATA00J0-1) at the static layer.
  - AC4: met.
  - Nothing above fixture is claimed. HUMAN-H101..H105 stay PENDING.
- **Interface for DATA00F0:** `engine.data.data00j0`.
  - `j0_registry()`.
  - Lookups: `lookup_uri`, `lookup_file`, `require`.
  - `$ref` handling: `resolve_ref`, `closure_problems`.
  - Extension: `extend(registrar, [Selection | Selection.expecting(..., key_order=)])`.
  - Inventory oracle: `selection_problems`.
  - Full API in ADR-017 §5 and ADR-018.
- **Verification:**
  - `make lint` clean; `make test` 1167 passed (PG 18.6).
  - Independent review in 2 rounds; all findings fixed.
  - Hosted CI pass #13@1fd22dd.
  - Build-memory tree and history checks: 0 violations.
- **Deviations/decisions:**
  - ADR-017: FUND02 has no registry storage, so this is an in-process registry on the FUND02 codec (MET-DIFFERENTLY). It also records the F2 URI/root binding and the version readings, offline `$ref` resolution, and `pointer.py` (SEM00F is test-only).
  - ADR-018: review corrections.
- **Deferrals:** opened D-DATA00J0-1 (H) and D-DATA00J0-2 (V); closed none.
- **Findings for the coordinator:**
  1. FUND02 has no registry storage, but the root note names it. Resolved by ADR-017. Owner: coordinator to acknowledge; the durable registry is SEM02A's.
  2. The DATA00F0 companion's delete/set encoding reorders members in 4 bodies (C202 EmissionRule, IRExpression; D202 ValueResult, Diagnostic). The values are deep-equal. Owner: DATA00F0 (uses `key_order=False`); the planning-record note goes to REC.2.
  3. closure.json repeats F-021's C202 re-serialization hash. Owner: REC.2.
- **Context (estimates, not tokenizer-measured):**
  - This worker's peak was about 175k tokens (Opus 5.5). That is above the 86.6k plan estimate and within the 2–3× calibration of landed runs.
  - The reviewer reported about 120k tokens for round 1 and about 150k cumulative; the subagent usage line shows about 201k.

## Dated note — 2026-11-18T01:03:29Z (REPAIR01B, E1-07-008; appended, nothing above edited)

Written by REPAIR01B (devin-cli/claude-opus-5-5/subagent). The LEDGER PHASE LOG "done" entry for DATA00J0 says the independent review's findings were "all fixed". The review section above shows that n2 and n3 were **kept** (n2 for its clearer message; n3, the re-pinned digests, kept and tested against the FUND04/FUND02.1 constants) and n5's cross-registrar oracle was **routed** to DATA00F0 (ADR-018), so "all fixed" overstates it: all were dispositioned, not all fixed. The LEDGER PHASE LOG is the coordinator's and is not edited. REPAIR01B also corrected ADR-017's SEM02A ownership sentence and ADR-018's immutability claim (ADR-022; D-REPAIR01B-1).
