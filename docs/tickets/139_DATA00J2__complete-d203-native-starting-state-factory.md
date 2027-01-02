# DATA00J2 — Complete D203 native starting-state factory

- **Sequence:** 139 · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA00J0, DATA02B, DISC03B, SEM00F
- **Run:** `implement-spec spec=docs/tickets/139_DATA00J2__complete-d203-native-starting-state-factory.md`
- **Gate status:** none; actual source/human/runtime claims retain their named gates
- **Live stage:** none; isolated synthetic engineering contribution
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; final context profile and actual preflight govern, not changed-line count.

> Planning contract; implementation requires separate authorization.

- Original scope: D203 complete execution fixture; no new production architecture.
- Offline-only; production mutations none.

## Goal

Own complete source-document/registry/native observations/batch/handles/bindings/parent packet/receipt/current-policy/locator starting state. Preserve distinct clocks, native grain and occurrence joins, no source acquisition. Factory validates exact full bodies through DATA00J0 and existing native-admission owners; no runtime acceptance fabricated.

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/DATA00J2/companion.json`, `docs/build/planning/v09/packets/DATA00J2/owning-sections.md`, `docs/build/planning/v09/packets/DATA00J2/schema.sql`, `docs/build/planning/v09/packets/DATA00J2/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.


Read this ticket, companion.json in full (every readable dictionary base/override and selection), owning-sections.md, installed implement-spec/self-review, AGENTS, manifest clauses and current DEFERRALS/LEDGER. The budget counts these. closure.json and assembly.json preserve audit provenance, not omitted semantic bodies. Read exact landed producer interfaces and relevant implementation at SETUP; no guessed runtime anchors.

## Deliverables and tests

Implement the complete declared fixture/schema/adapter concern using the sole earlier producers. Validate exact source selection/body equality, complete schema shape and unchanged references/digests. Preserve all arrays/order/nulls/types, complete starting state and all expected/forbidden outputs. Positive static conformance and mounted runtime results are distinct layers. Execute the adverse seam cases in the companion. DATA00J3 executes every original case through original handlers and produces exact results plus reached-layer evidence; PROOF04 checks this full result, never a synthetic Boolean or implied actual proof. No case sampling, no absent body manufactured, no replacement source semantics, no cached current authorization.

## Acceptance

- [ ] Every owned selection is exact and complete, and assembly equals the complete original source.
- [ ] Exact schema/ref/hash/body and complete oracle negatives pass; removing a decisive check makes a test fail.
- [ ] Current checks happen at the act in the original transaction/authority; unknown/stale/error/rollback outcomes and original root/effect reservations remain.
- [ ] Review the complete ticket and relevant companion again, resolve gaps, record current CI/PR/evidence and append build memory. All actual-source/human/public/independent-truth claims remain their exact original gated duties.

## Scope limits

These are exact fixture production and consumer-adapter contributions to original D203/PROOF04; original compound requirement accountability remains root's full conserved packets. A static schema-valid body never supplies runtime source truth or current authorization.

## Operating clauses and universal closeout

Follow every applicable manifest Operating rule and invariant. Verify original required versus achieved layers; close self-review/gaps/downstream checks, record actual PR/CI read_at, stamp affected IDs, route every owed leg to its explicit deferral/return pass, append BUILD_INDEX/LEDGER and protected records, and use real clock/harness/signatures. No implementation or actual evidence is claimed by this planning file.

## Integration anchors

Reconfirm exact current test/schema/fixture provider paths in the authorized isolated build at SETUP. Use the explicitly named prerequisite producers and complete ports in the required packet; no new production architecture or guessed source permission.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/DATA00J2.json. Supersedes provisional estimates. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## 2026-12-25T23:22:58Z — coordinator dispatch note (after RES01A and SEM02B are ready)

PR-Identity: DATA00J2

**Branch.** stevenvitali/enargeia-v09-data00j2 forks from the SEM02B tip (PR #83, 916fa494). #82 and #83 are ready; ancestors through #73 are merged, #74–#83 ready. The PR targets stevenvitali/enargeia-v09-sem02b while #83 is open. The coordinator merges later SEM02B changes forward.

**Paths.** The header's `base_branch: current checkout` and any ticket-named anchors are superseded: name code by responsibility (docs/engineering/architecture.md, conventions.md). This is a synthetic fixture factory: its home is `engine.synthetic` (beside `review_journey` and `corpus`), never production code; production code must not import it. Add any new module to the dependency-rules table, the module map and the review checker in the same change.

**ADR numbers.** SEM02B ended at ADR-207 and RES01A at ADR-208; DATA00J2's ADRs start at ADR-209. Validate with the CI-pinned validator ca89962 (ADR-173). PHASE LOG entries stay under 2 KiB (BM-LEDGER-06).

**Packet.** About 52 KB (companion, owning sections, schema.sql, requirements-owner, closure, budget); context profile docs/build/planning/v09/context-profiles/DATA00J2.json. Read the mandatory files and every normative value in full.

**Interfaces to consume, never duplicate** (dated AGENTS.md notes): `engine.schemas` (the one registry and validator; DATA00J0's selections), `engine.codec` (digests, pinned loading, refs), `engine.synthetic` (SEM00F's review journey loader and the DATA00F1 corpus; their pins are never edited), `engine.native_handles` (DATA02B), `engine.acquisition` (DISC03B: runs, checkpoints, evidence objects), and the database installers and test fixtures in `tests/support/`. Never a second validator, serializer, registry or loader.

**DEFERRALS.** Read the rows that name DATA00J2 (139), D203, DATA00J0's hand-offs (D-DATA00J0-*), DATA00F1 (D-DATA00F1-*), DATA02B and DISC03B consumers; close or note each one this ticket serves. DEFERRALS is about 580 KB: read by section and row, and record that.

**Testing (host CLEAR 2026-12-25T19:32Z, with limits).** Run targeted suites normally. Run anything against old code (fail-before) and every bound-removing mutant through the coordinator's guarded runner. Do NOT run a full `make test` locally (disk): CI is the full-suite gate. One pytest process at a time on the host.

**Scope and isolation.** Fixtures only: no network, source contact, held data/metadata, paid or model call. Never edit pinned fixtures, digests or expected values to pass a test. Run `uv run mypy --platform linux` and `make lint`. Keep reads selective.
