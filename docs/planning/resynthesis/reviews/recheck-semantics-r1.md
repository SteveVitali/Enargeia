# Affected semantic/experience recheck

SE-1_CLOSED_SE-2_REQUIRES_TWO_NARROW_CORRECTIONS

Main SHA256: `793fdb4a5b642a43ef4eecd884f3a395fa01db021d8b07ed825be1b5bb992fe0`. All inspected companion hashes are in the paired JSON.

Affected-only SE-1/SE-2 recheck, same integrated review; no original research or full assurance repeat

## Closed behavior

- SE-1: Baseline-only createExport enforced by guard_export, export_binding terminal window_completion/membership_seal FKs and ready unique-case count; UI/client explicit fresh baseline; nonempty baseline -> empty changes cannot replace with empty export.
- SE-2_core: Full current_member distinct from interval discovery_member; bounded seal equality; current-authority-first coarse exit reset; explicit existential current occurrences and Event.first_observed_at half-open predicate; possible qualification; finite root/predecessor retention; unchanged and changed member behavior are now concrete.

## Remaining grouped corrections

### SE-2a P1 — Separate correction-only delivery from current query membership application

Locations: [{"path": "docs/2_canonical_design_spec_v0.5_draft.md", "lines": [899, 1143, 1160]}, {"path": "docs/design/platform_v0_5/discovery-protocol.md", "lines": [62, 74]}, {"path": "docs/design/platform_v0_5/discovery.schema.json", "selector": "/$defs/Page/properties/groups and /$defs/MembershipQualification"}, {"path": "docs/design/platform_v0_4/core.schema.json", "selector": "/$defs/PublicationGroup"}]

Query current set is {A}. Case C was supplied under an earlier query, no longer belongs to this query, and receives an independently owed same-claim correction. The new window must deliver C correction but current_member remains {A}. Page.groups can carry correction events/case versions yet has no per-case query-membership classification. The client routines apply every complete group to the current query staging/update set. This can incorrectly add C; alternatively an implementer must invent a way to distinguish correction-only case content. Definite count can detect disagreement but cannot identify the intended members or complete the required correction.

Correction: Use an explicit existing-field convention if sufficient: group.case_versions are only definite query members and are the sole membership-upsert instructions; correction-only events/refs/service notices update separate semantic/delivery/repair history and never add a case to the query. Ensure correction-only case versions cannot appear as membership upserts, and preserve complete coherent correction payload/reference semantics without inventing Case↔Event edges. Define server set equality/stream completeness checks and client branching. If that convention cannot carry required correction payloads coherently, add a closed delivery-role/member disposition instead.

Affected probes:
- Current set {A}, unrelated previously delivered C correction -> C repair applied/owned, current set stays {A}.
- Mixed group with new B plus correction-only C -> query becomes {A,B}, C repaired separately.
- Baseline rebuild with correction-only C does not insert C or fail the definite-set terminal check.
- Retry dedups both logical applications; no extra charge, changed shared truth or dropped correction.

### SE-2b P2 — SQL clock predicate does not enforce strict producer timestamp components

Locations: [{"path": "docs/design/platform_v0_5/discovery.sql", "lines": [132, 139, 140, 141, 145, 146, 147]}, {"path": "docs/design/platform_v0_5/discovery-protocol.md", "lines": [15, 46]}]

A producer known observation instant 2026-01-01T24:00:00Z or an interval endpoint containing seconds60 passes the SQL digit-only regex and goes directly to PostgreSQL timestamptz conversion. The strict protocol forbids 24:00/leap seconds and says malformed producer clocks are possible with a quality duty. Permissive timestamp normalization can instead turn this into a definite match at another instant, changing current membership or reset behavior.

Correction: Validate actual lexical hour00..23, minute/second00..59 and calendar/year ranges before conversion, for points and both interval endpoints; or exact round-trip against a strict parsed representation that cannot normalize forbidden values. Retain malformed producer -> possible/quality duty and malformed query ->400 distinction. Do not rely only on PostgreSQL cast exceptions.

Affected probes:
- T24:00:00Z and T23:59:60Z -> possible under a bounded observation predicate.
- Either malformed interval endpoint -> possible.
- Valid end-boundary instant remains excluded; valid inside instant/date/interval retains existing behavior.
- Malformed query values reject before any session.

## Cold scenario 2

Same-claim semantic correction preserves original occurrence/event identity under TX-A, creates new semantic version and exact TX-P projection. Discovery0.2 freezes full definite membership separately from the interval. Ordinary exit aborts with coarse query_membership_changed; no false semantic retraction. No-exit window retains unchanged A and streams changed/new members plus independently owed repairs. Current permission runs before comparisons and every release. Client stages full baseline replacement, retains unchanged members on changes, and exports only a sealed terminal baseline; changes export returns baseline_required. Exact semantic/projection refs, whole group commits, original delivery lineage and no correction fee remain. Correction-only group application needs SE-2a definition; strict malformed producer handling needs SE-2b.

Actual runtime/schema/SQL/browser proof, admitted source/retention/repair recipient authority and finite adopted work limits remain unperformed; no new source/buyer/price decision is invented.

## Verification limits

- All18 discovery0.2 OpenAPI operation IDs/methods/paths agree with operation catalog; response/request roots target explicit0.2 variants or core0.1 imports.
- Wire schema/interpreter sidecars preserve semantic/native profile FK columns instead of relabelling them.
- Evaluation-extension actual discovery binding explicitly consumes sidecar, session/snapshot and membership seal with retained semantic/profile identity.
- Browser transport joins use method-aware Origin/Referer/Fetch-Metadata/CSRF successor, not impossible unconditional browser Origin GET.
- Original cold1/3 remain accepted; they were not repeated.
- Static semantic/schema/DDL inspection and exact hashing only. No PostgreSQL execution, standards validation, concurrency/browser, source or empirical pass claimed.
- Two residual findings are necessary corrected-path joins, not a new broad audit.
