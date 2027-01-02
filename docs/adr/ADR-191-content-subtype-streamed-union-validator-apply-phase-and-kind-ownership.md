# ADR-191: The content subtype: the streamed content union validator, the kernel's apply phase, phase integrity and artifact-kind ownership

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA02C (136), branch `data02c-work` from the dispatch commit 0d298231
- **Requirement ids:** contributor only (original slice DATA02; consumer-only REQ-P2-ARCH-0001,
  REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); no sole requirement ownership
- **Spec:** canonical v0.9 §11.1, §11.3, §11.4; D202 §4.3, §4.5, §4.6, §7.4; D202
  `x_required_semantic_checks` 0, 5, 6, 9, 15, 16; D201 `x-semantic-rules` 14, 18, 26, 27, 30;
  D202-fixtures `oracle_rules` and schema examples 10, 11, 13, 15, 16, 22, 23, 28; ADR-162..165,
  ADR-166..168
- **Inputs:** the DATA02C packet (companion, owning sections, requirements-owner; schema.sql is empty),
  the coordinator dispatch note of 2026-12-25T07:14:07Z and the DEFERRALS rows it names.

## Context

The canonical-commit kernel (DATA02A) accepts a change only through an installed subtype validator, and
the only one installed so far is the native handle owner's (DATA02B). DATA02C owns the content subtype:
the sole complete streamed content, allocation, key and reference union validator for D202
`ContentManifest` (inline or partitioned), with exact content and partition inspection, where a missing
semantic handler prevents acceptance and structural validity never substitutes for a registered
semantic validator. It is also the named trigger of kernel rows D-DATA02B-1 (a post-assignment phase on
the generic route), D-DATA02A-12 (a phase that issues transaction-control SQL), D-DATA02B-9 (artifact-kind
ownership) and of D-DATA00F1-2 (schema validity of `EffectAllocationManifest`).

## Decision

1. **Package and layer.** `engine.canonical_content` (layer `canonical_content -> canonical_commits,
   execution, schemas, codec`; library only, Django-free, no grant): `categories` (the six D202 content
   categories and their exact allocation keys, `engine.canonical_commits.allocation_key` of
   `[category, identity]`: assertion `effect_id`; plans and support `[kind, id, version]` of their
   `artifact`; reset obligations `[kind, id, version]`; closures the complete `LogicalRef`), `documents`,
   `union`, `handlers`, `validator`, `staging`, `inspection`. The layer is added to the dependency-rules
   table, the module map and the Django-free import list.

2. **Schema validity by composition (closes D-DATA00F1-2).** The production registry stays at its 180
   entries. `ContentManifest` and `DependencyManifest` are validated by the one validator over their
   registered D202 definitions. D202 `PartitionContent` lists exactly the members, bounds and constants of
   the registered `InlineContentManifest` except `contract_type` (`PartitionContent`) and an added
   non-empty `partition_id`, so `decode_partition` checks those two members and has the one validator judge
   the rest as that inline manifest. D201 `EffectAllocationManifest` and `AllocationPartition` are decoded
   by their closed member sets, constants and counts, with every identifier and reference judged by the one
   validator over the registered D201 `/$defs/Id` and `/$defs/VersionRef`. Tests compare every decoder with
   the independent oracle (the one validator over a registry extended with the original four definitions)
   on the fixtures, including D201 `correction_registry/2` and `/18`, and on member-by-member mutants; no
   disagreement. The kernel's own closed reading of the stored allocation (ADR-164 §4) is unchanged.

3. **The kernel's apply phase and phase integrity (D-DATA02B-1 kernel half, D-DATA02A-12 probes).** An
   installed validator may define `apply(conn, change, acceptance)`; TX-A calls it after its own writes and
   before the caller's `then`, inside the same savepoint, on the generic route too (a fresh acceptance
   only; a replay returns before validation). Neither phase may issue transaction-control SQL. After them,
   whether they returned or raised, `accept_change` checks that the caller's transaction is still the one it
   started in (`pg_current_xact_id()` taken at the start of its savepoint; an idle connection or another
   transaction id) and otherwise raises `CommitOutcomeUnknown` (a phase that committed may have committed
   the group: reconcile by resubmitting the same proposal), and that the group row is still present (else
   `subtype_phase_escaped`, unavailable: a phase rolled back to the kernel's savepoint and returned). An
   aborted transaction is the same transaction (a plain error), and a lost connection ended nothing it could
   commit. The native owner still runs through `then` and still refuses the generic route
   (`native_registration_owner_required`); moving it onto `apply` is its owner's change (D-DATA02B-1 stays
   PARTIAL). The remaining kernel test items X01, X02, X04, X06, X08 and X10 of D-DATA02A-12 are not done
   here (that row stays PARTIAL).

4. **The streamed union and its bounds.** `assemble(manifest, resolve, limits)` verifies, in this order:
   the schema-valid manifest declares itself complete; declared bounds (partition count, declared bytes,
   declared items) before any partition is resolved; then each partition in list order (ordinal, exact resolution, shape,
   identity, `logical-artifact/1` digest of the body, `byte_count` equal to its engine-cjson/1 bytes, the
   manifest's base snapshot and dependency manifest, complete, non-empty, per-kind counts equal to its body,
   first and last key equal to its least and greatest key, ascending non-overlapping ranges in byte order,
   pinned once; its actual bytes and counts must equal the declared ones, so no running total is
   needed), an inline manifest's item count, `partition_count`, `total_counts` equal to the verified sums
   (example 13) and key uniqueness across the whole union whatever the ranges say. `ContentLimits` defaults:
   1,024 partitions, 64 MiB of partition bodies, 1 MiB per partition (the artifact body bound) and 100,000
   items; an overflow is `content_deferred_oversize` (unavailable), never a first-N acceptance. Charging
   this work to the original root's finite budget is not done (D-DATA02C-1).

5. **Artifact-kind ownership (closes D-DATA02B-9) and staging.** `engine.canonical_commits.artifacts`
   gains `ARTIFACT_KIND_PRODUCERS`: `CanonicalChangeEffect`, `ChangeAttempt` and `CommitGroupReceipt` are
   `canonical commits`', `NativeHandleAttachment` is `native handles`', and `ContentManifest` and
   `PartitionContent` are `canonical content`'s. `store_artifact` refuses a reserved kind from any other
   producer (`artifact_kind_owned`, forbidden) before writing, and takes `schema=` (default D201; another
   registered document's revision must be registered with its pinned digest). `stage_content` is the one
   path that registers a content body: inside the caller's transaction, under the staging job's
   `require_effect_authority` in exactly the staging scope, a decoded sealed body stored once under the D202
   schema revision with the content producer's provenance (a held identity is `content_identity_held`).
   Staging is never acceptance; it writes no `g2_contract.staging_bundle` (that F5-path recovery,
   D-FUND06-4, has no producer here).

6. **The validator.** `ContentValidator(validator_ref, handlers, limits=None)` declares manifest kind
   `ContentManifest`, operations `initial_accept`, `append`, `correction`, `retraction`, `resolution` and
   required acts `derive`, `store`, and is installed with `install_validator` (one current revision per
   identity; content operations are not reserved). Order: manifest retained inline (`content_unavailable`);
   the union over the kernel's exact resolution in the change's readable scopes; the manifest's own identity
   (`content_identity`); base snapshot exactly the input vector (`content_base_stale`, stale); dependency
   manifest exactly the effect's lineage manifest (`content_dependency`), schema-valid and complete
   (`dependency_incomplete`); every partition in an owning scope (`partition_scope`); the registered
   handlers; the stored allocation bijective with the union and each key owned by the registered owner
   (`allocation_duplicate`, `allocation_unallocated`, `allocation_extra`, `allocation_owner_mismatch`, the
   last refusing the whole group as example 28). It moves each expected `scope_manifest` head of an owning
   scope to the codec's canonical `[id, version]` text of the manifest (at most 512 octets), plus the
   handlers' own head changes. Its `apply` binds each verified partition to the real commit of the owning
   scope it is stored in (`engine_p2.accepted_artifact`).

7. **Registered semantic handlers.** `ContentHandlers` holds one `ContentHandler` per D202 category
   (immutable; a second for a category is refused). A category with items and no handler refuses the
   change (`semantic_handler_missing`, unavailable) before any handler runs; a handler of another category
   never stands in. A handler judges all items of its category with the complete union in view and returns
   a `Judgement`: exactly its items' keys, each owned by an owning scope (`semantic_handler_result`), and its
   head changes. Ownership comes from the registered handler, never from a subject name. No handler is
   registered in the shipped runtime (D-DATA02C-2), so every content change stays refused.

8. **Inspection.** `inspect_content(conn, ref, *, tenant_id)` answers an accepted manifest of a group all
   of whose member jobs are the tenant's (else `None`), re-verifying the union now over the bodies retained
   in the group's member scopes, with each partition's commit; `inspect_staged(conn, ref, *, scopes)` is for
   the trusted stager holding those scopes. `schema_valid` and `structural` describe bodies only; `semantic`
   is always `not_judged`. No route serves it and no panel is added (6 compressed bytes are left, F-054):
   the operational content inspection and the dedicated views are routed to DATA02E (D-DATA02C-3).

## Consequences

- The generic `e201_canonical_commit` route can accept a content change once an owner installs the
  validator with registered handlers and a connected current-use gate; nothing is installed or connected
  in the shipped runtime.
- `store_artifact` callers that stored a reserved kind under another producer now fail; none existed (the
  test fixtures stage content through raw installation-owner SQL, recorded as `fixture staging`).
- Synthetic fixture success here is no source, runtime, human, cost or public evidence; assertion meaning,
  evidence sufficiency, membership proof and current eligibility remain the registered handlers' and
  SEM04E's.

## Alternatives considered

- Registering D201 `EffectAllocationManifest`/`AllocationPartition` and D202 `PartitionContent` in the
  production registry: rejected here, since it changes the pinned 180-entry inventory owned by the schema
  owners; the composition gives the same verdict as the original definitions on every tested body and mutant.
- Keeping the content phase in `then` (as the native owner does): rejected, because the generic route could
  then accept a partitioned manifest without its partition bindings.
- Preventing transaction-control SQL in a phase (a statement filter or a wrapped connection): rejected for
  now. psycopg exposes no such hook, and detection with an exact unknown outcome keeps the kernel's
  reconciliation rule.
- Running item and byte totals while streaming: dropped, because they are unreachable once the declared
  totals are bounded before any read and each partition must equal its declared bytes and counts.

## Revisit trigger

D-DATA02C-2 (the first real semantic handler or a runtime installation), D-DATA02C-1 (root charging),
D-DATA02B-1's native half, or a schema-owner decision to register the four original definitions.
