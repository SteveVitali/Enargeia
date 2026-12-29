"""Closed decoding, server identity and the trusted records of semantic task execution.

``TaskInvocation`` and ``TaskResult`` are not production schema selections (nor is the O207
``DraftProductionV1``): ``decode_invocation`` accepts exactly the pinned C202 members (the tests
check it against the one validator over a registry extended with that definition, as ADR-178 §2
did), and the records the broker writes are built here from server values only. The three draft
output kinds (``SemanticMappingProfile``, ``MappingProposal``, ``JoinabilityProposal``) *are*
registered C202 selections: a method's outputs are checked by the one validator
(``schema_validator``), never a second one. A NUL or a lone surrogate in any text is refused.

Identity is the server's (C202 ``x-semantic-guards``): a submitted ``task_id``,
``effect_fingerprint`` and ``cancellation_generation`` are replaced by the server's
(``scoped_id``, ``effect_fingerprint``, ``0``). The effect fingerprint is the SHA-256 of the
canonical bytes (the sole codec) of what 07 §6.2 says it covers: task kind, scope, exact
packet, package, program, policy and budget versions, result schema, the semantic operation
and the sink. A record's ``digest`` is the SHA-256 of its body's canonical bytes.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, cast

from engine.codec import JsonValue, encode, escape
from engine.schemas import C202, InstanceError, schema_validator

from .records import TaskRefusal
from .vocabulary import (
    C202_VERSION,
    CAPTURE_SOURCES,
    COORDINATE_SYSTEMS,
    E201_SCHEMA,
    EVIDENCE_CLASSES,
    EVIDENCE_MEMBERS,
    IMPLEMENTATION_ID,
    IMPLEMENTATION_KIND,
    IMPLEMENTATION_VERSION,
    INVOCATION_MEMBERS,
    LOCATOR_SOURCES,
    OPPOSED_LOCATOR_SOURCES,
    OUTPUT_KINDS,
    OUTPUT_MEMBERS,
    OUTPUT_STATUSES,
    OUTPUTS_MAX,
    RATIONALE_MAX,
    REPRESENTATION_SOURCES,
    SCOPE_MEMBERS,
    SINKS,
)

_DIGEST: Final = re.compile(r"^[a-f0-9]{64}$")
_DATE_TIME: Final = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})$"
)
ARTIFACT_REF_MEMBERS: Final = ("id", "version", "kind", "schema_version", "digest")


def plain(value: Any) -> Any:
    """A private deep copy of a plain JSON value (mappings and sequences become dict/list)."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def freeze(value: Any) -> Any:
    """An immutable view of a plain JSON value."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


def parse_time(value: Any) -> datetime | None:
    """The instant of an RFC 3339 ``date-time``, else ``None``."""
    if type(value) is not str or len(value) > 64 or not _DATE_TIME.match(value):
        return None
    try:
        moment = datetime.fromisoformat(value.replace("z", "Z").replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def wire_time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def digest_of(body: Any) -> str:
    """The SHA-256 of a body's canonical bytes under the sole codec."""
    return hashlib.sha256(encode(cast(JsonValue, plain(body)))).hexdigest()


def scoped_id(prefix: str, *parts: str) -> str:
    """An opaque record ID derived from the command identity (never from a name or URL)."""
    return (
        f"{prefix}-" + hashlib.sha256(encode(["semantic-tasks", prefix, *parts])).hexdigest()[:24]
    )


def same(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Two refs name the same exact artifact (kind, ID, version, digest)."""
    return all(
        left.get(n) is not None and left.get(n) == right.get(n)
        for n in ("kind", "id", "version", "digest")
    )


def exact_ref(left: Any, right: Any) -> bool:
    """Two C202 ``ArtifactRef`` values are equal in every member (schema version included)."""
    return isinstance(left, Mapping) and isinstance(right, Mapping) and dict(left) == dict(right)


def artifact(kind: str, identifier: str, body: Any, version: str = "1") -> dict[str, Any]:
    """The C202 ``ArtifactRef`` of a server record (its digest over the record's body)."""
    return {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": C202_VERSION,
        "digest": digest_of(body),
    }


def implementation_ref() -> dict[str, Any]:
    """This producer implementation's exact ``ArtifactRef`` (D-SEM03B-4)."""
    identity = {"implementation": IMPLEMENTATION_ID, "version": IMPLEMENTATION_VERSION}
    return artifact(IMPLEMENTATION_KIND, IMPLEMENTATION_ID, identity, IMPLEMENTATION_VERSION)


def e201_ref(ref: Mapping[str, Any], schema_uri: str = E201_SCHEMA) -> dict[str, Any]:
    """An E201 ``VersionedRef`` of a C202 ``ArtifactRef``."""
    return {"schema_uri": schema_uri} | {k: ref[k] for k in ("kind", "id", "version", "digest")}


# --- closed decoding ---------------------------------------------------------------------------


def _fail(code: str, pointer: str) -> TaskRefusal:
    return TaskRefusal("invalid", code, pointer)


def _text(value: Any, pointer: str, *, empty: bool = False) -> str:
    if type(value) is not str or (not empty and not value):
        raise _fail("invocation_schema_invalid", pointer)
    if "\x00" in value:
        raise _fail("nul_character", pointer)
    if any("\ud800" <= c <= "\udfff" for c in value):
        raise _fail("lone_surrogate", pointer)
    return value


def _object(value: Any, members: Sequence[str], pointer: str) -> dict[str, Any]:
    if type(value) is not dict or set(value) != set(members):
        raise _fail("invocation_schema_invalid", pointer or "/")
    for key in value:
        _text(key, f"{pointer}/{escape(str(key))}")
    return value


def _artifact_ref(value: Any, pointer: str) -> dict[str, Any]:
    ref = _object(value, ARTIFACT_REF_MEMBERS, pointer)
    for name in ARTIFACT_REF_MEMBERS:
        _text(ref[name], f"{pointer}/{name}")
    if not _DIGEST.match(ref["digest"]):
        raise _fail("invocation_schema_invalid", f"{pointer}/digest")
    return ref


def _texts(value: Any, pointer: str, *, minimum: int = 0) -> list[str]:
    if type(value) is not list or len(value) < minimum:
        raise _fail("invocation_schema_invalid", pointer)
    return [_text(v, f"{pointer}/{i}") for i, v in enumerate(value)]


def _scope(value: Any, pointer: str) -> dict[str, Any]:
    scope = _object(value, SCOPE_MEMBERS, pointer)
    for name in ("task_kind", "relation_class", "consequence_class"):
        _text(scope[name], f"{pointer}/{name}")
    _texts(scope["family_ids"], f"{pointer}/family_ids", minimum=1)
    for name in ("jurisdictions", "representation_versions"):
        _texts(scope[name], f"{pointer}/{name}")
    if type(scope["source_refs"]) is not list:
        raise _fail("invocation_schema_invalid", f"{pointer}/source_refs")
    for i, ref in enumerate(scope["source_refs"]):
        _artifact_ref(ref, f"{pointer}/source_refs/{i}")
    _artifact_ref(scope["population_ref"], f"{pointer}/population_ref")
    return scope


def decode_invocation(raw: Any) -> dict[str, Any]:
    """A private copy of a C202 ``TaskInvocation`` with exactly its pinned members, else
    ``invalid`` at the first offending pointer."""
    body = _object(plain(raw) if type(raw) is dict else raw, INVOCATION_MEMBERS, "")
    _text(body["task_id"], "/task_id")
    _scope(body["scope"], "/scope")
    for name in (
        "task_policy_ref",
        "packet_ref",
        "package_ref",
        "result_schema_ref",
        "current_authority_ref",
        "budget_profile_ref",
    ):
        _artifact_ref(body[name], f"/{name}")
    if body["model_program_ref"] is not None:
        _artifact_ref(body["model_program_ref"], "/model_program_ref")
    _texts(body["allowed_tool_operations"], "/allowed_tool_operations")
    _text(body["budget_root_id"], "/budget_root_id")
    if parse_time(body["deadline"]) is None:
        raise _fail("invocation_schema_invalid", "/deadline")
    generation = body["cancellation_generation"]
    if type(generation) is not int or generation < 0:
        raise _fail("invocation_schema_invalid", "/cancellation_generation")
    fingerprint = body["effect_fingerprint"]
    if type(fingerprint) is not str or not _DIGEST.match(fingerprint):
        raise _fail("invocation_schema_invalid", "/effect_fingerprint")
    if body["output_sink"] not in SINKS or type(body["output_sink"]) is not str:
        raise _fail("invocation_schema_invalid", "/output_sink")
    if body["canonical_write_authority"] is not False:
        raise _fail("canonical_write_refused", "/canonical_write_authority")
    return body


def effect_fingerprint(invocation: Mapping[str, Any], task_kind: str, operation_id: str) -> str:
    """The C202 ``EffectFingerprint`` of an invocation (module docstring)."""
    covered = {
        "task_kind": task_kind,
        "scope": plain(invocation["scope"]),
        "packet_ref": plain(invocation["packet_ref"]),
        "package_ref": plain(invocation["package_ref"]),
        "task_policy_ref": plain(invocation["task_policy_ref"]),
        "model_program_ref": plain(invocation["model_program_ref"]),
        "budget_profile_ref": plain(invocation["budget_profile_ref"]),
        "result_schema_ref": plain(invocation["result_schema_ref"]),
        "operation": operation_id,
        "output_sink": invocation["output_sink"],
    }
    return digest_of(covered)


# --- a method's structured output ------------------------------------------------------------


class OutputProblem(Exception):
    """A method's output that is not exactly the envelope (``failed_contract``, never coerced)."""

    def __init__(self, code: str, pointer: str) -> None:
        super().__init__(f"{code} at {pointer}")
        self.code = code
        self.pointer = pointer


def _bad_text(value: Any) -> bool:
    return (
        type(value) is not str or "\x00" in value or any("\ud800" <= c <= "\udfff" for c in value)
    )


def _evidence(value: Any, pointer: str) -> dict[str, Any]:
    if type(value) is not dict or set(value) != set(EVIDENCE_MEMBERS):
        raise OutputProblem("evidence_schema_invalid", pointer)
    for name in ("capture_ref", "representation_ref", "current_use_ref"):
        try:
            _artifact_ref(value[name], f"{pointer}/{name}")
        except TaskRefusal:
            raise OutputProblem("evidence_schema_invalid", f"{pointer}/{name}") from None
    for name in ("locator", "extraction_version"):
        if _bad_text(value[name]) or not value[name]:
            raise OutputProblem("evidence_schema_invalid", f"{pointer}/{name}")
    if value["coordinate_system"] not in COORDINATE_SYSTEMS:
        raise OutputProblem("evidence_schema_invalid", f"{pointer}/coordinate_system")
    if value["evidence_class"] not in EVIDENCE_CLASSES:
        raise OutputProblem("evidence_schema_invalid", f"{pointer}/evidence_class")
    uncertainties = value["uncertainties"]
    if type(uncertainties) is not list or any(_bad_text(u) or not u for u in uncertainties):
        raise OutputProblem("evidence_schema_invalid", f"{pointer}/uncertainties")
    return value


def decode_output(raw: Any) -> dict[str, Any]:
    """A private copy of a method's structured-output envelope (ADR-242 §4): a closed object
    whose status is one a method may declare, whose drafts each satisfy their registered C202
    definition through the one validator and whose evidence is C202 ``EvidenceRef``. Anything
    else raises ``OutputProblem`` (the attempt is ``failed_contract``)."""
    if type(raw) is not dict or set(raw) != set(OUTPUT_MEMBERS):
        raise OutputProblem("output_schema_invalid", "/")
    body: dict[str, Any] = plain(raw)
    if body["status"] not in OUTPUT_STATUSES or type(body["status"]) is not str:
        raise OutputProblem("output_status_invalid", "/status")
    validator = schema_validator()
    total = 0
    for member, kind in OUTPUT_KINDS.items():
        items = body[member]
        if type(items) is not list or len(items) > OUTPUTS_MAX:
            raise OutputProblem("output_schema_invalid", f"/{member}")
        total += len(items)
        for i, item in enumerate(items):
            pointer = f"/{member}/{i}"
            try:
                result = validator.validate(
                    item, C202.uri, f"/$defs/{kind}", version=C202.version, digest=C202.sha256
                )
            except InstanceError:
                raise OutputProblem("output_not_json", pointer) from None
            if not result.valid:
                raise OutputProblem(f"output_{kind}_invalid", pointer)
            if item["artifact"]["kind"] != kind:
                raise OutputProblem("output_kind_mismatch", f"{pointer}/artifact/kind")
    for member in ("support", "contrary"):
        if type(body[member]) is not list:
            raise OutputProblem("output_schema_invalid", f"/{member}")
        for i, item in enumerate(body[member]):
            _evidence(item, f"/{member}/{i}")
    rationale = body["checkable_rationale"]
    if _bad_text(rationale) or not rationale or len(rationale) > RATIONALE_MAX:
        raise OutputProblem("rationale_invalid", "/checkable_rationale")
    unresolved = body["unresolveds"]
    if type(unresolved) is not list or any(_bad_text(u) or not u for u in unresolved):
        raise OutputProblem("output_schema_invalid", "/unresolveds")
    if body["status"] == "proposed" and total == 0:
        raise OutputProblem("proposed_without_output", "/status")
    if body["status"] != "proposed" and body["status"] != "completed_typed_judgment" and total:
        raise OutputProblem("output_without_proposal", "/status")
    return body


def _identity(ref: Mapping[str, Any]) -> tuple[Any, ...]:
    return (ref["kind"], ref["id"], ref["version"], ref["digest"])


def _cited(ref: Any, schema_version: Any) -> dict[str, Any] | None:
    """The C202 ``ArtifactRef`` a packet C201 ``Ref`` is cited as: its kind, ID and version, the
    packet's schema version and its SHA-256 hex. ``None``: not citable (no SHA-256 digest)."""
    if not isinstance(ref, Mapping) or not isinstance(ref.get("digest"), Mapping):
        return None
    if ref["digest"].get("algorithm") != "sha256":
        return None
    return {
        "id": ref.get("id"),
        "version": ref.get("version"),
        "kind": ref.get("kind"),
        "schema_version": schema_version,
        "digest": ref["digest"].get("hex"),
    }


def _representation_of(capture: Mapping[str, Any]) -> str:
    """The packet member that represents a capture: a capture of the native schema is read
    through the packet's ``schema_ref``, every other capture through its selected projection."""
    digest = capture.get("digest")
    subject = digest.get("subject") if isinstance(digest, Mapping) else None
    return "schema_ref" if subject == "schema" else "projection_ref"


def packet_evidence(packet: Mapping[str, Any], role: str) -> list[dict[str, Any]]:
    """The packet's evidence items a cited ``EvidenceRef`` of ``role`` (``support``/``contrary``)
    may be: for each citable capture, its exact cited ref, the class its source gives it, the
    exact cited ref of the one representation that reads it and the locators the role may cite
    (the packet's ``locator_ids`` and the locators of its C201 evidence lists, never those of the
    opposed list, even when ``locator_ids`` or another list names them too: a packet ``contrary``
    locator is never support, a packet ``support`` locator never contrary). The packet binds no
    locator to a capture, so the locators are the packet's for that role (ADR-244 §5, ADR-245 §2,
    D-SEM03B-7)."""
    version = packet["envelope"]["schema_version"]
    opposed = OPPOSED_LOCATOR_SOURCES[role]
    locators = set(packet["locator_ids"]) | {
        e.get("locator_id")
        for member in LOCATOR_SOURCES
        if member != opposed
        for e in packet[member]
    }
    # Subtracted after the union: the opposed list's locators are never this role's.
    locators -= {e.get("locator_id") for e in packet[opposed]}
    locators.discard(None)
    items = []
    for member, evidence_class in CAPTURE_SOURCES.items():
        for capture in packet[member]:
            cited = _cited(capture, version)
            source = _representation_of(capture) if cited is not None else None
            representation = None if source is None else _cited(packet[source], version)
            if cited is None or representation is None:
                continue
            items.append(
                {
                    "capture_ref": cited,
                    "evidence_class": evidence_class,
                    "representation_ref": representation,
                    "locators": frozenset(locators),
                }
            )
    return items


def resolve_evidence(
    item: Mapping[str, Any],
    packet: Mapping[str, Any],
    receipt_ref: Mapping[str, Any],
    role: str = "support",
) -> tuple[dict[str, Any] | None, str]:
    """A decoded C202 ``EvidenceRef`` cited as ``role`` resolved against the task's exact packet
    and its accepted consumer receipt (07 §6.1 "a matching string or existing ID is
    insufficient"), with the evidence class the capture's provenance gives it; else
    ``(None, reason)``. The item must be **one** packet evidence item (``packet_evidence``) as a
    whole (ADR-244 §5):

    * ``capture_ref``: exactly (kind, ID, version, schema version, SHA-256 digest) one of the
      packet's ``catalog_refs`` (publisher documentation) or ``extraction_refs`` (publisher
      observation);
    * ``representation_ref``: exactly that capture's representation (``schema_ref`` for a schema
      capture, else ``projection_ref``);
    * ``locator``: one the packet offers for the role (never a packet ``contrary`` locator as
      support, nor a packet ``support`` locator as contrary);
    * ``current_use_ref``: exactly (every member) the packet's accepted consumer receipt (the
      record under which its current use was judged permitted).

    A packet C201 ``EvidenceRef`` (no version or digest) and its F1 ``UseEvaluation`` admission
    (no version or digest) cannot be resolved exactly here (ADR-243 §2, D-SEM03B-7). The
    method's ``evidence_class`` is replaced, never trusted."""
    items = packet_evidence(packet, role)
    captured = [e for e in items if e["capture_ref"] == dict(item["capture_ref"])]
    if not captured:
        return None, "capture_not_in_packet"
    version = packet["envelope"]["schema_version"]
    representations = {
        _identity(r)
        for r in (_cited(packet[member], version) for member in REPRESENTATION_SOURCES)
        if r is not None
    }
    matched = [e for e in captured if e["representation_ref"] == dict(item["representation_ref"])]
    if not matched:
        if _identity(item["representation_ref"]) in representations:
            return None, "representation_not_the_captures"
        return None, "representation_not_in_packet"
    located = [e for e in matched if item["locator"] in e["locators"]]
    if not located:
        everywhere = {
            e.get("locator_id") for member in LOCATOR_SOURCES for e in packet[member]
        } | set(packet["locator_ids"])
        if item["locator"] in everywhere:
            return None, f"locator_not_{role}"
        return None, "locator_not_in_packet"
    if dict(item["current_use_ref"]) != dict(receipt_ref):
        return None, "current_use_not_receipt"
    resolved: dict[str, Any] = plain(item)
    resolved["evidence_class"] = located[0]["evidence_class"]
    return resolved, "resolved"


def scope_within(part: Mapping[str, Any], task: Mapping[str, Any]) -> bool:
    """A claim's or edge's own C202 ``Scope`` equals, or falls within, the task's: the same task
    kind, relation and consequence class and population, and each list (families, sources,
    jurisdictions, representation versions) a subset of the task's (an empty task list admits
    only an empty one: no list widens the task)."""
    for name in ("task_kind", "relation_class", "consequence_class", "population_ref"):
        if part.get(name) != task.get(name):
            return False
    for name in ("family_ids", "source_refs", "jurisdictions", "representation_versions"):
        allowed = [plain(v) for v in task.get(name, ())]
        if any(plain(v) not in allowed for v in part.get(name, ())):
            return False
    return True


def receipt_artifact(receipt: Mapping[str, Any]) -> dict[str, Any]:
    """The C202 ``ArtifactRef`` of a packet's accepted consumer receipt (its body's digest)."""
    return artifact("ConsumerReceipt", str(receipt["envelope"]["id"]), receipt)


def output_refs(output: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The exact ``ArtifactRef`` of every draft in an envelope, in DraftProductionV1 order."""
    return [plain(item["artifact"]) for member in OUTPUT_KINDS for item in output[member]]
