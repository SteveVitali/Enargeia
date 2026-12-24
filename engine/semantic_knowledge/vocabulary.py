"""The closed vocabulary of source meaning profiles and domain knowledge packages (C202 §3, §4).

Kinds, schema URIs and lifecycles are the contracts' own: a profile is a C202
``SemanticMappingProfile`` and a package a C202 ``DomainKnowledgePackage``; their cited E201
authored artifacts are ``KnowledgeDefinition`` and ``RetrievalManifest`` versions; their exact
ontology modules are E201 ``OntologyVersion`` versions of the one ontology registry.
"""

from __future__ import annotations

from typing import Final, Literal

from engine.schemas import C202

C202_SCHEMA: Final = C202.uri
C202_VERSION: Final = C202.version
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
PROFILE_KIND: Final = "SemanticMappingProfile"
PACKAGE_KIND: Final = "DomainKnowledgePackage"
DEFINITION_KIND: Final = "KnowledgeDefinition"
MANIFEST_KIND: Final = "RetrievalManifest"
ONTOLOGY_KIND: Final = "OntologyVersion"
PROFILE_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{PROFILE_KIND}"
PACKAGE_SCHEMA_URI: Final = f"{C202_SCHEMA}#/$defs/{PACKAGE_KIND}"

# The C202 meaning claim vocabulary (``MeaningClaim``).
DIMENSIONS: Final = (
    "grain", "key", "namespace", "time_role", "unit", "missingness", "codebook",
    "source_population", "change_regime", "relationship", "identity_criterion",
)  # fmt: skip
BASES: Final = ("documented", "observed_pattern", "hypothesis", "unresolved", "contradicted")
# A basis that asserts what the source is needs support; a contradiction needs its contrary.
SUPPORTED_BASES: Final = ("documented", "observed_pattern")
# Evidence that can only ever be a hypothesis (07 §3: model output never overrides a definition).
HYPOTHESIS_CLASSES: Final = ("model_hypothesis",)
# The evidence classes each supported basis needs at least one item of (07 §4 step 1 separates
# publisher documentation, publisher data, third-party descriptions and model hypotheses):
# ``documented`` rests on documentation or a human adjudication, ``observed_pattern`` on the
# publisher's own data (ADR-179 §3).
BASIS_CLASSES: Final = {
    "documented": ("publisher_documentation", "third_party_documentation", "human_adjudication"),
    "observed_pattern": ("publisher_observation",),
}

# The authored review snapshot (``review_state``) and the owner's lifecycle of one profile
# version (C202 state transition 9): draft -> proposed -> reviewed | needs_evidence | rejected.
REVIEW_STATES: Final = ("draft", "proposed", "needs_evidence", "rejected", "reviewed")
AUTHORABLE_STATES: Final = ("draft", "proposed", "needs_evidence")
ProfileLifecycle = Literal["draft", "proposed", "needs_evidence", "rejected", "reviewed"]
# The C202 SemanticReviewDecision value each decision leaves the reviewed version in.
LIFECYCLE_OF_DECISION: Final = {
    "reviewed": "reviewed",
    "reject": "rejected",
    "needs_evidence": "needs_evidence",
}
DECISION_OF_STATE: Final = {"reviewed": "reviewed", "rejected": "reject"}

# A package version's lifecycle: authored draft, proposed for use, retired (no new use).
PackageLifecycle = Literal["draft", "proposed", "retired"]
PACKAGE_LIFECYCLES: Final = ("draft", "proposed", "retired")

# The package members that cite authored knowledge artifacts, and the kind each must name.
PACKAGE_MEMBERS: Final = (
    "artifact", "ontology_refs", "definition_refs", "source_overlay_refs", "rule_refs",
    "positive_example_refs", "counterexample_refs", "rubric_refs", "prohibited_inferences",
    "incompatibilities", "retrieval_manifest_ref",
)  # fmt: skip
DEFINITION_MEMBERS: Final = ("definition_refs", "source_overlay_refs")
# The one artifact kind each cited package member takes (closed; ADR-179 §2): definitions and
# overlays are E201 ``KnowledgeDefinition``s, rubrics E201 ``EvaluationRubric``s; the packet
# names no kind for rules, examples and counterexamples, so each has its own (D-SEM01B-5).
MEMBER_KINDS: Final = {
    "definition_refs": "KnowledgeDefinition",
    "source_overlay_refs": "KnowledgeDefinition",
    "rule_refs": "KnowledgeRule",
    "positive_example_refs": "PositiveExample",
    "counterexample_refs": "CounterExample",
    "rubric_refs": "EvaluationRubric",
}
# The members of a ``KnowledgeDefinition`` that are its meaning: two definitions of one concept
# conflict when any of them differs (names, versions and provenance refs are not meaning).
MEANING_MEMBERS: Final = (
    "definition", "identity_criteria", "temporal_meaning", "roles", "prohibited_inferences",
    "codebook_entries",
)  # fmt: skip
# The largest integer a manifest bound or priority may hold (an interoperable JSON integer).
SAFE_INTEGER: Final = 2**53 - 1
ARTIFACT_REF_MEMBERS: Final = ("id", "version", "kind", "schema_version", "digest")
# The precedence of a retrieved entry comes from where the package declares it (explicit
# ontology scope), never from its retrieval rank (RetrievalManifest ``precedence_rule``).
# A counterexample is contrary wherever else it is declared, so ``counterexample_refs`` is
# looked up first (``KnowledgePackages._declared``); the rank order is ``PRECEDENCE``.
PRECEDENCE: Final = (
    ("definition_refs", "ontology_definition"),
    ("source_overlay_refs", "source_overlay"),
    ("rule_refs", "rule"),
    ("positive_example_refs", "positive_example"),
    ("counterexample_refs", "counterexample"),
    ("rubric_refs", "rubric"),
)
SEARCH_METHODS: Final = ("lexical", "typed_concepts", "approved_embedding")
# Search methods this owner executes: no embedding or model call is ever made here.
EXECUTED_METHODS: Final = ("lexical", "typed_concepts")
