"""Assertion proposals checked against their registered predicate signature.

``check_proposal`` takes a C202 ``AssertionProposalV2`` as the sole codec parsed it from its
original bytes (exact numbers, every member) and answers, without changing it:

* ``canonical``: the proposal matches its predicate's registered signature exactly: the active
  module version named by ``predicate {id: "<module_id>/<predicate_id>", version}``; a subject and
  object of the declared endpoint types (or declared descendants of the same grain), each at its own
  type's grain (``identity_scope`` is the named type's identity policy, which must be the endpoint
  type's, and ``output_grain`` the subject endpoint's: no silent grain change through a subtype);
  endpoint types resolve through the active registry or, for an exact dependency the predicate's
  module pins, through that pinned version (a compatible successor of the dependency leaves the
  dependent's answers intact); a value of the declared literal type (a decimal stays an exact
  decimal string; a JSON number is never cast); an extent of the predicate's temporal mode whose
  bound states agree with its bounds; typed references that parse as the exact codec types (native
  and logical refs stay distinct);
* ``native_evidence``: the proposal carries only native meaning: a source-record subject for an
  entity predicate, or an ``inherited_native`` value for a literal predicate. It may remain
  permitted native evidence; it is never upgraded to a canonical assertion;
* ``refused``: anything else, with every problem located. A member outside the closed proposal,
  its value payload, extent or extent bounds is ``unvalidated_extension``, and the caller's
  ``structure`` check (the one schema validator over the C202 ``AssertionProposalV2``: every nested
  member closed and typed, evidence locators of their exact native kinds) must pass: no canonical
  extension JSON at any depth.

``check_batch`` adds the cardinality signature: under a ``one`` predicate, one extraction never
asserts two different values for one subject, identified by its kind and identifier whatever
type it names (different extractions may contradict and coexist).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from engine.codec import (
    C202ArtifactRef,
    CodecError,
    Json,
    JsonNumber,
    LiteralError,
    PortVersionRef,
    RefError,
    decimal_literal,
    encode,
    parse_port_logical_ref,
)

from .signatures import ContractRef, ModuleVersion, PredicateSignature, Problem, TypeSignature
from .vocabulary import NATIVE_OCCURRENCE_GRAIN, TYPE_KIND

CANONICAL: Final = "canonical"
NATIVE_EVIDENCE: Final = "native_evidence"
REFUSED: Final = "refused"

# C202-contracts.json /$defs/AssertionProposalV2 required members (closed object).
PROPOSAL_MEMBERS: Final = (
    "effect_id", "operation", "subject", "predicate", "value", "object", "polarity", "origin",
    "valid_extent", "support", "contrary", "program_ref", "emission_rule_ref", "replaces", "cause",
    "produced_at", "knowledge_commit", "extraction_ref", "mapping_ref", "rule_model_ref",
    "anomaly_codes", "conflict_group", "current_policy_binding", "activation_ref",
    "approved_join_ref", "native_preservation_refs", "observation_clocks", "output_grain",
    "inherited_valid_extent",
)  # fmt: skip
# D201 /$defs/Literal variants: kind -> closed member set.
_LITERAL_MEMBERS: Final = {
    "text": ("kind", "value"),
    "decimal": ("kind", "value", "unit", "currency", "quantity_scope"),
    "boolean": ("kind", "value"),
    "concept": ("kind", "id", "version"),
    "temporal": ("kind", "value"),
    "identifier": ("kind", "literal", "issuer", "namespace", "program", "epoch"),
}
_EXTENT_MEMBERS: Final = (
    "shape",
    "lower",
    "upper",
    "lower_state",
    "upper_state",
    "bounds",
    "uncertainty_reason",
)
_POINT_MEMBERS: Final = ("domain", "literal", "precision", "timezone_basis")
_BOUNDS: Final = ("[)", "[]", "(]", "()", "closed_point", "unknown")
_PAYLOAD_MEMBERS: Final = {
    "inherited_native": ("kind", "value"),
    "literal": ("kind", "literal"),
    "geometry": ("kind", "geometry"),
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class ResolvedPredicate:
    """A predicate's registered signature, the exact module version declaring it, whether that
    version is active, and the types of the exact versions it pins (by D201 ``TypeRef``
    ``(id, version)``): its endpoints resolve through them whatever their later supersession."""

    module: ModuleVersion
    module_ref: ContractRef
    predicate: PredicateSignature
    active: bool
    pinned_types: Mapping[tuple[str, str], TypeSignature] = field(
        default_factory=lambda: MappingProxyType({})
    )


# (module_id, version) of a type, from a D201 TypeRef {id: "<module>/<type>", version}.
TypeResolver = Callable[[str, str], TypeSignature | None]
PredicateResolver = Callable[[str, str], ResolvedPredicate | None]
# The caller's structural check of the whole proposal (the C202 ``AssertionProposalV2`` schema
# through the one schema validator): every problem it finds, empty when the shape is exact.
StructureCheck = Callable[[Json], Sequence[Problem]]


@dataclass(frozen=True, slots=True)
class ProposalCheck:
    outcome: str
    problems: tuple[Problem, ...]
    module_ref: ContractRef | None
    identity: str  # SHA-256 of the proposal's exact canonical bytes (unchanged by the check)


def _members(
    value: Json, pointer: str, names: Sequence[str], out: list[Problem]
) -> dict[str, Json]:
    if not isinstance(value, dict):
        out.append(Problem(pointer or "/", "type"))
        return {}
    out.extend(Problem(f"{pointer}/{k}", "unvalidated_extension") for k in value if k not in names)
    out.extend(Problem(f"{pointer}/{k}", "required") for k in names if k not in value)
    return value


def _type_key(ref: Json) -> tuple[str, str] | None:
    if not isinstance(ref, dict) or set(ref) != {"id", "version"}:
        return None
    ident, version = ref["id"], ref["version"]
    if not isinstance(ident, str) or not isinstance(version, str) or ident.count("/") != 1:
        return None
    return ident, version


def _endpoint_key(module: ModuleVersion, ref: ContractRef) -> tuple[str, str]:
    """The (TypeRef id, version) of a signature's endpoint type ref."""
    if ref.version is not None:
        return ref.id, ref.version
    return ref.id, module.version


def _descends(
    key: tuple[str, str], expected: tuple[str, str], types: TypeResolver, depth: int = 0
) -> bool:
    if key == expected:
        return True
    signature = types(*key)
    if signature is None or depth > 64:
        return False
    module_version = key[1]
    return any(
        _descends((p.id, p.version or module_version), expected, types, depth + 1)
        for p in signature.parent_type_refs
        if p.kind == TYPE_KIND
    )


def endpoint_admits(
    resolved: ResolvedPredicate, endpoint: ContractRef, type_id: str, version: str,
    types: TypeResolver,
) -> bool:  # fmt: skip
    """Whether a thing of the type ``type_id`` at ``version`` may stand at ``endpoint`` of the
    predicate: it is the declared type or a declared descendant of the same grain."""
    types = _through_pins(types, resolved.pinned_types)
    expected = _endpoint_key(resolved.module, endpoint)
    declared, own = types(*expected), types(type_id, version)
    if declared is None or own is None or not _descends((type_id, version), expected, types):
        return False
    return own.grain == declared.grain


def _entity(
    value: Json,
    pointer: str,
    expected: tuple[str, str],
    types: TypeResolver,
    out: list[Problem],
    code: str,
) -> None:
    got = _members(value, pointer, ("kind", "id", "type", "identity_scope"), out)
    if got.get("kind") != "entity":
        out.append(Problem(f"{pointer}/kind", code))
        return
    key = _type_key(got.get("type"))
    if key is None or not _descends(key, expected, types):
        out.append(Problem(f"{pointer}/type", code))
        return
    declared, own = types(*expected), types(*key)
    # The entity is at its own type's grain, and that grain is the endpoint's: a descendant of
    # another grain is a grain change, never silently counted at the ancestor's grain (AC2).
    if (
        declared is None
        or own is None
        or own.grain != declared.grain
        or got.get("identity_scope") != own.grain.id
    ):
        out.append(Problem(f"{pointer}/identity_scope", "grain_mismatch"))


def _literal(value: Json, pointer: str, literal_type: str, out: list[Problem]) -> None:
    kind = value.get("kind") if isinstance(value, dict) else None
    if kind != literal_type or kind not in _LITERAL_MEMBERS:
        out.append(Problem(f"{pointer}/kind", "literal_type_mismatch"))
        return
    got = _members(value, pointer, _LITERAL_MEMBERS[kind], out)
    held = got.get("value")
    if kind == "decimal":
        if isinstance(held, JsonNumber):
            out.append(Problem(f"{pointer}/value", "inexact_number"))  # never cast to a decimal
            return
        try:
            decimal_literal(held)
        except LiteralError:
            out.append(Problem(f"{pointer}/value", "decimal_literal"))
    elif (kind == "text" and not isinstance(held, str)) or (
        kind == "boolean" and not isinstance(held, bool)
    ):
        out.append(Problem(f"{pointer}/value", "literal_value"))


def _extent(value: Json, pointer: str, mode: str, out: list[Problem]) -> None:
    got = _members(value, pointer, _EXTENT_MEMBERS, out)
    if got.get("shape") != mode:
        out.append(Problem(f"{pointer}/shape", "temporal_mode_mismatch"))
    for end in ("lower", "upper"):
        state = got.get(f"{end}_state")
        if state not in ("known", "unknown", "unbounded"):
            out.append(Problem(f"{pointer}/{end}_state", "enum"))
        elif (state == "known") == (got.get(end) is None):
            out.append(Problem(f"{pointer}/{end}", "extent_bounds"))
        elif got.get(end) is not None:
            _members(got.get(end), f"{pointer}/{end}", _POINT_MEMBERS, out)
    if "bounds" in got and got.get("bounds") not in _BOUNDS:
        out.append(Problem(f"{pointer}/bounds", "enum"))


def _refs(got: Mapping[str, Json], out: list[Problem]) -> None:
    replaces = got.get("replaces")
    for i, ref in enumerate(replaces if isinstance(replaces, list) else []):
        try:
            parse_port_logical_ref(ref)
        except RefError:
            out.append(Problem(f"/replaces/{i}", "ref_form"))
    exact: list[tuple[str, Json]] = [("/extraction_ref", got.get("extraction_ref")),
                                     ("/mapping_ref", got.get("mapping_ref"))]  # fmt: skip
    if got.get("rule_model_ref") is not None:
        exact.append(("/rule_model_ref", got.get("rule_model_ref")))
    refs = got.get("native_preservation_refs")
    if isinstance(refs, list):
        exact += [(f"/native_preservation_refs/{i}", r) for i, r in enumerate(refs)]
    else:
        exact.append(("/native_preservation_refs", None))
    for pointer, ref in exact:
        try:
            PortVersionRef.from_json(ref)
        except RefError:
            out.append(Problem(pointer, "ref_form"))
    for name in ("program_ref", "emission_rule_ref", "activation_ref"):
        try:
            C202ArtifactRef.from_json(got.get(name))
        except RefError:
            out.append(Problem(f"/{name}", "ref_form"))


def identity_of(proposal: Json) -> str:
    """SHA-256 of the proposal's canonical bytes under the sole codec (exact numbers)."""
    return hashlib.sha256(encode(proposal)).hexdigest()


def _through_pins(
    types: TypeResolver, pinned: Mapping[tuple[str, str], TypeSignature]
) -> TypeResolver:
    """``types``, else the predicate module's exact pinned dependency types."""

    def resolve(type_id: str, version: str) -> TypeSignature | None:
        return types(type_id, version) or pinned.get((type_id, version))

    return resolve


def _subject_identity(subject: Json) -> bytes:
    """A subject's identity for the cardinality slot: its kind and identifier, never the type it
    names (two type refs of one subject are one subject)."""
    if isinstance(subject, dict):
        return encode({"kind": subject.get("kind"), "id": subject.get("id")})
    return encode(subject)


def check_proposal(
    proposal: Json,
    predicates: PredicateResolver,
    types: TypeResolver,
    structure: StructureCheck,
) -> ProposalCheck:
    """Check one proposal against its registered predicate signature (module docstring)."""
    try:
        identity = identity_of(proposal)
    except CodecError:
        return ProposalCheck(REFUSED, (Problem("/", "not_codec_json"),), None, "")
    out: list[Problem] = list(structure(proposal))
    got = _members(proposal, "", PROPOSAL_MEMBERS, out)
    key = _type_key(got.get("predicate"))
    resolved = None if key is None else predicates(*key)
    if resolved is None:
        out.append(Problem("/predicate", "predicate_unregistered"))
        return ProposalCheck(REFUSED, tuple(out), None, identity)
    if not resolved.active:
        out.append(Problem("/predicate/version", "module_not_active"))
    signature, module = resolved.predicate, resolved.module
    types = _through_pins(types, resolved.pinned_types)
    subject_type = _endpoint_key(module, signature.subject_type_ref)
    declared = types(*subject_type)
    native = False
    subject = got.get("subject")
    if isinstance(subject, dict) and subject.get("kind") == "source_record":
        _members(subject, "/subject", ("kind", "id"), out)
        native = declared is None or declared.grain.id != NATIVE_OCCURRENCE_GRAIN
    else:
        _entity(subject, "/subject", subject_type, types, out, "subject_type_mismatch")
    if declared is not None and got.get("output_grain") != declared.grain.id and not native:
        out.append(Problem("/output_grain", "grain_mismatch"))
    value, obj = got.get("value"), got.get("object")
    if signature.object_type_ref is not None:
        if value is not None:
            out.append(Problem("/value", "value_on_relation"))
        if obj is None:
            out.append(Problem("/object", "object_required"))
        else:
            expected = _endpoint_key(module, signature.object_type_ref)
            _entity(obj, "/object", expected, types, out, "object_type_mismatch")
    else:
        if obj is not None:
            out.append(Problem("/object", "object_on_literal"))
        kind = value.get("kind") if isinstance(value, dict) else None
        payload = _members(value, "/value", _PAYLOAD_MEMBERS.get(str(kind), ("kind",)), out)
        if payload.get("kind") == "inherited_native":
            native = True  # unknown native evidence: retained, never a canonical literal
        elif payload.get("kind") == "literal":
            _literal(payload.get("literal"), "/value/literal", str(signature.literal_type), out)
        else:
            out.append(Problem("/value", "literal_type_mismatch"))
    _extent(got.get("valid_extent"), "/valid_extent", signature.temporal_mode, out)
    _refs(got, out)
    outcome = REFUSED if out else NATIVE_EVIDENCE if native else CANONICAL
    return ProposalCheck(outcome, tuple(out), resolved.module_ref, identity)


def check_batch(
    proposals: Sequence[Json],
    predicates: PredicateResolver,
    types: TypeResolver,
    structure: StructureCheck,
) -> list[ProposalCheck]:
    """``check_proposal`` for each, then the ``one`` cardinality across the batch."""
    checks = [check_proposal(p, predicates, types, structure) for p in proposals]
    seen: dict[tuple[Any, ...], bytes] = {}
    for index, (proposal, check) in enumerate(zip(proposals, checks, strict=True)):
        if check.outcome != CANONICAL or not isinstance(proposal, dict):
            continue
        key = _type_key(proposal.get("predicate"))
        resolved = None if key is None else predicates(*key)
        if resolved is None or resolved.predicate.cardinality != "one":
            continue
        if proposal.get("polarity") != "asserts" or proposal.get("operation") != "assert":
            continue
        slot = (
            key,
            _subject_identity(proposal.get("subject")),
            encode(proposal.get("extraction_ref")),
        )
        held = encode({"value": proposal.get("value"), "object": proposal.get("object")})
        if seen.setdefault(slot, held) != held:
            checks[index] = ProposalCheck(
                REFUSED,
                (*check.problems, Problem("", "cardinality_exceeded")),
                check.module_ref,
                check.identity,
            )
    return checks
