# ADR-163: The ARCH-C03 commit owner, its routes and its panel

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DATA02A (128)
- **Requirement ids:** contributor only (original slice DATA02; consumer-only REQ-P2-ARCH-0001,
  REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); AC3's staging-verified layer is reached as the
  mounted fixture run only (D-DATA02A-9)
- **Spec:** ticket 128 AC3, API/admin co-delivery (`arch_c03_1`-`4`, `e201_canonical_commit`); E201 §§3,
  4, 7, 10, `Wire_arch_c03_1`-`4`, `Wire_e201_canonical_commit`, x-operation-contracts 231-235,
  x-precondition-protocol, x-http-command-identity, x-semantic-guards, x-readout-closure/49; OpenAPI
  `/v1/engine/commits*`; E201 capability ARCH-C03; ADR-104, ADR-124, ADR-133 §5, ADR-139 §1, ADR-162

## Context

ARCH-C03 ("Commits and dependencies", `/workbench/operations`) owns five operations: the receipt list,
one group's inspection, its history and its dependencies (permission `engine.operations.read`), and
`POST /v1/engine/commits` (`engine.knowledge.commit`, owner "D201 TX-A", collection admission, result
`CommitGroupReceipt`). The workbench may not import `engine.database` (that edge is ADMIN02's), so an
owner reaches PostgreSQL through psycopg on its own connections, as the job owner does. The shell bundle
had about 1.1 KB of compressed headroom.

## Decision

1. **Owner.** `engine.workbench.commits` (edge `workbench -> canonical_commits`): `CommitStore` (one
   fresh connection per read, a `REPEATABLE READ, READ ONLY` snapshot rolled back; the act is
   `commit_change`; the tenant set from the grant as `app.tenant_id`; a database error is a typed 503; a
   lost acknowledgement propagates as `CommitOutcomeUnknown`, so the shared protocol marks the command
   unknown and keeps its key) and `CommitsOwner` under the purpose `canonical commits`.
2. **Installed only with a subtype.** `install` adds the `e201_canonical_commit` handler only when the
   store has at least one subtype validator, and `provides` (used by `Runtime.installed` and the
   capability read) says the same: without a subtype the command is the shared protocol's uninstalled
   typed 503 (the precondition read refuses too), while the four reads mount.
3. **Command.** The handler decodes the proposal through the kernel, requires the effect's root to be
   the command guard's budget root (422 `budget_root_differs`) and the receipt identity to fit an E201
   `Ref` (422 `identifier_too_long`), and returns an `OwnerResult` whose target and result are the
   receipt (`producer_state` `succeeded`, also for a reconciled replay: the same completed effect;
   progress counts the members; no single job). Kernel refusals map by disposition: invalid 422, conflict
   and stale 409 (stale head or fence is the head/effect conflict), absent 404, forbidden 403, unavailable
   503 (`current_authority_unknown`); a schema-invalid proposal is 400 with its pointers, a changed policy
   epoch 412, an uninstalled subtype 503 `dependency_unavailable`. The kernel code is the field error at
   its pointer, or at `/input`, so the client sees the actionable reason (never data it cannot see).
4. **Reads.** `arch_c03_1`: the tenant's receipts in acceptance order, `filter_ref` an owning scope,
   cursor the last group ID shown (400 when it is not a visible group). `arch_c03_2`: the E201
   `ResourceState` (lifecycle `accepted`, omission `publication_owed` while a member outbox is not done,
   links to history and dependencies, no action: a receipt is immutable) and the receipt. `arch_c03_3`:
   one `HistoryEntry` per recorded outcome, actor "the canonical transaction" (the trusted writer; the
   command principal is not stored by the kernel), evidence the effect and attempt artifacts, owed
   obligations the member outboxes not done. `arch_c03_4`: the accepted lineage edges, each validated as
   a D201 `LineageEdge` by the one validator, paged by offset; an unretained or invalid body is an
   `unknown` page with omission `lineage_unavailable`. Every read is the caller's tenant's (a group with
   any other tenant's member is 404); a grant without a tenant is refused (403
   `platform_scope_required`, D-OPS03-10).
5. **Routes and shell.** `routes.COMMIT_ROUTES`, view `views/commits.py` over `serve_owned`;
   `Runtime.commits` is `None` in the shipped runtime (typed 503 everywhere); the shell serves
   `data-commits-purpose`.
6. **Panel.** `frontend/src/operations/commits-panel.tsx` is a configuration of the shared
   `RecordPanel` (the collection `commits` with its record and `dependencies` part, listed with its
   history; the commit as the closed D201 proposal through the shared protocol), mounted in the
   operations module. Measured shell total 153,071 of 153,600 compressed bytes. The dedicated decisive
   views (proposal body, acceptance sidecar, content partitions, commit vector and effect receipt panels)
   are owed (D-DATA02A-5).

## Consequences

- Direct API and keyboard browser paths share one handler: first use with an empty collection, the
  collection precondition, the atomic commit and its readouts, a current refusal that keeps the draft
  and an unknown outcome whose lookup stays unknown are exercised against a real PostgreSQL store.
- A same-proposal resubmission under a new transport key is the owner's reconciliation (the effect
  identity resolves the original receipt after current gates), never a second effect.
- 529 compressed bytes of shell headroom remain.

## Alternatives considered

- **Install the command always and refuse in the handler.** Rejected: the capability read would show
  the commit available while no subtype can execute it.
- **Code-split the panel now.** Deferred: the build is one esbuild bundle without splitting and its
  served assets are a fixed route list; the shared record panel fits the budget.

## Revisit trigger

The first subtype owner's validator (the command becomes usable), the dedicated decisive views
(D-DATA02A-5), or a bundle split decision.
