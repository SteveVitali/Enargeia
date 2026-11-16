# A3 generation-binding resolution

**Disposition: source-binding blocked.** The accepted text does not supply an exact selector witness that lets A3 validate only the current A2/B2 candidate while treating the old field as unused historical material. It does establish that the old field cannot authorize current A2/B2 validation. These are different conclusions.

The problem is limited to positive A3 and its dependent composed A3→A4/DATA08 proof. The explicit current A4 manifest and E maintenance’s independent A2/B2 + E-A starting state are not globally blocked by the historical body’s absence.

## Exact evidence

- `E201-backend-fixture-state.json#/records/150` has `schema_ref:null`, `digest_rule:whole_body`, and recorded body hash `5d66c8be9602078f44a3b1eb8806a12c572293856f160c4cf292399c85c5392c`. Its exact body contains both `scope_vector` and `release_candidate`. No registered generation-body schema classifies those fields.
- `E201-journeys.json#/stateful_slices/0/steps/4/request/body/input` targets that whole record. Its checkpoint is null and basis is the rubric. A3’s response and expected effect assert success for the whole generation, without a consumed manifest selector or digest binding.
- `E201-contracts.json#/$defs/Input_arch_c04_4/x-command-semantics` says “resolve all refs under current scope”; `ControlInput` supplies no nested field selector. `E201-backend-fixture-state.json#/reference_resolution` says missing/conflicting bodies fail fixture preparation and descriptors cannot replace typed positive inputs.
- Canonical §§10.2, 10.4, 11.1 steps 5–6 and 11.4; D201 `08_data_platform.md` §§4.5–4.6, 5; and `D201-contracts.json#/x-semantic-rules/12`, `/13`, `/14`, `/30`, `/33` require one exact accepted vector, complete required components, body/digest agreement and current authority. These provide validation predicates, not an adapter selecting an E201 wrapper field.
- `10_admin_api.md` §§8 and 11 states the intended A1/B1→A2/B2→publication flow and A4’s complete explicit publication manifest. Intended current data does not itself exempt another whole-target field from reference preparation.

The literal all-reference reading cannot produce the recorded positive success: `body.scope_vector` reaches old ComponentSnapshots in `D201-fixtures.json#/registry_additions/9`, `/12`, `/15`, `/18`, each of which refers to the **same** absent `ContentManifest fixture-content/1`, digest `765b0b2f597ac24e1fb235994cecab9d1502a90287011d3a3c7a296da3d07a59`. The parent’s 159-file locator audit and supplied locator probe establish that absence. This is one missing immutable body referenced four times.

A current-only typed interpretation could avoid that dependency, but it needs the missing owner declaration. Whole-body identity does not necessarily require every descriptive reference to be an execution dependency; conversely, no accepted declaration here makes this particular field merely descriptive. Neither “newer field wins” nor “only schema-valid object wins” supplies that authority.

## Current-data checks and negative witness

Read-only comparison confirms that `/records/150/body/release_candidate` equals all three of:

1. A4 `/stateful_slices/0/steps/5/request/body/input/release_manifest`;
2. `/records/149/body`;
3. `D201-fixtures.json#/schema_examples/13/instance`.

Its scope-vector projection equals `/records/150/body/knowledge_vector` = A:2/B:2, and its ordered validation receipts equal `/body/component_receipts`. The exact coherent vector is `/correction_registry/10`; AB2 receipts are `/correction_registry/13` through `/16`. Their status is `designed_expected_unexecuted`, so they do not prove a handler ran.

The preserved old `body.scope_vector` has fixture-scope:1 and fails the **current closed** EngineReleaseManifest root contract: it lacks `publish_attempt`, `root_budget_id`, and `vector_validation_ref`, and has forbidden `publisher_job_id` and `publisher_fence`. The current candidate has none of these root-shape violations. No old field or body was rehashed or changed.

Negative case **A3-OLD-SCOPE-AS-CURRENT**: offer that preserved old object as the manifest meant to satisfy current A2/B2 validation. Existing schema/vector/component rules require rejection, with no ready/validated state, success receipt, publish head or outbox. If its historical closure is explicitly requested, the exact missing body yields unavailable; current AB content cannot substitute. This rejection witness does **not** establish a positive selector rule.

The invariant remains: the selected current manifest, generation ID, complete accepted vector and causal proof, required component snapshots/schema/digests, and actual current receipts must agree. TX-P separately checks current policy, publisher fence/cancellation, original root and expected prior head. Neither a stored boolean nor a prior fixture pass supplies these checks.

## Minimal owner repair, not an adopted rule

An authoritative fixture-consumption binding can preserve the whole existing record and hash while explicitly mapping the current inputs to `body.generation_id`, `body.release_candidate`, `body.knowledge_vector`, and `body.component_receipts`. It must classify `body.scope_vector` as preserved historical documentary material outside **positive A3 current-validation closure**, clarify the all-reference rule at this adapter, and bind A3 evidence to the exact current manifest consumed by A4. Whole-body identity verification stays complete, and every actually consumed current reference still resolves exactly.

That is a narrow owner clarification/amendment proposal, not meaning this analysis may introduce through a packet. If the owner instead intends the historical field as positive input, it must provide the exact original missing body and reconcile its legacy schema/vector with A2/B2; adding the missing body alone does not resolve that mismatch. No guessed body, identity rewrite, rehash or AB substitution is permissible.

## Concrete packet disposition

- **DATA00F1:** preserve all of record150. Record that static body production does not establish A3 consumed-reference closure; retain the missing-body/binding exception.
- **DATA03B:** retain sole TX-P and ARCH-C04 ownership, but block the positive A3 fixture and its dependent A3→A4 evidence pending the source binding. Independent current-manifest validation/publication tests remain meaningful.
- **DATA08:** retain its full A-stateful blocker. Do not omit A3, jump to A4 or count an authored successful response as executed evidence.
- **E / DATA06D:** no blanket historical-body block; `/upstream_preconditions/E/native_snapshot` supplies a distinct explicit A2/B2 + E-A starting state.
- **Root review:** record C4 as this precise source-binding gap. No resolved-case packet mutation is justified yet.

The JSON companion records exact selectors, comparisons, source-index hashes, search limits and the proposed negative. Searches covered the 159 registered effective JSON files for the three wrapper binding terms; the only other `release_candidate` occurrence is an unrelated J1 `G7.ReleaseCandidate` projection. Relevant owning protocols and canonical sections were substantively read. No canonical repository access, network, held data/metadata, runtime execution, normative edits or packet edits occurred. Only these two analysis artifacts were written in the authorized safe projection. Dispatch is not authorized.
