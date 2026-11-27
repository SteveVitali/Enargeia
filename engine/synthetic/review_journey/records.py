"""Exact handles over the validated journey: immutable bodies, typed identity lookup, schema
source assignments and the C201 native-preservation reconstruction.

Lookup is by complete identity only (kind, id, version, digest, and schema_version for a C202
ArtifactRef; a C201 Ref binds through its structured digest hex). There is no id-only or
kind/id-only lookup of a versioned body. Bodies are returned as fresh deep copies, so a consumer
cannot change the shared fixture. Every handle is synthetic fixture state: it grants no runtime
eligibility, source use, human truth or production activation.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final, Literal

from engine.codec import (
    C201Ref,
    C202ArtifactRef,
    PortNativeRef,
    VersionRef,
    parse_port_logical_ref,
    parse_producer_version_ref,
)

from .integrity import SKIPPED_KEYS, validate_journey
from .source import C202_SOURCE, JOURNEY_SELECTOR

# Provenance: the build tickets the review-journey planning packet names as owners of the 66
# artifact bodies, by schema definition (packets/SEM00F/interface-contracts.json
# fixture_schema_and_body_edges), and as owner of their schema validation (the contract cases).
# Recorded as data from that packet, never interpreted here.
SCHEMA_VALIDATION_PROVENANCE: Final = "DATA00F0"
SEMANTIC_BODY_PROVENANCE: Final[Mapping[str, str]] = MappingProxyType(
    {
        "ActivationBinding": "SEM04A",
        "ApprovedJoinContract": "SEM01C",
        "ArtifactDescriptor": "FUND01",
        "BudgetProfile": "SEM03A",
        "CompileRecord": "SEM02B",
        "DependencyManifest": "SEM02B",
        "EmissionRule": "SEM02A",
        "EvaluationBinding": "EVAL02",
        "JoinabilityProposal": "SEM01C",
        "MappingProposal": "SEM01C",
        "OperatorRegistryVersion": "SEM02A",
        "PromotionDecision": "SEM04A",
        "ReplayImpact": "SEM04A",
        "SemanticEvidenceView": "SEM01A",
        "SemanticMappingProfile": "SEM01B",
        "SemanticProgram": "SEM02B",
        "SemanticReviewDecision": "DISC01A",
        "SemanticRule": "SEM02A",
        "TaskPolicyVersion": "SEM03A",
    }
)
C201_PRESERVATION_KIND: Final = "NativePreservationProfile"
C201_PRESERVATION_SCHEMA: Final = (
    "docs/design/engine-phase2/C201-contracts.json#/$defs/NativePreservationProfile"
)


_C202: Final = "C202.ArtifactRef"
_C201: Final = "C201.Ref"
_PORT: Final = "Port_D201_VersionRef"


def _refs(value: Any) -> Iterator[dict[str, Any]]:
    """Every versioned reference occurrence (the recipe's {id, kind, version, digest})."""
    if isinstance(value, list):
        for item in value:
            yield from _refs(item)
    elif isinstance(value, dict):
        if {"id", "kind", "version", "digest"} <= set(value) and "body" not in value:
            yield value
        for key, item in value.items():
            if key not in SKIPPED_KEYS:
                yield from _refs(item)


class FixtureResolutionError(LookupError):
    """No fixture body has exactly this identity (or the identity is ambiguous)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True, slots=True)
class ArtifactSchemaAssignment:
    """Which schema source a journey artifact body belongs to. Recorded, never interpreted here."""

    artifact_id: str
    schema_def: str
    schema_source: str  # path#/$defs/<schema_def> in the pinned C202 source
    # provenance: the planning packet's owner tickets (``SCHEMA_VALIDATION_PROVENANCE``,
    # ``SEMANTIC_BODY_PROVENANCE``)
    schema_validation_provenance: str
    semantic_body_provenance: str


@dataclass(frozen=True, slots=True)
class FixtureRecord:
    """One immutable fixture body with its exact identity and source location."""

    identity: C202ArtifactRef
    origin: Literal["artifact", "scenario_registry"]
    pointer: str  # RFC 6901 pointer of the body inside the pinned source
    schema: ArtifactSchemaAssignment | None  # registry bodies have no declared schema source
    _body: Any = field(repr=False)

    def body(self) -> Any:
        """A fresh deep copy of the exact body (artifact instance or registry body)."""
        return copy.deepcopy(self._body)


@dataclass(frozen=True, slots=True)
class FixtureRegistry:
    """All 129 immutable bodies of the validated journey, by complete identity."""

    records: tuple[FixtureRecord, ...]
    _index: Mapping[tuple[str, str, str], FixtureRecord] = field(repr=False)
    # Reference forms the journey itself uses for each identity ("C202.ArtifactRef",
    # "Port_D201_VersionRef", "C201.Ref:<subject>"); a lookup may only use one of them.
    _forms: Mapping[tuple[str, str, str], frozenset[str]] = field(repr=False)

    @classmethod
    def build(cls, journey: Any) -> FixtureRegistry:
        """Validate ``journey`` (``validate_journey``), then index its bodies."""
        validate_journey(journey)
        base = f"{JOURNEY_SELECTOR}"
        records: list[FixtureRecord] = []
        for i, row in enumerate(journey["artifacts"]):
            instance = row["instance"]
            schema_def = row["schema_def"]
            records.append(
                FixtureRecord(
                    identity=C202ArtifactRef.from_json(instance["artifact"]),
                    origin="artifact",
                    pointer=f"{base}/artifacts/{i}/instance",
                    schema=ArtifactSchemaAssignment(
                        artifact_id=row["id"],
                        schema_def=schema_def,
                        schema_source=f"{C202_SOURCE.path}#/$defs/{schema_def}",
                        schema_validation_provenance=SCHEMA_VALIDATION_PROVENANCE,
                        semantic_body_provenance=SEMANTIC_BODY_PROVENANCE[schema_def],
                    ),
                    _body=copy.deepcopy(instance),
                )
            )
        for i, record in enumerate(journey["scenario_registry"]):
            envelope = {k: record[k] for k in ("id", "version", "kind", "schema_version")}
            records.append(
                FixtureRecord(
                    identity=C202ArtifactRef.from_json({**envelope, "digest": record["digest"]}),
                    origin="scenario_registry",
                    pointer=f"{base}/scenario_registry/{i}/body",
                    schema=None,
                    _body=copy.deepcopy(record["body"]),
                )
            )
        index = {(r.identity.kind, r.identity.id, r.identity.version): r for r in records}
        if len(index) != len(records) or len({r.identity.id for r in records}) != len(records):
            raise FixtureResolutionError("ambiguous-id", "fixture identities are not unique")
        forms: dict[tuple[str, str, str], set[str]] = {key: {_C202} for key in index}
        for value in _refs(journey):
            key = (value["kind"], value["id"], value["version"])
            if isinstance(value["digest"], dict):
                forms[key].add(f"{_C201}:{value['digest']['subject']}")
            elif "schema_version" not in value:
                forms[key].add(_PORT)
        frozen = {key: frozenset(found) for key, found in forms.items()}
        return cls(tuple(records), MappingProxyType(index), MappingProxyType(frozen))

    def __iter__(self) -> Iterator[FixtureRecord]:
        return iter(self.records)

    def __len__(self) -> int:
        return len(self.records)

    def resolve(self, ref: C202ArtifactRef | C201Ref | VersionRef) -> FixtureRecord:
        """The body with exactly this identity; any differing field is refused."""
        record = self._index.get((ref.kind, ref.id, ref.version))
        if record is None:
            raise FixtureResolutionError(
                "unresolved", f"{ref.kind}/{ref.id}@{ref.version} is not a fixture body"
            )
        digest = ref.digest.hex if isinstance(ref, C201Ref) else ref.digest
        if digest != record.identity.digest:
            raise FixtureResolutionError("digest", f"{ref.kind}/{ref.id}: digest {digest}")
        own = record.identity.schema_version
        if isinstance(ref, C202ArtifactRef) and ref.schema_version != own:
            raise FixtureResolutionError("schema-version", f"{ref.kind}/{ref.id}")
        if isinstance(ref, C201Ref):
            form = f"{_C201}:{ref.digest.subject}"
        else:
            form = _C202 if isinstance(ref, C202ArtifactRef) else _PORT
        if form not in self._forms[(ref.kind, ref.id, ref.version)]:
            raise FixtureResolutionError(
                "ref-form", f"{ref.kind}/{ref.id} is never named as {form} in the fixture"
            )
        return record

    def resolve_json(self, value: Any) -> FixtureRecord:
        """Parse ``value`` as exactly one typed reference form (the codec's), then resolve it."""
        ref = parse_producer_version_ref(value)
        return self.resolve(ref)

    def resolve_native(self, value: Any) -> FixtureRecord:
        """A C202 port native ref ({kind, id}) to its exactly registered native body."""
        ref = parse_port_logical_ref(value)
        if not isinstance(ref, PortNativeRef):
            raise FixtureResolutionError("not-native", "a versioned ref goes through resolve")
        for record in self.records:
            if record.identity.id == ref.id and record.identity.kind == ref.kind:
                return record
        raise FixtureResolutionError("unresolved", f"{ref.kind}/{ref.id} is not registered")

    def schema_assignments(self) -> tuple[ArtifactSchemaAssignment, ...]:
        return tuple(r.schema for r in self.records if r.schema is not None)

    def c201_native_preservation_profile(self, ref: C201Ref) -> dict[str, Any]:
        """Reconstruct the exact C201 object ``{ref, **body}`` (registry_encoding rule).

        The wrapper ref must be a C201 Ref the journey itself uses for that registered
        NativePreservationProfile (same digest subject), so no subject is invented; the body
        keeps every field and omits only that self-ref.
        """
        if ref.kind != C201_PRESERVATION_KIND:
            raise FixtureResolutionError("kind", f"{ref.kind} is not {C201_PRESERVATION_KIND}")
        record = self.resolve(ref)
        body = record.body()
        if not isinstance(body, dict) or "ref" in body:
            raise FixtureResolutionError("self-ref", "a preservation body never carries its ref")
        return {"ref": ref.to_json(), **body}
