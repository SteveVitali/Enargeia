"""What the semantic fixture factory takes from the D203 execution journey, and from whom the
imported bodies come.

``OWNED_SELECTORS`` are the shared ``/evidence_class`` and ``/codec`` and the two semantic members
``/imports`` and ``/artifacts``, in the journey's own member order. ``ARTIFACT_ROWS`` is the exact
ordered inventory of the 59 bodies (identifier and C202 kind). The 22 ``/imports`` rows cite
bodies of the C202 review journey: ``IMPORT_ROWS`` is their exact ordered inventory, and
``imports`` takes the bodies from the pinned C202 bytes; none is copied here.
"""

from __future__ import annotations

from typing import Final

OWNED_SELECTORS: Final = ("/evidence_class", "/codec", "/imports", "/artifacts")
# The two members all three producers share, as each packet states them.
EVIDENCE_CLASS: Final = "fully invented expected execution; no production activation"
CODEC: Final = "Python sorted compact ensure_ascii JSON SHA256; own artifact.digest excluded only"
SHARED_TEXTS: Final = {"/evidence_class": EVIDENCE_CLASS, "/codec": CODEC}
JOURNEY_DOCUMENT: Final = "D203-execution-journey.json"  # the owned bodies' own document
JOURNEY_FILE: Final = "C202-contracts.json"  # the imported bodies'
JOURNEY_MEMBER: Final = "/x_review_journey"

SOURCE_TYPES: Final = (
    "NYCDOBPermitOccurrence",
    "NYCFootprintRecord",
    "NYCPLUTOContext",
    "NYCDCWPPermission",
)
RELATIONS: Final = {
    "BIN": "nyc:permit_references_footprint",
    "BBL": "nyc:footprint_represented_by_context",
    "BUSINESS": "nyc:permission_references_footprint",
}


def _artifact_rows() -> tuple[tuple[str, str], ...]:
    descriptors = (
        "frame", "ontology", "authority", "review-authority", "source-schema", "evidence-input",
        "assurance", "oracle", "charter", "input-manifest", "repair-plan", "rollback",
        "task-trace",
    )  # fmt: skip
    rows = [(f"nyc-{name}", "ArtifactDescriptor") for name in descriptors]
    for kind in SOURCE_TYPES:
        rows.append((f"view-{kind}", "SemanticEvidenceView"))
        rows.append((f"profile-{kind}", "SemanticMappingProfile"))
    rows += [
        (f"nyc-{name}", "SemanticRule")
        for name in ("validity", "null", "ambiguity", "multiplicity")
    ]
    for join, relation in RELATIONS.items():
        rows += [
            (relation, "ArtifactDescriptor"),
            (f"condition-{join}", "SemanticRule"),
            (f"evidence-{join}", "SemanticRule"),
            (f"evidence-right-{join}", "SemanticRule"),
            (f"proposal-{join}", "JoinabilityProposal"),
            (f"review-{join}", "SemanticReviewDecision"),
            (f"join-{join}", "ApprovedJoinContract"),
            (f"emit-{join}", "EmissionRule"),
        ]
    return (
        *rows,
        ("nyc-mapping", "MappingProposal"),
        ("nyc-task", "TaskPolicyVersion"),
        ("nyc-closure", "DependencyManifest"),
        ("nyc-program", "SemanticProgram"),
        ("nyc-profile-review", "SemanticReviewDecision"),
        ("nyc-compile", "CompileRecord"),
        ("nyc-evaluation", "EvaluationBinding"),
        ("nyc-replay", "ReplayImpact"),
        ("nyc-promotion", "PromotionDecision"),
        ("nyc-activation", "ActivationBinding"),
    )


ARTIFACT_ROWS: Final = _artifact_rows()
# (identifier, C202 kind, position in the review journey's artifacts), in the journey's order.
IMPORT_ROWS: Final = (
    ("fixture-budget", "BudgetProfile", 30),
    ("program-compiler_ref", "ArtifactDescriptor", 47),
    ("program-runtime_ref", "ArtifactDescriptor", 48),
    ("program-transform_library_ref", "ArtifactDescriptor", 49),
    ("program-input_schema_ref", "ArtifactDescriptor", 50),
    ("program-output_schema_ref", "ArtifactDescriptor", 51),
    ("operators-1", "OperatorRegistryVersion", 46),
    ("preserve-native", "SemanticRule", 6),
    ("contract-read", "ArtifactDescriptor", 34),
    ("implementation-read", "ArtifactDescriptor", 35),
    ("IR-input", "ArtifactDescriptor", 36),
    ("ValueResult", "ArtifactDescriptor", 37),
    ("contract-preserve_native", "ArtifactDescriptor", 38),
    ("implementation-preserve_native", "ArtifactDescriptor", 39),
    ("contract-eq", "ArtifactDescriptor", 40),
    ("implementation-eq", "ArtifactDescriptor", 41),
    ("contract-emit_assertion", "ArtifactDescriptor", 42),
    ("implementation-emit_assertion", "ArtifactDescriptor", 43),
    ("contract-emit_native_relation", "ArtifactDescriptor", 44),
    ("implementation-emit_native_relation", "ArtifactDescriptor", 45),
    ("task-policy-1-input_schema_ref", "ArtifactDescriptor", 31),
    ("task-policy-1-result_schema_ref", "ArtifactDescriptor", 32),
)
