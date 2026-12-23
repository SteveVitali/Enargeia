"""The native-contract registry: versioned stream contracts, native schemas, connector profiles and
capability probe plans, and the qualification of stream capabilities.

``NativeContracts`` (in-process, per realm; D-DISC03A-1 owes the durable store) keeps,
append-only, each record with the tenant whose grant created it. Only that tenant reads or
changes it (another tenant's record is absent to it; ADR-139 §1, ADR-133 §5):

* **acquisition streams** (C201 ``StreamContract``): the versioned recipe of one native namespace
  and source epoch over exact current catalog objects (publisher, publishing system, dataset,
  distributions, data services). A revision names the exact head in its ``ref``
  (compare-and-set) and keeps its native namespace (another namespace is another stream). Its
  ``schema_ref`` is **bound** when it names a native schema revision of this very stream, and its
  ``connector_ref`` when it names a connector profile version of the tenant; any other reference
  is recorded as cited and **unbound** (the read says so, and an unbound stream qualifies
  nothing). Its ``policy_evaluation`` must name a recorded admission use review of the tenant for
  an acquisition act whose candidates include **every** catalog object the stream acquires from:
  its publisher, its dataset, each distribution and each data service (one uncovered object
  refuses it; ADR-151 §1). The review is judged again at qualification, never trusted from
  authoring. A retirement keeps every version and stops new use.
* **native schemas** (C201 ``NativeSchemaRevision``): the declared and observed fields of one
  stream, recorded as the source states them. Unresolved meaning is permitted (no declared type,
  no units, no codebook, a candidate key, ``unknown`` drift) and nothing is coerced, inferred or
  installed as canonical semantics: a revision never changes its stream (the stream binds it by
  its own revision) and nothing here reaches an ontology or a mapping (AC2). A revision that
  changes the fields or the source epoch cannot claim ``none`` drift.
* **connector profiles** (E201 ``ConnectorDraft``) and **capability probe plans** (E201
  ``CapabilityProbeDraft``): authored drafts with ``expected_previous`` compare-and-set. Their
  capability claims are documentation only (``documented_only``, ``unsupported``, ``unknown``,
  ``withdrawn``). A probe plan is a plan: it never contacts a source (C201 I28) and its execution
  is the probe executor's (D-DISC03A-2).

Server-owned members (a C201 document's envelope ``id``, ``schema_version``, ``recorded_at`` and
``producer_id``, its ``ref`` and a stream's ``owner_id``) are replaced; the producer is a keyed
pseudonym of the principal scoped to the record's tenant and realm. Every write acts for one
tenant (``tenant_id=None`` would act platform-wide: ``platform_scope_required``, D-OPS03-10), and
stored text never holds a NUL (``ContractShapeError`` ``nul_character``: the durable store cannot
hold it, ADR-126). Every refusal is a ``ContractRefusal`` raised before any change. ``qualify``
and ``egress_plan`` are described in ``qualification`` and ``egress_planning``;
``register_stream_members`` makes acquisition streams resolvable source-group members of the one
source catalog.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Final

from engine.admission import CandidateAdmission, UseReview
from engine.codec import encode, escape
from engine.egress import EgressPlan
from engine.source_catalog import CatalogRef, Problem, SourceCatalog
from engine.use_policy import GateFailure, RecordError, evaluate_use, parse_time

from .documents import ContractShapeError, decode_native_schema, decode_stream_contract
from .egress_planning import AdmittedRoutes, _build_plan
from .identity import ContractRef, version_digest
from .qualification import (
    CapabilityObservation,
    CapabilityObservations,
    ContractRefusal,
    Qualification,
    QualificationRefused,
    _issue,
)
from .vocabulary import (
    ACQUISITION_ACTS,
    C201_SCHEMA_VERSION,
    CAPABILITY_NAMES,
    CLAIMING_STATUS,
    CONNECTOR_KIND,
    DOCUMENTATION_STATUSES,
    ENABLING_STATUS,
    NATIVE_SCHEMA_KIND,
    OBSERVED_STATUSES,
    ORIGIN_POLICY_KIND,
    PROBE_ACTS,
    PROBE_KIND,
    STREAM_KIND,
)

ZERO_HEX: Final = "0" * 64
MEMBER_STATES: Final = ("current", "superseded", "retired", "absent")
# The catalog object kinds each stream reference names.
STREAM_OBJECTS: Final = (
    ("publisher_ref", "publisher"),
    ("system_ref", "publishing_system"),
    ("dataset_ref", "dataset"),
)
STREAM_OBJECT_LISTS: Final = (
    ("distribution_refs", "distribution"),
    ("service_refs", "data_service"),
)
# The single references whose objects the stream's use review must cover (with every listed
# distribution and data service); the publishing system is the deployment the claims,
# observations and admitted route are bound to (ADR-151 §1).
COVERED_OBJECTS: Final = ("publisher_ref", "dataset_ref")
# The cited references with no owner here: kept as cited, but never an all-zero placeholder.
STREAM_CITED: Final = ("projection_ref", "parser_ref", "budget_ref", "retention_ref")
DRAFT_CITED: Final = {
    CONNECTOR_KIND: (
        "implementation_ref", "schema_ref", "parser_ref", "origin_policy_ref", "test_manifest_ref"
    ),
    PROBE_KIND: (),
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class ContractVersion:
    """One immutable recorded version."""

    ref: ContractRef
    document: Mapping[str, Any] = field(repr=False)
    recorded_by: str
    command_id: str
    recorded_at: datetime
    previous: ContractRef | None
    # A stream version's bound native schema and connector (absent when unbound); a probe
    # plan's connector.
    bindings: Mapping[str, ContractRef] = field(default_factory=dict)

    def body(self) -> dict[str, Any]:
        """A deep copy of the recorded document."""
        copied: dict[str, Any] = _thaw(self.document)
        return copied


@dataclass(frozen=True, slots=True)
class ContractEvent:
    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: ContractRef | None
    after: ContractRef | None
    basis: tuple[Mapping[str, Any], ...]  # the cited basis references, frozen as cited
    command_id: str


@dataclass(frozen=True, slots=True)
class ContractRecord:
    """A consistent read of one record: its versions and events in order, as of the read."""

    record_id: str
    kind: str
    tenant_id: str
    versions: tuple[ContractVersion, ...]
    events: tuple[ContractEvent, ...]
    retired: bool

    @property
    def head(self) -> ContractVersion:
        return self.versions[-1]

    @property
    def etag(self) -> str:
        """The transport head: changes with every event (a new version or a retirement)."""
        return f'"{self.record_id}.{len(self.events)}.{self.head.ref.digest[:16]}"'

    def version(self, version: str) -> ContractVersion | None:
        return next((v for v in self.versions if v.ref.version == version), None)


@dataclass
class _Record:
    record_id: str
    kind: str
    tenant_id: str
    versions: list[ContractVersion] = field(default_factory=list)
    events: list[ContractEvent] = field(default_factory=list)
    retired: bool = False

    @property
    def head(self) -> ContractVersion:
        return self.versions[-1]

    def snapshot(self) -> ContractRecord:
        return ContractRecord(
            self.record_id,
            self.kind,
            self.tenant_id,
            tuple(self.versions),
            tuple(self.events),
            self.retired,
        )


def recorded_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _identifier(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_freeze(v) for v in value)
    return value


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _thaw(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_thaw(v) for v in value]
    return value


def _contract_ref(raw: Mapping[str, Any]) -> tuple[str, str, str, str, str]:
    """``(kind, id, version, hex, subject)`` of a decoded C201 ``Ref``."""
    digest = raw["digest"]
    return raw["kind"], raw["id"], raw["version"], digest["hex"], digest["subject"]


class NativeContracts:
    """The in-process native-contract registry (module docstring). One lock serializes every
    change and every qualification; the catalog, the desk, the policy evaluator, the observation
    seam and the route seam are read under it, so one qualification (and the plan built from
    it) sees one state of this registry (ADR-151 §8). None of them may call back into this
    registry from another thread while it waits (the catalog releases its own lock before it
    calls a member resolver; the evaluator and the desk hold no lock of this registry); a call
    back on the same thread re-enters the lock."""

    def __init__(
        self,
        desk: CandidateAdmission,
        observations: CapabilityObservations | None = None,
        routes: AdmittedRoutes | None = None,
        new_id: Callable[[str], str] = _identifier,
    ) -> None:
        self.desk = desk
        self.catalog: SourceCatalog = desk.catalog
        self.observations = observations
        # The route owner's seam: bound here by the runtime, never passed per call.
        self.routes = routes
        self._lock = threading.RLock()
        self._new_id = new_id
        self._producer_key = secrets.token_bytes(32)
        self._records: dict[tuple[str, str], _Record] = {}

    # --- reads ------------------------------------------------------------------------------

    def record(self, realm: str, record_id: str, *, tenant_id: str) -> ContractRecord | None:
        """The record when it is the caller's tenant's (another tenant's is absent to it)."""
        with self._lock:
            found = self._records.get((realm, record_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return found.snapshot()

    def records(self, realm: str, kind: str, *, tenant_id: str) -> tuple[ContractRecord, ...]:
        """The caller's tenant's records of ``kind``, in creation order."""
        with self._lock:
            return tuple(
                s.snapshot()
                for (r, _), s in self._records.items()
                if r == realm and s.kind == kind and s.tenant_id == tenant_id
            )

    def tenant_of(self, realm: str, record_id: str) -> str | None:
        with self._lock:
            found = self._records.get((realm, record_id))
            return None if found is None else found.tenant_id

    # --- acquisition streams ----------------------------------------------------------------

    def create_stream(
        self, realm: str, raw: object, actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Record a new acquisition stream (its first version) under a new opaque identifier."""
        _tenant_scope(tenant_id)
        document = decode_stream_contract(raw)
        _no_nul(document)
        with self._lock:
            record_id = self._fresh_id(realm, "acquisition-stream")
            bindings = self._stream_checks(realm, document, tenant_id, record_id, None, now)
            state = _Record(record_id, STREAM_KIND, tenant_id)
            document["owner_id"] = self._producer(tenant_id, realm, actor)
            version = self._append(state, realm, document, actor, command_id, now, bindings)
            self._records[(realm, record_id)] = state
            self._event(state, now, actor, "create", None, version.ref, (), command_id)
            return version

    def revise_stream(
        self, realm: str, record_id: str, raw: object, actor: str, command_id: str,
        now: datetime, *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Append a stream revision whose ``ref`` names exactly the current head."""
        _tenant_scope(tenant_id)
        document = decode_stream_contract(raw)
        _no_nul(document)
        with self._lock:
            state = self._own(realm, record_id, STREAM_KIND, tenant_id)
            self._live(state)
            head = state.head
            if not head.ref.names(document["ref"]):
                raise ContractRefusal("conflict", "expected_prior_stale")
            bindings = self._stream_checks(realm, document, tenant_id, record_id, head, now)
            document["owner_id"] = head.document["owner_id"]
            version = self._append(state, realm, document, actor, command_id, now, bindings)
            self._event(state, now, actor, "revise", head.ref, version.ref, (), command_id)
            return version

    def retire_stream(
        self, realm: str, record_id: str, target: ContractRef,
        basis: tuple[Mapping[str, Any], ...], actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> ContractRecord:  # fmt: skip
        """Retire the stream at its exact head: no new use, every version stays."""
        _tenant_scope(tenant_id)
        _no_nul(list(basis), "/basis_refs")
        with self._lock:
            state = self._own(realm, record_id, STREAM_KIND, tenant_id)
            self._live(state)
            if target != state.head.ref:
                raise ContractRefusal("conflict", "target_not_head")
            if not basis:
                raise ContractRefusal("invalid", "retirement_basis_missing")
            state.retired = True
            self._event(state, now, actor, "retire", target, None, basis, command_id)
            return state.snapshot()

    def _stream_checks(
        self,
        realm: str,
        document: dict[str, Any],
        tenant_id: str,
        record_id: str,
        head: ContractVersion | None,
        now: datetime,
    ) -> dict[str, ContractRef]:
        """The stream's semantic problems (422) and, when none, its bindings."""
        problems: list[Problem] = []
        if head is not None and document["native_namespace"] != head.document["native_namespace"]:
            problems.append(Problem("/native_namespace", "native_namespace_changed"))
        for name, kind in STREAM_OBJECTS:
            problems += self._object_problems(realm, document[name], f"/{name}", kind, tenant_id)
        for name, kind in STREAM_OBJECT_LISTS:
            seen: set[str] = set()
            for index, raw in enumerate(document[name]):
                pointer = f"/{name}/{index}"
                if raw["id"] in seen:
                    problems.append(Problem(pointer, "reference_duplicate"))
                seen.add(raw["id"])
                problems += self._object_problems(realm, raw, pointer, kind, tenant_id)
        for name in STREAM_CITED:
            if document[name]["digest"]["hex"] == ZERO_HEX:
                problems.append(Problem(f"/{name}", "reference_digest_placeholder"))
        bindings: dict[str, ContractRef] = {}
        schema = self._bound(realm, document["schema_ref"], NATIVE_SCHEMA_KIND, tenant_id)
        if isinstance(schema, str):
            problems.append(Problem("/schema_ref", schema))
        elif schema is not None:
            revision = self._records[(realm, schema.id)].head
            if revision.document["stream_id"] != record_id:
                problems.append(Problem("/schema_ref", "schema_of_another_stream"))
            else:
                bindings["schema"] = schema
                selectors = {f["selector"] for f in revision.document["fields"]}
                for index, key in enumerate(document["key_selectors"]):
                    if key not in selectors:
                        problems.append(
                            Problem(f"/key_selectors/{index}", "key_selector_not_in_schema")
                        )
        elif document["schema_ref"]["digest"]["hex"] == ZERO_HEX:
            problems.append(Problem("/schema_ref", "reference_digest_placeholder"))
        connector = self._bound(realm, document["connector_ref"], CONNECTOR_KIND, tenant_id)
        if isinstance(connector, str):
            problems.append(Problem("/connector_ref", connector))
        elif connector is not None:
            bindings["connector"] = connector
        elif document["connector_ref"]["digest"]["hex"] == ZERO_HEX:
            problems.append(Problem("/connector_ref", "reference_digest_placeholder"))
        for name in ("key_selectors", "allowed_claims"):
            if len(set(document[name])) != len(document[name]):
                problems.append(Problem(f"/{name}", "value_duplicate"))
        problems += self._capability_problems(realm, document, tenant_id, record_id, connector, now)
        problems += self._policy_problems(realm, document, tenant_id)
        if problems:
            raise ContractRefusal("invalid", "stream_contract_invalid", tuple(problems))
        return bindings

    def _object_problems(
        self, realm: str, raw: Mapping[str, Any], pointer: str, kind: str, tenant_id: str
    ) -> list[Problem]:
        """An exact current catalog object of ``kind`` (C201 I02: a reference, never a name)."""
        if raw["kind"] != kind:
            return [Problem(pointer, "catalog_object_kind")]
        state = self.catalog.member_state(realm, CatalogRef.of(raw), tenant_id=tenant_id)
        if state != "current":
            return [Problem(pointer, f"catalog_object_{state or 'absent'}")]
        return []

    def _bound(
        self, realm: str, raw: Mapping[str, Any], kind: str, tenant_id: str
    ) -> ContractRef | str | None:
        """The exact current version of the tenant's ``kind`` record ``raw`` names, a refusal
        code when it names one inexactly, or ``None`` when it names no such record (cited)."""
        found = self._records.get((realm, raw["id"]))
        if raw["kind"] != kind or found is None or found.kind != kind:
            return None
        if found.tenant_id != tenant_id:
            return None  # another tenant's record is absent to the caller: cited, unbound
        version = next((v for v in found.versions if v.ref.names(raw)), None)
        if version is None:
            return "reference_not_exact"
        # Only streams retire: a bound native schema or connector profile is never retired.
        if version is not found.head:
            return "reference_superseded"
        return version.ref

    def _capability_problems(
        self,
        realm: str,
        document: Mapping[str, Any],
        tenant_id: str,
        record_id: str,
        connector: ContractRef | str | None,
        now: datetime,
    ) -> list[Problem]:
        problems: list[Problem] = []
        seen: set[str] = set()
        for index, capability in enumerate(document["capabilities"]):
            pointer = f"/capabilities/{index}"
            if capability["name"] in seen:
                problems.append(Problem(f"{pointer}/name", "capability_duplicate"))
            seen.add(capability["name"])
            if capability["deployment_ref"] != document["system_ref"]:
                problems.append(Problem(f"{pointer}/deployment_ref", "deployment_not_the_stream"))
            if capability["status"] not in OBSERVED_STATUSES:
                continue
            if capability["status"] == ENABLING_STATUS and capability["expires_at"] is None:
                problems.append(Problem(f"{pointer}/expires_at", "capability_expiry_missing"))
            try:
                found = self._observations_of(realm, tenant_id, capability, now)
            except QualificationRefused as refused:
                if refused.kind == "unavailable":
                    raise ContractRefusal(refused.kind, refused.code) from None
                problems.append(Problem(f"{pointer}/evidence_refs", refused.code))
                continue
            bound = connector.document() if isinstance(connector, ContractRef) else None
            for observation in found:
                code = _observation_mismatch(
                    observation, capability, record_id, document["source_epoch"], bound
                )
                if code is not None:
                    problems.append(Problem(f"{pointer}/evidence_refs", code))
                    break
            expiry = _time(capability["expires_at"])
            if capability["expires_at"] is not None and (
                expiry is None or any(expiry > o.valid_until for o in found)
            ):
                problems.append(
                    Problem(f"{pointer}/expires_at", "capability_expiry_beyond_evidence")
                )
        return problems

    def _observations_of(
        self, realm: str, tenant_id: str, capability: Mapping[str, Any], now: datetime
    ) -> tuple[CapabilityObservation, ...]:
        """The actual observations a capability's ``capability_observation`` evidence names, as
        their owner answers now (refused when none is cited, one does not resolve to exactly the
        cited observation of the caller's tenant, or one is dated after ``now``)."""
        cited = [
            e["id"] for e in capability["evidence_refs"] if e["kind"] == "capability_observation"
        ]
        if not cited:
            raise QualificationRefused("invalid", "capability_observation_missing")
        if self.observations is None:
            raise QualificationRefused("unavailable", "capability_observations_unavailable")
        found = []
        for observation_id in cited:
            try:
                observation = self.observations.observation(realm, tenant_id, observation_id)
            except Exception:  # any fault of the observation owner's seam is no answer
                raise QualificationRefused(
                    "unavailable", "capability_observations_unavailable"
                ) from None
            if (
                type(observation) is not CapabilityObservation
                or observation.tenant_id != tenant_id
                or observation.observation_id != observation_id
            ):
                raise QualificationRefused("invalid", "capability_observation_unresolved")
            if observation.observed_at > now:
                raise QualificationRefused("invalid", "capability_observation_in_future")
            found.append(observation)
        return tuple(found)

    def _policy_problems(
        self, realm: str, document: Mapping[str, Any], tenant_id: str
    ) -> list[Problem]:
        review = self.desk.review(realm, document["policy_evaluation"]["id"])
        pointer = "/policy_evaluation/id"
        if review is None or review.tenant_id != tenant_id:
            return [Problem(pointer, "policy_evaluation_unknown")]
        if review.request.scope.act not in ACQUISITION_ACTS:
            return [Problem(pointer, "policy_evaluation_not_acquisition")]
        # Every object the stream acquires from is a candidate the review judged: a stream never
        # broadens a member's authority (06 §3), so one uncovered object refuses it.
        covered = set(review.candidates)
        listed = [(f"/{name}", document[name]) for name in COVERED_OBJECTS] + [
            (f"/{name}/{index}", raw)
            for name, _ in STREAM_OBJECT_LISTS
            for index, raw in enumerate(document[name])
        ]
        uncovered = [Problem(at, "catalog_object_not_covered")
                     for at, raw in listed if raw["id"] not in covered]  # fmt: skip
        if uncovered:
            return [Problem(pointer, "policy_evaluation_not_covering"), *uncovered]
        return []

    # --- native schemas ---------------------------------------------------------------------

    def create_native_schema(
        self, realm: str, raw: object, actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Record a new native schema (its first revision) of one of the tenant's streams."""
        _tenant_scope(tenant_id)
        document = decode_native_schema(raw)
        _no_nul(document)
        with self._lock:
            self._schema_checks(realm, document, tenant_id, None)
            record_id = self._fresh_id(realm, "native-schema")
            state = _Record(record_id, NATIVE_SCHEMA_KIND, tenant_id)
            version = self._append(state, realm, document, actor, command_id, now)
            self._records[(realm, record_id)] = state
            self._event(state, now, actor, "create", None, version.ref, (), command_id)
            return version

    def revise_native_schema(
        self, realm: str, record_id: str, raw: object, actor: str, command_id: str,
        now: datetime, *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Append a native schema revision whose ``ref`` names exactly the current head."""
        _tenant_scope(tenant_id)
        document = decode_native_schema(raw)
        _no_nul(document)
        with self._lock:
            state = self._own(realm, record_id, NATIVE_SCHEMA_KIND, tenant_id)
            head = state.head
            if not head.ref.names(document["ref"]):
                raise ContractRefusal("conflict", "expected_prior_stale")
            self._schema_checks(realm, document, tenant_id, head)
            version = self._append(state, realm, document, actor, command_id, now)
            self._event(state, now, actor, "revise", head.ref, version.ref, (), command_id)
            return version

    def _schema_checks(
        self,
        realm: str,
        document: Mapping[str, Any],
        tenant_id: str,
        head: ContractVersion | None,
    ) -> None:
        problems: list[Problem] = []
        stream = self._records.get((realm, document["stream_id"]))
        if stream is None or stream.kind != STREAM_KIND or stream.tenant_id != tenant_id:
            problems.append(Problem("/stream_id", "stream_unresolved"))
        elif stream.retired:
            problems.append(Problem("/stream_id", "stream_retired"))
        if head is not None:
            if document["stream_id"] != head.document["stream_id"]:
                problems.append(Problem("/stream_id", "stream_changed"))
            changed = _thaw(document["fields"]) != _thaw(head.document["fields"]) or (
                document["source_epoch"] != head.document["source_epoch"]
            )
            if document["drift_class"] == "none" and changed:
                problems.append(Problem("/drift_class", "drift_class_none_with_changes"))
        selectors = [f["selector"] for f in document["fields"]]
        for index, selector in enumerate(selectors):
            if selectors.index(selector) != index:
                problems.append(Problem(f"/fields/{index}/selector", "field_selector_duplicate"))
        for index, raw in enumerate(document["affected_contract_refs"]):
            if raw["kind"] != STREAM_KIND:
                continue
            found = self._records.get((realm, raw["id"]))
            if (
                found is None
                or found.tenant_id != tenant_id
                or not any(v.ref.names(raw) for v in found.versions)
            ):
                problems.append(
                    Problem(f"/affected_contract_refs/{index}", "affected_contract_not_exact")
                )
        if problems:
            raise ContractRefusal("invalid", "native_schema_invalid", tuple(problems))

    # --- connector profiles and capability probe plans ---------------------------------------

    def author_connector(
        self, realm: str, record_id: str | None, body: Mapping[str, Any],
        expected: ContractRef | None, actor: str, command_id: str, now: datetime,
        *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Record a connector profile version: a new profile (``record_id`` and ``expected``
        ``None``) or a revision of ``record_id`` whose ``expected`` is exactly its head. Its
        ``origin_policy_ref`` names an exact versioned ``OriginPolicy`` (ADR-151 §4)."""
        _tenant_scope(tenant_id)
        _no_nul(body)
        with self._lock:
            problems = self._claim_problems(body["claimed_capabilities"], "/claimed_capabilities")
            problems += self._placeholder_problems(body, DRAFT_CITED[CONNECTOR_KIND])
            problems += _origin_policy_problems(body["origin_policy_ref"])
            if problems:
                raise ContractRefusal("invalid", "connector_profile_invalid", tuple(problems))
            return self._author(realm, CONNECTOR_KIND, record_id, body, expected, actor,
                                command_id, now, tenant_id, {})  # fmt: skip

    def author_probe(
        self, realm: str, body: Mapping[str, Any], expected: ContractRef | None,
        catalog_object: CatalogRef, connector: ContractRef, use_review_id: str, actor: str,
        command_id: str, now: datetime, *, tenant_id: str,
    ) -> ContractVersion:  # fmt: skip
        """Record a capability probe plan version (a new plan when ``expected`` is ``None``, else
        a revision of the plan ``expected`` names at its head). A plan contacts nothing. It probes
        only what the connector documents (``documented_only``) for the same deployment."""
        _tenant_scope(tenant_id)
        _no_nul(body)
        with self._lock:
            problems: list[Problem] = []
            if self.catalog.member_state(realm, catalog_object, tenant_id=tenant_id) != "current":
                problems.append(Problem("/catalog_object_ref", "catalog_object_not_current"))
            found = self._bound(realm, connector.document(), CONNECTOR_KIND, tenant_id)
            claimed: set[tuple[str, str]] = set()
            if not isinstance(found, ContractRef):
                problems.append(Problem("/connector_ref", "connector_not_current"))
            else:
                claimed = _connector_claims(self._records[(realm, found.id)].head.document)
            problems += self._claim_problems(body["claimed_capabilities"], "/claimed_capabilities")
            for index, claim in enumerate(body["claimed_capabilities"]):
                if isinstance(found, ContractRef) and _claim_key(claim) not in claimed:
                    problems.append(
                        Problem(f"/claimed_capabilities/{index}/name", "claim_not_in_connector")
                    )
            cases = [c["case_id"] for c in body["test_manifest"]["cases"]]
            for index, case in enumerate(cases):
                if cases.index(case) != index:
                    problems.append(
                        Problem(f"/test_manifest/cases/{index}/case_id", "case_duplicate")
                    )
            problems += self._probe_use_problems(
                realm, use_review_id, body["probe_class"], catalog_object, tenant_id
            )
            if problems:
                raise ContractRefusal("invalid", "capability_probe_invalid", tuple(problems))
            record_id = None if expected is None else expected.id
            bindings = {"connector": found} if isinstance(found, ContractRef) else {}
            return self._author(realm, PROBE_KIND, record_id, body, expected, actor, command_id,
                                now, tenant_id, bindings)  # fmt: skip

    def _probe_use_problems(
        self, realm: str, review_id: str, probe_class: str, target: CatalogRef, tenant_id: str
    ) -> list[Problem]:
        review = self.desk.review(realm, review_id)
        pointer = "/use_evaluation_ref"
        if review is None or review.tenant_id != tenant_id:
            return [Problem(pointer, "use_evaluation_unknown")]
        if review.request.scope.act not in PROBE_ACTS[probe_class]:
            return [Problem(pointer, "use_evaluation_not_the_probe_act")]
        if target.id not in review.candidates:
            return [Problem(pointer, "use_evaluation_not_covering")]
        return []

    @staticmethod
    def _claim_problems(claims: Iterable[Mapping[str, Any]], pointer: str) -> list[Problem]:
        """A connector's or a probe plan's claims are documentation only (C201 §7)."""
        problems: list[Problem] = []
        seen: set[tuple[str, str]] = set()
        for index, claim in enumerate(claims):
            key = _claim_key(claim)
            if key in seen:
                problems.append(Problem(f"{pointer}/{index}/name", "capability_duplicate"))
            seen.add(key)
            if claim["status"] not in DOCUMENTATION_STATUSES:
                problems.append(Problem(f"{pointer}/{index}/status", "claim_beyond_documentation"))
        return problems

    @staticmethod
    def _placeholder_problems(body: Mapping[str, Any], names: Iterable[str]) -> list[Problem]:
        return [
            Problem(f"/{name}", "reference_digest_placeholder")
            for name in names
            if body[name].get("digest") == ZERO_HEX
        ]

    def _author(
        self,
        realm: str,
        kind: str,
        record_id: str | None,
        body: Mapping[str, Any],
        expected: ContractRef | None,
        actor: str,
        command_id: str,
        now: datetime,
        tenant_id: str,
        bindings: Mapping[str, ContractRef],
    ) -> ContractVersion:
        """Append a draft version under ``expected_previous`` compare-and-set."""
        if record_id is None:
            if expected is not None:
                raise ContractRefusal("invalid", "expected_previous_on_create")
            record_id = self._fresh_id(realm, "connector" if kind == CONNECTOR_KIND else "probe")
            state = _Record(record_id, kind, tenant_id)
            version = self._append_draft(state, body, actor, command_id, now, bindings)
            self._records[(realm, record_id)] = state
            self._event(state, now, actor, "create", None, version.ref, (), command_id)
            return version
        state = self._own(realm, record_id, kind, tenant_id)
        if expected is None:
            raise ContractRefusal("conflict", "expected_previous_missing")
        if expected != state.head.ref:
            raise ContractRefusal("conflict", "expected_previous_stale")
        before = state.head.ref
        version = self._append_draft(state, body, actor, command_id, now, bindings)
        self._event(state, now, actor, "revise", before, version.ref, (), command_id)
        return version

    # --- qualification and egress ------------------------------------------------------------

    def qualify(
        self, realm: str, stream_id: str, capability: str, now: datetime, *, tenant_id: str,
        expected: ContractRef | None = None,
    ) -> Qualification:  # fmt: skip
        """The capability's qualification for the stream's current version now
        (``qualification``); ``QualificationRefused`` says why it is not qualified."""
        with self._lock:
            found = self._records.get((realm, stream_id))
            if found is None or found.kind != STREAM_KIND or found.tenant_id != tenant_id:
                raise QualificationRefused("absent", "stream_absent")
            if found.retired:
                raise QualificationRefused("conflict", "stream_retired")
            head = found.head
            if expected is not None and expected != head.ref:
                raise QualificationRefused("conflict", "stream_not_head")
            document = head.document
            if capability not in CAPABILITY_NAMES:
                raise QualificationRefused("invalid", "capability_unknown")
            claim = next((c for c in document["capabilities"] if c["name"] == capability), None)
            if claim is None:
                raise QualificationRefused("invalid", "capability_unsupported")
            if claim["status"] != ENABLING_STATUS:
                raise QualificationRefused("invalid", f"capability_{claim['status']}")
            system = CatalogRef.of(document["system_ref"])
            if self.catalog.member_state(realm, system, tenant_id=tenant_id) != "current":
                raise QualificationRefused("conflict", "deployment_not_current")
            self._objects_current(realm, document, tenant_id)
            expiry = _time(claim["expires_at"])
            if expiry is None or now >= expiry:
                raise QualificationRefused("conflict", "capability_expired")
            schema = self._current_binding(realm, head, "schema", "schema")
            revision = self._records[(realm, schema.id)].head.document
            if revision["source_epoch"] != document["source_epoch"]:
                raise QualificationRefused("conflict", "schema_epoch_mismatch")
            connector = self._current_binding(realm, head, "connector", "connector")
            profile = self._records[(realm, connector.id)].head.document
            if (capability, _ref_key(document["system_ref"])) not in _connector_claims(profile):
                raise QualificationRefused("invalid", "connector_claim_missing")
            observations = self._observations_of(realm, tenant_id, claim, now)
            for observation in observations:
                code = _observation_mismatch(
                    observation, claim, stream_id, document["source_epoch"], connector.document()
                )
                if code is not None:
                    raise QualificationRefused("conflict", code)
                if now >= observation.valid_until:
                    raise QualificationRefused("conflict", "capability_observation_expired")
            review_id = document["policy_evaluation"]["id"]
            evaluation_until = self._permitted(realm, review_id, tenant_id, now)
            until = min(expiry, evaluation_until, *(o.valid_until for o in observations))
            return _issue(
                stream=head.ref,
                capability=capability,
                deployment_ref=_freeze(_thaw(document["system_ref"])),
                api_version=claim["api_version"],
                source_epoch=document["source_epoch"],
                schema=schema,
                connector=connector,
                origin_policy_ref=_freeze(_thaw(profile["origin_policy_ref"])),
                max_response_bytes=int(profile["max_response_bytes"]),
                observation_ids=tuple(o.observation_id for o in observations),
                policy_evaluation_id=review_id,
                qualified_at=now,
                valid_until=until,
            )

    def qualification_states(
        self, realm: str, stream_id: str, now: datetime, *, tenant_id: str
    ) -> tuple[tuple[str, str | None], ...]:
        """Each claimed capability of the stream's head with ``None`` (qualified now) or the code
        of the refusal (``current_authority_unknown`` when an owner could not answer)."""
        record = self.record(realm, stream_id, tenant_id=tenant_id)
        if record is None:
            return ()
        states: list[tuple[str, str | None]] = []
        for claim in record.head.document["capabilities"]:
            try:
                self.qualify(realm, stream_id, claim["name"], now, tenant_id=tenant_id)
            except QualificationRefused as refused:
                unknown = refused.kind == "unavailable"
                code = "current_authority_unknown" if unknown else refused.code
                states.append((claim["name"], code))
            else:
                states.append((claim["name"], None))
        return tuple(states)

    def egress_plan(
        self, realm: str, stream_id: str, capability: str, now: datetime, *, tenant_id: str,
        expected: ContractRef | None = None,
    ) -> EgressPlan:  # fmt: skip
        """The ``EgressPlan`` of a fresh qualification of ``capability`` for the stream, over the
        route the bound route owner admitted under its connector's exact origin policy for the
        stream's own deployment (``egress_planning``). The qualification, the route read and the
        build happen under one acquisition of the registry lock, so no change to the stream, its
        schema or its connector lands between them; the plan is a snapshot the collector asks for
        again before each fetch (ADR-151 §3)."""
        with self._lock:
            qualification = self.qualify(
                realm, stream_id, capability, now, tenant_id=tenant_id, expected=expected
            )
            if self.routes is None:
                raise ContractRefusal("unavailable", "admitted_routes_unavailable")
            try:
                route = self.routes.route(
                    realm,
                    tenant_id,
                    _thaw(qualification.origin_policy_ref),
                    _thaw(qualification.deployment_ref),
                )
            except Exception:  # any fault of the route owner's seam is no answer
                raise ContractRefusal("unavailable", "admitted_routes_unavailable") from None
            if route is None:
                raise ContractRefusal("forbidden", "route_not_admitted")
            return _build_plan(qualification, route, now)

    def _current_binding(
        self, realm: str, head: ContractVersion, name: str, label: str
    ) -> ContractRef:
        bound = head.bindings.get(name)
        if bound is None:
            raise QualificationRefused("invalid", f"{label}_unbound")
        record = self._records[(realm, bound.id)]  # a native schema or connector never retires
        if record.head.ref != bound:
            raise QualificationRefused("conflict", f"{label}_superseded")
        return bound

    def _objects_current(self, realm: str, document: Mapping[str, Any], tenant_id: str) -> None:
        """Every catalog object the stream lists besides its deployment is still current: a
        superseded or retired publisher, dataset, distribution or data service qualifies
        nothing (``<kind>_not_current``)."""
        listed = [(document[name], kind) for name, kind in STREAM_OBJECTS if name != "system_ref"]
        listed += [(raw, kind) for name, kind in STREAM_OBJECT_LISTS for raw in document[name]]
        for raw, kind in listed:
            if self.catalog.member_state(realm, CatalogRef.of(raw), tenant_id=tenant_id) != (
                "current"
            ):
                raise QualificationRefused("conflict", f"{kind}_not_current")

    def _permitted(self, realm: str, review_id: str, tenant_id: str, now: datetime) -> datetime:
        """The review's exact request judged now by the one evaluator: its evaluation's
        ``valid_until`` when it permits, else refused (unknown authority: unavailable)."""
        review: UseReview | None = self.desk.review(realm, review_id)
        if review is None or review.tenant_id != tenant_id:
            raise QualificationRefused("invalid", "policy_evaluation_unknown")
        outcome = evaluate_use(review.request, self.desk.policy, self.desk.control, now)
        if isinstance(outcome, GateFailure):
            raise QualificationRefused("unavailable", "policy_service_unavailable")
        if outcome.result != "permit":
            raise QualificationRefused("forbidden", f"use_{outcome.result}")
        return outcome.valid_until

    # --- source-group members ---------------------------------------------------------------

    def register_stream_members(self) -> None:
        """Make acquisition streams resolvable source-group members of the one catalog (once)."""
        self.catalog.register_member_kind(STREAM_KIND, self.stream_member_state)

    def stream_member_state(self, realm: str, tenant_id: str | None, ref: CatalogRef) -> str:
        """A stream version's eligibility for the group's own tenant: ``current``,
        ``superseded``, ``retired`` or ``absent`` (another tenant's stream is absent)."""
        with self._lock:
            found = self._records.get((realm, ref.id))
            if found is None or found.kind != STREAM_KIND or found.tenant_id != tenant_id:
                return "absent"
            given = (ref.kind, ref.id, ref.version, ref.digest, ref.subject)
            version = next(
                (v for v in found.versions if _contract_ref(v.ref.document()) == given), None
            )
            if version is None:
                return "absent"
            if found.retired:
                return "retired"
            return "current" if version is found.head else "superseded"

    # --- internals (called under the lock) --------------------------------------------------

    def _producer(self, tenant_id: str, realm: str, actor: str) -> str:
        scoped = encode([tenant_id, realm, actor])
        return "producer-" + hmac.new(self._producer_key, scoped, hashlib.sha256).hexdigest()[:32]

    def _fresh_id(self, realm: str, prefix: str) -> str:
        for _ in range(8):
            candidate = self._new_id(prefix)
            if (realm, candidate) not in self._records:
                return candidate
        raise ContractRefusal("conflict", "identifier_exhausted")

    def _own(self, realm: str, record_id: str, kind: str, tenant_id: str) -> _Record:
        """The caller's tenant's record (another tenant's is absent to it, exactly as an
        unknown one)."""
        state = self._records.get((realm, record_id))
        if state is None or state.kind != kind or state.tenant_id != tenant_id:
            raise ContractRefusal("absent", f"{kind}_absent")
        return state

    @staticmethod
    def _live(state: _Record) -> None:
        if state.retired:
            raise ContractRefusal("conflict", "record_retired")

    def _append(
        self,
        state: _Record,
        realm: str,
        document: dict[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        bindings: Mapping[str, ContractRef] | None = None,
    ) -> ContractVersion:
        """Assign a C201 document's server-owned members, its identity, and append it."""
        number = str(len(state.versions) + 1)
        document["envelope"] |= {
            "id": f"{state.record_id}@{number}",
            "schema_version": C201_SCHEMA_VERSION,
            "recorded_at": recorded_time(now),
            "producer_id": self._producer(state.tenant_id, realm, actor),
        }
        hex_digest = version_digest(state.kind, state.record_id, number, document)
        ref = ContractRef(state.kind, state.record_id, number, hex_digest)
        document["ref"] = ref.document()
        previous = state.head.ref if state.versions else None
        version = ContractVersion(ref, _freeze(document), actor, command_id, now, previous,
                                  MappingProxyType(dict(bindings or {})))  # fmt: skip
        state.versions.append(version)
        return version

    @staticmethod
    def _append_draft(
        state: _Record,
        body: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        bindings: Mapping[str, ContractRef],
    ) -> ContractVersion:
        number = str(len(state.versions) + 1)
        document = _thaw(body)
        hex_digest = version_digest(state.kind, state.record_id, number, document)
        ref = ContractRef(state.kind, state.record_id, number, hex_digest)
        previous = state.head.ref if state.versions else None
        version = ContractVersion(ref, _freeze(document), actor, command_id, now, previous,
                                  MappingProxyType(dict(bindings)))  # fmt: skip
        state.versions.append(version)
        return version

    @staticmethod
    def _event(
        state: _Record,
        at: datetime,
        actor: str,
        action: str,
        before: ContractRef | None,
        after: ContractRef | None,
        basis: Iterable[Mapping[str, Any]],
        command_id: str,
    ) -> None:
        frozen = tuple(_freeze(_thaw(b)) for b in basis)  # never the caller's mutable values
        state.events.append(
            ContractEvent(len(state.events) + 1, at, actor, action, before, after, frozen,
                          command_id)
        )  # fmt: skip


def _tenant_scope(tenant_id: object) -> None:
    """Every write acts for one tenant: none would act platform-wide (D-OPS03-10)."""
    if type(tenant_id) is not str or not tenant_id:
        raise ContractRefusal("forbidden", "platform_scope_required")


def _nul_problems(value: Any, pointer: str) -> list[Problem]:
    if isinstance(value, str):
        return [Problem(pointer, "nul_character")] if "\x00" in value else []
    if isinstance(value, Mapping):
        found: list[Problem] = []
        for key, item in value.items():
            at = f"{pointer}/{escape(str(key))}"
            if isinstance(key, str) and "\x00" in key:
                found.append(Problem(at, "nul_character"))
            found += _nul_problems(item, at)
        return found
    if isinstance(value, list | tuple):
        return [p for i, item in enumerate(value) for p in _nul_problems(item, f"{pointer}/{i}")]
    return []


def _no_nul(value: Any, pointer: str = "") -> None:
    """Stored text never holds a NUL: the durable store cannot hold it (400, as ADR-126)."""
    problems = _nul_problems(value, pointer)
    if problems:
        raise ContractShapeError(problems)


def _ref_key(raw: Mapping[str, Any]) -> str:
    return encode(_thaw(raw)).decode()


def _claim_key(claim: Mapping[str, Any]) -> tuple[str, str]:
    """A claim's capability and deployment, compared exactly."""
    return claim["name"], _ref_key(claim["deployment_ref"])


def _connector_claims(profile: Mapping[str, Any]) -> set[tuple[str, str]]:
    """The capabilities a connector profile documents for each deployment: only a
    ``documented_only`` claim counts (``unsupported``, ``unknown`` and ``withdrawn`` say the
    connector does not provide it; ADR-151 §5)."""
    return {
        _claim_key(c) for c in profile["claimed_capabilities"] if c["status"] == CLAIMING_STATUS
    }


def _origin_policy_problems(raw: Mapping[str, Any]) -> list[Problem]:
    """A connector's ``origin_policy_ref`` names an exact versioned ``OriginPolicy`` (its routes
    are admitted under exactly that version; ADR-151 §4)."""
    problems: list[Problem] = []
    if raw.get("kind") != ORIGIN_POLICY_KIND:
        problems.append(Problem("/origin_policy_ref/kind", "origin_policy_kind"))
    if raw.get("version") is None or raw.get("digest") is None:
        problems.append(Problem("/origin_policy_ref", "origin_policy_not_exact"))
    return problems


def _time(text: object) -> datetime | None:
    """A recorded C201 ``Time`` as an aware instant (``None``: null or unreadable)."""
    if type(text) is not str:
        return None
    try:
        return parse_time(text)
    except (RecordError, ValueError):
        return None


def _observation_mismatch(
    observation: CapabilityObservation,
    claim: Mapping[str, Any],
    stream_id: str,
    source_epoch: str,
    connector: Mapping[str, Any] | None,
) -> str | None:
    """Why ``observation`` does not support ``claim`` for this exact stream, deployment, API
    version, epoch and connector (``None``: it does)."""
    if observation.capability != claim["name"]:
        return "observation_capability_mismatch"
    if _thaw(observation.deployment_ref) != _thaw(claim["deployment_ref"]):
        return "observation_deployment_mismatch"
    if observation.api_version != claim["api_version"]:
        return "observation_api_version_mismatch"
    if observation.stream_id != stream_id:
        return "observation_stream_mismatch"
    if observation.source_epoch != source_epoch:
        return "observation_epoch_mismatch"
    if connector is None or _thaw(observation.connector_ref) != _thaw(connector):
        return "observation_connector_mismatch"
    if claim["status"] == ENABLING_STATUS and observation.status != ENABLING_STATUS:
        return "observation_not_qualified"
    if observation.status not in OBSERVED_STATUSES:
        return "observation_unsupported"
    return None
