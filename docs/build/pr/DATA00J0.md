# DATA00J0 — complete D203 fixture schema registrar

Implements `docs/tickets/112_DATA00J0__complete-d203-fixture-schema-registrar.md` (row 112) with its binding "Amended 2026-11-17" root clarification. Stacked on #12 (`stevenvitali/enargeia-v09-sem00f`).

**Requirement ids:** none owned (packet `requirements-owner.json` has no roots; `schema.sql` is empty). Fixture/schema producer contribution to D203/PROOF04; `schema_owner: DATA00J0`.

**Layer:** fixture-verified. Static schema registration only: no instance validation, runtime eligibility, source truth, human truth or current authorization.

## Summary

New library `engine/data/data00j0/` (no database object, grant, route or operation):

- `sources.py` pins the four original documents by the SHA-256 of their committed bytes and parses them with the sole FUND02 codec (`cjson.parse`, exact numbers):
  - C201 `urn:enargeia:phase2:c201:candidate:1`, C202 `urn:enargeia:design:phase2:C202:contracts:1`, D201 `urn:enargeia:phase2:D201:contracts:1` (their `$id`, version `1`);
  - F2 `urn:enargeia:schema:F2:1.0.0` at `/design_schema` (version `1.0.0`), the binding that D201 `x-imports`, the J1 catalog rows and FUND04 already use.
- `selections.py` holds the 114 selections in companion order: C202 68, C201 27, D201 13, F2 6. It lists (file, selector) only; bodies are always read from the original bytes.
- `shape.py` runs a complete JSON Schema 2020-12 keyword and shape check. Unknown, base-changing and meta-schema keywords are refused. It also inventories `$ref` at keyword positions only.
- `registry.py` provides the single immutable registry:
  - `j0_registry()`;
  - lookups `lookup_uri(uri[, fragment])`, `lookup_file(path, selector)` and `require(..., version=, digest=)`;
  - offline `resolve_ref` (fragment, relative file, registered absolute URI) and `closure_problems()`;
  - atomic `extend(registrar, selections)` for DATA00F0, which refuses re-registration, changed documents, repeated registrars, wrong expected bodies, shape failures and an open closure;
  - the complete ordered inventory oracle `selection_problems`.
- `pointer.py` provides RFC 6901 resolution and typed comparison. SEM00F is test-only and may not be imported (ADR-016).

## Interface for DATA00F0

`engine.data.data00j0`: `j0_registry().extend("DATA00F0", [Selection(document, selector) | Selection.expecting(document, selector, body, key_order=False)])` returns the composed registry. The J0 entries in it are the same objects, unchanged. ADR-017 §5 records the full API, and ADR-018 records the review corrections. A test performs exactly this extension with DATA00F0's 66 companion selections and gets a closed 180-entry union.

## Acceptance criteria → evidence

| AC | required → achieved | status | evidence |
|---|---|---|---|
| 1 Selections exact and complete; registry equals the original | fixture → fixture-verified | met | `test_companion.py`: inventory equals the decoded companion, in order; every body is typed-equal (order, types, nulls) to the companion and to the original file; the 110 selections shared with DATA00F0 are deep-equal |
| 2 Exact schema/ref/hash/body; oracle negatives; removing a decisive check fails a test | fixture → fixture-verified | met | `test_sources.py`, `test_registry.py`, `test_shape.py`, `test_adverse.py` (companion failure tests 1–6 plus `test_each_check_is_decisive`), `test_strictness.py`; reviewer mutation run 54/58 killed, the remaining 3 equivalent or unreachable |
| 3 Current checks at the act; unknown/stale/rollback outcomes | static layer only | met-engineered (D-DATA00J0-1) | The registry owns no act or transaction and grants nothing; refused extensions are atomic. The act-time checks belong to DATA00J3 via SEM04E/DATA02D/RES01B, then PROOF04 |
| 4 Review, CI, build memory | engineered | met | Run ledger `runs/DATA00J0.md`, ADR-017/018, DEFERRALS, BUILD_INDEX, LEDGER |
| Root note: read-only extendable lookup | fixture-verified | met (MET-DIFFERENTLY: FUND02 has no registry storage, so this is an in-process registry built on the FUND02 codec, ADR-017) | `test_registry.py`, `test_strictness.py` |

## Verification

- `make lint` (ruff, format, mypy strict): clean.
- `make test`: 1167 passed (PostgreSQL 18.6 throwaway container). That is 150 new DATA00J0 tests, including one PG test that checks the installed `g2_contract`/`j1_contract.schema_catalog` rows agree with the registered URIs and digests.
- Hosted CI: read at closeout and recorded in the run ledger.
- Independent review: Claude Opus 5.5, effort high, fresh context; 2 rounds.
  - Round 1: PASS-WITH-FIXES, with 0 blocker, 1 major, 4 minor and 6 nit findings.
  - Recheck: PASS-WITH-FIXES with 1 minor and 1 nit. Both are fixed.
  - Details are in `runs/DATA00J0.md`.

## Deferrals

- **Opened:**
  - D-DATA00J0-1 (H): the journey-layer legs of companion failure tests 4–6, owned by DATA00J1/J2/J3 then PROOF04.
  - D-DATA00J0-2 (V): standards-engine 2020-12 meta-schema validation.
- **Closed:** none.

## Findings for the coordinator

1. FUND02 has no registry storage, although the root clarification names "FUND02's registry storage". This PR resolves that with ADR-017.
2. The DATA00F0 companion's delete/set factoring reorders members in 4 bodies. Two of them are shared with J0: C202 EmissionRule and IRExpression. The other two are F0-owned: D202 ValueResult and Diagnostic. Values are deep-equal. DATA00F0 uses `key_order=False`.
3. `closure.json` repeats F-021's C202 re-serialization hash `6ae3e371…`. The registry uses the committed bytes, `b6b6855f…`.

Spec: `docs/tickets/112_DATA00J0__complete-d203-fixture-schema-registrar.md`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
