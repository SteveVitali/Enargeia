# ADR-016: SEM00F populated C202 fixture library and static integrity validator

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** SEM00F
- **Requirement ids:** none owned (contributor only)
- **Spec:** ticket 111 AC1, AC2, AC-AUTH; C202-contracts.json `/x_review_journey`, `/x_journey_consistency_recipe`, `/x_digest_contract`, `/x_review_mutation_guards`; 07_semantic_agent_engine.md §R1.3 and "Narrow R1 populated-journey coherence correction"; SEM00F interface-contracts.json

## Context

Later tickets (DATA00F0 schema adapter, DATA00F1, SEM04E, SEM05, PROOF04) need the complete adopted
C202 populated journey (66 artifacts, 63 scenario-registry records) as exact, verified, immutable test
state. The source ships an executable stdlib recipe that checks it, and declares a fixture-only digest
codec that FUND02 already owns (`fixture-python-json-ascii/1`). The library must not add a second
codec, digest or typed-reference path, must not do schema validation (DATA00F0) or generic dispatch
(ADMIN01), and must never let fixture success read as runtime, source, human or production evidence.

## Decision

1. **Location and realm.** `engine/semantics/sem00f/` is a test-only library (importable by later
   tests; it owns no operation, route, writer or database object). `load_fixture(realm=...)` and
   `load_fixture_bytes(...)` refuse every realm except `synthetic-fixture` before reading anything.
   Tests live in `tests/engine/semantics/sem00f/` (the repo mirror convention; the ticket's proposed
   `tests/engine/sem00f/` and `workbench/meaning/` anchors are not used: there is no operation to mount).
   The realm is a caller-declared intent, not an environment proof (no landed environment marker
   exists); the compensating control is a test that no non-test `engine/` module imports `sem00f`.
2. **Exact source.** The committed `docs/design/engine-phase2/C202-contracts.json` bytes are pinned
   (SHA-256 `b6b6855f…9786`, the packet's `original_sha256`; FUND02's tests pin the same) and parsed
   twice: strictly by `fund02.cjson.parse` (duplicate keys, BOM, lone surrogates, non-JSON numbers
   refused) and by stdlib `json` (the view the fixture codec hashes). `typed_value_problems` requires
   the views to agree in value, type, key order, null and boolean, and refuses any non-integer number,
   so no fixture hash is computed over a rounded value. The nine C202 selections carried by the SEM00F
   packet are the declared selectors; an undeclared or missing selection is refused.
3. **Full recipe, collected.** `journey.journey_problems` re-implements every check of the original
   recipe over FUND02 (`verify_fixture_identity`, `fixture_python_json_ascii_sha256`, typed refs) and
   collects all problems with a guard code instead of stopping at the first assertion, so each guard is
   shown to fire on its own. The verbatim recipe is executed only in tests, from the pinned bytes, as a
   differential oracle: same counts on the positive fixture and rejection of every mutation it covers.
   Each row, triple, record and reference is its own check unit: a missing node or a node of the wrong
   JSON type is recorded (`missing-node`/`malformed-node`) and the walk continues; malformed input
   never raises. Claim locators are RFC 6901 through object members only (the recipe splits on `/`
   over dicts): stricter on leading/trailing slashes; array traversal refused, as in the recipe.
4. **Added static checks** (all pass on the adopted fixture): unique ids across artifacts and registry
   (the recipe's dicts silently collapse duplicates); every reference parses as exactly one FUND02 typed
   form (C202 ArtifactRef, C201 Ref with structured digest, C202 port VersionRef, registry envelope);
   C202 refs carry the target `schema_version`; one digest subject per C201 identity; port native refs,
   C201 batch refs and evidence refs resolve to their exact registered kind; journey copies equal their
   registered bodies; acceptance sidecars bind their batch, decision and store evaluation; every artifact
   keeps the synthetic evidence class and no descriptor claims runtime authority; the 12:15
   execution-use authority is not a dependency of the 12:12 manifest; instants are RFC 3339 UTC and
   compared as instants, not strings.
   Further: every inline policy binding (request, emission envelope, each proposal, each sidecar,
   each observation) equals exactly one registered PolicyBinding body; the journey keeps its synthetic
   evidence class, `integrated_J01` "unpassed" and the `synthetic_contract_fixture` activation
   environment; proposals, supports, events, sidecars (one per batch) and receipts (all registered) are
   non-empty; the emission envelope binds the request; request observations equal its batches'
   observations and the processed + withheld count; proposal subjects are bound native subjects;
   inference and production times lie inside the binding validity; request and activation name one
   manifest; the mapping-only remap keeps the original observation, batch and capture time.
5. **Handles.** `FixtureRegistry` looks bodies up only by complete identity (kind, id, version, digest,
   plus `schema_version` for a C202 ArtifactRef; a C201 Ref binds through its digest hex); there is no
   id-only or kind/id-only lookup. Bodies are returned as deep copies. Each artifact records its schema
   source (`C202-contracts.json#/$defs/<schema_def>`), schema-validation owner DATA00F0 and the semantic
   body owner from the interface audit; registry bodies have no declared schema source and record none.
   Constraints are never interpreted here.
   Lookups accept the C202 ArtifactRef form of every body (its own artifact or registry envelope
   carries kind/id/version/schema_version/digest) and otherwise only a form the journey itself uses
   for that identity (port VersionRef, or C201 Ref with the same digest subject); the registry is built
   only after `validate_journey` passes.
   A check unit records an unexpected TypeError/AttributeError/KeyError/IndexError/ValueError as
   `malformed-node` (fail closed); a library bug on valid input still fails the positive tests.
   Not checked statically (beyond the recipe and not identity-bearing): proposal-internal effect
   fields, event names, request mode and native-subject-binding internals; their semantics stay with
   DATA00F0/SEM05 (D-SEM00F-2).
6. **C201 reconstruction.** `c201_native_preservation_profile(ref)` builds `{ref, **body}` from the
   caller's exact C201 wrapper ref (taken from the journey) and the registered body; no digest subject
   or other value is invented.
   The C201 wrapper must be a form the journey itself uses for that identity (same digest subject).

## Consequences

- Consumers get one verified load path and exact typed handles; any byte change to the adopted file
  stops every consumer until a canonical amendment re-pins it (never a silent fix).
- Static integrity only: passing grants no runtime eligibility, source use, human truth or production
  activation. The R1 mutation guards (`/x_review_mutation_guards`) are exercised here only as static
  proxies; their runtime enforcement stays with SEM04E/SEM05 and actual proof with PROOF04.
- No database objects, grants or types are added (F-013 not triggered).

## Alternatives considered

- Executing the recipe text in the library: rejected; it would be a second digest serializer outside
  FUND02 and stops at the first failure.
- Stopping at the recipe: rejected; it cannot see duplicate ids, typed-form errors or kind mismatches.
- Validating registry F1/F2 bodies with FUND04's schema validator: rejected here as schema validation
  (DATA00F0's adapter); the FUND04 seam is used only to show fixture permits never seal into an
  executable binding.

## Revisit trigger

A canonical amendment changes C202-contracts.json bytes or the declared fixture codec; DATA00F0 or SEM05
needs a handle the registry does not expose; or a second runtime must reproduce these fixture digests
(D-FUND02-2).
