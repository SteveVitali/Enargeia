"""The type and predicate registry rows of the NYC first workload (D203 §3, ``/x_types`` and
``/x_predicates``), decoded closed and checked against the D201 storage domains.

``decode_registry`` accepts exactly the D203 row shapes (every member required, no other
member, strings non-empty, ``target_type`` one type name or ``null``: a target list, the only way
to state a mixed source/entity target, is ``target_not_single``) and returns immutable
``RegistryRows``; any other shape is a ``WorkloadShapeError`` listing every offending pointer.

``registry_problems`` then checks what the registration transaction relies on, by exact
registered type and class, never by a spelling convention:

* a type's class, identity scope and registration action are the closed D201 values, a
  source-record type has exactly the ``source_occurrence`` scope and an entity type exactly
  ``real_world_candidate`` (an entity reuses its existing B201 type at an exact registry version,
  ``reuse_existing_B201_type_with_exact_registry_version``; ADR-235 §1);
* a predicate's value kind, relation semantics, multiplicity and unit rule are the closed
  ``predicate_revision`` values; a literal has no target and a literal value kind; a relation's
  target is a registered type, ``source_link`` exactly when it is a source-record type and
  ``object`` exactly when it is an entity type; an ``identity`` relation never crosses types.

``PredicateRow.summable`` is false under ``unit_rule=none``: a categorical source count is never
summed. Nothing here registers, persists or activates anything.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.ontology import HORIZONS, Problem

from .vocabulary import (
    CLASS_SCOPES,
    ENTITY,
    IDENTITY_SCOPE_KINDS,
    LITERAL,
    LITERAL_VALUE_KINDS,
    MULTIPLICITIES,
    OBJECT,
    REGISTRATION_ACTIONS,
    RELATION_SEMANTICS,
    SOURCE_LINK,
    SOURCE_RECORD,
    TYPE_CLASSES,
    UNIT_RULES,
    VALUE_KINDS,
)

TYPE_MEMBERS: Final = (
    "id", "family", "type_class", "identity_scope_kind", "definition", "registration_action"
)  # fmt: skip
PREDICATE_MEMBERS: Final = (
    "id",
    "version",
    "subject_type",
    "target_type",
    "value_kind",
    "relation_semantics",
    "multiplicity",
    "temporal_role",
    "definition",
    "unit_rule",
    "owner",
)


class WorkloadError(Exception):
    """The one error base of the workload-profile contribution."""


class WorkloadShapeError(WorkloadError):
    """A document is not the closed D203 shape this owner reads."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        first = problems[0]
        super().__init__(f"{len(problems)} shape problem(s), first {first.pointer} {first.code}")
        self.problems = tuple(problems)


class Reader:
    """A closed-shape reader collecting every problem (shared by this package's decoders)."""

    def __init__(self) -> None:
        self.problems: list[Problem] = []

    def fail(self, pointer: str, code: str) -> None:
        self.problems.append(Problem(pointer or "/", code))

    def members(self, value: object, pointer: str, names: Sequence[str]) -> Mapping[str, Any]:
        if type(value) is not dict:
            self.fail(pointer, "type")
            return {}
        for name in value:
            if name not in names:
                self.fail(f"{pointer}/{name}", "additional_property")
        for name in names:
            if name not in value:
                self.fail(f"{pointer}/{name}", "required")
        return value

    def text(self, value: object, pointer: str) -> str:
        if type(value) is not str or not value:
            self.fail(pointer, "string")
            return ""
        return value

    def optional_text(self, value: object, pointer: str) -> str | None:
        return None if value is None else self.text(value, pointer)

    def flag(self, value: object, pointer: str) -> bool:
        if type(value) is not bool:
            self.fail(pointer, "boolean")
            return False
        return value

    def items(self, value: object, pointer: str) -> list[Any]:
        if type(value) is not list:
            self.fail(pointer, "type")
            return []
        return value

    def texts(self, value: object, pointer: str) -> tuple[str, ...]:
        return tuple(
            self.text(v, f"{pointer}/{i}") for i, v in enumerate(self.items(value, pointer))
        )

    def enum(self, value: object, pointer: str, allowed: Sequence[str]) -> str:
        if type(value) is not str or value not in allowed:
            self.fail(pointer, "enum")
            return ""
        return value

    def finish(self) -> None:
        if self.problems:
            raise WorkloadShapeError(self.problems)


@dataclass(frozen=True, slots=True)
class TypeRow:
    id: str
    family: str
    type_class: str
    identity_scope_kind: str
    definition: str
    registration_action: str


@dataclass(frozen=True, slots=True)
class PredicateRow:
    id: str
    version: str
    subject_type: str
    target_type: str | None
    value_kind: str
    relation_semantics: str
    multiplicity: str
    temporal_role: str
    definition: str
    unit_rule: str
    owner: str

    @property
    def summable(self) -> bool:
        """Whether values may be summed: never under ``unit_rule=none`` (D203 §3)."""
        return self.unit_rule != "none"


@dataclass(frozen=True, slots=True)
class RegistryRows:
    types: tuple[TypeRow, ...]
    predicates: tuple[PredicateRow, ...]

    def type(self, type_id: str) -> TypeRow | None:
        return next((t for t in self.types if t.id == type_id), None)

    def predicate(self, predicate_id: str) -> PredicateRow | None:
        return next((p for p in self.predicates if p.id == predicate_id), None)

    def type_class(self, type_id: str | None) -> str | None:
        found = None if type_id is None else self.type(type_id)
        return None if found is None else found.type_class


def decode_registry(types: object, predicates: object) -> RegistryRows:
    """The closed D203 type and predicate rows (``WorkloadShapeError`` otherwise)."""
    r = Reader()
    type_rows = []
    for i, row in enumerate(r.items(types, "/x_types")):
        p = f"/x_types/{i}"
        got = r.members(row, p, TYPE_MEMBERS)
        type_rows.append(TypeRow(*(r.text(got.get(n), f"{p}/{n}") for n in TYPE_MEMBERS)))
    predicate_rows = []
    for i, row in enumerate(r.items(predicates, "/x_predicates")):
        p = f"/x_predicates/{i}"
        got = r.members(row, p, PREDICATE_MEMBERS)
        target = got.get("target_type")
        if target is not None and type(target) is not str:
            r.fail(f"{p}/target_type", "target_not_single")
            target = None
        values = {
            n: (r.optional_text(target, f"{p}/{n}") if n == "target_type"
                else r.text(got.get(n), f"{p}/{n}"))
            for n in PREDICATE_MEMBERS
        }  # fmt: skip
        predicate_rows.append(PredicateRow(**values))  # type: ignore[arg-type]
    r.finish()
    return RegistryRows(tuple(type_rows), tuple(predicate_rows))


def _type_problems(rows: RegistryRows) -> list[Problem]:
    out: list[Problem] = []
    seen: set[str] = set()
    for i, t in enumerate(rows.types):
        p = f"/x_types/{i}"
        if t.id in seen:
            out.append(Problem(f"{p}/id", "duplicate_type"))
        seen.add(t.id)
        if t.family not in HORIZONS:
            out.append(Problem(f"{p}/family", "family"))
        if t.type_class not in TYPE_CLASSES:
            out.append(Problem(f"{p}/type_class", "type_class"))
            continue
        if t.identity_scope_kind not in IDENTITY_SCOPE_KINDS:
            out.append(Problem(f"{p}/identity_scope_kind", "identity_scope_kind"))
        elif t.identity_scope_kind != CLASS_SCOPES[t.type_class]:
            code = "source_record_scope" if t.type_class == SOURCE_RECORD else "entity_scope"
            out.append(Problem(f"{p}/identity_scope_kind", code))
        if t.registration_action != REGISTRATION_ACTIONS[t.type_class]:
            out.append(Problem(f"{p}/registration_action", "registration_action"))
    return out


def _predicate_problems(rows: RegistryRows) -> list[Problem]:
    out: list[Problem] = []
    seen: set[tuple[str, str]] = set()
    for i, s in enumerate(rows.predicates):
        p = f"/x_predicates/{i}"
        if (s.id, s.version) in seen:
            out.append(Problem(f"{p}/id", "duplicate_predicate"))
        seen.add((s.id, s.version))
        for name, allowed in (
            ("value_kind", VALUE_KINDS),
            ("relation_semantics", RELATION_SEMANTICS),
            ("multiplicity", MULTIPLICITIES),
            ("unit_rule", UNIT_RULES),
        ):
            if getattr(s, name) not in allowed:
                out.append(Problem(f"{p}/{name}", name))
        if rows.type(s.subject_type) is None:
            out.append(Problem(f"{p}/subject_type", "subject_unregistered"))
        if s.target_type is None:
            if s.relation_semantics != LITERAL:
                out.append(Problem(f"{p}/relation_semantics", "relation_without_target"))
            if s.value_kind not in LITERAL_VALUE_KINDS:
                out.append(Problem(f"{p}/value_kind", "literal_value_kind"))
            continue
        if s.relation_semantics == LITERAL:
            out.append(Problem(f"{p}/relation_semantics", "literal_with_target"))
        target_class = rows.type_class(s.target_type)
        if target_class is None:
            out.append(Problem(f"{p}/target_type", "target_unregistered"))
        elif target_class == SOURCE_RECORD and s.value_kind != SOURCE_LINK:
            out.append(Problem(f"{p}/value_kind", "source_target_not_source_link"))
        elif target_class == ENTITY and s.value_kind != OBJECT:
            out.append(Problem(f"{p}/value_kind", "entity_target_not_object"))
        if s.relation_semantics == "identity" and s.subject_type != s.target_type:
            out.append(Problem(f"{p}/relation_semantics", "cross_type_identity"))
    return out


def registry_problems(rows: RegistryRows) -> list[Problem]:
    """Every registration problem of ``rows`` (module docstring)."""
    return _type_problems(rows) + _predicate_problems(rows)
