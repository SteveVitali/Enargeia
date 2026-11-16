# Planning registers

These registers support the research ledger; they do not duplicate work-unit state.
Only the coordinator writes them. Workers return proposed entries with their assigned note.
`docs/research-ledger.md` owns unit status; `docs/planning/units.json` owns dependencies and
required decision questions; `docs/planning/DECISIONS.md` owns user decisions.

Use UTF-8 CSV, one header row, normal CSV quoting, stable IDs, and actual UTC timestamps.
Blank means unknown or inapplicable, never zero or passed. Preserve source evidence and
prior rationale when correcting a record; use a dated note/addendum for material changes.
No secrets or personal contact details are needed in these registers.

## sources.csv

```csv
source_id,url_or_path,title,publisher,retrieved_at,capture_path,sha256,evidence_class,limitations
```

One row per source/version actually inspected. Use the exact URL or local path and an
anchor in the note. `retrieved_at` is when it was inspected, not when a later note was written.
`capture_path` points to an allowed retained capture; `sha256` is populated only after hashing
that capture. For inaccessible sources, record the access limitation explicitly and do not
imply that a capture or content read occurred.

`evidence_class` describes origin/type, such as official documentation, primary dataset,
research paper, inspected code, vendor claim, operator report, field observation, measured
experiment, or fixture/simulation. It is not a verification verdict. Claim-level
`VERIFIED / PARTIALLY VERIFIED / UNVERIFIED / CONTRADICTED / INACCESSIBLE` statuses belong in
the note's finding format. Preserve the difference between a source reporting a result and
the program observing that result itself.

## findings.csv

```csv
finding_id,unit_id,severity,claim_or_contract,disposition,rationale,landing,evidence
```

Tracks actionable review findings and cross-stream conflicts. `severity` is
`blocker | major | minor | note`; `disposition` is `open | accept | adapt | rebut | defer`.
`landing` names the exact corrected note/spec anchor or the durable deferred-work home.
An accepted finding is not closed by a rationale alone: its landing must exist and be
verified. `evidence` points to the original finding and supporting sources. A deferral states
what remains owed, its owner/trigger, and which claims or gates remain restricted.

## observation-obligations.csv

```csv
obligation_id,question,owner,earliest_readout,required_evidence,blocks,landing,status
```

Tracks observations still required outside completed desk research/design: buyer behavior,
data access, realized economics, delivery outcomes, live integrations, and similar facts.
`status` is `open | collecting | satisfied | waived`; these are obligation states, not unit
states. `earliest_readout` is a milestone or an explicitly justified date, not an invented
schedule. `blocks` names the decisions, claims, gates, or deployment scope requiring proof.
`landing` points to real evidence or the explicit user ruling behind a waiver. A waiver
does not establish the fact; document the reduced claim/scope. Fixtures and simulation cannot
discharge an obligation that requires field or live evidence.

## scope-exclusions.csv

```csv
unit_id,decision_id,reason,evidence,recorded_at
```

Records explicit founder-authorized removal of unit scope, not a failed investigation or a
missing output. `decision_id` names the Q decision containing the verbatim founder answer;
`evidence` links to that local section, for example `docs/planning/DECISIONS.md#q-3-initial-market-fallback-and-specification-scope`.
In that Q section, the coordinator places the exact bare line `scope-exclusion: ID` next to
the actual answer, replacing `ID` with the unit ID. Keep the marker outside the quotation;
it indexes authorization and cannot create it.

The ruling and its interpretation must disposition affected obligations, replacement work or
explicit removal, and dependency treatment. Preserve the dropped ledger row and history;
explicitly remove or reroute all dependent edges, including those from open units, because a
dropped unit never satisfies a prerequisite. O1 and final DONE may use accepted non-O notes or
validated authorized exclusions under Enargeia's explicit adapter to the native all-rows-done
rule. O1–O6 are mandatory, cannot be excluded, and must all be accepted before final DONE.
No exclusions are authorized initially.
The checker validates recorded mechanics, not evidence quality or the substance of consent.

## dispatch.csv

```csv
unit_id,agent_id,started_at,last_heartbeat,outcome,work_path,req_family,req_first,req_last
```

One row per dispatch attempt; retries use another row for the same unit. `outcome` records
execution observations such as `running`, `returned`, `interrupted`, or `failed`; acceptance
and completion remain in the ledger. `work_path` identifies the assigned primary note or
its documented WIP location. A heartbeat is written only when an actual update is observed;
its absence does not prove a worker has stopped.

Before dispatch, allocate an exclusive inclusive requirement range. `req_family` contains
the full prefix, for example `REQ-DATA`; `req_first` and `req_last` are the allocated numbers.
No overlapping allocation is allowed. Repeated attempts for the same unit reuse its allocation
and preserve existing IDs. An enlargement is a coordinator-recorded nonoverlapping allocation;
workers cannot silently expand ranges. Unused IDs remain reserved.

Persist each current generated contract at `docs/planning/briefs/ID.md`, including selected
accepted-note anchors and the allocated REQ range. Split oversized contracts into explicit
ledger units rather than silently dropping required inputs from a fresh-worker brief.

## resource-log.csv

```csv
unit_id,category,amount,currency,measure_kind,source,recorded_at
```

Record material research/build resources and observed costs without false precision. `category`
identifies the resource and unit (for example, `inference_usd`, `elapsed_minutes`, or
`tokens`); `measure_kind` is `actual | estimate | cap`. `currency` is populated only for
monetary rows. `source` names a usage readout, receipt, estimate assumptions, or authorization.
Do not present an estimate as metered spend, add caps to actual costs, or treat missing usage
as free. The flexible hundreds-per-month preference covers total starting monthly cash cost:
research/build tools and model usage, initial operations, acquisition and source fees.
Identify the reporting month and component in the supporting source; show recurring subtotal
and one-offs separately, counting one-offs in the month paid and shared subscriptions once.
Founder noncash time and any opportunity-cost valuation remain separate from cash totals.
This register records accounting; it grants no spending authorization.

## requirement-map.csv

```csv
req_id,unit_id,outline_ids,decision_ids,note_anchor,spec_anchor,acceptance_layer,disposition
```

One row per allocated requirement actually emitted. Separate multiple referenced IDs with
semicolons. `disposition` is `proposed | adopted | amended | rejected | deferred`; preserve
the original ID through amendment and record the reason at its note/spec anchor. During
research, `spec_anchor` may be blank; final coverage must disposition every emitted requirement
and every outline obligation. Allocated-but-unused IDs stay in dispatch metadata rather than
becoming fictional requirements.

`acceptance_layer` uses the native vocabulary: `engineered`, `fixture-verified`,
`staging-verified`, `live-executed`, `public`, or `human-completed`. Separate multiple required
layers with semicolons. State the exact proof required at the note/spec anchor; do not collapse
layers into a generic "tested" state. Planning document review accepts a research/design
artifact; it is distinct from these production acceptance layers and cannot satisfy live,
public, or human work by itself. The final specification and its readiness review decide
which requirements are normative; the existence of a REQ ID alone does not ratify a proposal.
