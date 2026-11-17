"""The 30 selected fixture records, in companion order, and the schema each is validated against.

Only ``(document, selector)`` plus what the sources themselves declare is listed: every body is
read from the SHA-256-pinned original bytes, and a test proves this table, its order, owners and
consumers and every body equal the decoded DATA00F1 companion.

Each selection's *form* is the registry it comes from, which fixes its identity and digest rule
(``factory`` checks them):

* ``e201-record``: an E201 wrapper ``{kind, id, version, schema_ref, body, body_sha256, ...}``;
  identity digest ``body_sha256`` over ``body`` (``digest_rule: whole_body``, the file's declared
  ``codec``: the FUND02 fixture codec ``fixture-python-json-ascii/1``);
* ``d201-registry-addition``: ``{ref, body, codec, digest_subject}``; ``ref.digest`` over ``body``
  under the item's own declared ``codec``;
* ``d201-correction``: a D201 owner record carrying its own ``artifact`` VersionRef; digest under
  D201's logical-artifact digest profile (08_data_platform.md §4.2: the record minus only
  ``/artifact/digest``);
* ``d202-schema-example``: a D202 ``/schema_examples/N/instance`` owner record (the same profile),
  whose example metadata (``definition``, ``schema_valid``) is pinned too.

Schema targets are pinned by registered URI, version and document digest, and resolved through the
DATA00F0 composed registry only (a wrong or unregistered target is refused, never substituted).
The basis of each target is the source's own declaration (wrapper ``schema_ref``, owner kind, a
D201 fixture ``imports`` entry, or an exact D202 ``$ref`` alias). A record whose source declares no
schema has ``schema=None`` and a stated reason; two records whose source schema exists but is not
registered are ``UNREGISTERED`` (D-DATA00F1-2): the factory does not claim their schema validity.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

from engine.foundation.fund02.refs import VersionRef

from .sources import D201_FIXTURES, D202_FIXTURES, E201_STATE, FixtureDocument

Form = Literal["e201-record", "d201-registry-addition", "d201-correction", "d202-schema-example"]

D201_URI: Final = "urn:enargeia:phase2:D201:contracts:1"
D201_DIGEST: Final = "716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13"
D202_URI: Final = "urn:enargeia:engine-phase2:D202:contracts:1"
D202_DIGEST: Final = "7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae"


@dataclass(frozen=True, slots=True)
class SchemaTarget:
    """A registered schema entry pinned by its original URI, version and document digest."""

    uri: str  # full entry URI, ``<document $id>#/$defs/<Name>``
    version: str
    digest: str
    basis: str  # what in the source declares this schema


def _d201(name: str, basis: str) -> SchemaTarget:
    return SchemaTarget(f"{D201_URI}#/$defs/{name}", "1", D201_DIGEST, basis)


def _d202(name: str, basis: str) -> SchemaTarget:
    return SchemaTarget(f"{D202_URI}#/$defs/{name}", "1", D202_DIGEST, basis)


WRAPPER: Final = "the wrapper's own schema_ref"
OWNER_KIND: Final = "the record's artifact kind is this D201 owner type"
NO_SOURCE_SCHEMA: Final = "no-source-schema"
UNREGISTERED: Final = "unregistered-source-schema"


@dataclass(frozen=True, slots=True)
class FixtureSelection:
    """One selected record: where it is, its form, its schema and its declared consumers."""

    document: FixtureDocument
    selector: str
    form: Form
    current_semantic_owner: str
    consumers: tuple[str, ...]
    schema: SchemaTarget | None
    no_schema: str | None = None  # NO_SOURCE_SCHEMA or UNREGISTERED, with ``schema=None``
    no_schema_reason: str = ""

    def __post_init__(self) -> None:
        if (self.schema is None) == (self.no_schema is None):
            raise ValueError(f"{self.selector}: exactly one of schema / no_schema is required")
        if self.no_schema is not None and (
            self.no_schema not in (NO_SOURCE_SCHEMA, UNREGISTERED) or not self.no_schema_reason
        ):
            raise ValueError(f"{self.selector}: a missing schema needs a kind and a reason")

    @property
    def key(self) -> tuple[str, str]:
        return (self.document.path, self.selector)


def _e201(n: int, owner: str, consumers: tuple[str, ...], schema: SchemaTarget | None,
          reason: str = "") -> FixtureSelection:  # fmt: skip
    if schema is None:
        return FixtureSelection(E201_STATE, f"/records/{n}", "e201-record", owner, consumers,
                                None, NO_SOURCE_SCHEMA, reason)  # fmt: skip
    return FixtureSelection(E201_STATE, f"/records/{n}", "e201-record", owner, consumers, schema)


def _correction(n: int, owner: str, consumers: tuple[str, ...], schema: SchemaTarget | None,
                no_schema: str | None = None, reason: str = "") -> FixtureSelection:  # fmt: skip
    return FixtureSelection(D201_FIXTURES, f"/correction_registry/{n}", "d201-correction", owner,
                            consumers, schema, no_schema, reason)  # fmt: skip


def _addition(n: int, owner: str, consumers: tuple[str, ...], reason: str) -> FixtureSelection:
    return FixtureSelection(D201_FIXTURES, f"/registry_additions/{n}", "d201-registry-addition",
                            owner, consumers, None, NO_SOURCE_SCHEMA, reason)  # fmt: skip


_A3: Final = ("DATA03B", "DATA08")
_A3_WIDE: Final = ("DATA03B", "DATA04B", "DATA04D", "DATA05", "DATA05B", "DATA08")
_COVERAGE: Final = "kind Coverage: no $defs Coverage in C201/C202/D201/D202/E201 contracts"
_RECEIPT: Final = "kind ValidationReceipt: no $defs ValidationReceipt in any contract"
_SCHEMA_KIND: Final = "kind Schema (a component schema identity): no $defs Schema in any contract"
_ALLOCATION: Final = (
    "D201 $defs/EffectAllocationManifest (and EffectAllocation, AllocationPartition) exists in the "
    "source but is not registered in the DATA00F0 composed registry; schema validity unclaimed "
    "(D-DATA00F1-2)"
)

CORPUS_SELECTIONS: Final[tuple[FixtureSelection, ...]] = (
    _e201(207, "DATA02A", ("DATA02B", "DATA08"), _d201("CommitGroupReceipt", WRAPPER)),
    _correction(2, "DATA02C", ("DATA02D", "DATA08"), None, UNREGISTERED, _ALLOCATION),
    _e201(148, "DATA02C", ("DATA02D", "DATA08"), _d202("ContentManifest", WRAPPER)),
    _correction(6, "DATA02A", ("DATA02D",), _d201("CommitGroupReceipt", OWNER_KIND)),
    _correction(
        10, "DATA02A", ("DATA02D", *_A3_WIDE), _d201("KnowledgeVectorValidation", OWNER_KIND)
    ),
    _correction(11, "DATA03A", _A3_WIDE, None, NO_SOURCE_SCHEMA, _COVERAGE),
    _correction(12, "DATA03A", _A3, None, NO_SOURCE_SCHEMA, _COVERAGE),
    _addition(10, "FUND02", _A3, _SCHEMA_KIND),
    _correction(13, "DATA03A", _A3, None, NO_SOURCE_SCHEMA, _RECEIPT),
    _addition(16, "FUND02", _A3, _SCHEMA_KIND),
    _correction(15, "DATA03A", _A3, None, NO_SOURCE_SCHEMA, _RECEIPT),
    _addition(19, "FUND02", _A3, _SCHEMA_KIND),
    _correction(16, "DATA03A", _A3, None, NO_SOURCE_SCHEMA, _RECEIPT),
    _addition(13, "FUND02", _A3, _SCHEMA_KIND),
    _correction(14, "DATA03A", _A3, None, NO_SOURCE_SCHEMA, _RECEIPT),
    FixtureSelection(
        D202_FIXTURES,
        "/schema_examples/25/instance",
        "d202-schema-example",
        "DATA02A",
        ("RES04C",),
        _d201(
            "CommitGroupReceipt",
            "example definition CommitGroupReceipt: D202 $defs/CommitGroupReceipt is exactly "
            '{"$ref": "D201-contracts.json#/$defs/CommitGroupReceipt"}',
        ),
    ),
    _correction(18, "DATA02C", ("DATA08",), None, UNREGISTERED, _ALLOCATION),
    _e201(146, "RES01B", ("DATA08",), _d202("NormalizeResult", WRAPPER)),
    _correction(
        8,
        "RES04A",
        ("DATA08",),
        _d202(
            "DependencyManifest",
            "D201-fixtures /imports/1 names D202 $defs/DependencyManifest (closed owner shape)",
        ),
    ),
    _e201(206, "DATA02A", ("DATA08",), _d201("CommitGroupReceipt", WRAPPER)),
    _e201(
        150,
        "DATA03B",
        ("DATA06D", "DATA08"),
        None,
        "generation wrapper: schema_ref is null (A3 binding: no schema for record150)",
    ),
    _addition(
        6, "RES03", ("DATA08",), "kind ResolutionView: no $defs ResolutionView in any contract"
    ),
    _e201(149, "DATA03B", ("DATA08",), _d201("EngineReleaseManifest", WRAPPER)),
    _e201(208, "DATA04B", ("DATA06D", "DATA08"), _d201("EngineResultManifest", WRAPPER)),
    _addition(
        1,
        "DATA02D",
        ("DATA08",),
        "kind AssertionVersion: no $defs AssertionVersion in any contract (its body's "
        "self-declared contract_type AcceptedAssertionEnvelope is not its registered kind; "
        "D-DATA00F1-3)",
    ),
    _e201(153, "DATA02D", ("DATA08",), _d201("AcceptedAssertionEnvelope", WRAPPER)),
    _e201(216, "DATA05", ("DATA05B",), _d201("EngineDeliveryReceipt", WRAPPER)),
    _e201(174, "RES04B", ("RES04E",), _d202("RepairPlan", WRAPPER)),
    _e201(178, "RES04B", ("RES04E",), _d202("RepairRun", WRAPPER)),
    _e201(177, "RES04B", ("RES04E",), _d202("RepairTransition", WRAPPER)),
)

# Example metadata of the one D202 schema example (``/schema_examples/25`` minus ``instance``).
D202_EXAMPLE_METADATA: Final = {
    "id": "two-scope-accepted-receipt",
    "definition": "CommitGroupReceipt",
    "schema_valid": True,
    "semantic_guard": (
        "Every member matches actual participant commit/job/fence/outbox; exact frontier and "
        "complete group required."
    ),
}
# The exact D202 alias that makes D201 CommitGroupReceipt the example's schema.
D202_COMMIT_GROUP_RECEIPT_ALIAS: Final = {"$ref": "D201-contracts.json#/$defs/CommitGroupReceipt"}

# Companion bodies whose members are reordered relative to the original, with equal values (the
# companion encoding; LEDGER F-023 pattern). Only these compare by JSON object equality.
KEY_ORDER_RELAXED: Final[frozenset[tuple[str, str]]] = frozenset(
    {(E201_STATE.path, "/records/153")}
)

# The declared identity of every selected record (its registry's own kind/id/version/digest), so a
# different self-consistent record at a selector is a substitution, refused by the factory.
CORPUS_IDENTITIES: Final[Mapping[tuple[str, str], VersionRef]] = MappingProxyType(
    {
        (E201_STATE.path, "/records/207"): VersionRef(
            "CommitGroupReceipt",
            "group-G1",
            "1",
            "d09d8485a4874e10051a79d7f4645a39a51e2e44ba809c2976dfebcefecb92cc",
        ),
        (D201_FIXTURES.path, "/correction_registry/2"): VersionRef(
            "EffectAllocationManifest",
            "allocation-AB",
            "1",
            "cbcad40579ace8695a97391bcbc024610345c4ccdaf8d7230d32e2f6971269e8",
        ),
        (E201_STATE.path, "/records/148"): VersionRef(
            "ContentManifest",
            "accepted-content",
            "1",
            "3d16e789e07e0a263dad0d4bbcc683a37a9426c07ecb72e871f536151330eac3",
        ),
        (D201_FIXTURES.path, "/correction_registry/6"): VersionRef(
            "CommitGroupReceipt",
            "G2-receipt",
            "1",
            "fca54188cc75f1f929f2562d481c31c2f3c43839841e063f4cf6aa66fe98fe6b",
        ),
        (D201_FIXTURES.path, "/correction_registry/10"): VersionRef(
            "KnowledgeVectorValidation",
            "vector-AB2",
            "1",
            "49a093f4f8ba8bd10bd490dc3899f8f30e47051efa09dfe2ddf6d4e445015646",
        ),
        (D201_FIXTURES.path, "/correction_registry/11"): VersionRef(
            "Coverage",
            "coverage-A",
            "1",
            "f1b93b4d5aa2758086e9eb0feffcceb27884b89e852cfd8040a924987e47ee45",
        ),
        (D201_FIXTURES.path, "/correction_registry/12"): VersionRef(
            "Coverage",
            "coverage-B",
            "1",
            "cd80964ffdf3f4f0fc95a389fc2bd021734a551fb4fb9438e315684ae76497ab",
        ),
        (D201_FIXTURES.path, "/registry_additions/10"): VersionRef(
            "Schema",
            "fixture-canonical_manifest-schema",
            "1",
            "c2ef3b392ccba48ec11272549816a9b60e2dba8552ab74195cc5b1f4f8f00384",
        ),
        (D201_FIXTURES.path, "/correction_registry/13"): VersionRef(
            "ValidationReceipt",
            "AB2-canonical_manifest-validated",
            "1",
            "c00d8e26b2926fd4ae10c7d889419e48ee53f9bdf99ccbdfa2f4c0f6e8ff532d",
        ),
        (D201_FIXTURES.path, "/registry_additions/16"): VersionRef(
            "Schema",
            "fixture-key_index-schema",
            "1",
            "6d9563fc5f4e4a06f9454297d5f285376e1243529bed1b2be5e6470360dedf4b",
        ),
        (D201_FIXTURES.path, "/correction_registry/15"): VersionRef(
            "ValidationReceipt",
            "AB2-key_index-validated",
            "1",
            "a0c767cb7f2d9db84320d1fd7bc4e0d50f68e979a847b75458f92f7c9060c86d",
        ),
        (D201_FIXTURES.path, "/registry_additions/19"): VersionRef(
            "Schema",
            "fixture-lineage_index-schema",
            "1",
            "5ccaf6f05308feee4fc38525689723c9a9b8458277534977762a4b91f8488bca",
        ),
        (D201_FIXTURES.path, "/correction_registry/16"): VersionRef(
            "ValidationReceipt",
            "AB2-lineage_index-validated",
            "1",
            "8ce5158122485741e0b297c17c0959181f9ae4225bb3a04e8e078ab185aaac9e",
        ),
        (D201_FIXTURES.path, "/registry_additions/13"): VersionRef(
            "Schema",
            "fixture-pg_serving-schema",
            "1",
            "6500915df838448131e96221c6d2bbc800810a655702f472c7069bd606adfbcd",
        ),
        (D201_FIXTURES.path, "/correction_registry/14"): VersionRef(
            "ValidationReceipt",
            "AB2-pg_serving-validated",
            "1",
            "fe832eb9e197af1af152bfb5d0e16f0b52f0062b26a71e259ad6939844e43095",
        ),
        (D202_FIXTURES.path, "/schema_examples/25/instance"): VersionRef(
            "CommitGroupReceipt",
            "receipt-AB",
            "1",
            "0bb87ed6936b5cbf46f2f55ee56496c790c452682748780921e38216cd6c0d38",
        ),
        (D201_FIXTURES.path, "/correction_registry/18"): VersionRef(
            "EffectAllocationManifest",
            "native-allocation-AB",
            "1",
            "8a3a08460153e99a719a32d65af4c4b89c57bff5813daee41e1500352340bdc0",
        ),
        (E201_STATE.path, "/records/146"): VersionRef(
            "NormalizeResult",
            "normalize-result",
            "1",
            "5560e35092bfa74f94c6742165621ddae1b41ccb45fc3bb821b75b25ac0360ee",
        ),
        (D201_FIXTURES.path, "/correction_registry/8"): VersionRef(
            "DependencyManifest",
            "lineage-AB",
            "1",
            "9f8fec92dc37a04aa28d098b6e2b8708bbdfd0a0ab75623982f60c94e3263c0c",
        ),
        (E201_STATE.path, "/records/206"): VersionRef(
            "CommitGroupReceipt",
            "group-G2",
            "1",
            "a3e9f11716947cde97bf1eb0935b5ab04c8e6301b1bb3ed62e705c92a6b5194f",
        ),
        (E201_STATE.path, "/records/150"): VersionRef(
            "generation",
            "fixture-generation",
            "1",
            "5d66c8be9602078f44a3b1eb8806a12c572293856f160c4cf292399c85c5392c",
        ),
        (D201_FIXTURES.path, "/registry_additions/6"): VersionRef(
            "ResolutionView",
            "fixture-no-equality",
            "1",
            "2a1bbade5e85d58a83bf7907d6be0b7ce38ebb6dcaff23fe4c01f81752b428dc",
        ),
        (E201_STATE.path, "/records/149"): VersionRef(
            "EngineReleaseManifest",
            "fixture-release-1",
            "1",
            "71b5b89d9b74443c547322c2d5ca74482190742ecf0058773415554bf2be767c",
        ),
        (E201_STATE.path, "/records/208"): VersionRef(
            "EngineResultManifest",
            "E-A-result",
            "1",
            "f6dd5593cfa8fd39489e48fa0781137fc6bb6ca3efeee2223845de9cd5f24f05",
        ),
        (D201_FIXTURES.path, "/registry_additions/1"): VersionRef(
            "AssertionVersion",
            "fixture-assertion-2",
            "1",
            "14b55d5ff135ba8d7acdd1b228a25bad31f614725a573ea68fdcf7dbb10f523a",
        ),
        (E201_STATE.path, "/records/153"): VersionRef(
            "AcceptedAssertionEnvelope",
            "fixture-assertion-2",
            "1",
            "f3ea2a8d102a79298b24ad1ca4ae6ed7d313e56bc9eec248420214df6640e27f",
        ),
        (E201_STATE.path, "/records/216"): VersionRef(
            "EngineDeliveryReceipt",
            "E-D2-completed",
            "1",
            "ac2ea4ef7ee3beb3ac49eff09f0bcf87313fac45ad4c1d361e2f088abf38e7ea",
        ),
        (E201_STATE.path, "/records/174"): VersionRef(
            "RepairPlan",
            "repair-plan-control",
            "1",
            "b3b9a8f95a0180c82e08da4fde2894f4389e7f2dbd2844d4734fbbb4090b5457",
        ),
        (E201_STATE.path, "/records/178"): VersionRef(
            "RepairRun",
            "repair-control",
            "1",
            "a36ec388374c0027769032ea0703ac1c12698089687af50882f301d3b8555347",
        ),
        (E201_STATE.path, "/records/177"): VersionRef(
            "RepairTransition",
            "repair-transition-final",
            "1",
            "21b8175fbe21d530ea4f2a43ce152d95e16410b209c83bf9e9b50acb3f04967e",
        ),
    }
)
