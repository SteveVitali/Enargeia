# ADR-022: DATA00F1 fixture factory — binding readings and recorded canonical defects

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F1
- **Requirement ids:** none owned
- **Spec:** ticket 114; `docs/build/planning/v09/packets/DATA00F1/companion.json` (decoded
  `roots.selections`, `roots.currentness`, `roots.old_generation_scope_boundary`),
  `A3-approved-clarification.md`, `A3-fixture-consumption-binding.json`, `closure.json`;
  the E201 `reference_resolution` clause and D201F `digest_vectors`/`codec` declarations.

## Context

The DATA00F1 packet is a 30-selection corpus over three fixture documents. Its dispatch
names each selection's source, kind, schema binding rule and digest rule but leaves the
exact mechanics to the implementer. This ADR records every reading the implementation
took, plus two canonical defects found while applying the packet's own rules — both
recorded, neither silently repaired.

## Decisions

1. **Entry kind is dispatched by selector, not by shape.** `/records/N` → record
   wrapper (`schema_ref`-bound, `body_sha256` declared-verified);
   `/registry_additions/N` → `{ref, body, codec, digest_subject}` (`contract_type`-bound,
   `ref.digest` declared-verified, `digest_subject == "body"`);
   `/correction_registry/N` → the correction body itself carrying its `artifact`
   self-identity (`artifact.kind`-bound); `/schema_examples/N/instance` → the instance
   (`artifact.kind`-bound, digest computed fresh). Shape mismatches are
   `entry-shape` problems.
2. **Correction `artifact.digest` is an identity claim, not a derivable hash.** It does
   not equal the `fixture-python-json-ascii/1` hash of the entry or of the entry minus
   `artifact` (checked all 25); it is recorded as the declared digest and is not
   recomputed.
   - *Corrected 2026-11-17 (ADR-023):* wrong subject checked. `artifact.digest` **is**
     derivable — under FUND02's `logical-artifact/1` profile (subject: the entry minus
     only `/artifact/digest`), and all 25 `correction_registry` entries verify via the
     sole-owner `verify_logical_artifact`. The factory now verifies every correction
     digest through it; a mutated body or digest fails as `body-digest`.
3. **The declared digest scheme is `fixture-python-json-ascii/1`**, i.e.
   `sha256(json.dumps(body, sort_keys=True, separators=(",", ":")))` over the
   stdlib-parsed value (`1` stays `1`, unlike FUND02's canonical `1e0`). The factory
   therefore keeps a stdlib-JSON view of the same pinned bytes *only* for digest
   verification and for the standards validator (which requires plain-JSON
   instances). Every corpus value travels as the FUND02 view (`cjson`); no second
   codec touches corpus content.
4. **Def-name binding picks the sole validating candidate.** When several registered
   defs carry a name (`DependencyManifest`: D202 and C202), the bound schema is the
   unique candidate the body validates against — D202's for `correction_registry/8`.
   Zero validating candidates binds the first candidate by URI and surfaces the
   failure (§5a). Multiple validating candidates is a `schema-ambiguous` problem.
   Kinds with no registered def (`EffectAllocationManifest`, `Coverage`,
   `ValidationReceipt`, `ResolutionView`, `Schema`) are unbound: bodies still
   materialize verbatim with computed digests and no schema claim. The D202
   `CommitGroupReceipt`/`EffectAllocationManifest` `$defs` are `$ref` ports to D201's,
   but the D202 URI is unregistered, so `schema_examples/25` binds D201's def.
5. **Recorded canonical defects (never silently fixed):**
   a. `D201-fixtures.json /registry_additions/1` (an `AssertionVersion` ref whose body
      names `contract_type: AcceptedAssertionEnvelope`) fails its named schema:
      `acceptance_group_id` and `record_digest` are required. Its sibling
      `registry_additions/0` fails identically. The corpus records the two
      `schema-validation` problems; `require_clean()` refuses. → D-DATA00F1-1.
   b. The packet's `closure.json`/companion pin stale file hashes:
      `E201-backend-fixture-state.json` `1fed11a3…` vs committed `863bd74c…`,
      `D202-fixtures.json` `97f273ef…` vs committed `203b05c6…` — while all 30
      companion-embedded bodies equal the committed entries exactly. The factory pins
      the committed bytes (the fixture contract); the stale provenance is a packet
      defect. → D-DATA00F1-2.
6. **The resolver implements the E201 `reference_resolution` order** — injected
   accepted-C202 registry, D201F `registry_additions` (ref→body), D201F
   `correction_registry` (artifact→body), D201F native validated_record rows (only
   through the exact owner native relation: `body.id` match where the ref kind is the
   row's `record_type` or the subject kind `source_record`), D202F scenario registry
   additions by id, E201 records by `(kind,id,version)` + `body_sha256` whole-body
   hash. The first exact hit wins; a same-identity different-digest claim is
   `ref-digest`; a C202 body named without its `schema_version` form is `ref-conflict`
   (the ref fails to name producer/schema); a `schema_version`-carrying ref hitting a
   non-C202 layer is `ref-form`. The corpus's reachable references resolve to a fixed
   recorded set (236 resolved / 38 problems) — including genuinely dangling artifact
   references (`G1-receipt`, `receipt-AB`, `attempt-AB-1`, `d202-lineage-1`,
   `dcore-two-scope-content`), which are fixture content, not substitute-invented
   bodies.
7. **A3 is the approved fixed binding and nothing more.** `a3_binding` verifies the
   complete immutable wrapper (`whole_body` rule, recomputed declared digest, unbound
   schema) then maps exactly the four consumed fields; `scope_vector` is excluded
   (historical fixture-scope material, `fixture-content/1` unavailable, no AB
   substitute); the five metadata fields are never consulted. The release candidate is
   canonically identical to `/records/149`'s body — A3→A4 identity continuity. The
   accepted-C202 registry is a structural parameter (`resolve_json`/`resolve_native`);
   `engine.data.data00f1` never imports `engine.semantics.sem00f`.

## Consequences

A clean materialization surfaces exactly two problems (the §5a defect). The corpus is
immutable: records expose only deep copies; the factory hands out deep copies of the
parsed documents. Static fixture validity is never eligibility, semantic validity or
runtime authority; missing imported inputs refuse (`source-missing`/`source-digest`)
and never fabricate bodies.

## Revisit trigger

- D-DATA00F1-1 closes (operator/REC.2 disposes of the `registry_additions/1` defect): re-run
  the corpus — `require_clean()` must then pass, and the two pinned `schema-validation`
  problems and their tests are re-asserted or retired.
- D-DATA00F1-2 closes (packet provenance corrected): re-pin `F1_DOCUMENTS` if the
  coordinator rules the recorded hashes authoritative for different bytes.
- A new schema def lands for a currently unbound kind (`EffectAllocationManifest`,
  `Coverage`, `ValidationReceipt`, `ResolutionView`, `Schema`, `AssertionVersion`): the
  binding table and `test_all_bindings` must be re-asserted.
- DATA00F0's composed registry changes: the sole-validating-candidate rule may pick a
  different binding (e.g. `DependencyManifest`) — re-run the full binding/resolver tables.
