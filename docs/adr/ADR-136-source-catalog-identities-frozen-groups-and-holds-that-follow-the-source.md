# ADR-136: Source catalog identities, frozen source groups and holds that follow the source

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01A (122)
- **Requirement ids:** REQ-P2-DISC-0001 (engineered and fixture-verified layers only; its runtime,
  source, native, human and autonomy legs stay at their gates, D-DISC01A-2)
- **Spec:** docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md (AC1, AC2,
  AC-AUTH, the 2026-11-17 D-REPAIR01A-2 amendment); packet `docs/build/planning/v09/packets/DISC01A/`
  (06_discovery_acquisition.md §§3, 4, 5; C201 `CatalogObject`, `SourceGroup`, `NativeIdentity`,
  `Ref`, `Digest`, I02, I11)

## Context

C201 §4 makes catalog identity a normative design decision: publishers, publishing systems,
catalogs, catalog entries, datasets, distributions and data services keep stable internal
identities that are never derived from display names, private URLs or unsalted content digests;
equal titles, URLs or bytes never collapse two records (I02). A `SourceGroup` is a versioned
control selection with explicit member versions; it freezes a membership manifest and never
creates a union grant or an atomic multi-source snapshot (I11). REPAIR01A left D-REPAIR01A-2 here:
a FUND04 hold binds every version of a resource id, but a source recorded again under a new id
escaped it, because deciding that two resource records are the same source is catalog identity.

The C201 catalog definitions are not in the one schema registry (DATA00J0/DATA00F0 registered 180
selections and their inventory is a pinned oracle). FUND05 (ADR-122) set the precedent of a
closed domain decoder, checked in tests against the one validator as an independent oracle.

## Decision

1. **Package.** `engine.source_catalog` (layer `source_catalog -> codec`; added to the
   dependency-rules table, the module map and architecture.md) owns the C201 catalog vocabulary,
   the closed decoders, the identities and `SourceCatalog`. Named by responsibility
   (`source_catalog`, not `catalog`, which is the workbench's capability catalog).
2. **Closed decoders, schema oracle in tests.** `decode_catalog_object` and `decode_source_group`
   accept exactly the C201 definitions (closed objects at every depth, types, enums, the digest
   pattern, `Id` length 1..512, `Time` any string since `format` is an annotation, and
   `authority_union: const false`). Tests re-derive every member set and enum from the pinned
   C201 file and run every single mutation of valid documents through both the decoder and the
   one `SchemaValidator` over `schema_registry().extend(...)` with `CatalogObject`,
   `NativeIdentity` and `SourceGroup`; they must agree. The production registry is not
   extended (its 180-entry inventory is a pinned oracle of two other packets).
3. **Identities.** The catalog assigns an opaque random identifier per record (`catalog-object-…`,
   `source-group-…`). A version's digest is the sole codec's `logical-artifact/1` over
   `{artifact: {kind, id, version}, schema_uri, document-without-ref}`; its C201 `Ref` names it
   with digest subject `selected_projection`. A group's `membership_digest` is `logical-artifact/1`
   over `{artifact: {kind: SourceGroupMembership, id}, members}` with subject `manifest`, so equal
   memberships of one group have equal digests whenever frozen. A record kind is the C201 `Ref`
   `kind` (the object kind, or `source_group`).
4. **Server-owned members.** The envelope's `id`, `schema_version`, `recorded_at` and
   `producer_id`, the `ref`, and a group's `resolved_at`, `membership_digest` and
   `authority_union` are recomputed by the server (a submitted value is a proposal). Because a
   catalog record is read across tenants, `producer_id` is a stable keyed pseudonym of the
   principal under the catalog's own process-local secret (`producer-<hex>`), never the principal
   identifier. The client's `retention_ref` and `input_refs`, names, native identities and
   evidence refs are kept as submitted: they are reference-only and unverified here (their
   owners are later tickets); the workbench form requires the operator to enter the exact
   retention class reference and never fills one in.
5. **Object lifecycle here.** A new object starts `discovered`/`unknown`; a revision names the
   exact head in `expected_prior_ref` (else 409) and keeps kind, readiness and health (readiness
   transitions are the admission owner's, DISC01B; health is an operations observation); a
   retirement takes the exact head and at least one basis reference and appends the `retired`
   version. Parents must be exact recorded versions of a catalog object kind (never a group) and a
   revision may not make an object its own ancestor (`parent_cycle`). Reads return immutable
   snapshots (`RecordState` with tuples; documents read through deep copies), so no caller can
   change stored state. Nothing is ever edited or deleted.
6. **Groups.** Members must be exact current versions of a resolvable kind: the seven object kinds
   are resolved by the catalog; any other kind (an acquisition stream, DISC03A) is refused until
   its owner calls `register_member_kind`. A selection expression is refused (filters are not
   evaluated here). Every group version is a frozen manifest; `resolve` (`c201_ui04_7`) freezes
   the same members again with each member's eligibility now (`current`, `superseded`, `retired`,
   `absent`), never upgrading, dropping or adding a member. A group's revision names its head by
   its `ref` (the C201 `SourceGroup` has no `expected_prior_ref`). Nothing a group does reaches the
   policy registry.
7. **Holds follow the source (D-REPAIR01A-2).** `PolicyRegistry.record_source_identity(resource_id,
   source_id, actor, now)` records, in the sole policy registry, that a resource id is a
   recording of a source. A resource id may be recorded as several sources: they are joined,
   never split, and `PolicySnapshot.same_source` returns the connected component of resources
   and sources (so a resource first recorded as a wrong source X and later as Y is still bound by
   a hold on any recording of Y: a wrong record can only over-restrict, never let a hold
   escape). The evaluator asks each hold with that component (`SourceHold.blocks(...,
   identities)`). It only restricts, so any appointed worker may record it (`QUARANTINE_ROLES`,
   like a hold); the same pair twice is refused; nothing is ever removed; it advances the epoch.
   `SourceCatalog.bind_source` is the catalog's call: it refuses an absent object or a group and
   records `catalog-source:<realm>:<object id>`. No second hold or binding store exists. The
   identity is in-process like holds (`UNSTORED_WRITES`). Its first production caller is the
   admission owner (D-DISC01A-6), so D-REPAIR01A-2 is met at the engineered/fixture layer only.
8. **In process.** `SourceCatalog` is in-process, per realm, tenantless (catalog records describe
   shared institutional sources), under one lock (D-DISC01A-1 owes the durable store).

## Consequences

- Equal names, URLs, native identifiers and bytes never merge records; a hold on R1 blocks a
  catalog-identical R1′ recorded under a new id (`test_hold_source_identity.py`).
- Readiness and health cannot be set through UI01 revisions; until DISC01B every object reads
  `discovered`. Acquisition streams cannot be group members until DISC03A registers a resolver.
- A wrong `bind_source` over-restricts (joins two sources) and cannot be undone here;
  correcting it needs a later owner decision (D-DISC01A-4).

## Alternatives considered

- *Register the C201 catalog selections in the production schema registry*: rejected for this
  ticket: it changes the pinned 180-entry inventory oracles of DATA00J0/DATA00F0 (and D-REPAIR01B-1
  owns the durable registry gap). The decoder plus the differential oracle keeps the one validator
  authoritative for meaning.
- *A catalog-side hold or binding store*: rejected (the contract forbids a second hold store).
- *Resolve-members as a separate manifest record*: rejected; no C201/E201 schema exists for it,
  and a group version already is the frozen manifest the design describes.

## Revisit trigger

The durable catalog store lands (D-DISC01A-1), DISC01B owns readiness transitions, DISC03A
registers stream members, a schema-registry decision admits the C201 catalog selections, or the
operator rules on correcting a wrong source identity (D-DISC01A-4).
