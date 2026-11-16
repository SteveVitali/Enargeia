> Current disposition 2026-11-13T01:46:31Z: one substantive review preserved below; all R1–R4 design findings CLOSED by E201-recheck.md. Root applied and validated N1/N2 exact scalar corrections before installation. See E201-narrow-correction-check.json. No runtime/human/source proof or founder adoption.

# E201 independent API/admin review — original-first criteria

Recorded 2026-11-13T00:18:39.626927+00:00. Reviewer: `/root/phase2_admin_api_review`.

**Status: CHANGES REQUIRED after final-candidate substantive review.** Four grouped findings below block E201 acceptance. The original-first criteria remain unchanged; accepted D-core architecture and its closed R1–R4 are not reopened. Root remains sole canonical writer.

The founder’s complete administrative workbench is the acceptance source: every supported backend capability must be inspectable and operable over the shared HTTP API and first admin app during buildout. Typed workflows and substantive semantics determine coverage; route/screen counts do not. Accepted B201/C201/C202 contracts and selected inherited authority/accessibility contracts refine that obligation.

## E-AC01 — Complete original capability denominator

Authority: Founder ENGINE_VISION full statement; units E201; B201 §7/§10.

Every actual backend capability has appropriate shared HTTP and admin inspection, control, state, evidence, history, error and recovery paths. Cover source/catalog/discovery/acquisition, ontology/schema/mapping, canonical population queries, identity/correction, prompt/knowledge/model/agent/eval, budgets/work and recovery. Unsupported/disabled operations remain visible unmet obligations. Capability grouping is allowed; route or screen count is not evidence. Administration ships alongside its backend capability.

Decisive counterexample: A backend-only correction or an omitted disabled capability cannot vanish from the denominator.

## E-AC02 — Complete typed authoring and readout

Authority: units E201 complete contracts; C201 §11; C202 §10; B201 ONT-C01–07.

Each supported action has an editable request body, typed validation, outcome/readout, error and UI field/interaction contract sufficient to implement without inventing domain meaning. Immutable artifacts use new revisions/retirement/correction/disposition, not generic CRUD. Referenced plans must themselves have complete authoring/inspection contracts.

Decisive counterexample: A POST accepting only plan_ref fails if no designed form/API can create the actual plan.

## E-AC03 — Producer-to-canonical route succession

Authority: C201 §11; C202 §10; B201 §7; final accepted D producer tables awaited.

Map every concrete producer route and capability to a canonical HTTP operation or explicit owned retained route/disposition. Resolve producer path/name/body differences without creating alternative authorities or silently dropping suboperations. Reuse unchanged official OpenAPI structural assurance; independently inspect semantic joins.

Decisive counterexample: Source-profile revise or evidence validate present upstream but absent from successor map is a real gap even if all capability IDs appear.

## E-AC04 — Authenticated authority and boundaries

Authority: G3 permission_catalog/role_permissions/role_qualifiers/semantic_invariants; J1 permission_extension.

Server-authenticated role, realm, tenant/purpose and exact scoped current policy authorize both objects and operations. Cookie mutations require CSRF; sensitive actions retain reauthentication/independent owner constraints. UI affordances, SSR, Django admin and agent tools cannot bypass shared authority. No source secrets/private metadata/hidden reasoning leaks through payloads, errors, URLs, telemetry, counts or history.

Decisive counterexample: A stale visible activation control cannot authorize a revoked actor; client realm or author-supplied policy receipt is not authority.

## E-AC05 — Version, fences and uncertain completion

Authority: G4 release_guard; G5 control_protocol; C201 x_invariants I07/I08; C202 semantic constraints.

Expected head/version, effect fingerprint/idempotency, cancellation generation, budget and fence checks occur at owner transaction/effect boundary and after waits/retries, including completed-result retrieval. Unknown transport/result is distinct from failed, cancelled or complete. UI inspects original operation before any retry; cancel fetch does not cancel durable work.

Decisive counterexample: A timed-out mutation cannot obtain a fresh effect key and bypass a possibly completed original operation.

## E-AC06 — Native/semantic ABI and truthful authority

Authority: C201 x_native_bridge/x_consumer_seam; C202 x_abi_ownership/x_digest_contract.

NativeObservationV2/native-preservation profiles remain distinct from semantic profiles and canonical assertions. Exact kind/version/digest subject/import references, native handle identity and clocks survive UI/API projection. Extraction/store/derive permissions stay separate. Consumer receipt is not activation; proposal/review is not accepted knowledge. Bind final D-core corrections after acceptance.

Decisive counterexample: Native V2-only batch cannot be coerced into legacy F2; model-supplied source_record or content hash cannot create trusted native identity.

## E-AC07 — Population search and query truth

Authority: B201 §§4–5 Q01–Q17, ONT-C03/06; B201-workloads /queries.

Cross/within-model population query supports type/predicate/spatial/time/coverage filters rather than requiring known IDs. Typed result grain, evidence/origin/version, support/conflict/unknown, qualified empty, partial/truncated/denied/unavailable and completeness frames remain visible. Counts and graph degrees cannot leak restricted existence.

Decisive counterexample: Two addresses by five role assignments cannot be displayed as ten businesses; missing or truncated results cannot be a complete zero.

## E-AC08 — Seven clocks/modes and actual delivery

Authority: B201 §4 and Q11 temporal corpus; C201 I25.

Expose currently_asserted, observed, known, as_published, as_delivered, recomputed_history and availability with distinct required inputs and exact retained projections. Source-valid filtering is separate. Current policy governs historical results. Delivery requires actual delivery/result identity; missing retained body is unavailable, never current reconstruction.

Decisive counterexample: At t7 current A2 and published P2 must not replace actual delivered D1/P1/A1; withdrawal at t8 denies old-view access.

## E-AC09 — Association, identity and correction history

Authority: B201 §§3–5 Q02/Q05/Q15/Q16 and C01–C14; final D202 semantics awaited.

Source-record association, copied observation, scoped identifier equality, entity identity and possible continuity remain separate typed relations. Immutable decisions/history and original handles survive reversible merge/split/retract/migrate workflows. Display impact, coherent old/new views, owed repairs, current restrictions and correct authority.

Decisive counterexample: Same address or shared brand cannot cause transitive entity equality; split cannot redirect blindly to first successor.

## E-AC10 — Operational discovery and source understanding

Authority: B201 J01; C201 UI01–18; C202 §10.

Operator can steer bounded seed/frontier discovery, inspect candidate provenance/admission/coverage, author semantic knowledge/profiles/mappings, review exact proposals, activate and monitor ingest/refresh with partial/drift/re-extraction semantics. Prepopulated cards or preloaded final profiles do not substitute for production of these artifacts.

Decisive counterexample: Seed-to-source journey must not require operator to pre-supply every final dataset ID; metadata inspection must not silently fetch rows.

## E-AC11 — Agent/evaluation/provider controls

Authority: Founder ER-02; C202 §10/semantic constraints; G4 release_guard.

Expose prompt/config/model/provider version limitations, knowledge and retrieval traces, tasks/tools/budgets, attempts, refusal/escalation, independent evaluation/labels, exact artifact/manifest/impact binding, promotion/downgrade/rollback. Provider/source permission remains separate; model confidence/self-approval cannot authorize deployment.

Decisive counterexample: Unchanged provider model ID is not proof of unchanged hidden weights; changed executable artifact cannot use old evaluation.

## E-AC12 — Budgets, required work and recovery

Authority: B201 §8/§10; C201 I03/I04/I17; G4 budget_dimensions; G5 control_protocol; H5/J1 operator_origin_protocol.

Expose unknown/null versus zero limits, same-root reservation/spend/retry accounting, actual active work versus waiting, original ages/owners and required pending duties. Recovery/restore preserves current control, source rights and original-effect identity; never reopens from stale snapshot or UI closure. ER-03 scenario arithmetic is not adopted budget.

Decisive counterexample: Closing a work projection cannot settle upstream command or remove required correction; unknown paid maximum blocks dispatch.

## E-AC13 — Backed complete compound journeys

Authority: B201 J01 fixed denominator; units E201 workflows and browser acceptance.

Declared fixture starting state must contain or precisely bind every prerequisite, identity, authority and referenced version. Trace actual typed request/result bodies across the proposed 17-step journeys through success, failure, stale authority, rejection, unknown-result and same-effect retry. Negative guards have concrete expected states and no claimed execution.

Decisive counterexample: A successful activation response backed only by a dangling plan/evaluation ref is not a complete designed journey.

## E-AC14 — Accessible usable operator interactions

Authority: H1 state_authority; H3 display_composition; H6 §2/§5/§7; H7 /study /downstream.

Define information architecture, component fields/states/focus/errors/confirmation/version conflicts and bounded large-table navigation. Graph has equivalent accessible table/path inspection and actions; no drag/color/hover-only dependency. Keep independent state axes and exact evidence-row provenance. Preserve actual keyboard/browser/AT/human gates.

Decisive counterexample: A graph-only correction impact, generic JSON blob editor or assertion cells zipped to unrelated evidence rows cannot discharge the workflow.

## E-AC15 — Evidence scope and conservation

Authority: META_PLAN; B201 §10; accepted C package limits; H5/H6/H7 gates; frozen v0.5.

Final review relies on accepted producer freeze and exact input identities. Preserve compound original source/OBS/RC/CAP/GATE/REC/DOC/current-state/human duties at actual reliance points. Design/schema/fixture/runtime/live/human/commercial proof remain distinct. ER-04 unanswered; source/jurisdiction/buyer/budget/adoption not inferred. No repeated upstream research or provisional E acceptance.

Decisive counterexample: A structural schema pass cannot establish browser usability, actual cross-domain relation, source permission or final founder adoption.

## Review execution and retained limits

The final candidate supplied by root was reviewed once against these criteria and actual producer/schema joins. The final handoff is `docs/planning/engine-phase2/E201-review-candidates.json`; all eleven identities are recorded in E201-review.json. Unchanged official OpenAPI structure and accepted producer assurance are reused within their stated limits. Only grouped affected correction/recheck remains.

Current baseline makes no implementation/runtime/source/model/browser/AT/human/commercial claim. Preserve unresolved ER-03 budgets, ER-04 proof choice, source restrictions and exact adoption. No final candidate files were edited.

## Final substantive review

Completed 2026-11-13T00:59:06.674869+00:00. **CHANGES REQUIRED — E201-R1 through E201-R4.** This is one review of the final E201 contribution, not another data-core audit. The complete frozen criteria and exact input identities are retained.

The candidate has a coherent first-workbench architecture, strong written current-authority and immutable-history rules, direct accepted D-core imports, population queries and all seven temporal modes, accessible graph/table equivalents, and appropriately separated source/runtime/AT/human/commercial gates. Those strengths do not close the concrete contract disagreements below.

### E201-R1 [P1] — Close the actual domain authoring and typed readout contracts behind the capability registry

Several operational features have route names and prose editors but no complete editable domain request or typed readout. PlanInput is only target/policy/input-manifest/head/output-contract references; no writable manifest endpoint or per-operation closed manifest schema closes the demonstrated cases. StatusDocument similarly provides status/progress and references, not the claimed domain fields. The generic artifact-content reader is read-only and does not create missing manifests or specify how an ordinary resource response exposes its owner-shaped body.

- **Counterexample:** Create connector K via c201_ui03_15 with ConnectorDraft(max_response_bytes=1024, parser_ref=P1). GET c201_ui03_13 requires document:PlanInput, so the created ConnectorDraft cannot be returned. POST c201_ui03_16 to change max_response_bytes to2048 or parser_ref toP2 also accepts only PlanInput. Its closed schema rejects those editable fields; there is no declared manifest authoring port completing the revision. The advertised connector version editor cannot round-trip even an already typed configuration.

- **Counterexample:** POST sem_c11_4 assurance-policies accepts PlanInput, while the assurance record GET sem_c11_9 returns StatusDocument. No typed assurance-policy authoring body specifies cadence/expiry/triggers/claim scope, and the read contract cannot return the accepted C202 SemanticAssuranceRecord assessed_at/due_at/expires_at/limits fields. The promised operator assurance controls and currentness readout require implementers to invent contracts.

- **Counterexample:** D201 ARCH-C13 supplies collection commands /maintenance/compact, /verify, /purge. E201 changes these to /maintenance/{id}/compact|verify|purge with ControlInput/ReviewInput, but /maintenance is GET-only and no maintenance-plan creation command exists. Starting from no maintenance action, the operator cannot author the affected file/snapshot/read-lease scope and obtain the action ID through this API. Nominal producer-row mapping loses the ability to initiate the supported maintenance capability.

- **Counterexample:** GET /inherited-duties and /work-items returns generic StatusDocument, whereas the M01–M28 matrix promises current origin, first_detected_at, accountable owner, exact action/effect, active/wait/cash and next readout. No typed mapping in these routes binds the full inherited work projection and retained handler to those columns. Keeping the duty IDs and prose column inventory alone does not supply the complete compound operational readout.

**Exact anchors:** E201-contracts.json `/$defs/ConnectorDraft` (line 15967); E201-contracts.json `/$defs/Input_c201_ui03_15`; E201-contracts.json `/$defs/Input_c201_ui03_16` (line 20258); E201-contracts.json `/$defs/Wire_c201_ui03_13` (line 15642); E201-contracts.json `/$defs/PlanInput` (line 971); E201-contracts.json `/$defs/StatusDocument` (line 600); E201-contracts.json `/$defs/Input_sem_c11_4`; E201-contracts.json `/$defs/Wire_sem_c11_9` (line 8061); E201-openapi.json `/paths/~1v1~1engine~1maintenance~1{id}~1compact` (line 27708); E201-contracts.json `/$defs/Wire_e201_access_6` (line 15370); E201-route-successors.json `/mappings[capability_id=ARCH-C13]`; E201.md `§§5–6,10`.

**Correction:** Close each affected family with exact existing owner schema imports or complete typed draft/result contracts and a real author/inspect/preview/control/history path. Reconcile producer successors operation by operation where a route was changed from collection to item. A valid guarded apply may consume refs after their actual authoring/inspection route is named. Bind UI fields and readout renderers to these bodies; retain current ownership and immutable history. Do not fix by accepting arbitrary JSON, exposing a generic API console, adding route counts, or deleting unsupported capabilities from the denominator.

**Affected recheck:** Trace connector create→read→revise→read with a changed concrete field; author/inspect assurance policy and exact due-state record; create first maintenance action from empty state; inspect one complete actual-origin work item. Inspect the grouped PlanInput/readout closure table and changed successor bindings once.

The complete18-operation PlanInput closure scope is listed in E201-review.json. This is a family-level correction request, not18 repeated findings: each reference-only input needs a real typed authoring/inspection binding or a precise justified disposition. The same report names generic readout families requiring owner-schema/renderer bindings. A valid summary and reference-based apply may remain once that closure exists.

### E201-R2 [P1] — Define command precondition bootstrap and make unknown-outcome lookup a complete recovery protocol

The universal POST wrapper requires If-Match and a new guarded/budgeted202 Operation even for collection-only creation and operation lookup, but the named collection admission/configuration ETag cannot be obtained for several first-use commands. The lookup result is generic StatusDocument rather than a typed match/absence/unknown result bound to the original command. This leaves the documented timeout recovery path incomplete.

- **Counterexample:** A user wants their first source filter. E201.md§3 requires the collection observed admission/configuration ETag, never*. POST /filters requires If-Match, but /filters has no GET/HEAD/bootstrap and /filters/{id} requires an existing filter. CapabilityDescriptor/ActionAvailability contain no target admission ETag or binding. No rule identifies another resource whose ETag is valid for this create. The implementation must invent a bootstrap contract or bypass its specified precondition; the same pattern affects other collection-only commands.

- **Counterexample:** C6 loses the suspension response before the Operation ID arrives. Its declared next action is lookup key-C6+operation+fingerprint. POST /operations/lookup itself requires a new Idempotency-Key, If-Match, CommandContext/current budget and returns202 Operation for lookup, with x-result-schema StatusDocument. There is no lookup collection ETag read and no closed result discriminating original-operation found, authoritative absent, expired evidence, denied or still-unknown. No actual lookup request/result/next same-key retry appears in the stateful slices. The central unknown-outcome recovery requires an unspecified command and unspecified absence proof, rather than resolving the original effect safely.

**Exact anchors:** E201.md `§3 preconditions/idempotency/timeout recovery` (line 27); E201-openapi.json `/paths/~1v1~1engine~1filters/post` (line 42203); E201-openapi.json `/paths/~1v1~1engine~1operations~1lookup/post` (line 38854); E201-contracts.json `/$defs/LookupInput` (line 1553); E201-contracts.json `/$defs/Wire_e201_ops_2` (line 15194); E201-contracts.json `/$defs/CapabilityDescriptor`; E201-contracts.json `/$defs/ActionAvailability`; E201-journeys.json `/stateful_slices[id=C-stateful]/steps[id=C6]/failure` (line 19554).

**Correction:** Specify where each collection/action obtains its exact precondition (a concrete bootstrap/admission read or explicitly bound existing resource), including first-use state. Classify lookup as a bounded current-authorized read/reconciliation operation with a complete typed response tied to original principal/realm/operation/key/fingerprint; do not require knowing the missing Operation ID or silently spend a fresh effect/root to discover the old one. If POST is retained for privacy, POST need not imply mutation/new202 command. Pin the fingerprint codec/subject clients must supply or provide an unambiguous server lookup identity. Define absent versus unknown/expired handling and same-key continuation.

**Affected recheck:** From empty filter state obtain a real precondition then create. Carry a timed-out command through an actual typed lookup result and same-key retry or completed receipt; include missing/expired retention, conflict and current-revocation cases with no new owner effect.

### E201-R3 [P2] — Expose the accepted result and delivery capabilities through capability discovery

The final capability rows and route successors include ARCH-C19 and ARCH-C20, but the closed CapabilityDescriptor.capability_id enum still excludes both. GET /capabilities uses this descriptor. The central manifest-driven UI/command palette therefore cannot return these supported features without violating its schema or omitting them.

- **Counterexample:** Emit a current-authorized capability item with capability_id=ARCH-C20 (actual delivery/replay). It is rejected by the declared enum; replacing with an older capability ID loses the fixed producer identity. ARCH-C19 has the same defect. Exact retained result/delivery inspection remains outside the runtime-discoverable capability denominator despite being listed in the static84 rows.

**Exact anchors:** E201-contracts.json `/$defs/CapabilityDescriptor/properties/capability_id/enum` (line 1578); E201-contracts.json `/$defs/Wire_arch_c01_4/properties/items/items`; E201-capabilities.json `/capabilities[id=ARCH-C19 or ARCH-C20]`; E201-openapi.json `/paths/~1v1~1engine~1capabilities/get`.

**Correction:** Reconcile the descriptor enum with the exact capability registry and preserve both explicit IDs for supported/disabled states. Update dependent fixtures/expected discovery cells, not the denominator.

**Affected recheck:** Check registry-to-descriptor equality and two concrete capability response items, then their existing result/delivery UI routes. No data-core re-review is required.

### E201-R4 [P1] — Make positive stateful journeys satisfy their actual API authorization contracts

The new stateful bodies are substantially more concrete than the explicitly symbolic illustrations, but their declared positive actors do not possess the exact permissions demanded by the frozen API. The fixture role table uses a separate unprefixed vocabulary, and even charitable engine-prefix normalization does not supply the necessary actions. Therefore success examples currently rely on implicit grants inconsistent with the default-deny/current-auth model.

- **Counterexample:** A3 invokes arch_c04_4 as scenario-writer and expects success. The route requires engine.operations.validate. A_physical_state.sessions[scenario-writer].role grants only engine.knowledge.read, engine.knowledge.commit, engine.operations.publish and engine.knowledge.replay; validate is absent. A5 and D2 require engine.knowledge.execute, also absent. These positive transitions should fail authorization before their owner request bodies are evaluated.

- **Counterexample:** C1 invokes sem_c07_11 under semantic_author with required engine.evaluation.create. The fixture authority role grants meaning.read/author/execute only. C3 requires engine.evaluation.lock-readout while independent_evaluator has evaluation.run/lock; B1–B2R similarly requires engine.knowledge.create/pause/resume versus knowledge.repair. There is no exact alias or operation-grant binding supplying these capabilities. The synthetic independent author/evaluator/control journey cannot serve as an executable normative request→response chain.

**Exact anchors:** E201-backend-fixture-state.json `/control_tables/A_physical_state/sessions` (line 17759); E201-backend-fixture-state.json `/control_tables/roles` (line 17682); E201-backend-fixture-state.json `/records[id=fixture-authority]/body/roles` (line 10351); E201-journeys.json `/stateful_slices[id=A-stateful]/steps[id=A3]` (line 15732); E201-journeys.json `/stateful_slices[id=A-stateful]/steps[id=A5]` (line 16477); E201-journeys.json `/stateful_slices[id=C-stateful]/steps[id=C1]` (line 18516); E201-openapi.json `/paths/~1v1~1engine~1generations~1{id}~1validate/post/x-current-permission` (line 22902); E201-openapi.json `/paths/~1v1~1engine~1queries/post/x-current-permission` (line 23774).

**Correction:** Pin one exact role/operation grant vocabulary and scope in each independent fixture starting state, consistent with production contract semantics. Supply only the actions intended for each actor, preserving author/evaluator/release independence, tenant/realm and exact source grants. Resolve the actual frozen route permission for every stateful request and verify it against that starting state plus prior transitions; rejected mutations must exercise the intended guard rather than fail earlier for unrelated missing permission. Do not add broad administrator wildcards or infer grants from UI labels.

**Affected recheck:** For all24 current stateful steps plus added R2 recovery steps, check exact principal/realm/tenant/route permission and prerequisites. Show designated positive requests eligible and unauthorized/self-review/current-revoked variants denied. Reuse accepted producer bodies and their scoped assurance; no D-core architecture audit.

## Assurance and remaining gates

Reused root official OpenAPI3.1 structure/unique-ID/path-parameter PASS for exact `a0501f7ff495b554a8d61ae16544b03ff82769afe946bbafe1829d3859a220ee` (474 operations); this does not validate SchemaObjects or operation semantics. Reused the qualified author66 selected shape expectations and14 static joins without promoting them to owner/security/runtime proof. Accepted D-core R1–R4 remain closed at their own scope.

New work was read-only semantic inspection and finite static comparisons of declared schemas, route families, capability IDs and fixture grants. No API/server/browser, source payload, provider/model, human or accessibility experiment was run; no new primary web research was necessary. Preserve ER-03 budgets undecided, ER-04 unanswered, exact O204 adoption, original compound source/OBS/RC/CAP/GATE/REC/DOC duties and all operational gates.

Root may send grouped corrected files for one affected recheck of these findings and changed joins. No candidate or canonical files were edited.
