# Proposed A3 fixture-consumption clarification

Status: proposed, not adopted. This would amend the authoritative fixture adapter contract; it is not implemented or smuggled into a ticket. Existing source fixtures, their whole-body hashes and historic records remain unchanged.

## Problem

The accepted A3 positive scenario targets a generation wrapper containing both an obsolete single-scope manifest and the complete current A:2/B:2 release candidate. The wrapper has no registered consumed-field binding. Its general all-reference preparation rule reaches one absent historical ContentManifest through four old components, although A4 explicitly publishes the complete current candidate. The old manifest also violates the current closed schema and vector. Neither substituting data under the old hash nor silently ignoring the old field is valid.

Exact evidence and independent bounded interpretation are in generation-binding-resolution.md/json. This affects the positive A3→A4/DATA08 composed proof, not every independent current-manifest test or the explicitly current E maintenance setup.

## Proposed authoritative wording

For the synthetic E201 A-stateful fixture only, the trusted fixture adapter for operation arch_c04_4 maps the exact generation record at E201-backend-fixture-state.json#/records/150 to the original D201 current generation validator using these complete consumed fields:

- generation identity: /body/generation_id;
- current candidate: /body/release_candidate;
- required accepted vector: /body/knowledge_vector;
- complete required validation receipts: /body/component_receipts.

The adapter first verifies the entire immutable wrapper body and its original whole-body digest. The declared fixture-consumption binding is fixed by the fixture owner for this exact record and operation; a caller cannot supply a selector, downgrade a phase, change scope, or request a historical field as current input.

The preserved /body/scope_vector object is historical documentary material, outside this positive A3 execution-reference closure. This scoped classification is the only clarification to the fixture's general resolve-all-references rule: every reference reachable from the four consumed current fields still resolves to the complete exact registered owner body, schema, version and digest. Missing/conflicting current bodies fail preparation. If historical replay or interpretation of /body/scope_vector is requested, its missing original body remains unavailable and blocks that historical operation; current AB content never substitutes.

Validate original D201 accepted-vector/causal proof/component/schema/digest/receipt/current-authority invariants. The selected manifest must equal the A4 explicit current publication input by exact identity/body/digest and match the wrapper generation ID, complete A:2/B:2 vector and ordered component receipts. A3 success identifies that exact current candidate; no authored fixture response, static schema result or earlier conformance token counts as actual handler success. A4 separately executes all existing TX-P policy, original-root, publisher-fence/cancel and expected-prior-head checks.

This fixture adapter adds no public wire field, persisted approval token, production selector mechanism, source permission, human truth or relaxed runtime authority. It changes no canonical knowledge-engine/product objective.

## Required negative and composed evidence

A3-OLD-SCOPE-AS-CURRENT: attempting to use the preserved old manifest as current A:2/B:2 input rejects under existing schema/vector/component rules, with no ready transition, success receipt, publish head or outbox. Asking to resolve its old history yields unavailable for the missing exact body. Missing/mismatched current fields, wrong wrapper digest, altered binding, wrong component receipt and current-authority changes also reject.

The whole A-stateful sequence must run its complete ordered A0→A1→A1R→A2→A3→A4→A5→A6 steps through actual implemented owners. Retained-delivery proof remains its separate complete composed obligation, not an invented A-stateful step. The positive A3 step cannot be skipped, replaced by an authored response, or credited from A4 alone. DATA00F1 preserves the full wrapper; DATA03B implements the scoped adapter/validation; DATA08 and PROOF04 exercise complete composed proof. DATA06D retains E's independently explicit current starting-state closure.

## Activation and reconciliation if approved

Apply the exact wording as a narrow authoritative E201 fixture-consumption amendment, preserving original fixture bytes/hashes and stating its precedence over the conflicting generic preparation interpretation only for this exact adapter. Record the actual operator decision and amendment identity, update canonical packet/handoff successor identities and manifest amendment record without claiming the previous exact approval covers new bytes. Rebuild only affected DATA00F1/DATA03B/DATA08/PROOF04 and any actual consumers, retain all original duties, rerun exact extraction/reference/negative/conservation checks and the independent affected recheck. Reuse unchanged upstream assurance; do not restart research or change architecture.

