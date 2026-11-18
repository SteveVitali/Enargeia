# REPAIR01B (113a): FUND02 C202 fixture identity and codec bounds, and D203 registry repairs (E1)

> **For the coordinator first:**
> 1. **Deviation needing confirmation:** deliverable 2 (encode refuses canonical tokens over 4096) contradicts two landed assertions in `tests/engine/foundation/fund02/test_cjson.py`, which asserted the E1-04-002 defect itself (a 4102-character and a 5008-character canonical token emitted). They were changed to keep their intent and assert the repaired behaviour (the 4096-character token still parses; exact int encoding is checked at 4008 characters; the over-long tokens are refused). No vector, corpus case, fixture, pinned digest or canonical byte changed. Recorded in ADR-022; reject it if you read "no existing assertion is weakened" differently.
> 2. **Independent review not run in-ticket:** this Devin CLI worker has no tool to spawn a nested fresh-context subagent. The on-disk self-review discipline and 19 author mutation checks were run. The coordinator must run the fresh-context review and its recheck.

## Summary

Repairs the confirmed E1 findings in landed FUND02 (E1-04-001…007) and DATA00J0 (E1-07-001…009, and the J0 leg of E1-02-003), per ticket `docs/tickets/113a_REPAIR01B__fund02-c202-fixture-identity-codec-bounds-and-d203-registry-repairs.md`. Every finding was re-confirmed on the base `a729254b` first. Fixture-verified only.

## What changed

- `engine/foundation/fund02/producers.py`: `verify_fixture_identity` uses the C202 logical subject (body minus only `/artifact/digest`) for a `C202ArtifactRef` and a body with an `artifact` object, checking the envelope `id`/`version`/`kind`/`schema_version` and the own digest; whole-body subject otherwise.
- `engine/foundation/fund02/cjson.py`: `encode` refuses canonical tokens over `MAX_NUMERIC_TOKEN` (parse bound stays 4096, D201 §4.2); one declared `MAX_NESTING_DEPTH = 128` in parse (pre-scan) and encode (iterative), no `RecursionError` mapping.
- `tests/engine/foundation/fund02/test_ownership.py`: AST sole-owner guard with a reviewed two-entry allowlist (ADR-022 §4).
- `engine/data/data00j0/sources.py`, `registry.py`: declared nested-root URI table checked by `register`/`extend`; `$ref` targets must be schemas; relative-file `$ref` into a nested-root document refused; `j0_registry()` built under a lock, `_reset_for_tests()`.
- New tests: `tests/engine/foundation/fund02/test_e1_repairs.py` (33), `tests/engine/data/data00j0/test_e1_repairs.py` (29); the tautological C202 test in `test_producers.py` replaced.
- Records: ADR-022 (amends ADR-007/017/018) and the regenerated ADR index; DEFERRALS notes on D-FUND02-2 and D-REPAIR01B-1; dated notes in `runs/FUND02.md` and `runs/DATA00J0.md`; run ledger `runs/REPAIR01B.md`.

## Design decisions

ADR-022: encode-side token refusal (canonical text fixes the parse bound); nesting bound 128 (deepest committed JSON 19; consumer-parsed documents 10–14; an implementation limit D201 §4.2 does not state, added to D-FUND02-2's corpus); file refs into F2 refused rather than re-resolved (DATA00F0's projection unchanged; no body uses one); helper duplication kept with a differential test; ADR-018's immutability claim corrected to "cannot be altered through its public API".

## Requirement ids

None owned or contributed (FUND02, DATA00J0 and this insert own none).

## Acceptance criteria → evidence

| AC | layer reached | status | evidence |
|---|---|---|---|
| AC1 C202 logical subject | fixture-verified | met | 66 journey records verify full-record; independent walker 71 = 66 + 5 named refused; every field/envelope/own-digest change refused; SEM00F journey, 21 D201 identities and registry envelopes verify; fail-before recorded |
| AC2 token bound + nesting bound | fixture-verified | met | audit token + 4094–4096 sweep idempotent where it succeeds; bound at 0/450/600 frames parses, encodes, digests; bound+1 refused by both; no `RecursionError`; codec vectors unchanged |
| AC3 AST guard, decisive guards | engineered | met | 10 evading shapes flagged (old heuristic misses all 10); consumers and current tree pass with the 2-entry allowlist; C201Ref 512/513 and `PortNativeRef` type guard (mutants killed) |
| AC4 J0 identity, schema targets, file refs, lock | fixture-verified | met | F6/attacker relabels refused with `document-identity`; `#/$defs/Digest/type` probe reported by closure; both F2 file-ref readings refused; 180-entry union has no such ref; 1 build / 1 object under 8 concurrent threads |
| AC5 import guard, differential, immutability | engineered | met | 9 import forms caught (old check misses 6); pointer/value differential agrees on the corpus; public accessors cannot alter the registry |
| AC6 records, protected paths | engineered | met | ADR-022, both dated notes; no change under `docs/design/`, `docs/2_canonical_design_spec_*`, `docs/build/planning/v09/packets/`, `engine/semantics/sem00f/`; no pinned digest changed |
| AC7 consumer re-check | fixture-verified | met | importer list in the run ledger; `make test` 1360 passed incl. PG; no consumer code changed |
| AC-DISABLED | fixture-verified | met | library/test code only |
| AC-LAYERS | fixture-verified | met | no production/cross-runtime/source/runtime claim; D-FUND02-2 and D-DATA00J0-1 stay OPEN |

## Verification

- Baseline `make test` 1299 passed; after: `make test` 1360 passed (PostgreSQL 18.6 container, PG tests ran).
- Lint: `ruff check`, `ruff format --check`, `mypy` clean on a clean worktree copy (the original checkout's only lint error is in a pre-existing untracked directory).
- Fail-before: 23 new tests fail on the base (run ledger lists them); guard fail-before via the base's own heuristics.
- 19/19 author mutants killed.
- No runtime surface: live verification n/a.

## Deferrals

Opened none; closed none; noted D-FUND02-2 (bounds join the cross-runtime corpus) and D-REPAIR01B-1 (ADR-022 points here).

## Self-reported harness

devin-cli/claude-opus-5-5/subagent; model and effort unverified (F-025).

## Review and corrections (2026-11-18T01:54:47Z)

The independent review of `057154c` returned **PASS-WITH-FIXES**: 0 blocker, 0 major, 3 minor, 4 nit. Reviewer model and effort are unverified. All seven findings are applied in the follow-up commit and recorded in **ADR-023**, which amends ADR-022.

1. **(minor) AST guard evasions:** the guard now folds `%` right sides, `.join` over a bound name and keyword `.format` fields. It counts dumps aliases, `**{"sort_keys": True}` and `importlib.import_module`/`__import__("hashlib")`. 15 shapes are tested, and all 15 passed the old guard.
2. **(minor) FUND04 consumer impact (no FUND04 change):** a `PolicySource` epoch whose canonical token exceeds 4096 characters now makes `evaluate_use` raise `CodecError` `reject_numeric_token_limit`. Over-deep nesting is unreachable: the sealed schemas' deepest value is 4 or 5 levels, and the encoder refuses depth 129 with `CodecError`. Before REPAIR01B both records sealed. Pinned in `tests/engine/foundation/fund04/test_codec_bounds.py`. **For REPAIR01A.**
3. **(nit)** A `C202ArtifactRef` body with a non-object `artifact` is now refused rather than whole-body hashed.
4. **(nit)** The 128 rationale is now "serde_json's default recursion limit".
5. **(nit)** The dumps allowlist is pinned per call site (`DUMPS_DIGEST_SITES`). A new hashing or sorted-dumps site in either allowlisted module fails the guard.
6. **(nit)** The encode-side refusal and the 128 nesting bound are implementation limits that D201 §4.2 does not state. New DEFERRALS row **D-REPAIR01B-3** (kind D, REC.2) asks the operator to decide an erratum or amendment.
7. **(minor)** ADR-022's "true only from this ADR's AST guard" is corrected to "a heuristic AST test flags the listed shapes".

**Verification:**
- Fail-before: 29 of 31 new fund02 tests fail on `057154c`. The 2 that pass are the consumer and whole-body controls. 2 FUND04 tests fail on `a729254b`.
- Mutation checks: 11 of 11 mutants killed.
- `make lint` is clean on a clean worktree copy.
- `make test`: **1396 passed** with PostgreSQL 18.6 through Docker; 36 new tests.

Deferrals: opened D-REPAIR01B-3; closed none.

## Second audit and corrections (2026-11-18T02:39:25Z)

A second independent audit of `c7d52700` returned **PASS-WITH-FIXES**: 0 blocker, 0 major, 7 minor, 3 nit. Auditor model and effort are unverified. ADR-024 records the corrections and amends ADR-022 and ADR-023. The repair worker was devin-cli/claude-opus-5-5/subagent; its model and effort are unverified.

1. **(minor) Encode output always parses:** `JsonNumber` checks its field types exactly, and `encode` checks every emitted number token. Repeated keys raise `reject_duplicate_key` and member-access failures raise `reject_unsupported_type`. No non-`CodecError` crash escapes for the documented types.
2. **(minor) `as_decimal` range:** it raises `CodecError` `reject_decimal_range`. J0 decides counts without building an `int` (exponent bound 18) and range-checks `multipleOf`. The `minLength 1e100000000` hang is gone. Consumers: refs unaffected; FUND04 `validate`, DATA00F0 `plain`, SEM00F and the J0 typed comparison raise `CodecError` instead of `InvalidOperation` (DATA00F0 `plain` and the J0 typed comparison are unreachable from registered bodies); `json_instance` unaffected (ADR-024 §2).
3. **(minor) `$ref` lands on a schema position:** the bare `properties` map, `examples/0` and `const` are refused. All 696 refs of the 180 union bodies still resolve.
4. **(minor) Guard:** any sorted dumps flags, and so does a hash module (`hashlib`/`_hashlib`/`hmac`) with any dumps or hand-sorted items. `getattr`, `sys.modules` and `json.encoder` now resolve. Four reviewed allowlist entries are added: the three installer digests the audit named, plus `fund02_1/installer.py` `StorageEvidence.to_json`. Known limits are named.
5. **(minor)** D-FUND02-2 gets an appended addition: its bound legs depend on D-REPAIR01B-3.
6. **(minor)** A missing envelope member test kills mutant P6.
7. **(minor) Fixture codec:** non-string keys and depth over 128 raise `BindingError`; no `RecursionError` escapes.

- **N1** is recorded as a limit, **N2** is left as is (it fails closed), and **N3**'s docstring is fixed.
- **Deviation for coordinator confirmation:** landed assertions that accepted the shapes findings 3–4 now refuse were changed to keep their intent. ADR-024 lists each.

**Verification:**
- Fail-before on `c7d52700`: 51 of 65 new tests fail, including the hang test, which fails at its 60 s guard. The 14 that pass are controls and the P6 tests.
- Mutation checks: 25 of 25 killed.
- `make test`: **1473 passed** with PostgreSQL through Docker.
- `make lint` is clean on a clean worktree copy of the code commit.
- `check-build-memory.sh .`: no violations.

Deferrals: opened none; closed none; D-FUND02-2 noted.

## Recheck and corrections (2026-11-18T03:08:54Z)

A recheck review of `cba7c3f1` returned **PASS-WITH-FIXES**. All 7 second-audit findings are closed, with 1 minor and 4 nits remaining. Reviewer model and effort are unverified. ADR-025 records the corrections and amends ADR-024. The repair worker was devin-cli/claude-opus-5-5/subagent; its model and effort are unverified.

- **N-1 (minor) Huge exponent:** `JsonNumber` refuses `|exponent| >= 10**4094` with `reject_numeric_token_limit` at construction, by integer comparison, and `canonical()` repeats the check. `encode`, `canonical()` and `as_decimal()` raise `CodecError`, never the int-to-text `ValueError`. Exponents from `parse`, `from_int` and `from_decimal` are unaffected.
- **N-2 (nit):** the output check refuses `e-0`.
- **N-3 (nit):** the unreachable `RecursionError` handler is removed. The claim is now only that no `RecursionError` escapes for bodies within the 128 bound called from ordinary depth (corrects ADR-024 §7).
- **N-4 (nit):** hashing allowlist entries are selected by `_DigestScan.hashlib_imported`, not by text.
- **N-5 (nit):** two more guard limits are recorded: a `JSONEncoder` subclass with `sort_keys=True`, and a hand-sorted dumps in a module with no hash import.
- The `cjson.py` docstring names `reject_duplicate_key`, `reject_unsupported_type`, `reject_decimal_range` and `reject_numeric_token_limit`.

**Verification:**
- Fail-before on `cba7c3f1`: 7 of 16 new tests fail. The 9 that pass are preservation tests and already-refused cases.
- Mutation checks: 6 of 6 killed.
- `make test-offline`: **1155 passed, 334 deselected**, which is +16 tests.
- PG: hosted CI only (local Docker unavailable).
- `make lint` is clean on a clean worktree copy of the code commit.
- `check-build-memory.sh .`: no violations.

Deferrals: opened none; closed none.
