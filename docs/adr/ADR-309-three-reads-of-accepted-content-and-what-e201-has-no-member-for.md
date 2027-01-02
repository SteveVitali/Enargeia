# ADR-309: Three reads of accepted content, their names, pages and view, and what E201 has no member for

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA02E
- **Requirement ids:** none of its own; consumes REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010
- **Spec:** E201 `e201_commit_content`, `e201_content_partition`, `e201_artifact_content`, `ContentInspection`, `ArtifactContentPage`; `docs/design/engine-phase2/10_admin_api.md` (correction inspector); ADR-308; ADR-102, ADR-280 §7

## Context

E201 declares the three routes. It does not say what `{id}` of an artifact is, although an artifact is named by kind, ID and version; its commit route has a cursor in the answer and none among the parameters; and its documents have
no member for several things that ADR-308 finds.

## Decision

`engine.workbench.content_inspection` owns the three reads, over `engine.content_inspection` and the landed `ReleasedReads`. Purpose: "content inspection". `Runtime.content_inspection` is `None` in the shipped runtime, so each
route is a typed 503.

### 1. Names

- `{id}` of a commit is its group ID, as on the other commit routes.
- `{id}` of a partition or an artifact is `[kind, id, version]` as JSON in base64url (`engine.workbench.path_names`, shared with the lineage routes). The storage has one artifact of each such name over all scopes.
- A name that no path can carry (over 256 characters) has no link. The answer says so.

### 2. Kinds and parameters

- `content-pages` serves `ContentManifest`, `PartitionContent` and `SupportAttachment`. Any other kind is 422 `artifact_kind_not_served`, whether there is such an artifact or not: nobody here knows who may be told of it.
- `kind` is required and must be the one in the name, as must `version` when it is given: else 400.

### 3. Pages

- A page of bytes is at most 65,536 of the canonical JSON of the whole stored body, always `exact_registered_body`. `projection_sha256` is that of all its bytes. Put together, the pages are the body.
- The last page has no cursor. There is no empty page.
- The commit route gives 200 partition references at a time, in the manifest's order.
- A cursor is bound to the caller, the epoch, the artifact with its digest and, for a commit, which partitions are missing. One of another caller or artifact is 400; one of a past epoch or of content that changed since is 410.
- Every page asks again who may be told (ADR-308 §1).
- A body that no answer can hold is never clipped. A manifest is then `null`, with an omission and a link to its bytes. A partition is 503 and names `e201_artifact_content`, because its answer has nowhere to say it.

### 4. Refusals

| case | answer |
|---|---|
| may not be told, another tenant's, only staged, never was, a registration of handles | 404 `absent`, byte for byte the same |
| nobody can say who may be told; the store raises or answers another type | 503 `current_authority_unknown` |
| no longer stored, too large to compare, or not exactly what was accepted | 503 `dependency_unavailable`, each with its own words |
| the grant's epoch moved while the answer was built | 412 |
| a grant without a tenant | 403 `platform_scope_required` |
| no store connected, or the database fails | 503 `dependency_unavailable` |

### 5. What E201 has no member for

| what | what is done |
|---|---|
| what `{id}` of an artifact or partition is | §1 |
| the cursor of the commit route, which is no declared parameter | accepted as `cursor` |
| a validation receipt of its own | `validation_receipt_refs` has the group's receipt: the validator ran inside that commit |
| that the whole content was not compared; which partitions are missing | omissions in the state; the references of missing partitions are in the manifest |
| that something may not be told | nothing says so: the whole answer is 404 |
| staged content: `staging_only` | always `false`; what is only staged is told to nobody here |

They are D-DATA02E-1, for REC.2.

### 6. The view

One view, "Accepted content", in the knowledge module, in the asset that is loaded on demand. It is a configuration of the shared record panel: the commit's content, then a partition, then the bytes of any of them page by page.
It shows what the answer says and decodes nothing itself. E201 puts `content-pages` under the operations module. It has no view of its own there: whoever reads bytes comes from a commit or a partition (D-DATA02E-3).

## Consequences

- The mounted shell is at most 153,384 of 153,600 compressed bytes, 216 left. The on-demand asset is 3,934 bytes, with a tested budget of 8,192. The next change to the shell needs another split (D-ADMIN01A2-2).
- D-DATA02C-3 closes. Of D-DATA02A-5, the views of the manifest and its partitions have landed; the others have not.
- A page costs the whole body again: a partition of 1 MiB is read and digested 16 times. That is the price of asking again for every page.

## Alternatives considered

- **`{id}` is the artifact's ID, with `kind` and `version` beside it.** Rejected: the partition route has no such parameters, and a version left out would mean "the latest", which these reads never say.
- **Keep the bytes of the first page's snapshot for the next ones.** Rejected: the current policy repeats on every chunk (10), and a cache of content is a copy that no retention owner knows.
- **200 with an empty document where something may not be told.** Rejected: that says that there is something.

## Revisit trigger

REC.2's answer to D-DATA02E-1; a second kind of artifact whose owner says who may be told of it.
