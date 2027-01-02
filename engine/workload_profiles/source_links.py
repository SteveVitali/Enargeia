"""The source-record relation envelope (D203 §3, "a consequential closed-schema seam").

The inherited ``F3_EntityLinkValue.target_type`` enum cannot name a new type. A relation whose
target is a source-record type therefore travels as ``value.kind=inherited_native``,
``value.value.kind=EntityLinkValue``, ``target.kind=source_record``,
``target_type=SourceRecordHandle`` and the exact relation scope, with ``object=null``.
``SourceRecordHandle`` is the transport envelope, not a type erasure: the trusted target handle's
actual ``source_subject`` type and version are resolved (``HandleTypes``) and must be exactly the
predicate's registered range; the subject handle's must be its domain, and both handles must be
of the caller's tenant.

``source_link_problems`` answers every problem of one proposal against a ``source_link``
predicate row (ADR-235 §7):

* the closed shapes are the one validator's: the subject is validated by
  ``engine.schemas.schema_validator()`` against C202 ``F3_SubjectRef`` and the link against C202
  ``F3_EntityLinkValue`` (each issue is ``schema:<keyword>`` at its instance path); the proposal
  names only C202 ``AssertionProposalV2`` members (``unvalidated_extension`` otherwise) and holds
  ``predicate``, ``subject``, ``value`` and ``object`` (``required``); each other member it holds
  is validated against ``AssertionProposalV2`` by the same validator (ADR-236 §4), and the
  inherited value is exactly ``{kind, value}``;
* the semantic checks are this owner's: the proposal's ``predicate`` is exactly the expected
  registered predicate (``predicate_differs``), ``object`` is null, the value is
  ``inherited_native`` → ``EntityLinkValue``, the targets are ``source_record`` handles, the
  ``target_type`` is the envelope (a new type name is refused: the inherited enum is never
  extended), the relation scope is the expected one, and each handle resolves to exactly the
  predicate's domain or range type and version in the caller's tenant.

A physical entity relation (``value_kind=object``) never uses this envelope: it uses the object
port with independently accepted anchors (``not_source_link_predicate``). Nothing here writes a
link or an index row.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.ontology import PROPOSAL_MEMBERS, Problem
from engine.schemas import C202, InstanceError, schema_validator

from .registry_rows import PredicateRow
from .vocabulary import (
    ENTITY_LINK_VALUE,
    ENVELOPE_TARGET_TYPE,
    INHERITED_NATIVE,
    SOURCE_LINK,
    SOURCE_RECORD,
)


@dataclass(frozen=True, slots=True)
class ResolvedHandle:
    """A trusted handle's registered ``source_subject``: its type, type version and tenant."""

    type_id: str
    type_version: str
    tenant_id: str


# A trusted handle id -> its registered ``source_subject`` (``None``: not registered).
HandleTypes = Callable[[str], ResolvedHandle | None]
_REQUIRED: Final = ("predicate", "subject", "value", "object")
_VALUE_MEMBERS: Final = ("kind", "value")
SUBJECT_REF_SCHEMA: Final = "/$defs/F3_SubjectRef"
ENTITY_LINK_SCHEMA: Final = "/$defs/F3_EntityLinkValue"
PROPOSAL_SCHEMA: Final = "/$defs/AssertionProposalV2"


def _shape(instance: object, fragment: str, pointer: str, out: list[Problem]) -> bool:
    """Validate ``instance`` with the one validator; ``True`` when it has the closed shape."""
    try:
        result = schema_validator().validate(
            instance, C202.uri, fragment, version=C202.version, digest=C202.sha256
        )
    except InstanceError:
        out.append(Problem(pointer, "schema:not_json"))
        return False
    for issue in result.issues:
        out.append(Problem(f"{pointer}{issue.instance_path}" or "/", f"schema:{issue.keyword}"))
    return result.valid


def _handle(
    ref: object,
    pointer: str,
    expected: tuple[str, str],
    tenant_id: str,
    handle_types: HandleTypes,
    out: list[Problem],
    mismatch: str,
) -> None:
    if not _shape(ref, SUBJECT_REF_SCHEMA, pointer, out):
        return
    assert type(ref) is dict
    if ref["kind"] != SOURCE_RECORD:
        out.append(Problem(f"{pointer}/kind", "not_source_record"))
        return
    actual = handle_types(ref["id"])
    if actual is None:
        out.append(Problem(f"{pointer}/id", "handle_unresolved"))
    elif type(actual) is not ResolvedHandle:
        raise TypeError("a handle owner answers a ResolvedHandle")
    elif actual.tenant_id != tenant_id:
        out.append(Problem(f"{pointer}/id", "handle_tenant_differs"))
    elif (actual.type_id, actual.type_version) != expected:
        out.append(Problem(f"{pointer}/id", mismatch))


def _other_members(proposal: Mapping[str, Any], out: list[Problem]) -> None:
    """Validate the proposal's other ``AssertionProposalV2`` members with the one validator
    (ADR-236 §4): every issue inside a member this owner does not judge itself. The envelope is a
    partial proposal, so the root's ``required`` issues are not this check's."""
    others = [n for n in proposal if n in PROPOSAL_MEMBERS and n not in _REQUIRED]
    if not others:
        return
    try:
        result = schema_validator().validate(
            dict(proposal), C202.uri, PROPOSAL_SCHEMA, version=C202.version, digest=C202.sha256
        )
    except InstanceError:
        out.append(Problem("/", "schema:not_json"))
        return
    seen: set[tuple[str, str]] = set()
    for issue in result.issues:
        member = issue.instance_path.split("/")[1] if issue.instance_path else ""
        found = (issue.instance_path, f"schema:{issue.keyword}")
        if member in others and found not in seen:
            seen.add(found)
            out.append(Problem(*found))


def source_link_problems(
    proposal: Mapping[str, Any],
    predicate: PredicateRow,
    *,
    predicate_ref: tuple[str, str],
    domain_version: str,
    range_version: str,
    relation_scope: str,
    tenant_id: str,
    handle_types: HandleTypes,
) -> list[Problem]:
    """Every envelope problem of ``proposal`` for ``predicate`` (module docstring).
    ``predicate_ref`` is the exact registered ``(id, version)`` the proposal must name (its id
    ``<module_id>/<predicate id>``); ``domain_version``/``range_version`` are the exact registered
    versions of the predicate's subject and target types; ``relation_scope`` is the approved
    relation scope and ``tenant_id`` the caller's tenant."""
    if predicate.value_kind != SOURCE_LINK or predicate.target_type is None:
        return [Problem("/predicate", "not_source_link_predicate")]
    if type(proposal) is not dict:
        return [Problem("/", "type")]
    out: list[Problem] = []
    for name in proposal:
        if name not in PROPOSAL_MEMBERS:
            out.append(Problem(f"/{name}", "unvalidated_extension"))
    for name in _REQUIRED:
        if name not in proposal:
            out.append(Problem(f"/{name}", "required"))
    _other_members(proposal, out)
    named = proposal.get("predicate")
    ref_id, ref_version = predicate_ref
    if named != {"id": ref_id, "version": ref_version} or ref_id.rsplit("/", 1)[-1] != predicate.id:
        out.append(Problem("/predicate", "predicate_differs"))
    if "object" in proposal and proposal["object"] is not None:
        out.append(Problem("/object", "object_on_source_link"))
    _handle(proposal.get("subject"), "/subject", (predicate.subject_type, domain_version),
            tenant_id, handle_types, out, "subject_type_mismatch")  # fmt: skip
    value = proposal.get("value")
    if type(value) is not dict:
        out.append(Problem("/value", "type"))
        return out
    for name in value:
        if name not in _VALUE_MEMBERS:
            out.append(Problem(f"/value/{name}", "unvalidated_extension"))
    if value.get("kind") != INHERITED_NATIVE:
        out.append(Problem("/value/kind", "not_inherited_native"))
        return out
    link = value.get("value")
    if not _shape(link, ENTITY_LINK_SCHEMA, "/value/value", out):
        return out
    assert type(link) is dict
    if link["kind"] != ENTITY_LINK_VALUE:
        out.append(Problem("/value/value/kind", "not_entity_link_value"))
    if link["target_type"] != ENVELOPE_TARGET_TYPE:
        out.append(Problem("/value/value/target_type", "target_type_not_envelope"))
    if link["relation_scope"] != relation_scope:
        out.append(Problem("/value/value/relation_scope", "relation_scope_differs"))
    target = link["target"]
    if type(target) is not dict or target.get("kind") != SOURCE_RECORD:
        out.append(Problem("/value/value/target/kind", "not_source_record"))
        return out
    _handle(target, "/value/value/target", (predicate.target_type, range_version), tenant_id,
            handle_types, out, "target_type_mismatch")  # fmt: skip
    return out
