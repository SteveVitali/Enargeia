"""The 30 selected corpus records, in the order of their planning companion, with their exact rules.

Source: the corpus planning companion's ``roots.selections`` (decoded losslessly). Only the
location (document, selector), the current semantic owner and the consumers are taken from it (the
last two are plan provenance: the owning and consuming plan items, kept as data); every body is
read from the SHA-256-pinned committed source bytes, and a test proves this table, its order and
every body equal the decoded companion.

Per record the table also fixes, from the source's own declarations (ADR-031 §3-§4):

* ``node_sha256``: the declared fixture codec's SHA-256 (``fixture-python-json-ascii/1``) of the
  whole selected node, derived from the committed bytes. It pins each body independently of its
  file, so a changed body is named even if a file pin were bypassed;
* ``identity``: the owner rule that binds the record's own digest:

  - ``e201-whole-body``: an E201 wrapper's ``body_sha256`` is the fixture-codec hash of its
    ``/body`` (E201 ``codec``; ``digest_rule: whole_body``);
  - ``d201-registry-addition``: a D201 ``/registry_additions`` row's ``ref.digest`` hashes its
    ``body`` under the declared fixture codec (its ``codec`` and ``digest_subject``);
  - ``d201-logical-artifact``: a D201 artifact body (``/correction_registry``, a schema example)
    binds its own ``/artifact`` under the D201 logical-artifact profile.

  Each is verified only through the codec (``verify_fixture_identity``,
  ``verify_logical_artifact``);
* ``inner_artifact``: an E201 wrapper whose ``/body`` carries its own D201 ``/artifact`` that
  the logical-artifact profile binds (also verified). RepairPlan ``repair-plan-control``
  (records/174) carries one that no registered codec digest subject reproduces; it is recorded, not
  verified, and the wrapper's whole-body digest stays its identity (E201 ``reference_resolution``);
* ``schema``: the registered schema the body is validated against, only where the source
  declares it (an E201 ``schema_ref``; a schema example's ``definition``; the body's own declared
  type naming a ``$defs`` entry of its contract) and only through ``schema_validator``. ``None``
  carries the reason (no declared schema, a historical pre-correction body, a registry Schema row
  with no declared JSON-Schema, or a declared type whose schema is not registered).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from engine.schemas import D201, D202

from .sources import D201_FIXTURES, D202_FIXTURES, E201_STATE, FixtureDocument


class IdentityRule(StrEnum):
    WRAPPER_WHOLE_BODY = "e201-whole-body"
    REGISTRY_ADDITION = "d201-registry-addition"
    LOGICAL_ARTIFACT = "d201-logical-artifact"


@dataclass(frozen=True, slots=True)
class CorpusSchemaAssignment:
    """A registered schema and where in the selected node its instance is."""

    uri: str  # original document URI + fragment
    target: str  # RFC 6901 pointer of the instance inside the selected node ("" = the node)
    basis: str  # the source declaration the assignment rests on


@dataclass(frozen=True, slots=True)
class CorpusSpec:
    """One pinned corpus record (location, owner rules, pins)."""

    document: FixtureDocument
    selector: str
    node_sha256: str
    identity: IdentityRule
    semantic_owner_provenance: str  # the plan item that owns the record's semantics
    consumers_provenance: tuple[str, ...]  # the plan items that consume it
    schema: CorpusSchemaAssignment | None
    note: str = ""  # why ``schema`` is None, or the inner-artifact record (records/174)
    inner_artifact: bool = False

    @property
    def location(self) -> str:
        return f"{self.document.path}#{self.selector}"


def _ref(document: str, name: str) -> str:
    return f"{document}#/$defs/{name}"


_SCHEMA_REF = "the E201 wrapper's own schema_ref"
_NO_SCHEMA = "no $defs entry of D201-contracts or D202-contracts is named {}; no schema declared"
_HISTORICAL = (
    "historical D201 /registry_additions body (pre-correction fixture-scope:1 corpus); no current "
    "schema is declared for it"
)
_SCHEMA_ROW = (
    "registry Schema row (D201 /registry_additions, kind Schema; in the current A3 closure); no "
    "JSON-Schema is declared for it"
)
_UNREGISTERED = (
    "declared type D201 EffectAllocationManifest ({}) is not registered in schema_registry "
    "(engine.schemas selects no such schema); not validated, never substituted (D-DATA00F1-2)"
)


def _wrapper(
    selector: str,
    node: str,
    kind: str,
    owner: str,
    consumers: tuple[str, ...],
    *,
    d202: bool,
    inner: bool,
    note: str = "",
) -> CorpusSpec:
    uri = _ref(D202.uri if d202 else D201.uri, kind)
    return CorpusSpec(
        E201_STATE,
        selector,
        node,
        IdentityRule.WRAPPER_WHOLE_BODY,
        owner,
        consumers,
        CorpusSchemaAssignment(uri, "/body", _SCHEMA_REF),
        note,
        inner,
    )


def _d201(
    selector: str,
    node: str,
    identity: IdentityRule,
    owner: str,
    consumers: tuple[str, ...],
    schema: CorpusSchemaAssignment | None,
    note: str = "",
) -> CorpusSpec:
    return CorpusSpec(D201_FIXTURES, selector, node, identity, owner, consumers, schema, note)


_LA = IdentityRule.LOGICAL_ARTIFACT
_RA = IdentityRule.REGISTRY_ADDITION
_A3 = ("DATA03B", "DATA08")
_REPAIR_PLAN_NOTE = (
    "inner /body/artifact digest 51e0c537… is reproduced by no registered FUND02 subject (it is "
    "the fixture-codec hash of the body without its artifact member); recorded, not verified; "
    "identity is the wrapper's whole_body digest (D-DATA00F1-3)"
)

CORPUS: Final[tuple[CorpusSpec, ...]] = (
    _wrapper(
        "/records/207",
        "c339bbd8f07ea10b0a9fc15518920aaadf45253fe949f9d8cee411386ff428ec",
        "CommitGroupReceipt",
        "DATA02A",
        ("DATA02B", "DATA08"),
        d202=False,
        inner=True,
    ),
    _d201(
        "/correction_registry/2",
        "c615f6aa41a20977b20928d86af7d12a3860d8e878e85af8b422c3c1334e2110",
        _LA,
        "DATA02C",
        ("DATA02D", "DATA08"),
        None,
        _UNREGISTERED.format("allocation-AB"),
    ),
    _wrapper(
        "/records/148",
        "83f66a1ea9b57e807fd40325ec7cf17ffeac20c4da9d999d8f3363dcb3c74f16",
        "ContentManifest",
        "DATA02C",
        ("DATA02D", "DATA08"),
        d202=True,
        inner=True,
    ),
    _d201(
        "/correction_registry/6",
        "a3e9f11716947cde97bf1eb0935b5ab04c8e6301b1bb3ed62e705c92a6b5194f",
        _LA,
        "DATA02A",
        ("DATA02D",),
        CorpusSchemaAssignment(
            _ref(D201.uri, "CommitGroupReceipt"),
            "",
            "own /artifact/kind; D201 schema example 'group-receipt' (definition "
            "CommitGroupReceipt, schema_valid true) is this exact body",
        ),
    ),
    _d201(
        "/correction_registry/10",
        "d4b631d90b23645b52abe6503d1040d6894483f6d82ed9984f44579ac5fa6bf5",
        _LA,
        "DATA02A",
        ("DATA02D", "DATA03B", "DATA04B", "DATA04D", "DATA05", "DATA05B", "DATA08"),
        CorpusSchemaAssignment(
            _ref(D201.uri, "KnowledgeVectorValidation"),
            "",
            "own /artifact/kind; D201 schema example 'vector-validation' (definition "
            "KnowledgeVectorValidation, schema_valid true) is this exact body",
        ),
    ),
    _d201(
        "/correction_registry/11",
        "3b0c9c8015ad605cdada2090c1babaad239d06b0ed050c7994c3ef1a002db978",
        _LA,
        "DATA03A",
        ("DATA03B", "DATA04B", "DATA04D", "DATA05", "DATA05B", "DATA08"),
        None,
        _NO_SCHEMA.format("Coverage"),
    ),
    _d201(
        "/correction_registry/12",
        "e0dcd19b564fd65124dc5aac15170b1389b07c6d5c04c53c3d46865e1f5eed4a",
        _LA,
        "DATA03A",
        _A3,
        None,
        _NO_SCHEMA.format("Coverage"),
    ),
    _d201(
        "/registry_additions/10",
        "97f787f1961725199c40eb4ac05b16d5ea3fe31a8c32520dfe0927a51d97f8e7",
        _RA,
        "FUND02",
        _A3,
        None,
        _SCHEMA_ROW,
    ),
    _d201(
        "/correction_registry/13",
        "e2868b7693662256deaf793f399238b7d39c6f7ab47d2be16013e4403df376c5",
        _LA,
        "DATA03A",
        _A3,
        None,
        _NO_SCHEMA.format("ValidationReceipt"),
    ),
    _d201(
        "/registry_additions/16",
        "d67ef3e69245ac5d72ade5c63e9bdb0abbed5fadc5de81186adcdf00d63cc93a",
        _RA,
        "FUND02",
        _A3,
        None,
        _SCHEMA_ROW,
    ),
    _d201(
        "/correction_registry/15",
        "e4f546ee9ebd38150b78a13a14517f8b37fda156362bbeb24c416dbfb9f8a378",
        _LA,
        "DATA03A",
        _A3,
        None,
        _NO_SCHEMA.format("ValidationReceipt"),
    ),
    _d201(
        "/registry_additions/19",
        "6fd8e4315edeb0d717ff27466b7564a18e5aaaf65a91ced0acb2f238191982e0",
        _RA,
        "FUND02",
        _A3,
        None,
        _SCHEMA_ROW,
    ),
    _d201(
        "/correction_registry/16",
        "fc5102f98965c77211762832688a576c0b52cb8b9b20c29f30f5a59a642acf22",
        _LA,
        "DATA03A",
        _A3,
        None,
        _NO_SCHEMA.format("ValidationReceipt"),
    ),
    _d201(
        "/registry_additions/13",
        "d6bd30a455b41012546514435a7102d4211b5aeaf17f73a895f78aba6269499e",
        _RA,
        "FUND02",
        _A3,
        None,
        _SCHEMA_ROW,
    ),
    _d201(
        "/correction_registry/14",
        "fdebd772fca833967b5fb7d5cd542cb52757e85196f7948b83adeaaf34873064",
        _LA,
        "DATA03A",
        _A3,
        None,
        _NO_SCHEMA.format("ValidationReceipt"),
    ),
    CorpusSpec(
        D202_FIXTURES,
        "/schema_examples/25/instance",
        "29fe323a6bde04cb1073615ed761d3acd703278b73366968a541f2361efa2b59",
        _LA,
        "DATA02A",
        ("RES04C",),
        CorpusSchemaAssignment(
            _ref(D201.uri, "CommitGroupReceipt"),
            "",
            "D202 schema example 'two-scope-accepted-receipt' definition "
            "CommitGroupReceipt (schema_valid true); D202 /$defs/"
            "CommitGroupReceipt is exactly {$ref: D201 CommitGroupReceipt}",
        ),
    ),
    _d201(
        "/correction_registry/18",
        "81581a02c741ea882e7b65090350cefc1e0e5b891fef4cb92914338a4265b506",
        _LA,
        "DATA02C",
        ("DATA08",),
        None,
        _UNREGISTERED.format("native-allocation-AB"),
    ),
    _wrapper(
        "/records/146",
        "92cc4154fed2a958fde79db6a59a7a96bf4eb5bfc4d3d1eabd8da459faee2364",
        "NormalizeResult",
        "RES01B",
        ("DATA08",),
        d202=True,
        inner=False,
    ),
    _d201(
        "/correction_registry/8",
        "16b0222fc7c48c5e56eabd148bafbdb7e06781b3b1df3df3507504b8d691cbf7",
        _LA,
        "RES04A",
        ("DATA08",),
        CorpusSchemaAssignment(
            _ref(D202.uri, "DependencyManifest"),
            "",
            "own contract_type DependencyManifest; D201-fixtures /imports names "
            "D202-contracts /$defs/DependencyManifest as the exact closed owner shape",
        ),
    ),
    _wrapper(
        "/records/206",
        "8cdec12fb0d295cb4742742790db3ab14e6182bd189d5118cfbc4d1128a4d57e",
        "CommitGroupReceipt",
        "DATA02A",
        ("DATA08",),
        d202=False,
        inner=True,
    ),
    CorpusSpec(
        E201_STATE,
        "/records/150",
        "2f5d6f829bc4136bab3d22f481b3e6d72484a786bb00e0e7e8d626dbda7257df",
        IdentityRule.WRAPPER_WHOLE_BODY,
        "DATA03B",
        ("DATA06D", "DATA08"),
        None,
        "schema_ref null: the D201 current generation validator is DATA03B's (A3 binding)",
    ),
    _d201(
        "/registry_additions/6",
        "eb8b5f1b70922ab982a42492c8ab3d433f3192708f551d6c2ec62ff5f1af9ff0",
        _RA,
        "RES03",
        ("DATA08",),
        None,
        _HISTORICAL,
    ),
    _wrapper(
        "/records/149",
        "704ab8739ebc64e3a26856ea0d597d3b953b9b81f282dd19d087c50a5cfc4231",
        "EngineReleaseManifest",
        "DATA03B",
        ("DATA08",),
        d202=False,
        inner=False,
    ),
    _wrapper(
        "/records/208",
        "659206689aa67759e3debeeec2962abcfb458e8faff2e18f0b069ebbfe1cb675",
        "EngineResultManifest",
        "DATA04B",
        ("DATA06D", "DATA08"),
        d202=False,
        inner=True,
    ),
    _d201(
        "/registry_additions/1",
        "5e5f9edd58c3d44e587175e42b6e520a06a505696a1e7baa97c337ee827f0f7d",
        _RA,
        "DATA02D",
        ("DATA08",),
        None,
        _HISTORICAL + " (the current D201 AcceptedAssertionEnvelope rejects it: it has no "
        "acceptance_group_id or record_digest)",
    ),
    _wrapper(
        "/records/153",
        "06366a4a982df86e10fe12e7a5cecd6c822dfa405003d9d6edda152f1d029f9c",
        "AcceptedAssertionEnvelope",
        "DATA02D",
        ("DATA08",),
        d202=False,
        inner=False,
    ),
    _wrapper(
        "/records/216",
        "a8244895a3d07a0ef50ebebf50ac875ab264683aa755ecc4c618ab991bf62c46",
        "EngineDeliveryReceipt",
        "DATA05",
        ("DATA05B",),
        d202=False,
        inner=True,
    ),
    _wrapper(
        "/records/174",
        "3181dbc6c078714e50dcfd3680e680fc9157c902a2ab42c5035165898ea5be0c",
        "RepairPlan",
        "RES04B",
        ("RES04E",),
        d202=True,
        inner=False,
        note=_REPAIR_PLAN_NOTE,
    ),
    _wrapper(
        "/records/178",
        "0668cd42d6efa3874c289806c9429bdeec8629372224f90377505c8816aec12a",
        "RepairRun",
        "RES04B",
        ("RES04E",),
        d202=True,
        inner=False,
    ),
    _wrapper(
        "/records/177",
        "fdc88eb6da9f6e230450a5aef8a92d0c9aaeab376403a67d1a89b1be713ffd74",
        "RepairTransition",
        "RES04B",
        ("RES04E",),
        d202=True,
        inner=True,
    ),
)

# Companion bodies whose encoding reorders object members relative to the committed source
# (equal values, like the four of the schema registry's companion, F-023), each with the exact
# pointers inside the node whose member order alone differs; everything else stays strict. The
# committed bytes stay authoritative for order (ADR-033).
KEY_ORDER_RELAXED: Final[Mapping[tuple[str, str], frozenset[str]]] = MappingProxyType(
    {(E201_STATE.path, "/records/153"): frozenset({"/body"})}
)
