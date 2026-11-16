# Second affected semantic/experience recheck

**CLOSED — SE-2a and SE-2b.** No remaining material finding in these two corrected joins. Previously closed SE-1 and SE-2 core, and accepted cold scenarios 1/3, are reused without reopening them.

## Verified candidate

All four inspected files exactly match `recheck-candidate.json`:

- `docs/2_canonical_design_spec_v0.5_draft.md`: `68169e73abd47900c9c959d68fb55a87bed9a1807e831ba1b3a688f5352f8b0e`
- `docs/design/platform_v0_5/discovery.schema.json`: `b9a0917653bba3973cccaf210b165c3556c40ed85f01094f840665f43dfb1ef7`
- `docs/design/platform_v0_5/discovery.sql`: `53a25489070aec16589fd10d46f1acdf9de08c8ffbba524780576af04cc52095`
- `docs/design/platform_v0_5/discovery-protocol.md`: `bff6917eb32da5cf625a1e09569f5b3e2ba17b8df573c336942d023acd146f33`

## Closure evidence

**SE-2a:** `discovery.schema.json:397,420,975` requires closed exact QueryMemberRef tuples on every Page. `discovery.sql:345–366` requires a sealed session, derives the complete carried-case intersection using exact stored Case body/storage/publication identity, compares sorted exact tuple sets and rejects duplicate/omitted/extra tuples. The closed Page/current release checks remain explicit caller preconditions; the assertion is not mistaken for authorization.

`discovery-protocol.md:103–111` and main §11.4.1 (`:908–920`) define ordinary discovery_member/selected_count separately from whole coherent group/repair history, distinguish Page.count from full-set membership.definite_count, demand all-page union equality and baseline equality to the complete seal, and include query_members in immutable hashing before page/token persistence. Main §13.1 (`:1147`) applies complete groups to semantic/correction history and only exact query_members to query staging. Correction-only B therefore cannot join current {A}; a mixed group preserves correction semantics while only definite current members enter the query. Terminal set/count conflicts abort staging, and retries retain exact request/page identity.

**SE-2b:** `discovery.sql:132–161` uses an anchored shared timestamp pattern with hour00–23, minute/second00–59 and supported fractional precision. Null value, unknown state/basis and year0000 return possible before conversion; both interval endpoints receive the same lexical checks, including the second endpoint year. Gregorian cast errors return possible. Date clocks require UTC/Z. The half-open point predicate and conservative interval qualification remain unchanged. `discovery-protocol.md:113` and main `:920` require forbidden-clock/invalid-date/null tests and preserve producer defect→possible/quality-duty versus malformed query→400. No permissive PostgreSQL normalization is relied on for the reported forbidden components.

## Cold scenario 2, corrected contract only

**Bounded PASS.** Producer chain is semantic same-claim correction TX-A → exact case/event/publication projection TX-P → trusted discovery writer → durable client. Inputs retain semantic occurrence identity, exact core0.1 projection refs, closed discovery0.2 criteria, completed predecessor checkpoint, current ordinary/repair authority and finite frozen scope cut.

The writer classifies and seals full current membership. Ordinary exit aborts before a window using coarse query_membership_changed, without fabricating semantic retraction. No-exit changes retain unchanged members while carrying changed/new projections and independently owed coherent corrections. After closed-page/current-release validation, exact query-membership assertion precedes immutable page hash, request effect, page result and token commit. The client deduplicates complete semantic/repair history separately, stages only exact query_members, verifies terminal set/count, and then replaces a baseline generation or commits changes while retaining unchanged members. Invalid bodies/tuples/counts or partial windows do not advance the complete checkpoint. Current policy can still withhold forbidden cached content.

Reasoned controls now have determinate expected results: correction-only B leaves query {A}; new B plus correction-only C adds only B; a fresh A baseline with B correction terminates with {A}; baseline A→empty changes retains A and requires a new completed baseline for a current export; ordinary area A→B resets and rebuilds; forbidden hour24/second60/year0000/null/invalid date or interval endpoint remains possible under a bounded observation predicate. These are contract derivations, not executed tests.

External prerequisites remain admitted source and repair-recipient authority, current query/scope permissions, valid retained predecessor/root membership, adopted finite limits, and qualified schema/PostgreSQL/runtime/browser/client/export execution. No source, buyer or price is chosen. No ordinary design invention is required to separate query membership from correction history or interpret the corrected clocks.

## Limits

Static semantic/schema/DDL inspection and exact hashing only. No PostgreSQL, standards-validation, concurrency, browser, source or empirical pass is claimed. This is a narrow closure recheck, not a repeated full audit; original accepted cold scenarios 1/3 and unchanged assurances are retained.
