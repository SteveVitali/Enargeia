# ADR-022: E1 repairs for FUND02 and DATA00J0 (amends ADR-007, ADR-017 and ADR-018)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01B
- **Requirement ids:** none owned (FUND02 and DATA00J0 own none either)
- **Spec:** ticket 113a deliverables 1–15 and AC1–AC7; C202-contracts.json `/x_digest_contract` (`logical_subject`, `fixture_codec`); D201 §4.2 (`08_data_platform.md`); ADR-007, ADR-017, ADR-018

## Context

The E1 evaluation (records on branch `stevenvitali/enargeia-v09-eval-e1`, commit `090d283`) confirmed
defects in landed FUND02 code (E1-04-001…007) and DATA00J0 code (E1-07-001…009). REPAIR01B
re-confirmed each one on its base (`a729254b`) before repairing it. ADR-007, ADR-017 and ADR-018
are immutable, so this ADR records the corrected behaviour and corrects their claims.

## Decision

### FUND02 (`engine.foundation.fund02`)

1. **C202 fixture identity uses the C202 logical subject (E1-04-001, claim E1-04-006).** For a
   `C202ArtifactRef` and a body carrying an `artifact` object, `verify_fixture_identity` hashes the
   body minus only `/artifact/digest`, the shape of `logical_artifact_subject`, under the fixture
   codec. It requires the body's `/artifact` `id`, `version`, `kind` and `schema_version` to equal
   the ref's, and its own `digest`, when present, to equal `ref.digest`. A D201 `VersionRef` and a
   C202 body without an `artifact` member (the registry envelopes) keep the whole-body subject. It
   stays the fixture codec, never production evidence.
2. **The numeric token bound is closed under canonicalization (E1-04-002).** `encode` refuses
   (`reject_numeric_token_limit`) any number whose canonical token would exceed
   `MAX_NUMERIC_TOKEN` (4096), so `canonicalize` is idempotent wherever it succeeds. The parse
   bound stays exactly 4096 characters, because D201 §4.2 says parse rejects "numeric tokens
   longer than 4096 characters", and a 4096-character token can canonicalize to 4102 characters
   (`"1" + "0"*4094 + "1"` → `1.0…01e4095`). Raising the parse bound would contradict canonical
   text, so the refusal is on the encode side. `MAX_NUMERIC_TOKEN` is unchanged, so DATA00F0's
   `json_instance` bound (`exponent >= MAX_NUMERIC_TOKEN` refused) is unchanged.
3. **One declared, stack-independent nesting bound (E1-04-003).** `MAX_NESTING_DEPTH = 128`
   containers (`[]` is 1, `[[]]` is 2). `parse` counts brackets outside strings before decoding and
   refuses depth 129 with `reject_nesting_depth`. `encode` (and so every digest) is iterative and
   refuses the same depth by an explicit count. No `RecursionError` is caught or mapped any more.
   Measurement at REPAIR01B: the deepest committed JSON file in the repository is 19 levels
   (`docs/build/planning/v09/packets/DATA08/companion.json`); the documents landed consumers parse
   through `cjson.parse` are 10–14 levels deep (C201 13, C202 14, D201 contracts 10, D201
   fixtures 13, F2 10, D202 11). 128 is the common cross-runtime default (for example
   serde_json's recursion limit), so a second runtime (D-FUND02-2) can match it. **The bound is
   an implementation limit that D201 §4.2 does not state**; a dated note on D-FUND02-2 adds it to
   that row's cross-runtime corpus. A value at the bound parses, encodes and digests when called
   from 450 and 600 frames deep (tested).
4. **The sole-owner guard is an AST check (E1-04-004, claim E1-04-007).** ADR-007 §1 says "a test
   enforces" one codec owner; the substring heuristic it relied on missed split, aliased and
   computed shapes. `tests/engine/foundation/fund02/test_ownership.py` now parses every module
   under `engine/` outside `engine/foundation/fund02` and flags: a string or bytes value
   (constants, `+`, f-strings, `%`, `.format`, `.join`, names bound in the module) that forms
   `enargeia/<registered profile>` or `enargeia/` followed by a part it cannot evaluate; the
   markers `engine-cjson` and `x-digest-profiles`; a registered profile id in a module that does
   not import `engine.foundation.fund02`; and a module that imports `hashlib` (any form or alias)
   and calls `json.dumps`/`json.JSONEncoder` (any alias, also through a wrapper call such as
   `functools.partial`) with `sort_keys` not literally false. The last rule has this **reviewed
   allowlist; any new entry needs an ADR**:
   - `engine/foundation/amend01/installer.py`: `policy_digest` is an installation-evidence digest
     over the AM-02 policy manifest that backs the pinned `AM02_POLICY_DIGEST`; it is not an engine
     digest profile.
   - `engine/foundation/fund01_2/installer.py`: `MIGRATION_LOCK_KEY` (an advisory-lock key hash)
     and `InstallationEvidence.to_json` (an unhashed rendering) share a module; neither is a JSON
     digest.

   Neither module is changed and no digest is re-pinned. A test checks that each entry still
   matches the rule, so a stale entry is caught.
5. **Decisive guards (E1-04-005).** The C201Ref id bound (512 accepted, 513 refused) and the
   native-handle ref type guard (`PortNativeRef` with the right kind and id refused) have tests
   proven by removing each check.

### DATA00J0 (`engine.data.data00j0`)

6. **Exact nested-root identity (E1-07-001).** `sources.NESTED_ROOT_URIS` declares the only
   nested-root document, F2 `docs/design/F2_artifacts/P01_contract.json` `/design_schema` →
   `urn:enargeia:schema:F2:1.0.0`. `register`/`extend` refuse (`document-identity`) a nested-root
   document under any other URI, and any undeclared nested-root document until an ADR adds it to
   the table. The version suffix alone no longer suffices.
7. **A `$ref` lands on a schema (E1-07-002).** `resolve_ref`, and so `closure_problems`, refuse a
   target that is not a JSON Schema (an object or a boolean).
8. **No file `$ref` into a nested-root document (E1-07-003).** J0 resolved a relative-file
   fragment against the nested root, as DATA00F0's standards projection does (`validator.py`
   263–292, `_projected` 375–379, which maps F2's `/design_schema` onto top-level `$defs`); RFC
   3986 resolves it against the file root. Both cannot hold without changing DATA00F0's projection.
   So `resolve_ref`/`closure_problems` refuse any relative-file `$ref` whose file part names a
   nested-root document, with a problem naming the ambiguity; a body reaches F2 through its URI
   (`urn:enargeia:schema:F2:1.0.0#…`). DATA00F0's projection is unchanged; same-document `#…` refs
   keep their resolution. Proven first: no registered body (all 180 of the composed union) uses a
   file `$ref` into `P01_contract.json`, so J0 closure and DATA00F0's ref-agreement stay green.
9. **Import guard (E1-07-004).** J0's no-SEM00F test now catches every form SEM00F's own guard
   catches (`import … as`, `from engine.semantics import sem00f`, `importlib.import_module`,
   `__import__`, relative module names) with a marker-plus-AST check.
10. **Helper duplication accepted (E1-07-005).** J0 production code must not import SEM00F
    (ADR-017), so the pointer/compare helpers stay duplicated; a differential test pins their
    agreement on escapes, missing members, array indices, `-`, leading zeros and non-container
    steps.
11. **Single construction under concurrency (J0 leg of E1-02-003).** `j0_registry()` is built
    under a lock (double-checked) instead of the bare `functools.cache`; a module-private
    `_reset_for_tests()` lets a test observe a first build. REPAIR01C's `f0_registry()` lock relies
    on it.
12. **Immutability claim corrected (E1-07-009).** ADR-018 §Consequences says the registry "cannot
    be forged or altered in-process except through the checked constructors". Correct reading: it
    **cannot be altered through its public API** (`body()`, `lookup_*`, `require`,
    `resolve_ref(...).target()` return copies or frozen entries); the private `SchemaEntry._body`
    can still be mutated in-process, as the audit showed. A test documents both.

### Corrected claims

- **ADR-007 §1** ("a test enforces" one codec owner): true only from this ADR's AST guard (4).
- **ADR-007 §7** ("reproducing the 21 accepted fixture identities … C202 ArtifactRef"): the 21
  are D201 VersionRef identities. Before this repair no C202 ArtifactRef record verified as a full
  record. Reproduced now: of the 71 C202 records carrying a 64-hex `/artifact/digest`, the 66
  `/x_review_journey/artifacts` records verify against their own envelope; the 5 others are
  refused: `/schema_instance_checks/{2,3,7,8}/instance` carry the all-zero `synthetic_fixture`
  placeholder digest, and `/x_review_correction_instances/6/instance` (R1-no-self-activation,
  `expected_valid: false`) is a designed negative keeping the journey binding's digest.
- **ADR-017 §Consequences** ("A durable operator registry is SEM02A's"): SEM02A owns only an
  operator registry, not a durable schema registry. The durable schema-registry successor has no
  owner: DEFERRALS **D-REPAIR01B-1** (E1-07-006).
- **ADR-018 §Consequences**: as corrected in (12).

### Recorded deviation: two existing FUND02 test assertions changed (for coordinator confirmation)

Deliverable 2 requires `encode` to refuse a canonical token longer than 4096 characters. Two
landed assertions in `tests/engine/foundation/fund02/test_cjson.py` asserted the opposite, which
is the E1-04-002 defect itself:
- `test_numeric_token_bound_counts_the_whole_token`: `canon("[" + "9"*4096 + "]").startswith("[9.")`
  (a 4102-character canonical token);
- `test_encode_exact_python_numbers_and_booleans`: `encode(-(10**5000) - 7)` emitting a
  5008-character token.

No implementation can satisfy both those assertions and deliverable 2 with the D201 §4.2 parse
bound. Each was changed to keep its original intent and assert the repaired behaviour: the
4096-character token still **parses** exactly and its canonicalization is refused; exact Python
int encoding is asserted with `-(10**4000) - 7` (a 4008-character token) and the 5000-digit value
is asserted refused. No source vector, corpus case, fixture, pinned digest or canonical byte
changed. The ticket's "no existing assertion is weakened" and the brief's "never edit an expected
value to make a test pass" are flagged to the coordinator, who may reject this reading.

### Consumers (deliverable 15)

No consumer code changed. SEM00F (`journey.py` pre-strips the digest and still verifies; its
registry envelopes keep the whole-body subject), FUND04, DATA00J0 and DATA00F0 (including
`json_instance`) and all their tests pass unchanged.

## Consequences

- DATA00F1 can verify a full C202 record with `verify_fixture_identity` without a workaround.
- Every encode output parses again; depth refusals no longer depend on the caller's stack.
- A JSON value nested deeper than 128 containers can no longer be parsed or digested by
  engine-cjson/1. Nothing committed comes close; a future source needing more needs a new ADR.
- Body authors must reach F2 by its URI, never by a relative file path.
- Fixture-verified only: no cross-runtime, production, source or runtime evidence
  (D-FUND02-2, D-DATA00J0-1 stay OPEN).

## Alternatives considered

- **Raise the parse bound to admit canonical tokens (option b):** rejected at the Phase-4
  review; it contradicts D201 §4.2.
- **Depth bound from the interpreter (keep mapping `RecursionError`):** rejected; it is
  stack-dependent and parse and encode disagreed (parse accepted depth 5000, encode refused 600
  from 450 frames deep).
- **Higher depth bound (512/1000):** works with the iterative encoder but exceeds what recursive
  consumers (jsonschema validation in DATA00F0) can process from deep callers; 128 is >6× the
  deepest committed document.
- **Resolve file refs into F2 against the file root (RFC 3986):** needs DATA00F0's projection to
  change; out of scope (REPAIR01C) and no body uses such a ref.
- **Fold the pointer helpers into one shared module:** J0 cannot import SEM00F (ADR-016/017).

## Revisit trigger

A canonical amendment to D201 §4.2 (token or depth bounds); a second engine-cjson runtime
(D-FUND02-2); a committed document deeper than 32 levels or a source needing more than 128; a new
nested-root schema document; a new hashlib-plus-sorted-dumps module; the durable schema registry
(D-REPAIR01B-1).
