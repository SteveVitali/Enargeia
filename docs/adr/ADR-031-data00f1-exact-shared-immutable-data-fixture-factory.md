# ADR-031: DATA00F1 exact shared immutable data fixture factory

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** DATA00F1
- **Requirement ids:** none owned (the DATA00F1 `requirements-owner.json` lists none)
- **Spec:** ticket 114 (with its 2026-11-18 B27 seam note); `packets/DATA00F1/companion.json`,
  `owning-sections.md`, `A3-approved-clarification.md`, `A3-fixture-consumption-binding.json`

## Context

DATA00F1 owns exact static schema use, body materialization, reference and hash conformance of
the 30 records its companion selects (12 E201 `/records` wrappers, 11 D201
`/correction_registry` entries, 6 D201 `/registry_additions` rows and 1 D202 schema example),
and supplies the approved A3 fixed binding of `E201-backend-fixture-state.json#/records/150`.
It must consume the landed sole owners: FUND02 (codec, `verify_fixture_identity` under the
repaired C202 logical subject, `verify_logical_artifact`), DATA00F0 (`f0_registry`,
`f0_validator`, `json_instance`) and SEM00F's `load_fixture` (passed in; production code never
imports SEM00F). The sources state the identity, schema and resolution rules only in part, so
several readings had to be decided.

## Decision

1. **Package.** `engine.data.data00f1` (`sources`, `corpus`, `resolution`, `factory`, `a3`).
   `build_corpus(fixture)` returns an immutable `FixtureCorpus` whose `passed` requires no problem
   and validation by exactly `f0_validator()` (a caller validator is used, recorded, never passes,
   as ADR-030 did for the adapter). It imports neither SEM00F nor DATA00J0 (AGENTS.md: DATA00F0
   is the interface), so it carries its own small RFC 6901 resolver and typed comparison (no
   codec). No `json.dumps` in the package; every digest goes through FUND02.
2. **Sources are the committed bytes.** Four documents are pinned by the SHA-256 of their
   committed bytes (effective-index `original_sha256`). The A3 binding names E201 by its O203
   effective hash `1fed11a3…`: the committed bytes with seven documentary import-path
   substitutions, none under `/records`; a test reproduces that hash (the F-021 pattern).
3. **Identity per record (owner rule, FUND02 only).** E201 wrapper: `body_sha256` =
   fixture-codec hash of `/body` (`verify_fixture_identity` with a VersionRef of the wrapper
   identity: the whole-body subject; E201 `codec`, `digest_rule: whole_body`). D201 registry
   addition: `verify_fixture_identity(ref, body)` with the declared codec and subject checked.
   D201 artifact body (correction registry, D202 schema example 25): `verify_logical_artifact`.
   Six wrappers' inner D201 `/artifact` is verified the same way. RepairPlan
   `repair-plan-control` (records/174) carries an inner digest that is the fixture-codec hash of
   its body *without* the artifact member: no registered FUND02 subject reproduces it, so it is
   recorded, not verified, and no local rule is added (D-DATA00F1-3).
4. **Schema only where the source declares it**, always through `f0_validator` at the pinned
   document version and digest: an E201 `schema_ref` (11); a schema example's `definition` (D202
   example 25 → the D202 alias `{$ref: D201 CommitGroupReceipt}`, validated at its target); the
   body's own declared type naming a `$defs` entry of its contract (correction registry 6 and 10,
   which also equal D201 schema examples with that definition; correction registry 8 by
   `contract_type` and D201-fixtures' declared D202 DependencyManifest import). 15 records are
   validated. Not validated, with the reason recorded: Coverage/ValidationReceipt (no such `$defs`
   anywhere), the historical registry additions (pre-correction fixture-scope:1 bodies;
   registry addition 1 is rejected by the current AcceptedAssertionEnvelope, which a test shows),
   records/150 (`schema_ref` null; DATA03B's generation validator) and correction registry 2/18
   (declared EffectAllocationManifest, which DATA00F0 did not register: D-DATA00F1-2; never
   substituted, never registered here, since one registry and one validator are mandated).
5. **References.** Every `{kind,id,version,digest}` (+`schema_version`) occurrence is resolved
   in the declared order: C202 (SEM00F `registry.resolve`, then `verify_fixture_identity` on the
   record's own C202 identity, full record), D201 registry additions, D201 correction registry,
   E201 records by whole-body hash, and — **MET-DIFFERENTLY** — an E201 wrapper body's own D201
   `/artifact` identity, verified by the wrapper's whole-body digest and then
   `verify_logical_artifact`. The E201 records name each other this way (RepairRun →
   RepairTransition, delivery receipt → E-D2); "E201 fixture-state refs resolve only against
   records whole_body hashes" is read as governing references to a wrapper's own identity. Native
   unversioned refs and the D202 scenario additions hold no versioned body. Unresolved means no
   exact body; conflict means a body under that identity that does not verify or bodies that
   differ. Of 193 occurrences, 167 resolve; the 26 others are pinned with their reason in
   `EXPECTED_UNRESOLVED` (a frozen oracle: 3 all-zero schema placeholders, 17 AssertionVersion
   refs by envelope `record_digest`, 4 C202 artifacts named in a VersionRef form SEM00F refuses,
   2 RepairPlan refs that cannot verify per §3). Any other unresolved or conflicting reference,
   or a pinned one changing status, is a problem. Owed: D-DATA00F1-1.
6. **A3.** `prepare_a3_inputs(corpus)` takes no selector, phase or scope. It reads the pinned
   binding (other bytes refused; target, operation, four consumed selectors and historical field
   re-checked), verifies the wrapper against the binding's whole-body digest before mapping,
   maps the four fields, checks the binding's static candidate identities and its three exact
   candidate equalities, and resolves the complete transitive current closure (71 occurrences,
   all resolved; receipts → correction registry 13–16, vector proof correction registry 10).
   `resolve_historical_scope_vector` always raises `A3HistoricalUnavailable` naming the missing
   `ContentManifest fixture-content/1`; a test shows the old manifest's closure reaches exactly
   that unresolved body. The validator-boundary negatives are DATA03B's (D-DATA00F1-4).

## Consequences

- Consumers (DATA02*/DATA03*/DATA04*/DATA05*/DATA06D/DATA08/RES*) take exact bodies from one
  factory with verified identities; a pass is static conformance only, never eligibility,
  authority, truth, approval or handler success.
- The B27 seam is shown: every C202 body the factory resolves verifies through
  `verify_fixture_identity` and not under its whole record; over the three seam files, all
  C202-envelope records but five E201 C6 successor copies (eval-run-2, promotion-2,
  activation-2) verify under the logical subject and none under the whole body (finding for the
  coordinator).
- New deferrals D-DATA00F1-1..4.

## Alternatives

- Assigning schemas by kind-name matching everywhere: rejected (registry addition 1 shows a
  historical body is not the current shape).
- Extending `f0_registry` with EffectAllocationManifest under a DATA00F1 registrar: rejected (a
  second registry/validator instance).
- Treating every unresolved reference as a corpus failure: rejected (the committed corpus holds
  designed placeholders); a pinned oracle keeps each one visible and decisive.
- Strict "whole_body only" for E201: rejected (the E201 records' own repair/delivery references
  would not resolve); recorded as MET-DIFFERENTLY for the coordinator.

## Revisit trigger

D-DATA00F1-1..4 closing; an operator reading of the E201 resolution rule (§5); DATA00F0 adding
EffectAllocationManifest; any change to the pinned sources or the A3 binding.
