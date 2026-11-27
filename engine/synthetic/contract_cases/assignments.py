"""The 83 C202 fixture-schema assignments, in companion order: 66 journey artifacts, then the 7
``/x_review_correction_instances``, then the 10 ``/schema_instance_checks``.

Source: ``docs/build/planning/v09/packets/DATA00F0/companion.json``
``roots.c202_fixture_schema_adapter.assignments`` (decoded losslessly). Each assignment names the
original case (``case_selector`` in ``C202-contracts.json``), its body (``<case>/instance``,
loaded by the review journey), its schema target (``C202-contracts.json#/$defs/<schema_def>``) and
the original case metadata (every case member except ``instance``, in source order, with its
types). The metadata is pinned here so a changed expectation in the loaded fixture is detected;
a test proves this table equals the companion and the original source cases.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from engine.schemas import C202

# Provenance: the build ticket the companion names as owner of the case bodies (the review
# journey), kept as data from the companion's ``fixture_body_owner``.
FIXTURE_BODY_PROVENANCE: Final = "SEM00F"
# Case groups in assignment order: (C202 selection, list pointer inside it).
GROUPS: Final = (
    ("/x_review_journey", "/artifacts"),
    ("/x_review_correction_instances", ""),
    ("/schema_instance_checks", ""),
)


@dataclass(frozen=True, slots=True)
class FixtureSchemaAssignment:
    """One original C202 case: where its body is and which registered schema validates it."""

    case_selector: str
    row_sha256: str  # the original case row under the declared C202 fixture codec
    _metadata: Mapping[str, Any] = field(repr=False)

    @property
    def body_selector(self) -> str:
        return f"{self.case_selector}/instance"

    @property
    def group(self) -> str:
        """The C202 list holding the case (``/x_review_journey/artifacts``, ...)."""
        return self.case_selector.rpartition("/")[0]

    @property
    def index(self) -> int:
        return int(self.case_selector.rpartition("/")[2])

    @property
    def schema_def(self) -> str:
        return str(self._metadata["schema_def"])

    @property
    def schema_selector(self) -> str:
        return f"/$defs/{self.schema_def}"

    @property
    def schema_target(self) -> str:
        return f"{C202.path}#{self.schema_selector}"

    @property
    def case_id(self) -> str:
        return str(self._metadata["id"])

    @property
    def expected_valid(self) -> bool:
        return self._metadata["expected_valid"] is True

    def metadata(self) -> dict[str, Any]:
        """A fresh copy of the original case metadata (source member order)."""
        return dict(self._metadata)


def _case(case_selector: str, row_sha256: str, metadata: dict[str, Any]) -> FixtureSchemaAssignment:
    return FixtureSchemaAssignment(case_selector, row_sha256, MappingProxyType(dict(metadata)))


CASE_ASSIGNMENTS: Final[tuple[FixtureSchemaAssignment, ...]] = (
    _case(
        "/x_review_journey/artifacts/0",
        "8e822f6bac02d7039fb86ec44d998c4845e531d894b495ecb4aef18e0516ddd4",
        {
            "id": "view-permit-0007",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/1",
        "dcc4587f83733e6bf680e0a78002b982a22b71e2ff7fe694f145b5bd1a5d5380",
        {
            "id": "positive-sample-only",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/2",
        "0d98d1c4eb904a9d3773da0cc62bbe6cbd7546626a76f24cdae9119dad0a9eeb",
        {
            "id": "permit-profile-1-assurance_policy_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/3",
        "bf56520f231af30fff60baf4be406acfa9d94134471bfbdafc967cdc9d23118f",
        {
            "id": "permit-profile-1",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/4",
        "09b37fe55ed3c4ea2294ef19a30bc331b7c382161213e1c265c460d9881cdbb1",
        {
            "id": "licence-profile-1-assurance_policy_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/5",
        "b693dbc9a920dfa891416ff878c30d057f78e913ef062bdc3122ee16060dc6af",
        {
            "id": "licence-profile-1",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/6",
        "59967a5b6c69bbec062aa50dea98a7da1fd1dfae485e28d56b3edd0195c537a4",
        {
            "id": "preserve-native",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/7",
        "68e42da9b885c7028ee71a93086abe4c2cf5be904276806b8c11a174855c088d",
        {
            "id": "status-selector",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/8",
        "1d18a369dafe47e51132bfde63e39b362363d4003e82dc6f09702e9a7370919c",
        {
            "id": "crossref-selector",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/9",
        "5d7180ee12937b815b151d3364085ebf58c3eba02366dc4dd8f7385a1a0b9498",
        {
            "id": "unknown-validity",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/10",
        "da9a430e435f14f8db8ddb039e2c9edc89b91c278fe9458a212d0e3e9afc9887",
        {
            "id": "crossref-equality",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/11",
        "d9c6fbb44b181f3d2c56aed064eaf22497bc00c3806c6b5c8c54e0375d5358c0",
        {
            "id": "null-abstain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/12",
        "42eb7a7c3127a8794cc102d00ab9d1be5aaa15eb43bd65118c5f282a64a8c75e",
        {
            "id": "ambiguity-abstain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/13",
        "221516a46e93ac3cbb9def4674cad16bda8718a96c5ae61876f701a14de7fd5d",
        {
            "id": "relation-witness-grain",
            "schema_def": "SemanticRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/14",
        "b464c80906a77622a857db012ccf521e4048f8005c1f8112d6b614cf5f9b3e46",
        {
            "id": "predicate.source_permit_status",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/15",
        "8f1e16ae7fe5cc7d999ee3bd25abc1a7429745aebc0be0e8ab8949bac94847f6",
        {
            "id": "predicate.review_pending",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/16",
        "f25fdad8757166eea648cd84da152f21eaf80d08574439440006249ab06cecd2",
        {
            "id": "predicate.source_declared_shared_site",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/17",
        "887d4f69f00426c3529169e57d9264a53b4a03a306ee3fa98c88b3710fedbbcc",
        {
            "id": "emit-native-status",
            "schema_def": "EmissionRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/18",
        "fce90c5b67475e0b595dd9dd6d67d546bd856e9f5a16d2e302135cd7cabd20f3",
        {
            "id": "emit-scoped-relation",
            "schema_def": "EmissionRule",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/19",
        "6c8bfe424c4a0de9ea8597e1f6df7f085563132db0aaafb8afd3148549d34a79",
        {
            "id": "P-paused-counterexample",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/20",
        "aa03404aaa93e77e05b76170d719af2600e766de38f0d0b9545bedf164149eaf",
        {
            "id": "join-proposal-1-diagnostic_manifest_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/21",
        "f1f676ad6d9e37ab170d117f9f8180aec7f1f7dbad9c9d5b0bdb55389a47c45c",
        {
            "id": "join-proposal-1-counterexample_refs-item",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/22",
        "82fe018263315fe0ed0a51f8c6f0d450aea5d0e8c8558f52188ed5c3ab303ff8",
        {
            "id": "join-proposal-1",
            "schema_def": "JoinabilityProposal",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/23",
        "856be1860d8013beb02a9ebffa9da0efb9db75e165a1a07af0c21b59a694a35a",
        {
            "id": "ontology-H3-H4",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/24",
        "8879291e2dbbeb317b3c4d2e41496b1d9dd6115714f48fd61b0487d900c56d43",
        {
            "id": "author-trace",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/25",
        "c57010ef7066aa15b915118796fb4298f0c8f21633e83c98bf2a343082076833",
        {
            "id": "mapping-proposal-1",
            "schema_def": "MappingProposal",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/26",
        "f70a365e45d8dd7f955d14e4899830b15399f338ae2644a18d5a930e67270656",
        {
            "id": "reviewer-role",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/27",
        "5433bbb048f178a5f5ec53941263ffa8a36ee76cffb98fc961c239b16c7ef119",
        {
            "id": "profile-review-1",
            "schema_def": "SemanticReviewDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/28",
        "31291e43099f2650ff00f615e4d5f8c48ac642296b2b3247dd58f1546434f415",
        {
            "id": "join-review-1",
            "schema_def": "SemanticReviewDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/29",
        "0dbdffa058e14be1de5e3e184d08504e7b7363af2cdda60fad53aa136ac54fc4",
        {
            "id": "approved-join-1",
            "schema_def": "ApprovedJoinContract",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/30",
        "42eab64fb6e017f646f51b3e408665815037635ddb70c494e96ff81210899e62",
        {
            "id": "fixture-budget",
            "schema_def": "BudgetProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/31",
        "1cd98a93453bc1bdbfc8fb1fc9af67cca2cc77a1b94eff0429dd3b5e11540166",
        {
            "id": "task-policy-1-input_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/32",
        "a11b95af74f19ff751efce85e640368a95c1e472bcfc2ca773f504873d683e2c",
        {
            "id": "task-policy-1-result_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/33",
        "dac3ee691d4f44552c2cb0378d1bdd98edcb6588327952f560daa6bf41c62832",
        {
            "id": "task-policy-1",
            "schema_def": "TaskPolicyVersion",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/34",
        "e8cc465180696fa038fb7fcd7bcb8eeb759795f4609085ec6cd797a2c3c1bc4f",
        {
            "id": "contract-read",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/35",
        "0dea4faa760c0d76aa1d0df791d8e607135ac598b6db09eaffae15100e539296",
        {
            "id": "implementation-read",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/36",
        "c5c4d21dd7b3ca9cf3e82debfb3891ca371bc8b97ff6fa5679be5645102bfbe6",
        {
            "id": "IR-input",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/37",
        "8bec1b23998cd692a2b8e65e6933f426099f6e1c136feef2c1397866d0906657",
        {
            "id": "ValueResult",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/38",
        "b7a2edf0ccaa7c049f9ff58f1ad19f5a6823aa5a245dacc644640ef3cc85314f",
        {
            "id": "contract-preserve_native",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/39",
        "522c41eb81753fc7977ff2fd3b50e65ea836feb33861c496767544836ca7c8fb",
        {
            "id": "implementation-preserve_native",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/40",
        "1f0abc43cceffcb64888faeeed712d2ad66d8f068c65ad46d658739b3bbf2a91",
        {
            "id": "contract-eq",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/41",
        "bb409a238b15bc9d379121ec2585e777acd03f5ab506bc3a15b63f5117845427",
        {
            "id": "implementation-eq",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/42",
        "fe3b7a0b656e625aed95aace9c1c681706750423ac32fa72dec342ee39b48acc",
        {
            "id": "contract-emit_assertion",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/43",
        "c1a6643c49de0ea82ade9a97c2810011e6029a8403a8a14d272bc504c6ad5bdf",
        {
            "id": "implementation-emit_assertion",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/44",
        "297b43de38396d0d3acdeed11d5d95946cce4de0aa966e726e6be465853aff4f",
        {
            "id": "contract-emit_native_relation",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/45",
        "69196b4caf344988e3fcc59e37c27568f159a9559c134c4f15da4cb48bd10a42",
        {
            "id": "implementation-emit_native_relation",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/46",
        "6623849f2083b64d17030f02405711ed497ec2768751e10837b84fe45d13fbef",
        {
            "id": "operators-1",
            "schema_def": "OperatorRegistryVersion",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/47",
        "fb9c1d23b1344ca43490bda23f775c14a5abbec8f8d8dd68b5f602859300698b",
        {
            "id": "program-compiler_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/48",
        "d9f29aef5bbba8149f5b106f915f82f10b78478a9d63885bd35fda3222209a71",
        {
            "id": "program-runtime_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/49",
        "af6648ed7afa52acc591669f6f2afbfd41b43f57b6b86d22e0d3e1070079d801",
        {
            "id": "program-transform_library_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/50",
        "6ec46284fb611bcbedb827e126563be0518489b8f44da3dcd485a7f74d502042",
        {
            "id": "program-input_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/51",
        "ca6adcd211ce85b25e9406873ab6bdbfaa6e47eab5e99296d6b6fa7a44b0cb31",
        {
            "id": "program-output_schema_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/52",
        "1cde4942e835c8dfff5139f93c87a1d91fffe72193b15b40fc418c944958b8a6",
        {
            "id": "dependency-closure-1",
            "schema_def": "DependencyManifest",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/53",
        "f07298d2df2efbfe7019edbaf50da65642a6a1a875e50c6548fcf9792f244f14",
        {
            "id": "program-1",
            "schema_def": "SemanticProgram",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/54",
        "20afe6502a80dd1844ff1ea130f4846dcb2c579c7858ce7efa4934376c8049ad",
        {
            "id": "compile-1",
            "schema_def": "CompileRecord",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/55",
        "50f9d47e1d690c607699bf3dd1261c23046069f94ed2a33b1119760eb908eab4",
        {
            "id": "fixture-charter",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/56",
        "9d5d08c3611fba76a5d8be8ba734339e10000bf96f07372720b645082c6d0337",
        {
            "id": "fixture-oracle",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/57",
        "2a84077c0854e8d293872de24c0235dc49f81613f4e2fa05c5fb9de82a0cbd96",
        {
            "id": "fixture-inputs",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/58",
        "4e2fbfe13081f43e993c2a215a6596a2a4167c9d7df84104fc3683b5ee60e9af",
        {
            "id": "evaluation-1",
            "schema_def": "EvaluationBinding",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/59",
        "86d3fc0b508d201c669bf441830c9f51345e122b7de042239969e9badf107b0b",
        {
            "id": "repair-plan",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/60",
        "fecf30107d6f105065c40423505ab3f454ca463fe9d090137d7119b0b53a6398",
        {
            "id": "replay-impact-1",
            "schema_def": "ReplayImpact",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/61",
        "3995c74258bf23771be5bbb7ead3dfad4557a3e9e24f10dceec85442f91778cd",
        {
            "id": "fixture-authority",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/62",
        "50a25bb9da8b088c9ce848f6c51fd25aba5c264f7ce5e640f0a588bc99b06adf",
        {
            "id": "fixture-promotion-1-rollback_plan_ref",
            "schema_def": "ArtifactDescriptor",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/63",
        "839565150968dbb28c587e027e389b605a8c83cc3eb939730c99c2fabd27004d",
        {
            "id": "fixture-promotion-1",
            "schema_def": "PromotionDecision",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/64",
        "79c14664c115908e82c10d82f3fa2df3ad3d5a210893b9151dc8fd50531665b2",
        {
            "id": "activation-1",
            "schema_def": "ActivationBinding",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_journey/artifacts/65",
        "116d24d72182940041e6959db02be6ea3c3c6a6177783c07658d94fd6ab23c20",
        {
            "id": "view-licence-L001",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_design_expected_unexecuted",
        },
    ),
    _case(
        "/x_review_correction_instances/0",
        "7799ced5dcfa5cfbe01c382e8d0102b27c1e1bfafdb1b8fc1a3331b591ed4ebd",
        {"id": "R2-native-ready", "schema_def": "C201Packet", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/1",
        "447fb04236dfaa34bc947e9e4493195bdf441be35fb2b2f0b3d61b3a2a6ce0d1",
        {"id": "R1-execution", "schema_def": "ExecutionRequest", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/2",
        "32ceb897fcfa8b6f52e193c3b4f8fdecf560e89d424fe4603206aed88a22e8f9",
        {
            "id": "R1-partial-status-output",
            "schema_def": "AssertionProposalV2",
            "expected_valid": True,
        },
    ),
    _case(
        "/x_review_correction_instances/3",
        "5f71e03e3f6fdabe1bc39349062743883e1930b0df193c85cbcede0861be081e",
        {
            "id": "R1-scoped-join-output",
            "schema_def": "AssertionProposalV2",
            "expected_valid": True,
        },
    ),
    _case(
        "/x_review_correction_instances/4",
        "7eefee35022341378f7683f72af6389a6ba8d22c53b040f323b22fe05618f70b",
        {"id": "R1-emission-batch", "schema_def": "EmissionBatch", "expected_valid": True},
    ),
    _case(
        "/x_review_correction_instances/5",
        "0b4ee791e74c20fd3cd29964ad2b64541aa89d4527876ecfb67ca659bea0610b",
        {
            "id": "R1-no-invented-commit",
            "schema_def": "AssertionProposalV2",
            "expected_valid": False,
        },
    ),
    _case(
        "/x_review_correction_instances/6",
        "af4f337219d08334725a78ce2acc8d188f4b631b1cf1dc081afb3860579f1a3d",
        {"id": "R1-no-self-activation", "schema_def": "ActivationBinding", "expected_valid": False},
    ),
    _case(
        "/schema_instance_checks/0",
        "265f98ad36ae04a7941f129146dda36e3c26f4148d006248b74a76a79eb319d1",
        {
            "id": "SEAM-PACKET-POS",
            "schema_def": "C201Packet",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Metadata-only source-understanding intake; no actual source truth",
        },
    ),
    _case(
        "/schema_instance_checks/1",
        "6f818c4bc0acfb783ada37354ac78a184c844e9193288ce4b3f8a62807fa1de5",
        {
            "id": "SEAM-RECEIPT-POS",
            "schema_def": "ConsumerReceipt",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Accepted for semantic authoring; semantic_activation_claim remains false",
        },
    ),
    _case(
        "/schema_instance_checks/2",
        "1543e5be31aaad7664cf8562003e9ea961acdb3789a0665b8f820f51e830251c",
        {
            "id": "SEAM-VIEW-POS",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": (
                "Derived view binds original structured C201 digest without widening authority"
            ),
        },
    ),
    _case(
        "/schema_instance_checks/3",
        "6e694a7cb8f7bd1e4524df5f75a9878ea4d475fd59a94fd254ada0ba5963c067",
        {
            "id": "SEAM-PROFILE-POS",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Unknown grain remains needs_evidence with no activation",
        },
    ),
    _case(
        "/schema_instance_checks/4",
        "904a1acce3f93ee06394fb72e243a8cadaaf3a4efd509fa270fca76ed7c674ef",
        {
            "id": "SEAM-NEED-POS",
            "schema_def": "EvidenceNeed",
            "expected_valid": True,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Typed proposal to admission owner; no fetch",
        },
    ),
    _case(
        "/schema_instance_checks/5",
        "2f353689e8c253a1c838bff23bf93efdf9ff195acce116be84ed82918b10044d",
        {
            "id": "SEAM-BATCH-NEG",
            "schema_def": "C201Packet",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "NativeBatchReady cannot have null accepted_batch",
        },
    ),
    _case(
        "/schema_instance_checks/6",
        "b387301651450842fc2d6a61e8aba774852b93bfa243aaf0ddaa668df3f4f25e",
        {
            "id": "SEAM-RECEIPT-NEG",
            "schema_def": "ConsumerReceipt",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Intake receipt cannot grant semantic activation",
        },
    ),
    _case(
        "/schema_instance_checks/7",
        "616779ca523dbecc7b9571e986dc08aa488777f0221e662ada329c7f3f6109f6",
        {
            "id": "SEAM-VIEW-NEG",
            "schema_def": "SemanticEvidenceView",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Derived semantic view cannot lose exact upstream packet",
        },
    ),
    _case(
        "/schema_instance_checks/8",
        "f3dfa7b70a77e9319d476b5fc2b59f08bc7971540cdd940788fdaf7f0134b092",
        {
            "id": "SEAM-PROFILE-NEG",
            "schema_def": "SemanticMappingProfile",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Unsupported author-controlled activation state rejected",
        },
    ),
    _case(
        "/schema_instance_checks/9",
        "1545456f4780ee85f3e48ef4d4c754dea7934ddbabae964c57f484a64f6b73cf",
        {
            "id": "SEAM-NEED-NEG",
            "schema_def": "EvidenceNeed",
            "expected_valid": False,
            "evidence_class": "synthetic_schema_fixture_unexecuted",
            "reason": "Evidence gap cannot authorize acquisition",
        },
    ),
)
