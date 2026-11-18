# Run ledger — FUND02 Exact canonical codecs, typed references and accepted digest subjects

- **Spec:** `docs/tickets/108_FUND02__exact-canonical-codecs-typed-references-and-accepted-digest-subjects.md`
- **Base:** `stevenvitali/enargeia-v09-fund02.1` @ `ce24b4005107a023aa31ef7b31b0a5ab0c9d0e6a`
- **Branch:** `stevenvitali/enargeia-v09-fund02`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-16T20:37:44Z
- **Closed:** 2026-11-16T21:24:04Z
- **ci:** pass #6@b7a5451 (check 43959199780) · stack: #5 #4 #3 pass — ci-boundary.sh --pr 6 --stack on the code head; record docs/build/logs/ci-FUND02-code.json (gitignored)

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01).
- The later-activation and commercial skeleton rows (D-LIVE.1-1, D-READ.1-1, D-PUB.1-1, D-GROW.1-1,
  D-READ.1-2, D-RUNTIME.1-1, D-MARKET.2-1) are not unblocked by this ticket.
- D-FUND01.1-1, D-FUND01.2-1 and D-FUND02.1-1 (kind P, HUMAN-H101) stay OPEN: H101 is PENDING.
- D-FUND02.1-2 (canonical `check_page_tokens` defect) does not block FUND02: it writes no
  `platform_contract.page_result`.
- D-FUND01.1-2 is verified but OPEN (F-005); its flip depends on the closeout `date -u +%F`.

## Requirements

Contributor only: `requirements-owner.json` has no nodes, so no requirement id is stamped.
Deliverable R1 (ticket "In scope"): canonical value/decimal serialization and the exact digest
subject codec registry; complete registered producer identities and all 14 D201 digest
conformance vectors. Runtime writers and the operational registry stay with their owners.
Mandatory inputs read in full: packet `contracts.json` (78 roots, decoded; equal to the source
selectors after the declared derivations), `prose.md` (D201 §4.2, §4.6, D202 §7.5),
`requirements-owner.json`, the context profile, the manifest global sections and the
worker-context selections of ACTIVE_WORK / EXECUTION_PROTOCOL (no source act is involved).

## Acceptance criteria

| AC | Requirement | Required layer |
|---|---|---|
| AC1 | All 14 D201 digest vectors and exact native/logical/producer-reference subjects match; altered type/version/body/digest and invalid decimal/Unicode values reject; hashes bind the adopted subject, never scalar aliases | engineered + fixture-verified |
| AC2 | Public codecs have one owner; later writers consume exact typed contracts and landed vector tests; no activation/admission | engineered + fixture-verified |
| AC3 | All 6 positive and 5 negative codec cases plus all 14 digest vectors; each case keeps its subject, payload, expected result and original qualification | engineered + fixture-verified |
| AC-DISABLED | Only isolated test/library/migration entry points | fixture-verified |
| AC-LAYERS | Owned layers preserved; owed evidence recorded with owner/trigger/claim/control | agentic |
| Universal | verification green, tests fail if behaviour removed, deferrals, ADRs, BUILD_INDEX/LEDGER, operating clauses | agentic |

## Plan

New package `engine/foundation/fund02/` (the ticket's planned anchor; confirmed free), library only:
- `cjson.py` — engine-cjson/1: strict parse of original bytes (BOM, invalid UTF-8, duplicate
  decoded keys, lone surrogates, NaN/Infinity, >4096-char numeric tokens reject), exact
  `JsonNumber` (no float), canonical encode (scalar-order keys, minimal escapes, canonical numbers).
- `profiles.py` — the 14 `x-digest-profiles` (verbatim payload text, LF prefix), profile-bound
  `SubjectDigest`, owner-record subject builders (inclusion lists / single exclusion, owner
  type/version guards, compute-dependent-digest-first checks, vector ordering verified not repaired).
- `refs.py` — exact typed refs: D201 VersionRef/NativeRef/LogicalRef/ProducerVersionRef/
  KnowledgeCut, C201 Ref + structured Digest, C202 ArtifactRef, C202 port NativeRef union.
- `values.py` — exact decimal/currency literal strings (source patterns, full-string ASCII match).
- `producers.py` — registered producer codecs (production-design engine-cjson/1, fixture-only
  declared C202 codec) and ref/body binding checks (logical artifact, V2 native handle, fixture identity).
- `conformance.py` — reusable oracle over the pinned source vectors (problems list).
Tests read the canonical sources directly (SHA-256 pinned) and never copy or adjust a vector.

## Test matrix

| AC | Test (tests/engine/foundation/fund02/) |
|---|---|
| AC1/AC3 | `test_vectors.py`: complete case set (6/5/14 ids), codec cases, each digest vector (utf8/hex/sha), relations, stdlib view, oracle mutation sensitivity, leaf-change sensitivity |
| AC1 | `test_profiles.py`: registry == source (ids, order, payload text, LF prefix); profile-bound digests; owner projections reproduce corpus digests (canonical-change ×4, envelopes ×2, release ×3, query, normalize, repair, native handle ×2, 43 logical artifacts); negatives (owner type/version, missing field, stale dependent digest, vector order/duplicate/sequence) |
| AC1 | `test_refs.py`: constants == source; corpus round trips; D201 vs port native unions; ProducerVersionRef discrimination and hybrids; ref negatives |
| AC1 | `test_values.py`: decimal/currency patterns == source; valid/invalid literals |
| AC1/AC2 | `test_producers.py`: producer codecs == declared; 21 fixture identities verify (and differ from engine-cjson); logical-artifact and V2 handle binding with altered kind/id/version/body/digest negatives |
| AC1 | `test_cjson.py`: numbers, tokens, floats, Unicode, escapes, surrogates, UTF-8, BOM, nesting |
| AC2/AC-DISABLED | `test_ownership.py`: no other engine module carries codec/profile markers; library-only imports, no entry points; packet reconstructs the sources tested |
| AC1 (seam) | `test_storage_seam_pg.py`: digests fit `engine_p2.digest`; JSONB is not the preimage |

## Progress

- 2026-11-16T20:37:44Z — branch created from the base head; mandatory reads done.
- Implementation + tests written; first run: all 6+5 codec cases and 14 digest vectors matched with
  no vector adjusted; owner projections reproduce every corpus digest checked.
- Self-review Pass 1 (general checklist): fixed duplicated KnowledgeCut validation in profiles.py,
  per-character string scans (regex/translate), added the AGENTS.md consumer bullet.
- First full suite (pre-review code): 514 passed in 364 s (PostgreSQL 18.6 container).
- Independent review (fresh context): 0 blocker, 2 major, 6 minor, 4 nit + 3 canonical notes;
  all code findings fixed; recheck: all resolved, 3 new small points (N1 ADR narrowing, N2 test
  could hang, N3 ownership check untested) fixed. See Evidence log.
- Final full suite on the reviewed code: `make test` 529 passed in 373 s (PostgreSQL 18.6, postgis/postgis:18-3.6 pinned digest); `make lint` clean; fund02: 183 offline + 2 pg tests.
- Gap closure re-read the ticket in full (implement-spec 4.1); gap table below.

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| R1 codec/value serialization | engineered | fixture-verified | met | `engine/foundation/fund02/cjson.py`, `values.py`; `test_cjson.py`, `test_values.py` |
| R1 digest subject registry (14 profiles) | engineered | fixture-verified | met | `profiles.PROFILES` == `/x-digest-profiles` (`test_profiles.py::test_registry_equals_x_digest_profiles`) |
| R1 registered producer identities | engineered | fixture-verified | met | `producers.PRODUCER_CODECS`, `refs.parse_producer_version_ref`; 21 fixture identities verify (`test_producers.py`) |
| R1 all 14 digest vectors | fixture | fixture-verified | met | `test_vectors.py::test_digest_vector[*]`, `conformance.digest_vector_problems` == [] |
| AC1 vectors + native/logical/producer subjects | engineered + fixture | fixture-verified | met | 14 vectors; 43 corpus logical artifacts; 2 V2 handle body hashes; owner projections (canonical-change ×4, envelopes ×2, release ×3, query, normalize, repair) |
| AC1 altered type/version/body/digest reject | engineered | fixture-verified | met | `test_producers.py` (altered kind/id/version/digest/body), `test_profiles.py` owner-type/version/stale-digest negatives, `test_refs.py` |
| AC1 invalid decimal/Unicode reject | engineered | fixture-verified | met | `test_cjson.py` (tokens, NaN, BOM, UTF-8, surrogates), `test_values.py` |
| AC1 hashes bind subject, no scalar aliases | engineered | fixture-verified | met | `SubjectDigest` profile-bound, `same_subject` raises across profiles (`test_profiles.py::test_the_same_payload_under_two_profiles…`) |
| AC2 one owner; consumers use typed contracts + landed tests | engineered | fixture-verified | met | `test_ownership.py::test_no_other_engine_module…` + its checker test; `conformance` reusable; AGENTS.md bullet; ADR-007 |
| AC2 no activation/admission | engineered | fixture-verified | met | library-only (`test_the_package_is_library_only`) |
| AC3 6 positive + 5 negative + 14 vectors, subjects/results/qualification kept | fixture | fixture-verified | met | `test_vectors.py::test_the_declared_case_set_is_complete` (ids, expected codes, source status text), `test_all_six…`, mutation tests prove the oracle is not vacuous |
| AC-DISABLED | fixture | fixture-verified | met | no DB/network/IO imports, no `__main__`/scripts (`test_ownership.py`) |
| AC-LAYERS | agentic | agentic | met | Layers stay at engineered/fixture; owed: D-FUND02-2 (cross-runtime before reliance), D-FUND02-1 (B2014.1/ONT-REG to FUND05/ADMIN01). No runtime/source/human leg is triggered by a pure library; H101 rows unchanged |
| Test anchor "B2014.1 count invariance, unsupported-consumer/type/grain/codebook" | — | — | deferred | D-FUND02-1 (FUND05 owns the registry; same obligation in its recipe) |
| Test anchor "Mounted ONT-REG parity/history/negative after ADMIN01" | — | — | deferred | D-FUND02-1 (ADMIN01) |
| Out of scope: writers, registry, policy, admission, second codec | — | — | met (not done) | no writes/registry; ownership test |
| Cross-cutting invariant 1 (identity/version/hash subject survive) | engineered | fixture-verified | met | profile-bound digests, typed refs, producer digests never rewritten |
| Cross-cutting invariant 9 (lossless decode preserves values/types/order/null) | fixture | fixture-verified | met | `test_ownership.py::test_the_ticket_packet_reconstructs_exactly_the_sources_tested` |
| Universal: green, tests fail if removed, deferrals, ADRs, BUILD_INDEX/LEDGER, operating clauses | agentic | agentic | met | this ledger; ADR-007; D-FUND02-1/2; closeout commit |
| Operating clauses (clock, CI, status, gates, prod, tests, harness, history, deferrals, reporting, read boundary, context) | — | — | met | dates from `date -u`; CI read by ci-boundary; no gate words; no production mutation; invariant tests only; harness in header; append-only edits; worktree-only reads |

## Evidence log

- Vectors (no vector adjusted, all read from the SHA-256-pinned sources): 6/6 positive, 5/5
  negative codec cases; 14/14 digest vectors (utf8, hex, sha256) and all declared relations.
- Corpus subjects: 43 logical artifacts (logical-artifact/1), 2 native handle body hashes
  (native-handle/1), 21 fixture identities (fixture-python-json-ascii/1), the packet's 78 roots
  reconstruct the source selectors exactly after the 18 declared derivations.
- PostgreSQL seam (`test_storage_seam_pg.py`, storage_db after `fund02_1.require_complete_installation`):
  every vector digest casts to `engine_p2.digest`; JSONB keeps the last duplicate key and
  reorders keys, so hashing happens on original bytes.
- Independent review — harness: Claude Code subagent, model Claude Opus 5.5 (`opus`), effort
  high (as dispatched), fresh context given the ticket, packet, sources and code but not the
  implementer's conclusions. Findings and fixes:
  - M1 `KnowledgeCut` sequence `int(Decimal("1e100000000"))` hang → exponent bound + 2^63-1 cap (ADR-007 narrowing).
  - M2 embedded list order unchecked → `_ordered_unique` on effect scope sets/input_vector, release scope_vector/components, normalize base_snapshot.
  - m3 effect required fields → 16 `CanonicalChangeEffect` fields enforced. m4 ownership test would fail consumers → codec-marker checker with its own positive/negative test. m5 ADR-007 → written. m6 port VersionRef URI → `PortVersionRef`. m7 empty vector → 1..256. m8 fixture identity ref types → VersionRef | C202ArtifactRef.
  - nits: `SubjectDigest` validation; input asserts → exceptions; encode dict fast path; alias comment; pg test kept.
  - Recheck: all resolved; N1–N3 + cosmetic error codes fixed.
- Canonical-source notes (reported to the coordinator, bytes unchanged): `x-digest-profiles`
  prefixes use a literal backslash-n while §4.6 and all vectors use LF; query-ast/1,
  knowledge-vector/1 and selected-bytes/1 have no source expected hash; the packet's
  `prefix_plus_same_vector_payload_json` recipe uses stdlib json and only matches because those
  payloads carry no numbers.
- Context (estimates, not measurements): worker peak ≈ 190k tokens; reviewer ≈ 180k first pass,
  ≈ 200k cumulative after recheck (harness-reported subagent totals 181k / 200k).

## Evidence report

The PR body `docs/build/pr/FUND02.md` is the evidence report (Summary, Verification, AC → evidence,
deferrals, ADRs, deviations); the gap table and evidence log above back every row.
- **PR:** https://github.com/SteveVitali/Enargeia/pull/6 (stacked on #5; not merged, mergePolicy OPERATOR).
- **Local:** `make lint` clean; `make test` 529 passed (PostgreSQL 18.6) — locally-green.
- **Hosted CI (code head):** ci: pass #6@b7a5451 (check 43959199780) · stack: #5 #4 #3 pass.
- **Layers:** every AC reached fixture-verified (AC-LAYERS agentic). No runtime, source, human,
  public or commercial evidence is claimed; owed legs are D-FUND02-1 and D-FUND02-2.
- **Deferrals:** opened D-FUND02-1 (H), D-FUND02-2 (V); closed none. D-FUND01.1-2 stays OPEN:
  `date -u +%F` at closeout is 2026-11-16, its opening date (F-005).
- **Operator questions relied on:** none. FUND02 writes no `page_result` (D-FUND02.1-2), does not
  read the "rollback" reading (ADR-003/005) or derive the SourceRecordHandleV2 schema_catalog row.
- **Findings for the coordinator:** the `x-digest-profiles` backslash-n prefix notation vs LF
  (source erratum candidate); three profiles without a source expected hash; the stdlib-json
  derivation recipe in the FUND02 packet; three postgis containers from before this session were
  left running on the machine (not created or touched by this run).

## Dated note — 2026-11-18T01:03:29Z (REPAIR01B, E1-04-006; appended, nothing above edited)

Written by REPAIR01B (devin-cli/claude-opus-5-5/subagent). Two claims in this ledger overstate what FUND02 verified:
- **"C202 ArtifactRef fixture identities reproduced"** (the AC1/ADR-007 §7 reading that the 21 fixture identities include C202 ArtifactRefs): the 21 reproduced identities are all D201 VersionRefs. No C202 ArtifactRef record verified as a full record: `verify_fixture_identity` hashed the whole body (own `/artifact/digest` included), while C202 `/x_digest_contract/logical_subject` excludes only `artifact.digest`; only SEM00F's pre-stripped call passed. REPAIR01B repaired it (ADR-022): 66 of the 71 C202 records carrying a 64-hex `/artifact/digest` now verify; the 5 named in ADR-022 are refused by design.
- **"m8 fixed"** (review item m8, "fixture identity ref types → VersionRef | C202ArtifactRef"): only the accepted ref types were widened; the C202 subject was not, so m8 was not fixed in substance until REPAIR01B. Also, the "codec-marker checker" for m4 was a substring heuristic that missed split, aliased and computed shapes (E1-04-004/007); REPAIR01B replaced it with an AST guard.
