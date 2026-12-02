"""Module versions: the closed E201 ``OntologyVersion`` document, its typed signatures and its
identity.

``decode_module_version`` reads a plain JSON instance (decoded from the request's original bytes
by the sole codec) and accepts exactly the E201 ``OntologyVersion`` definition: every member
required, no other member, the declared string bounds, enums and the ``Ref`` one-of
(``VersionedRef`` with a 64-hex digest, or ``UnversionedRef``). Any other shape is a
``ShapeError`` listing every offending RFC 6901 pointer.

``signature_problems`` then checks the meaning a registry relies on (ADR-122 §2):

* type references are ``OntologyType`` refs whose id is ``<module_id>/<type_id>``: a type of the
  same version is named unversioned; a type of another module is named with that dependency's
  exact version and digest, and the dependency must be listed in ``dependency_refs``;
* a type's grain is its ``identity_policy_ref`` (kind ``IdentityPolicy``); a predicate's clock is
  its ``temporal_policy_ref`` (kind ``TemporalPolicy``, id one of the D201 extent shapes); its
  value is exactly one of an object type (a relation) or a literal type (a D201 literal kind);
* identifiers are unique, parent types are acyclic and resolve, and the compatibility
  declaration is one of the closed plan kinds (``BreakingMigration`` always exact).

``version_digest`` is the version's identity: the sole codec's ``logical-artifact/1`` digest of
``{artifact, schema_uri, document}``, over the document exactly as submitted (no member dropped,
reordered by meaning or re-rendered). Nothing here registers or activates anything.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, cast

from engine.codec import JsonValue, encode, owner_digest, parse

from .vocabulary import (
    BREAKING_MIGRATION,
    CARDINALITIES,
    E201_CONTRACTS,
    EVIDENCE_REQUIREMENT_KIND,
    HORIZONS,
    IDENTITY_POLICY_KIND,
    LITERAL_TYPES,
    PLAN_KINDS,
    TEMPORAL_MODES,
    TEMPORAL_POLICY_KIND,
    TYPE_KIND,
    VERSION_KIND,
)

ID_MAX: Final = 256
DEFINITION_MAX: Final = 4096
ONTOLOGY_VERSION_SCHEMA: Final = f"{E201_CONTRACTS}#/$defs/OntologyVersion"
_HEX64: Final = re.compile(r"[a-f0-9]{64}")
_MEMBERS: Final = (
    "module_id",
    "version",
    "parent_ref",
    "horizon_ids",
    "type_signatures",
    "predicate_signatures",
    "dependency_refs",
    "compatibility_plan_ref",
)
_TYPE_MEMBERS: Final = ("type_id", "definition", "parent_type_refs", "identity_policy_ref")
_PREDICATE_MEMBERS: Final = (
    "predicate_id",
    "definition",
    "subject_type_ref",
    "object_type_ref",
    "literal_type",
    "cardinality",
    "temporal_policy_ref",
    "evidence_requirement_ref",
)


class OntologyError(Exception):
    """The one error base of the ontology registry."""


@dataclass(frozen=True, slots=True)
class Problem:
    """One refusal reason at an RFC 6901 pointer of the submitted document."""

    pointer: str
    code: str


class ShapeError(OntologyError):
    """The document is not the closed E201 ``OntologyVersion`` shape."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__(f"{len(problems)} shape problem(s)")
        self.problems = tuple(problems)


@dataclass(frozen=True, slots=True)
class ContractRef:
    """An E201 ``Ref`` inside an ontology version: versioned (version and digest) or not."""

    schema_uri: str
    kind: str
    id: str
    version: str | None = None
    digest: str | None = None

    @property
    def versioned(self) -> bool:
        return self.version is not None

    def to_json(self) -> dict[str, str]:
        out = {"schema_uri": self.schema_uri, "kind": self.kind, "id": self.id}
        if self.version is not None and self.digest is not None:
            out |= {"version": self.version, "digest": self.digest}
        return out


@dataclass(frozen=True, slots=True)
class TypeSignature:
    type_id: str
    definition: str
    parent_type_refs: tuple[ContractRef, ...]
    identity_policy_ref: ContractRef

    @property
    def grain(self) -> ContractRef:
        """The type's grain: its identity policy."""
        return self.identity_policy_ref


@dataclass(frozen=True, slots=True)
class PredicateSignature:
    predicate_id: str
    definition: str
    subject_type_ref: ContractRef
    object_type_ref: ContractRef | None
    literal_type: str | None
    cardinality: str
    temporal_policy_ref: ContractRef
    evidence_requirement_ref: ContractRef

    @property
    def temporal_mode(self) -> str:
        return self.temporal_policy_ref.id


@dataclass(frozen=True, slots=True)
class ModuleVersion:
    """One immutable module version as submitted (typed view plus the exact document)."""

    module_id: str
    version: str
    parent_ref: ContractRef | None
    horizon_ids: tuple[str, ...]
    type_signatures: tuple[TypeSignature, ...]
    predicate_signatures: tuple[PredicateSignature, ...]
    dependency_refs: tuple[ContractRef, ...]
    compatibility_plan_ref: ContractRef
    _document: bytes = field(repr=False)

    def document(self) -> dict[str, Any]:
        """A fresh copy of the exact submitted document."""
        # An ontology version holds no JSON number, so the codec's value is plain JSON.
        return cast(dict[str, Any], parse(self._document))

    def type(self, type_id: str) -> TypeSignature | None:
        return next((t for t in self.type_signatures if t.type_id == type_id), None)

    def predicate(self, predicate_id: str) -> PredicateSignature | None:
        return next((p for p in self.predicate_signatures if p.predicate_id == predicate_id), None)


class _Reader:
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

    def text(self, value: object, pointer: str, maximum: int = ID_MAX) -> str:
        if type(value) is not str or not 1 <= len(value) <= maximum:
            self.fail(pointer, "string")
            return ""
        return value

    def items(self, value: object, pointer: str) -> list[Any]:
        if type(value) is not list:
            self.fail(pointer, "type")
            return []
        return value

    def ref(self, value: object, pointer: str) -> ContractRef:
        names = ("schema_uri", "kind", "id", "version", "digest")
        if type(value) is not dict:
            self.fail(pointer, "type")
            return ContractRef("", "", "")
        versioned = "version" in value or "digest" in value
        got = self.members(value, pointer, names if versioned else names[:3])
        schema_uri = self.text(got.get("schema_uri"), f"{pointer}/schema_uri")
        kind = self.text(got.get("kind"), f"{pointer}/kind")
        identifier = self.text(got.get("id"), f"{pointer}/id")
        if not versioned:
            return ContractRef(schema_uri, kind, identifier)
        version = self.text(got.get("version"), f"{pointer}/version")
        digest = got.get("digest")
        if "digest" in got and (type(digest) is not str or not _HEX64.fullmatch(digest)):
            self.fail(f"{pointer}/digest", "pattern")
        return ContractRef(schema_uri, kind, identifier, version, str(digest))

    def optional_ref(self, value: object, pointer: str) -> ContractRef | None:
        return None if value is None else self.ref(value, pointer)

    def refs(self, value: object, pointer: str) -> tuple[ContractRef, ...]:
        return tuple(
            self.ref(v, f"{pointer}/{i}") for i, v in enumerate(self.items(value, pointer))
        )


def decode_module_version(plain: object) -> ModuleVersion:
    """The exact E201 ``OntologyVersion`` of a plain JSON instance (``ShapeError`` otherwise)."""
    r = _Reader()
    got = r.members(plain, "", _MEMBERS)
    module_id = r.text(got.get("module_id"), "/module_id")
    version = r.text(got.get("version"), "/version")
    parent = r.optional_ref(got.get("parent_ref"), "/parent_ref")
    horizons = r.items(got.get("horizon_ids"), "/horizon_ids")
    if "horizon_ids" in got and not horizons:
        r.fail("/horizon_ids", "min_items")
    for i, h in enumerate(horizons):
        # A non-string (a list or object is not even hashable) is a shape problem, never a
        # TypeError that would leave a command's outcome unknown.
        if type(h) is not str or h not in HORIZONS:
            r.fail(f"/horizon_ids/{i}", "enum")
    types = []
    for i, row in enumerate(r.items(got.get("type_signatures"), "/type_signatures")):
        p = f"/type_signatures/{i}"
        t = r.members(row, p, _TYPE_MEMBERS)
        types.append(
            TypeSignature(
                r.text(t.get("type_id"), f"{p}/type_id"),
                r.text(t.get("definition"), f"{p}/definition", DEFINITION_MAX),
                r.refs(t.get("parent_type_refs"), f"{p}/parent_type_refs"),
                r.ref(t.get("identity_policy_ref"), f"{p}/identity_policy_ref"),
            )
        )
    predicates = []
    for i, row in enumerate(r.items(got.get("predicate_signatures"), "/predicate_signatures")):
        p = f"/predicate_signatures/{i}"
        s = r.members(row, p, _PREDICATE_MEMBERS)
        literal = s.get("literal_type")
        if literal is not None:
            literal = r.text(literal, f"{p}/literal_type")
        cardinality = s.get("cardinality")
        if "cardinality" in s and cardinality not in CARDINALITIES:
            r.fail(f"{p}/cardinality", "enum")
        predicates.append(
            PredicateSignature(
                r.text(s.get("predicate_id"), f"{p}/predicate_id"),
                r.text(s.get("definition"), f"{p}/definition", DEFINITION_MAX),
                r.ref(s.get("subject_type_ref"), f"{p}/subject_type_ref"),
                r.optional_ref(s.get("object_type_ref"), f"{p}/object_type_ref"),
                literal,
                str(cardinality),
                r.ref(s.get("temporal_policy_ref"), f"{p}/temporal_policy_ref"),
                r.ref(s.get("evidence_requirement_ref"), f"{p}/evidence_requirement_ref"),
            )
        )
    dependencies = r.refs(got.get("dependency_refs"), "/dependency_refs")
    plan = r.ref(got.get("compatibility_plan_ref"), "/compatibility_plan_ref")
    if r.problems:
        raise ShapeError(r.problems)
    return ModuleVersion(
        module_id,
        version,
        parent,
        tuple(horizons),
        tuple(types),
        tuple(predicates),
        dependencies,
        plan,
        encode(plain),  # type: ignore[arg-type]
    )


def type_ref_id(module_id: str, type_id: str) -> str:
    """The ``OntologyType`` ref id of a type: ``<module_id>/<type_id>``."""
    return f"{module_id}/{type_id}"


def version_ref(version: ModuleVersion, digest: str) -> ContractRef:
    """The exact ``OntologyVersion`` ref of a registered version."""
    return ContractRef(E201_CONTRACTS, VERSION_KIND, version.module_id, version.version, digest)


def version_record(version: ModuleVersion) -> dict[str, JsonValue]:
    """The owner record whose ``logical-artifact/1`` digest is the version's identity."""
    return {
        "artifact": {"kind": VERSION_KIND, "id": version.module_id, "version": version.version},
        "schema_uri": ONTOLOGY_VERSION_SCHEMA,
        "document": parse(version._document),
    }


def version_digest(version: ModuleVersion) -> str:
    """The version's identity: ``logical-artifact/1`` over its exact submitted document."""
    return owner_digest("logical-artifact/1", version_record(version)).hex


# --- meaning checks ---------------------------------------------------------------------------

DependencyTypes = Callable[[ContractRef], ModuleVersion | None]


def _same_module(module_id: str, ref: ContractRef) -> bool:
    return ref.id.split("/", 1)[0] == module_id


def _type_ref_problems(
    version: ModuleVersion,
    ref: ContractRef,
    pointer: str,
    dependencies: Mapping[str, ContractRef],
    resolve: DependencyTypes,
) -> list[Problem]:
    if (ref.schema_uri, ref.kind) != (E201_CONTRACTS, TYPE_KIND) or ref.id.count("/") != 1:
        return [Problem(pointer, "type_ref_form")]
    module_id, type_id = ref.id.split("/")
    if _same_module(version.module_id, ref):
        if ref.versioned:
            return [Problem(pointer, "own_type_ref_versioned")]
        return [] if version.type(type_id) else [Problem(pointer, "type_unresolved")]
    dependency = dependencies.get(module_id)
    if dependency is None or (ref.version, ref.digest) != (dependency.version, dependency.digest):
        return [Problem(pointer, "type_dependency_undeclared")]
    target = resolve(dependency)
    if target is None or target.type(type_id) is None:
        return [Problem(pointer, "type_unresolved")]
    return []


def _policy_problems(ref: ContractRef, pointer: str, kind: str) -> list[Problem]:
    if (ref.schema_uri, ref.kind) != (E201_CONTRACTS, kind):
        return [Problem(pointer, "policy_ref_kind")]
    if kind == TEMPORAL_POLICY_KIND and ref.id not in TEMPORAL_MODES:
        return [Problem(pointer, "temporal_mode")]
    return []


def _cycle(version: ModuleVersion) -> bool:
    parents = {
        t.type_id: [
            r.id.split("/", 1)[1] for r in t.parent_type_refs if _same_module(version.module_id, r)
        ]
        for t in version.type_signatures
    }
    done: set[str] = set()

    def walk(node: str, path: tuple[str, ...]) -> bool:
        if node in path:
            return True
        if node in done or node not in parents:
            return False
        if any(walk(p, (*path, node)) for p in parents[node]):
            return True
        done.add(node)
        return False

    return any(walk(t, ()) for t in parents)


def signature_problems(version: ModuleVersion, resolve: DependencyTypes) -> list[Problem]:
    """Every meaning problem of ``version``; ``resolve`` returns a dependency's registered version
    (``None``: not registered under that exact version and digest)."""
    out: list[Problem] = []
    if len(set(version.horizon_ids)) != len(version.horizon_ids):
        out.append(Problem("/horizon_ids", "duplicate_horizon"))
    if version.parent_ref is not None and (
        (version.parent_ref.schema_uri, version.parent_ref.kind) != (E201_CONTRACTS, VERSION_KIND)
        or not version.parent_ref.versioned
        or version.parent_ref.id != version.module_id
    ):
        out.append(Problem("/parent_ref", "parent_ref_form"))
    if "/" in version.module_id:
        out.append(Problem("/module_id", "identifier_form"))
    dependencies: dict[str, ContractRef] = {}
    for i, dep in enumerate(version.dependency_refs):
        pointer = f"/dependency_refs/{i}"
        if (dep.schema_uri, dep.kind) != (E201_CONTRACTS, VERSION_KIND) or not dep.versioned:
            out.append(Problem(pointer, "dependency_ref_form"))
        elif dep.id == version.module_id or dep.id in dependencies:
            out.append(Problem(pointer, "dependency_repeated"))
        elif resolve(dep) is None:
            out.append(Problem(pointer, "dependency_unregistered"))
        else:
            dependencies[dep.id] = dep
    seen: set[str] = set()
    for i, t in enumerate(version.type_signatures):
        p = f"/type_signatures/{i}"
        if t.type_id in seen:
            out.append(Problem(f"{p}/type_id", "duplicate_type"))
        if "/" in t.type_id:
            out.append(Problem(f"{p}/type_id", "identifier_form"))
        seen.add(t.type_id)
        out += _policy_problems(t.identity_policy_ref, f"{p}/identity_policy_ref",
                                IDENTITY_POLICY_KIND)  # fmt: skip
        for j, parent in enumerate(t.parent_type_refs):
            out += _type_ref_problems(
                version, parent, f"{p}/parent_type_refs/{j}", dependencies, resolve
            )
    if _cycle(version):
        out.append(Problem("/type_signatures", "type_cycle"))
    seen = set()
    for i, s in enumerate(version.predicate_signatures):
        p = f"/predicate_signatures/{i}"
        if s.predicate_id in seen:
            out.append(Problem(f"{p}/predicate_id", "duplicate_predicate"))
        if "/" in s.predicate_id:
            out.append(Problem(f"{p}/predicate_id", "identifier_form"))
        seen.add(s.predicate_id)
        out += _type_ref_problems(
            version, s.subject_type_ref, f"{p}/subject_type_ref", dependencies, resolve
        )
        if (s.object_type_ref is None) == (s.literal_type is None):
            out.append(Problem(p, "value_kind"))  # exactly one of an object or a literal type
        if s.object_type_ref is not None:
            out += _type_ref_problems(
                version, s.object_type_ref, f"{p}/object_type_ref", dependencies, resolve
            )
        if s.literal_type is not None and s.literal_type not in LITERAL_TYPES:
            out.append(Problem(f"{p}/literal_type", "unsupported_literal_type"))
        out += _policy_problems(s.temporal_policy_ref, f"{p}/temporal_policy_ref",
                                TEMPORAL_POLICY_KIND)  # fmt: skip
        out += _policy_problems(s.evidence_requirement_ref, f"{p}/evidence_requirement_ref",
                                EVIDENCE_REQUIREMENT_KIND)  # fmt: skip
    plan = version.compatibility_plan_ref
    if plan.kind not in PLAN_KINDS:
        out.append(Problem("/compatibility_plan_ref/kind", "compatibility_plan_kind"))
    elif plan.kind == BREAKING_MIGRATION and not plan.versioned:
        out.append(Problem("/compatibility_plan_ref", "breaking_migration_not_exact"))
    return out
