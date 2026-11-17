# Operator rulings and amendments — 2026-11-17

Recorded 2026-11-17T00:25:04Z by claude-code/claude-opus-5-5/coordinator. The operator's words are verbatim in
`docs/build/LEDGER.md` GATE DECISIONS B6–B14 (Claude Code AskUserQuestion; each question gave context, a
recommendation and alternatives). This file is the amendment record those decisions point to. It does not
alter `docs/2_canonical_design_spec_v0.9.1.md` or any packet byte: each amendment is applied by the
implementing ticket named below, on top of the pinned canonical bytes, and every pin moves only with a
recorded delta.

## AM-01 — page-token guard compiles (B7)

- Defect: platform overlay statement 59 (line 535), `platform_contract.check_page_tokens()`, has an
  unparenthesized `CASE … THEN … END` inside a PL/pgSQL `IF` condition, so it does not compile on
  PostgreSQL 18 (finding F-006, D-FUND02.1-2).
- Amendment: wrap that `CASE` expression in parentheses. No other byte and no semantic change.
- Applied by AMEND01 (row 110a): re-package the overlay with the delta recorded (old and new statement
  SHA-256 and full-file SHA-256), empty `DEFERRED_BODY_CHECKS`, re-pin the storage definition digest, and
  test matching and mismatching page-token inserts.

## AM-02 — shared-writer path and engine tenant RLS (B9, approved in principle)

- Gap: no writer-only path for tenantless (shared) rows (F-003) and no RLS on `engine_p2` tenant-carrying
  tables (F-007); G3 §3 requires an explicit writer-only policy/function path and forbids an owner or
  BYPASSRLS bypass (D-FUND03-4).
- Amendment, additive only: (a) a dedicated NOLOGIN writer role with RLS policies allowing INSERT/UPDATE of
  tenantless rows only, no broader read; (b) tenant policies on every tenant-carrying `engine_p2` table,
  modelled on J1's existing tenant policy, with `FORCE ROW LEVEL SECURITY`; (c) `verify_isolation` and the
  installation verifiers extended to the new objects; no BYPASSRLS anywhere.
- The exact object list, the tables covered and the tests are fixed in the AMEND01 contract, which gets a
  fresh-context review before execution. Applied by AMEND01.

## AM-03 — digest-prefix notation erratum (B12)

- `D201-contracts.json` `/x-digest-profiles` writes each prefix with a backslash followed by `n`; the spec
  prose and all 14 conformance vectors use one line feed (U+000A). The erratum: the prefix contains a line
  feed. The file bytes and every SHA-256 pin are unchanged (finding F-009; ADR-007 already follows it).

## Confirmations (no amendment)

- B8: "installation and rollback" means one transaction, all or nothing, plus `dry_run`; no post-commit
  uninstall (ADR-003, ADR-005, ADR-008).
- B10: FUND04's readings (ADR-009..012) are the provisional working policy; reassessment owed
  (D-FUND04-6).
- B11: the FUND02.1 `D201.SourceRecordHandleV2` `schema_catalog` row is confirmed (ADR-005/006).

## Plan changes

- B13: insert SEC01 (row 124a, before DISC03A) owning G3-SEC-01..09 (fetch egress, archive bounds, parser
  sandbox) at the engineered/fixture layer; OPS04 qualifies at runtime (F-012).
- B13/B7/B9: insert AMEND01 (row 110a, before SEM00F) for AM-01 and AM-02.
- B6/B14: the Opus drive continues through OPS03 (row 121), then the Devin switch.

## 2026-11-17T04:42:30Z — later rulings (B15–B21)

- B15–B18 (AM-02 items O1–O4): policies target `validated_writer`; the writer reads tenantless rows only, as
  much as its write path needs; the 7 `engine_p2` child tables get parent-join RLS; the writer's tenantless
  path extends to `engine_p2.query_session` and `engine_p2.engine_delivery`.
- B19/B20: AMEND01's 7 restrictive child DELETE policies and the child policies' parent-tenant condition
  are accepted (ADR-014/015).
- **AM-04 (B21):** a restrictive policy on `engine_p2.engine_delivery` and its parts requiring the
  delivery's tenant to equal the referenced result's tenant, enforced in the database. It is applied by the
  first ticket that writes `engine_p2.engine_delivery`, at the latest REC.2 (D-AMEND01-3).

