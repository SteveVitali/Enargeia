"""The exact registered D201 digest subject profiles (``x-digest-profiles``, D201 section 4.6).

Every profile except ``selected-bytes/1`` hashes::

    SHA-256( ASCII "enargeia/" + profile id + one LF byte + engine-cjson/1(subject) )

The domain prefix is not JSON. The contract writes each prefix as ``enargeia/<id>\\n`` with a
two-character backslash-n notation; the normative byte is one LF (0x0a), as section 4.6 says
("one LF byte", "actual LF") and every conformance vector's preimage shows (ADR-007).

Each ``*_subject`` builder projects exactly the registered subject out of its owner record:
named inclusions or the single named exclusion, never a recursive strip of fields called
``digest``. Builders never repair an owner record: a missing field, a wrong owner type/version,
a mis-ordered or duplicated scope vector, or a stale dependent digest is rejected. A digest is a
``SubjectDigest`` bound to its profile, so a hash computed under one subject never stands in for
another (no scalar aliases).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, NoReturn

from . import canonical_json
from .canonical_json import JsonValue
from .refs import KnowledgeCut, RefError

DIGEST_ALGORITHM: Final = "sha256"
_HEX64: Final = re.compile(r"[a-f0-9]{64}")
DOMAIN: Final = b"enargeia/"


class SubjectError(ValueError):
    """An owner record cannot yield the registered subject. ``code`` names the rejection."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class DigestMismatchError(ValueError):
    """A claimed digest is not the digest of its registered subject."""


class ProfileMismatchError(ValueError):
    """Two digests of different registered subjects were compared."""


def _reject(code: str, detail: str) -> NoReturn:
    raise SubjectError(code, detail)


@dataclass(frozen=True, slots=True)
class DigestProfile:
    """One registered digest subject profile (``x-digest-profiles`` entry, verbatim payload)."""

    id: str
    payload: str  # the normative subject text, verbatim from x-digest-profiles
    prefixed: bool  # False only for selected-bytes/1 (plain SHA-256 of the bytes)

    @property
    def prefix(self) -> bytes | None:
        return DOMAIN + self.id.encode("ascii") + b"\n" if self.prefixed else None

    @property
    def encoding(self) -> str | None:
        return canonical_json.CODEC_ID if self.prefixed else None


def _profile(id: str, payload: str, *, prefixed: bool = True) -> DigestProfile:
    return DigestProfile(id=id, payload=payload, prefixed=prefixed)


# Order and payload text exactly as D201-contracts.json /x-digest-profiles (a test re-derives
# both from that file).
PROFILES: Final[Mapping[str, DigestProfile]] = MappingProxyType(
    {
        p.id: p
        for p in (
            _profile(
                "logical-artifact/1",
                "Entire immutable owner body with only /artifact/digest removed. Preserve every "
                "referenced digest, identity, kind, schema and version.",
            ),
            _profile("native-handle/1", "Entire SourceRecordHandleV2 body; no field removed."),
            _profile(
                "canonical-change/2",
                "Exactly CanonicalChangeProposal.effect. fingerprint and entire attempt are "
                "outside subject. All effect fields required, no other exclusion.",
            ),
            _profile(
                "accepted-assertion-semantic/1",
                "Object with assertion_id,version,proposal copied exactly from "
                "AcceptedAssertionEnvelope. No proposal field removed, including original "
                "producing policy/clock/dependency refs.",
            ),
            _profile(
                "accepted-assertion-record/1",
                "Entire AcceptedAssertionEnvelope except /record_digest. Includes "
                "semantic_digest, actual knowledge_commit,acceptance_group_id,retention_ref. "
                "Compute semantic digest first.",
            ),
            _profile(
                "release-manifest/2",
                "Object containing exactly release_id,generation_id,storage_mode,scope_vector,"
                "components,compiler_ref,vector_validation_ref. Excludes manifest_digest,"
                "fingerprint,effect_key,expected_prior_release,root_budget_id,publish_attempt.",
            ),
            _profile(
                "release-effect/2",
                "Object containing exactly release_id,manifest_digest,expected_prior_release,"
                "effect_key,root_budget_id. Compute manifest_digest first; publish_attempt "
                "excluded.",
            ),
            _profile(
                "query-effect/1",
                "Object containing trusted principal_id,nullable tenant_id,and request (complete "
                "QueryRequest except /idempotency_key). Current authority and worker attempt are "
                "not request fields.",
            ),
            _profile(
                "query-ast/1",
                "Complete normalized typed AST only; registered compiler identity is separately "
                "fixed by query command.",
            ),
            _profile(
                "knowledge-vector/1",
                "Unique scope vector sorted lexicographically by scope_id, exact nonnegative "
                "sequence; duplicate scopes rejected rather than merged.",
            ),
            _profile(
                "normalize-effect/1",
                "Object containing NormalizeRequest.run_id,base_snapshot,expected_heads,limits,"
                "root_budget_id and execution_request with exactly current_policy_binding,"
                "current_control_generation,inference_at removed. Other execution fields "
                "including program/activation/dependency refs,request_id,mode,effect_key,"
                "budget_root_id,budget_ref,expected_knowledge_head,native batches/observations/"
                "bindings remain. Top-level job_id,fence,cancellation_scope_id,"
                "cancellation_generation,request_fingerprint excluded.",
            ),
            _profile(
                "repair-effect/1",
                "Object containing exactly effect_key,plan_ref,root_budget_id copied from "
                "RepairRun. Exact immutable plan_ref binds full base/heads/impact/lineage/limits/"
                "obligations. Attempt/job/fence/state/transitions/clocks/receipts excluded and "
                "independently validated.",
            ),
            _profile(
                "selected-bytes/1",
                "No JSON or domain prefix: SHA256 of concatenation of exact selected ResultPart "
                "bytes in explicitly listed order. Each part separately hashes original bytes; "
                "lengths/order are included in EngineDeliveryRecord logical digest.",
                prefixed=False,
            ),
            _profile(
                "release-record/1",
                "Complete accepted EngineReleaseManifest including manifest_digest,fingerprint "
                "and actual successful publish_attempt; no field excluded. Registry digest is "
                "outside body. Re-fenced retry cannot rewrite this original accepted record.",
            ),
        )
    }
)


def profile(profile_id: str) -> DigestProfile:
    try:
        return PROFILES[profile_id]
    except KeyError:
        _reject("unregistered_profile", f"{profile_id!r} is not a registered digest profile")


@dataclass(frozen=True, slots=True)
class SubjectDigest:
    """A SHA-256 digest bound to the registered subject profile it was computed under."""

    profile_id: str
    hex: str

    def __post_init__(self) -> None:
        profile(self.profile_id)
        if not isinstance(self.hex, str) or _HEX64.fullmatch(self.hex) is None:
            _reject("invalid_digest", "a digest is 64 lowercase hexadecimal characters")

    def verify(self, claimed: str) -> SubjectDigest:
        """Return self when ``claimed`` is exactly this digest, else raise."""
        if claimed != self.hex:
            raise DigestMismatchError(
                f"{self.profile_id}: claimed {claimed!r} but the subject hashes to {self.hex}"
            )
        return self

    def same_subject(self, other: SubjectDigest) -> bool:
        """Equality of two digests of the same registered subject; other subjects refuse."""
        if other.profile_id != self.profile_id:
            raise ProfileMismatchError(
                f"{self.profile_id} digest compared with a {other.profile_id} digest"
            )
        return other.hex == self.hex


def preimage(profile_id: str, subject: JsonValue) -> bytes:
    """The exact hash preimage: domain prefix + LF + engine-cjson/1 bytes of ``subject``."""
    prefix = profile(profile_id).prefix
    if prefix is None:
        _reject("raw_bytes_profile", f"{profile_id} hashes raw bytes; use selected_bytes_digest")
    return prefix + canonical_json.encode(subject)


def digest(profile_id: str, subject: JsonValue) -> SubjectDigest:
    """The registered digest of an already-projected ``subject``."""
    return SubjectDigest(profile_id, hashlib.sha256(preimage(profile_id, subject)).hexdigest())


# --- owner-record projections ---------------------------------------------------------------


def _object(value: JsonValue, what: str) -> Mapping[str, JsonValue]:
    if not isinstance(value, Mapping):
        _reject("not_an_object", f"{what} must be a JSON object")
    return value


def _field(record: Mapping[str, JsonValue], name: str, what: str) -> JsonValue:
    if name not in record:
        _reject("missing_field", f"{what} lacks required field {name!r}")
    return record[name]


def _exactly(
    record: Mapping[str, JsonValue], names: Sequence[str], what: str
) -> dict[str, JsonValue]:
    return {name: _field(record, name, what) for name in names}


def _owner_type(record: Mapping[str, JsonValue], field: str, expected: str, what: str) -> None:
    actual = record.get(field)
    if actual != expected:
        _reject("wrong_owner_type", f"{what} {field} is {actual!r}, not {expected!r}")


def logical_artifact_subject(body: JsonValue) -> dict[str, JsonValue]:
    """logical-artifact/1: the entire owner body with only ``/artifact/digest`` removed."""
    record = _object(body, "logical artifact body")
    artifact = _object(_field(record, "artifact", "logical artifact body"), "/artifact")
    subject: dict[str, JsonValue] = dict(record)
    subject["artifact"] = {key: value for key, value in artifact.items() if key != "digest"}
    return subject


def native_handle_subject(handle: JsonValue) -> Mapping[str, JsonValue]:
    """native-handle/1: the entire final SourceRecordHandleV2 body, nothing removed."""
    record = _object(handle, "native handle")
    _owner_type(record, "kind", "SourceRecordHandleV2", "native handle")
    return record


def canonical_change_subject(proposal: JsonValue) -> Mapping[str, JsonValue]:
    """canonical-change/2: exactly ``CanonicalChangeProposal.effect`` (version 2)."""
    record = _object(proposal, "canonical change proposal")
    _owner_type(record, "contract_type", "CanonicalChangeProposal", "proposal")
    _owner_type(record, "contract_version", "2", "proposal")
    effect = _object(_field(record, "effect", "proposal"), "/effect")
    for name in CANONICAL_CHANGE_EFFECT_FIELDS:
        _field(effect, name, "/effect")  # "All effect fields required"
    _ordered_unique(effect["owning_scope_ids"], None, "/effect/owning_scope_ids")
    _ordered_unique(effect["read_scope_ids"], None, "/effect/read_scope_ids")
    knowledge_vector_subject(effect["input_vector"])
    return effect


def _ordered_unique(
    items: JsonValue,
    key: str | None,
    what: str,
    *,
    codes: tuple[str, str] = ("duplicate_scope", "unsorted_vector"),
) -> None:
    """Section 4.6: scope sets, vectors and component lists carry their unique canonical order
    (ascending by Unicode scalar value of the scope or component id) before freezing; an
    unordered or duplicated list is rejected, never repaired."""
    if not isinstance(items, list | tuple):
        _reject("not_an_array", f"{what} is a JSON array")
    previous: str | None = None
    for item in items:
        ident = item if key is None else _object(item, what).get(key)
        if not isinstance(ident, str):
            _reject("missing_field", f"{what} entries need a string {key or 'id'}")
        if previous is not None and ident == previous:
            _reject(codes[0], f"{what}: {ident!r} appears twice")
        if previous is not None and ident < previous:
            _reject(codes[1], f"{what} is not in ascending canonical order")
        previous = ident


# D201-contracts.json /$defs/CanonicalChangeEffect/required (a test re-derives it).
CANONICAL_CHANGE_EFFECT_FIELDS: Final = (
    "group_id",
    "root_budget_id",
    "effect_key",
    "owning_scope_ids",
    "read_scope_ids",
    "input_vector",
    "expected_heads",
    "native_batches",
    "activation_refs",
    "proposed_content_manifest",
    "allocation_manifest_ref",
    "impact_manifest",
    "impact_complete",
    "lineage_manifest",
    "validator_version",
    "requested_operation",
)

_SEMANTIC_FIELDS: Final = ("assertion_id", "version", "proposal")


def accepted_assertion_semantic_subject(envelope: JsonValue) -> dict[str, JsonValue]:
    """accepted-assertion-semantic/1: exactly {assertion_id, version, proposal}."""
    record = _object(envelope, "accepted assertion envelope")
    _owner_type(record, "contract_type", "AcceptedAssertionEnvelope", "envelope")
    return _exactly(record, _SEMANTIC_FIELDS, "envelope")


def accepted_assertion_record_subject(envelope: JsonValue) -> dict[str, JsonValue]:
    """accepted-assertion-record/1: the envelope except ``/record_digest``.

    The semantic digest is computed first: the envelope's ``semantic_digest`` must already be the
    accepted-assertion-semantic/1 digest of the same envelope.
    """
    record = _object(envelope, "accepted assertion envelope")
    semantic = digest("accepted-assertion-semantic/1", accepted_assertion_semantic_subject(record))
    claimed = _field(record, "semantic_digest", "envelope")
    if claimed != semantic.hex:
        _reject("stale_dependent_digest", "semantic_digest is not the semantic subject's digest")
    return {key: value for key, value in record.items() if key != "record_digest"}


_RELEASE_MANIFEST_FIELDS: Final = (
    "release_id",
    "generation_id",
    "storage_mode",
    "scope_vector",
    "components",
    "compiler_ref",
    "vector_validation_ref",
)
_RELEASE_EFFECT_FIELDS: Final = (
    "release_id",
    "manifest_digest",
    "expected_prior_release",
    "effect_key",
    "root_budget_id",
)


def _release(manifest: JsonValue) -> Mapping[str, JsonValue]:
    record = _object(manifest, "engine release manifest")
    _owner_type(record, "contract_type", "EngineReleaseManifest", "release manifest")
    return record


def release_manifest_subject(manifest: JsonValue) -> dict[str, JsonValue]:
    """release-manifest/2: exactly the seven manifest fields; scope_vector ordered by scope_id
    and components by component_id."""
    subject = _exactly(_release(manifest), _RELEASE_MANIFEST_FIELDS, "release manifest")
    _ordered_unique(subject["scope_vector"], "scope_id", "/scope_vector")
    _ordered_unique(
        subject["components"],
        "component_id",
        "/components",
        codes=("duplicate_entry", "unsorted_list"),
    )
    return subject


def release_effect_subject(manifest: JsonValue) -> dict[str, JsonValue]:
    """release-effect/2: exactly five fields; ``manifest_digest`` must be computed first."""
    record = _release(manifest)
    expected = digest("release-manifest/2", release_manifest_subject(record))
    if _field(record, "manifest_digest", "release manifest") != expected.hex:
        _reject("stale_dependent_digest", "manifest_digest is not the release-manifest/2 digest")
    return _exactly(record, _RELEASE_EFFECT_FIELDS, "release manifest")


def release_record_subject(manifest: JsonValue) -> Mapping[str, JsonValue]:
    """release-record/1: the complete accepted manifest, both hashes and the publish attempt."""
    record = _release(manifest)
    expected = digest("release-effect/2", release_effect_subject(record))
    if _field(record, "fingerprint", "release manifest") != expected.hex:
        _reject("stale_dependent_digest", "fingerprint is not the release-effect/2 digest")
    _field(record, "publish_attempt", "release manifest")
    return record


def query_effect_subject(
    *, principal_id: str, tenant_id: str | None, request: JsonValue
) -> dict[str, JsonValue]:
    """query-effect/1: trusted principal/tenant plus the QueryRequest minus ``idempotency_key``.

    ``principal_id`` and ``tenant_id`` come from the trusted authenticated context, never from
    the request body.
    """
    if not isinstance(principal_id, str) or not principal_id:
        _reject("missing_field", "query-effect/1 needs a trusted non-empty principal_id")
    if tenant_id is not None and (not isinstance(tenant_id, str) or not tenant_id):
        _reject("missing_field", "tenant_id is a non-empty string or null")
    record = _object(request, "query request")
    _owner_type(record, "contract_type", "QueryRequest", "query request")
    body = {key: value for key, value in record.items() if key != "idempotency_key"}
    return {"principal_id": principal_id, "tenant_id": tenant_id, "request": body}


def query_ast_subject(ast: JsonValue) -> Mapping[str, JsonValue]:
    """query-ast/1: the complete normalized AST exactly as the trusted compiler emitted it."""
    return _object(ast, "normalized query AST")


def _cut_scope(cut: JsonValue) -> str:
    try:
        return KnowledgeCut.from_json(cut).scope_id
    except RefError as exc:
        _reject("invalid_knowledge_cut", str(exc))


KNOWLEDGE_VECTOR_MAX: Final = 256  # D201 /$defs/KnowledgeVector minItems 1, maxItems 256


def knowledge_vector_subject(vector: JsonValue) -> Sequence[JsonValue]:
    """knowledge-vector/1: an already canonical vector (unique scopes, ascending scope_id).

    Verification never repairs: an unsorted vector is rejected, a duplicate scope is rejected
    rather than merged. Use ``canonical_knowledge_vector`` to order a fresh vector first.
    """
    if not isinstance(vector, list | tuple):
        _reject("not_an_array", "a knowledge vector is a JSON array")
    if not 1 <= len(vector) <= KNOWLEDGE_VECTOR_MAX:
        _reject("invalid_vector_length", f"a knowledge vector has 1..{KNOWLEDGE_VECTOR_MAX} cuts")
    for cut in vector:
        _cut_scope(cut)
    _ordered_unique(vector, "scope_id", "knowledge vector")
    return vector


def canonical_knowledge_vector(cuts: Sequence[JsonValue]) -> list[JsonValue]:
    """Order a fresh vector by scope_id (Unicode scalar order); duplicate scopes reject."""
    keyed = sorted(((_cut_scope(cut), cut) for cut in cuts), key=lambda item: item[0])
    ordered = [cut for _, cut in keyed]
    knowledge_vector_subject(ordered)
    return ordered


_NORMALIZE_FIELDS: Final = (
    "run_id",
    "base_snapshot",
    "expected_heads",
    "limits",
    "root_budget_id",
)
_EXECUTION_EXCLUDED: Final = frozenset(
    {"current_policy_binding", "current_control_generation", "inference_at"}
)


def normalize_effect_subject(normalize_request: JsonValue) -> dict[str, JsonValue]:
    """normalize-effect/1: five NormalizeRequest fields and the execution request minus exactly
    current_policy_binding, current_control_generation and inference_at.

    Top-level job/fence/cancellation/request_fingerprint fields are outside the subject; every
    other execution field (program/activation/dependency refs, native bindings, budget...) stays.
    """
    record = _object(normalize_request, "normalize request")
    subject: dict[str, JsonValue] = dict(_exactly(record, _NORMALIZE_FIELDS, "normalize request"))
    knowledge_vector_subject(subject["base_snapshot"])
    execution = _object(_field(record, "execution_request", "normalize request"), "execution")
    subject["execution_request"] = {
        key: value for key, value in execution.items() if key not in _EXECUTION_EXCLUDED
    }
    return subject


_REPAIR_FIELDS: Final = ("effect_key", "plan_ref", "root_budget_id")


def repair_effect_subject(repair_run: JsonValue) -> dict[str, JsonValue]:
    """repair-effect/1: exactly effect_key, plan_ref and root_budget_id from the RepairRun."""
    return _exactly(_object(repair_run, "repair run"), _REPAIR_FIELDS, "repair run")


def part_sha256(part: bytes) -> str:
    """The plain SHA-256 of one exact original ResultPart byte string."""
    return hashlib.sha256(_bytes(part)).hexdigest()


def selected_bytes_digest(parts: Sequence[bytes]) -> SubjectDigest:
    """selected-bytes/1: plain SHA-256 of the selected parts concatenated in listed order."""
    if isinstance(parts, bytes | bytearray | memoryview):
        _reject("not_a_part_list", "pass the ordered list of selected part byte strings")
    hasher = hashlib.sha256()
    for part in parts:
        hasher.update(_bytes(part))
    return SubjectDigest("selected-bytes/1", hasher.hexdigest())


def _bytes(part: object) -> bytes:
    if not isinstance(part, bytes | bytearray | memoryview):
        _reject("not_bytes", "a result part is exact original bytes")
    return bytes(part)


# The registered owner-record projection of each profile whose subject comes from one record.
# query-effect/1 additionally needs the trusted principal/tenant and selected-bytes/1 the raw
# parts, so they are called directly.
SUBJECT_BUILDERS: Final[Mapping[str, Callable[[JsonValue], JsonValue]]] = MappingProxyType(
    {
        "logical-artifact/1": logical_artifact_subject,
        "native-handle/1": native_handle_subject,
        "canonical-change/2": canonical_change_subject,
        "accepted-assertion-semantic/1": accepted_assertion_semantic_subject,
        "accepted-assertion-record/1": accepted_assertion_record_subject,
        "release-manifest/2": release_manifest_subject,
        "release-effect/2": release_effect_subject,
        "release-record/1": release_record_subject,
        "query-ast/1": query_ast_subject,
        "knowledge-vector/1": knowledge_vector_subject,
        "normalize-effect/1": normalize_effect_subject,
        "repair-effect/1": repair_effect_subject,
    }
)


def owner_digest(profile_id: str, owner_record: JsonValue) -> SubjectDigest:
    """Project ``owner_record`` to the profile's registered subject, then digest it."""
    try:
        build = SUBJECT_BUILDERS[profile_id]
    except KeyError:
        profile(profile_id)  # unregistered ids reject as such
        _reject("needs_direct_call", f"{profile_id} has no single-record subject builder")
    return digest(profile_id, build(owner_record))
