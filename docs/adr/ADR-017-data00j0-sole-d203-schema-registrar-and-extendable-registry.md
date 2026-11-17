# ADR-017: DATA00J0 sole D203 schema registrar and the extendable in-process schema registry

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00J0
- **Requirement ids:** none owned (fixture/schema producer contribution to D203/PROOF04)
- **Spec:** ticket 112 Goal, Deliverables, Acceptance 1–4 and its "Amended 2026-11-17" root clarification; manifest Plan extensions 2026-11-17 (DATA00J0/DATA00F0 shared schema registration); packet `docs/build/planning/v09/packets/DATA00J0/` (companion.json `roots.selections`, `producer_interface`; owning-sections.md); C201/C202/D201 contracts `$defs`; F2 `P01_contract.json /design_schema`; D201 `x-imports`

## Context

DATA00J0 must register 114 exact schema selections (C202 68, C201 27, D201 13, F2 6) once, under
their unchanged original URI, version and digest, validate their complete shape and `$ref` closure,
and expose a read-only lookup by (URI, selector) and (file, selector) "stored through FUND02's
registry storage", which DATA00F0 extends with its own 66 selections without changing or
re-registering J0 entries.

What exists: FUND02 (`engine.foundation.fund02`) is a library of codecs, digest profiles and typed
refs only. It has **no registry storage**. The two database catalogs (`j1_contract.schema_catalog`,
`g2_contract.schema_catalog`) are record-type catalogs for stored `validated_record` rows: each row
is a record type with a closed `semantic_owner` CHECK (F1..F6, plus the D201 delta) and an
`identity_shape`; they are byte-pinned canonical SQL and part of pinned definition digests. They are
not a general schema store, and none of the 114 bodies is a stored record type here. SEM00F is a
test-only library that production modules must not import (ADR-016).

## Decision

1. **Storage: an immutable in-process registry built on FUND02.** `engine/data/data00j0/` is a
   library. `SchemaRegistry` holds ordered `SchemaEntry` values whose bodies are the exact FUND02
   views (`cjson.parse` of the committed bytes; numbers are `JsonNumber`) of the SHA-256-pinned
   original files. No database object, grant, codec, digest profile or loader of another owner's
   selection is added, so F-013 is not triggered. This is the single registry; FUND02 remains the
   sole codec owner. The clarification's "FUND02's registry storage" is read as "storage built on
   FUND02's codec", since no such FUND02 storage exists (reported as a finding).
2. **Original identity per document** (`sources.py`):
   - URI = the document `$id` for C201 (`urn:enargeia:phase2:c201:candidate:1`), C202
     (`urn:enargeia:design:phase2:C202:contracts:1`) and D201 (`urn:enargeia:phase2:D201:contracts:1`),
     equal to FUND02's `*_SCHEMA_ID`. The F2 file has no `$id`; its URI `urn:enargeia:schema:F2:1.0.0`
     with schema root `/design_schema` is the binding the D201 `x-imports` entry, the J1 catalog rows
     and FUND04 (`fund04.schemas.F2_URI`) already use. An entry URI is `<document URI>#<fragment>`,
     the fragment being the selector relative to the schema root (F2: `/design_schema/$defs/X` →
     `#/$defs/X`, exactly the J1 catalog `schema_uri`).
   - Version = the version token the identity carries: `1` for the three phase-2 documents (the
     `$id` suffix; C202 ArtifactRefs in the populated journey also carry `schema_version` "1"), and
     `1.0.0` for F2 (URI suffix and `contract_version` `F2/1.0.0`). Checked against the bytes at load.
   - Digest = SHA-256 of the committed file bytes, the catalogs' `artifact_sha256` convention. The
     planning `effective_sha256` for C202 (`6ae3e371…`, a re-serialization; F-021) is not used.
3. **Registration rules** (`registry.py`): all-or-nothing; refuses changed bytes under a pinned
   digest, a strict-parse failure, a mismatched `$id`/root/version, a selector outside the schema
   root or naming no node, a body whose stdlib view is not value-for-value equal to the exact view, a
   selection already registered (by file+selector or by URI, even with an equal body), a document
   path/URI already registered with another identity, a repeated registrar, an expected body that
   differs, any body failing the complete 2020-12 shape check (`shape.py`: unknown keywords and
   base-changing/meta-schema keywords such as `$id`, `$anchor`, `$dynamicRef`, `$vocabulary` inside
   a body are refused), and any `$ref` in the resulting union that does not resolve (an unavailable
   imported body blocks the whole registration).
4. **Offline `$ref` resolution**: `#fragment` in the same document; a relative file path resolved
   against the referencing document's repository directory (`C201-contracts.json#/$defs/Digest`
   from C202), since a URN base gives RFC 3986 no hierarchical path; an absolute URI only when it is
   a registered document URI (`urn:enargeia:schema:F2:1.0.0#/$defs/PolicyBinding` from D201).
   Nothing is fetched. A pointer below a registered entry resolves into that entry's body.
5. **Interface for DATA00F0** (module `engine.data.data00j0`):
   - `j0_registry() -> SchemaRegistry` (cached; registrar `DATA00J0`, the 114 entries in companion order);
   - `SchemaRegistry.lookup_uri(uri, selector=None)` (full `doc#/$defs/X`, or document URI plus
     fragment), `lookup_file(path, selector)` (file pointer), `require(uri, selector, *, version,
     digest)`, `document(path=|uri=)`, `entries(registrar=None)`, `inventory()`, `registrars`;
   - `SchemaEntry`: `uri`, `path`, `selector`, `fragment`, `version`, `digest`, `registrar`,
     `body()` (fresh exact copy), `refs()`, `problems_against(plain)` (order/type/null-sensitive);
   - `SchemaRegistry.resolve_ref(entry, ref) -> ResolvedRef(entry, pointer)`, `closure_problems()`;
   - `SchemaRegistry.extend(registrar, [Selection(document, selector) | Selection.expecting(document,
     selector, body)], root=, sources=) -> SchemaRegistry` (a new registry; J0 entries are the same
     objects, unchanged); `register(...)` for an independent registry; `SchemaDocument` for a new
     document such as D202; `selection_problems(registry, expected, registrar=)`, the complete
     ordered inventory oracle.
   DATA00F0 calls `j0_registry().extend("DATA00F0", ...)` for its 66 and exposes the composed
   registry and validator; it never registers the 110 shared selections again.
6. **Own pointer/compare helpers.** `pointer.py` carries RFC 6901 resolution and the typed value
   comparison (the same semantics as SEM00F's test-only helpers, which production code must not
   import). Neither is a codec.

## Consequences

- One registry, exact bodies, original identities; DATA00F0 and later consumers resolve `$ref`
  over one union with no second copy. FUND04's vendored F2 definitions and the installed catalog rows
  are tested to agree with it.
- The registry is static: no instance validation (DATA00F0's composed validator), no runtime
  eligibility, source/human truth or current authorization. The D203 journey's runtime oracles
  (native join/grain/clock, current head/control/policy refusals, forbidden effects) stay with
  DATA00J1/J2/J3 and PROOF04 through the original handlers; J0 executes their schema-layer analogues.
- In-process only: every process rebuilds it from the committed files (cheap, deterministic). A
  durable operator registry is SEM02A's ("sole actual operator registry/semantic owner").
- The F2 URI binding and the version readings are this ticket's readings of the sources (2, above).

## Alternatives considered

- **Rows in `g2_contract`/`j1_contract.schema_catalog`**: rejected. They are record-type catalogs with
  closed owner CHECKs inside pinned canonical SQL; adding 114 non-record definitions changes canonical
  semantics and pinned digests without an amendment.
- **A new database table** (with F-013 revocations): rejected. Nothing in the contract needs durable or
  cross-process storage, and the companion makes FUND02 the storage authority, not a new schema.
- **A vendored JSON copy of the bodies** (FUND04 style): rejected. Reading the pinned original bytes
  removes a second copy that could drift; the companion bodies are checked in tests instead.
- **Reusing SEM00F's pointer helpers**: not allowed (test-only library, ADR-016).
- **Registering the 110 shared selections again in DATA00F0**: forbidden by the root clarification.

## Revisit trigger

- FUND02 or a later ticket adds actual registry storage, or SEM02A lands the durable operator
  registry: move these entries there with the same identities.
- A canonical amendment gives F2 an `$id` or states schema versions differently from (2).
- A consumer needs `$ref` forms beyond (4) (for example `$anchor` or `$dynamicRef`).
