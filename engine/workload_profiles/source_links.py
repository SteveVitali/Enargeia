"""The source-record relation envelope (D203 §3, "a consequential closed-schema seam").

The inherited ``F3_EntityLinkValue.target_type`` enum cannot name a new type. A relation whose
target is a source-record type therefore travels as ``value.kind=inherited_native``,
``value.value.kind=EntityLinkValue``, ``target.kind=source_record``,
``target_type=SourceRecordHandle`` and the exact relation scope, with ``object=null``.
``SourceRecordHandle`` is the transport envelope, not a type erasure: the trusted target handle's
actual ``source_subject`` type and version are resolved (``HandleTypes``) and must be exactly the
predicate's registered range; the subject handle's must be its domain.

``source_link_problems`` answers every problem of one proposal's ``subject``, ``value`` and
``object`` against a ``source_link`` predicate row: the closed envelope members, a new type name
in ``target_type`` (refused: the inherited enum is never extended), an unresolved handle, a wrong
actual type or version, a relation scope that is not the expected one. A physical entity relation
(``value_kind=object``) never uses this envelope: it uses the object port with independently
accepted anchors (``not_source_link_predicate``). Nothing here writes a link or an index row.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from engine.ontology import Problem

from .registry_rows import PredicateRow
from .vocabulary import (
    ENTITY_LINK_VALUE,
    ENVELOPE_TARGET_TYPE,
    INHERITED_NATIVE,
    SOURCE_LINK,
    SOURCE_RECORD,
)

# A trusted handle id -> its registered ``source_subject`` (type id, type version); ``None``
# when the handle is not registered.
HandleTypes = Callable[[str], tuple[str, str] | None]
_VALUE_MEMBERS: Final = ("kind", "value")
_LINK_MEMBERS: Final = ("kind", "target", "target_type", "relation_scope")
_REF_MEMBERS: Final = ("kind", "id")


def _members(
    value: object, pointer: str, names: Sequence[str], out: list[Problem]
) -> Mapping[str, Any]:
    if type(value) is not dict:
        out.append(Problem(pointer, "type"))
        return {}
    for name in value:
        if name not in names:
            out.append(Problem(f"{pointer}/{name}", "unvalidated_extension"))
    for name in names:
        if name not in value:
            out.append(Problem(f"{pointer}/{name}", "required"))
    return value


def _handle(
    ref: object,
    pointer: str,
    expected: tuple[str, str],
    handle_types: HandleTypes,
    out: list[Problem],
    mismatch: str,
) -> None:
    got = _members(ref, pointer, _REF_MEMBERS, out)
    if not got:
        return
    if got.get("kind") != SOURCE_RECORD:
        out.append(Problem(f"{pointer}/kind", "not_source_record"))
        return
    identifier = got.get("id")
    if type(identifier) is not str or not identifier:
        out.append(Problem(f"{pointer}/id", "string"))
        return
    actual = handle_types(identifier)
    if actual is None:
        out.append(Problem(f"{pointer}/id", "handle_unresolved"))
    elif actual != expected:
        out.append(Problem(f"{pointer}/id", mismatch))


def source_link_problems(
    proposal: Mapping[str, Any],
    predicate: PredicateRow,
    *,
    domain_version: str,
    range_version: str,
    relation_scope: str,
    handle_types: HandleTypes,
) -> list[Problem]:
    """Every envelope problem of ``proposal`` for ``predicate`` (module docstring);
    ``domain_version``/``range_version`` are the exact registered versions of the predicate's
    subject and target types and ``relation_scope`` the approved relation scope."""
    out: list[Problem] = []
    if predicate.value_kind != SOURCE_LINK or predicate.target_type is None:
        return [Problem("/predicate", "not_source_link_predicate")]
    if proposal.get("object") is not None:
        out.append(Problem("/object", "object_on_source_link"))
    _handle(proposal.get("subject"), "/subject", (predicate.subject_type, domain_version),
            handle_types, out, "subject_type_mismatch")  # fmt: skip
    value = _members(proposal.get("value"), "/value", _VALUE_MEMBERS, out)
    if not value:
        return out
    if value.get("kind") != INHERITED_NATIVE:
        out.append(Problem("/value/kind", "not_inherited_native"))
        return out
    link = _members(value.get("value"), "/value/value", _LINK_MEMBERS, out)
    if not link:
        return out
    if link.get("kind") != ENTITY_LINK_VALUE:
        out.append(Problem("/value/value/kind", "not_entity_link_value"))
    if link.get("target_type") != ENVELOPE_TARGET_TYPE:
        out.append(Problem("/value/value/target_type", "target_type_not_envelope"))
    if link.get("relation_scope") != relation_scope:
        out.append(Problem("/value/value/relation_scope", "relation_scope_differs"))
    _handle(link.get("target"), "/value/value/target", (predicate.target_type, range_version),
            handle_types, out, "target_type_mismatch")  # fmt: skip
    return out
