"""What an accepted assertion rests on: the ten roles of 09 §7.1 and the rows
``engine_p2.assertion_dependency`` (D-DATA02D-10; ADR-293).

An assertion's dependencies are what its own body names (``body_dependencies``) and what the lineage
manifest of its change states of it: a field that only excluded a record, a join or a contrary
claim that changed the choice is in the manifest alone, for the body has no member for it. Where
both say how one field influenced the assertion, they say the same (``stated_dependencies``). The
act writes one row for each in the accepting transaction, and every reading compares the rows with
the body and the manifest again. ``claims`` judges what a manifest says of anything accepted.

``dependency_kind`` refines a role and never replaces it (``REFINES``). ``other_registered`` needs
a registered rule; an edge has no member that names one, so none is ever admitted. A row has an
empty version only where the parent has no version at all; no version is made up for it.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import astuple, dataclass, fields
from types import MappingProxyType
from typing import Any, Final

import psycopg

from .records import ASSERTION, AssertionIdentity, Connection, refuse, require

Doc = Mapping[str, Any]
Key = tuple[str, str, str]  # kind, ID, version ("" for an identity without one)
ROLES: Final = ("value", "selection", "join", "membership", "inference", "feature", "label",
                "model", "contrary_evidence", "control")  # fmt: skip
# The roles a kind may refine. 09 §7.1 and 08 §6 restrict every kind but ``evidence``.
REFINES: Final[Mapping[str, frozenset[str]]] = MappingProxyType({
    "evidence": frozenset(ROLES),
    "negative_coverage": frozenset({"selection"}),
    "mapping": frozenset({"inference"}),
    "ontology": frozenset({"inference"}),
    "calibration": frozenset({"model", "label"}),
    "policy": frozenset({"control"}),
    "publication": frozenset({"membership", "control"}),
    "projection": frozenset({"membership", "control"}),
    "identity": frozenset({"membership", "inference"}),
    "other_registered": frozenset(),
})  # fmt: skip
DEPENDENCIES_MAX: Final = 10_000  # of one assertion
HANDLE: Final = "D201.SourceRecordHandleV2"
_HANDLES: Final = (HANDLE, "F3.SourceRecordHandle")  # the two registered kinds of one handle
ENTITY: Final = "entity_anchor"
EVALUATION: Final = "F1.UseEvaluation"
RESOURCE: Final = "F1.SourceResource"
FIELD_POLICY: Final = "F1.FieldPolicy"
F6_MANIFEST: Final = "F6.LineageManifest"
# What PostgreSQL answers for a row it cannot keep: a key's text may be longer than an index holds.
_REFUSED: Final = (psycopg.IntegrityError, psycopg.DataError, psycopg.errors.ProgramLimitExceeded)
_USE: Final = "/current_policy_binding"
_SCOPE: Final = f"{_USE}/f1_evaluation/request_scope"


@dataclass(frozen=True, slots=True, order=True)
class Dependency:
    """One dependency of an assertion, as its row states it. ``parent_scope``: where the parent
    was read, by the manifest; the assertion's own scope where the manifest does not say."""

    parent_kind: str
    parent_id: str
    parent_version: str
    parent_scope: str
    role: str
    dependency_kind: str
    field_selector: str

    @property
    def parent(self) -> Key:
        return self.parent_kind, self.parent_id, self.parent_version


_COLUMNS: Final = tuple(f.name for f in fields(Dependency))
_INSERT: Final = (
    "INSERT INTO engine_p2.assertion_dependency (assertion_id, version, " + ", ".join(_COLUMNS)
    + ") SELECT * FROM unnest(" + ", ".join(["%s::text[]"] * (len(_COLUMNS) + 2)) + ")"
).encode()  # fmt: skip
_STORED: Final = (
    "SELECT v.assertion_id, v.version, " + ", ".join(f"d.{c}" for c in _COLUMNS)
    + " FROM engine_p2.commit_group_member m JOIN engine_p2.assertion_version v"
    " ON v.scope_id = m.scope_id AND v.known_from = m.knowledge_sequence"
    " JOIN engine_p2.assertion_dependency d"
    " ON d.assertion_id = v.assertion_id AND d.version = v.version"
    " WHERE m.group_id = %s AND (%s::text IS NULL OR v.assertion_id = %s) LIMIT %s"
).encode()  # fmt: skip


def key_of(ref: Doc) -> Key:
    """The identity a D201 ``LogicalRef`` names, without its digest."""
    return str(ref["kind"]), str(ref["id"]), str(ref.get("version", ""))


def as_stored(key: Key) -> Key:
    """The one kind under which the graph has the record ``key``."""
    return (HANDLE, *key[1:]) if key[0] in _HANDLES else key


# --- what the body names ----------------------------------------------------------------------


def body_dependencies(body: Doc) -> Iterator[tuple[Key, str, str, str]]:
    """``(parent, role, dependency_kind, field_selector)`` for every reference in an
    ``AssertionProposalV2``. Evidence is selected by its own field, any other parent by the member
    that names it. What only names something nobody registers under an identity (a clock's captures,
    a conflict group, a unit of a native quantity) is no reference (ADR-293 §2)."""
    yield from _subject(body["subject"], "/subject")
    if body["object"] is not None:
        yield from _subject(body["object"], "/object")
    yield _versioned("predicate_revision", body["predicate"]), "inference", "ontology", "/predicate"
    if body["value"] is not None:
        yield from _value(body["value"])
    for member, role in (("support", "value"), ("contrary", "contrary_evidence")):
        for located in body[member]:
            for part in ("observation_ref", "batch_ref", "locator_ref"):
                yield key_of(located[part]), role, "evidence", located["selector"]
    for clock in body["observation_clocks"]:
        yield key_of(clock["observation_ref"]), "value", "evidence", "/observation_clocks"
    yield key_of(body["extraction_ref"]), "value", "evidence", "/extraction_ref"
    for member in ("program_ref", "emission_rule_ref", "mapping_ref", "approved_join_ref"):
        if body[member] is not None:
            yield key_of(body[member]), "inference", "mapping", f"/{member}"
    for ref in body["native_preservation_refs"]:
        yield key_of(ref), "inference", "mapping", "/native_preservation_refs"
    if body["rule_model_ref"] is not None:
        yield key_of(body["rule_model_ref"]), "model", "calibration", "/rule_model_ref"
    yield key_of(body["activation_ref"]), "control", "policy", "/activation_ref"
    yield from use_dependencies(body["current_policy_binding"])


def stated_digests(body: Any) -> dict[Key, set[str]]:
    """The digest that each exact reference in ``body`` states."""
    found: dict[Key, set[str]] = {}
    waiting = [body]
    while waiting:
        one = waiting.pop()
        if isinstance(one, Mapping):
            named = [one.get(member) for member in ("kind", "id", "version", "digest")]
            if all(type(member) is str for member in named):
                kind, name, version, digest = map(str, named)
                found.setdefault((kind, name, version), set()).add(digest)
            waiting += one.values()
        elif isinstance(one, (list, tuple)):
            waiting += one
    return found


def _versioned(kind: str, ref: Doc) -> Key:
    return kind, str(ref["id"]), str(ref["version"])


def subject_key(ref: Doc) -> Key:
    """The identity under which the graph has the subject ``ref``."""
    return (HANDLE if ref["kind"] == "source_record" else ENTITY), str(ref["id"]), ""


def _subject(ref: Doc, pointer: str) -> Iterator[tuple[Key, str, str, str]]:
    yield subject_key(ref), "membership", "identity", pointer
    if "type" in ref:
        yield _versioned("type_revision", ref["type"]), "inference", "ontology", f"{pointer}/type"


def _value(value: Doc) -> Iterator[tuple[Key, str, str, str]]:
    if value["kind"] == "inherited_native":
        yield from _native(value["value"])
    elif value["kind"] == "literal":
        literal, pointer = value["literal"], "/value/literal"
        if literal["kind"] == "concept":
            yield _versioned("concept_revision", literal), "inference", "ontology", pointer
        elif literal["kind"] == "entity":
            yield (ENTITY, str(literal["id"]), ""), "membership", "identity", pointer
            kind = _versioned("type_revision", literal["entity_type"])
            yield kind, "inference", "ontology", f"{pointer}/entity_type"
        elif literal["kind"] == "decimal" and literal["unit"] is not None:
            unit = ("unit_definition", str(literal["unit"]), "")
            yield unit, "inference", "ontology", f"{pointer}/unit"


def _native(value: Doc) -> Iterator[tuple[Key, str, str, str]]:
    if value["kind"] == "NativeValue":
        policy = value["cell"].get("policy_ref")
        if policy is not None:
            named = _versioned(FIELD_POLICY, policy)
            yield named, "control", "policy", "/value/value/cell/policy_ref"
    elif value["kind"] == "CodeValue":
        mapping = _versioned("F3.CodeMapping", value["mapping_ref"])
        yield mapping, "inference", "mapping", "/value/value/mapping_ref"
    elif value["kind"] == "EntityLinkValue":
        target, pointer = value["target"], "/value/value/target"
        if target["kind"] == "source_resource":
            yield _versioned(RESOURCE, target["ref"]), "membership", "identity", pointer
        else:
            yield from _subject(target, pointer)


def use_dependencies(binding: Doc) -> Iterator[tuple[Key, str, str, str]]:
    """What one F1 use binding names, as ``body_dependencies`` gives it for an assertion's."""
    evaluation = binding["f1_evaluation"]
    scope = evaluation["request_scope"]
    yield (EVALUATION, str(evaluation["id"]), ""), "control", "policy", _USE
    named = (
        (RESOURCE, scope["resource_versions"], f"{_SCOPE}/resource_versions"),
        (FIELD_POLICY, scope["field_policy_versions"], f"{_SCOPE}/field_policy_versions"),
        ("F1.AdmissionDecision", evaluation["decision_versions"],
         f"{_USE}/f1_evaluation/decision_versions"),
        (F6_MANIFEST, evaluation["input_lineage_refs"],
         f"{_USE}/f1_evaluation/input_lineage_refs"),
        ("retention_policy", [binding["retention_ref"]], f"{_USE}/retention_ref"),
    )  # fmt: skip
    for kind, refs, pointer in named:
        for ref in refs:
            yield _versioned(kind, ref), "control", "policy", pointer
    projection = evaluation["allowed_projection_ref"]
    if projection is not None:
        pointer = f"{_USE}/f1_evaluation/allowed_projection_ref"
        yield ("projection", str(projection), ""), "control", "projection", pointer


# --- what a manifest states -------------------------------------------------------------------


def edge_problem(edge: Doc) -> str | None:
    """Why a D201 ``LineageEdge`` cannot state an influence."""
    kind = edge["dependency_kind"]
    if kind == "other_registered":
        return "dependency_rule_unregistered"
    return None if edge["role"] in REFINES[kind] else "dependency_kind_role_differs"


def has_cycle(edges: Iterable[tuple[Any, Any]]) -> bool:
    """Whether the ``(child, parent)`` edges lead from anything back to itself."""
    parents: dict[Any, set[Any]] = {}
    children: dict[Any, set[Any]] = {}
    for child, parent in edges:
        parents.setdefault(child, set()).add(parent)
        children.setdefault(parent, set()).add(child)
        parents.setdefault(parent, set())
    waiting = {node: len(up) for node, up in parents.items()}
    free = [node for node, count in waiting.items() if not count]
    ordered = 0
    while free:
        node = free.pop()
        ordered += 1
        for child in children.get(node, ()):
            waiting[child] -= 1
            if not waiting[child]:
                free.append(child)
    return ordered != len(waiting)


def undeclared_parents(manifest: Doc) -> list[Key]:
    """The accepted assertions that ``manifest`` has as parents and neither declares as roots nor
    follows further: its closure is not complete whatever it says (D202 example 7)."""
    known = {key_of(r) for r in manifest["roots"]}
    known |= {key_of(e["child"]) for e in manifest["edges"]}
    parents = {key_of(e["parent"]) for e in manifest["edges"]}
    return sorted(p for p in parents - known if p[0] == ASSERTION)


def require_sound(manifest: Doc, beside: Iterable[tuple[Key, Key]] = ()) -> None:
    """Each edge states an influence the design has, none leads back to its own child, and the
    closure the manifest claims has every assertion it names and no influence it does not know.
    ``beside``: the ``(child, parent)`` pairs that the bodies of the change state themselves."""
    unknown = manifest.get("unknown_influence_reason")
    require(unknown is None, "dependency_influence_unknown", "invalid", "the lineage manifest")
    edges = manifest["edges"]
    for edge in edges:
        problem = edge_problem(edge)
        if problem is not None:
            raise refuse(problem, "invalid", f"{edge['role']} {edge['dependency_kind']}")
    pairs = [(key_of(e["child"]), key_of(e["parent"])) for e in edges]
    whole = [(as_stored(child), as_stored(parent)) for child, parent in (*pairs, *beside)]
    require(not has_cycle(whole), "dependency_cycle", "invalid",
            "the lineage manifest")  # fmt: skip
    require(not undeclared_parents(manifest), "dependency_root_undeclared", "invalid",
            "the lineage manifest")  # fmt: skip


def edges_by_child(edges: Iterable[Doc]) -> dict[Key, list[Doc]]:
    found: dict[Key, list[Doc]] = {}
    for edge in edges:
        found.setdefault(key_of(edge["child"]), []).append(edge)
    return found


def stated_dependencies(
    identity: AssertionIdentity, body: Doc, edges: Iterable[Doc], scope_id: str
) -> tuple[Dependency, ...]:
    """Every dependency of one assertion, once each and in one order: what its body names and what
    ``edges``, of the manifest of its change, state of it (those of another child do not).

    The two agree (08 §6): a parent that both name has one digest, and a field through which the
    body says that it had one influence has no other in the manifest. What the manifest says of the
    parent through another field is a further influence, and is kept. A source record handle is one
    record under both its kinds, and each row keeps the kind it was named by."""
    child = (ASSERTION, identity.assertion_id, identity.version)
    mine = [e for e in edges if key_of(e["child"]) == child]
    name = f"{identity.assertion_id} {identity.version}"
    scopes: dict[Key, str] = {}
    digests = stated_digests(body) if mine else {}
    for edge in mine:
        parent, scope = key_of(edge["parent"]), str(edge["parent_scope"])
        require(scopes.setdefault(as_stored(parent), scope) == scope,
                "dependency_scope_differs", "invalid", name)  # fmt: skip
        stated = digests.setdefault(parent, {str(edge["parent"].get("digest"))})
        require(stated == {str(edge["parent"].get("digest"))}, "dependency_digest_differs",
                "invalid", name)  # fmt: skip
    kinds: dict[tuple[Key, str, str], str] = {}
    agreed: dict[tuple[Key, str, str], str] = {}  # the same, under the one name of each record

    def add(parent: Key, role: str, kind: str, selector: str) -> None:
        # the row's key has no kind: two kinds of one influence cannot both be kept
        require(agreed.setdefault((as_stored(parent), role, str(selector)), kind) == kind,
                "dependency_kind_differs", "invalid", name)  # fmt: skip
        kinds[parent, role, str(selector)] = kind
        require(len(kinds) <= DEPENDENCIES_MAX, "dependencies_exhausted", "unavailable", name)

    said: dict[tuple[Key, str], set[str]] = {}
    for parent, role, kind, selector in body_dependencies(body):
        said.setdefault((as_stored(parent), str(selector)), set()).add(role)
        add(parent, role, kind, selector)
    for edge in mine:
        for selector in edge["field_selectors"]:
            roles = said.get((as_stored(key_of(edge["parent"])), selector))
            require(roles is None or edge["role"] in roles, "dependency_role_differs", "invalid",
                    name)  # fmt: skip
            add(key_of(edge["parent"]), edge["role"], edge["dependency_kind"], selector)
    return tuple(sorted(
        Dependency(*parent, scopes.get(as_stored(parent), scope_id), role, kind, selector)
        for (parent, role, selector), kind in kinds.items()
    ))  # fmt: skip


# --- the rows ---------------------------------------------------------------------------------


def write_dependencies(
    conn: Connection, stated: Mapping[AssertionIdentity, Sequence[Dependency]]
) -> None:
    rows = [(i.assertion_id, i.version, *astuple(d)) for i, found in stated.items() for d in found]
    if not rows:
        return
    try:
        conn.execute(_INSERT, [list(column) for column in zip(*rows, strict=True)])
    except _REFUSED as error:
        raise refuse("dependency_row_refused", "invalid", type(error).__name__) from None


def stored_dependencies(
    conn: Connection, group_id: str, assertion_id: str | None, most: int
) -> dict[AssertionIdentity, list[Dependency]]:
    """The rows of a group's assertions, or of one, up to ``most`` in all."""
    found: dict[AssertionIdentity, list[Dependency]] = {}
    values = (group_id, assertion_id, assertion_id, most)
    for name, version, *rest in conn.execute(_STORED, values).fetchall():
        found.setdefault(AssertionIdentity(name, version), []).append(Dependency(*rest))
    return found


__all__ = [
    "DEPENDENCIES_MAX",
    "REFINES",
    "ROLES",
    "Dependency",
    "as_stored",
    "body_dependencies",
    "edge_problem",
    "edges_by_child",
    "has_cycle",
    "key_of",
    "require_sound",
    "stated_dependencies",
    "stated_digests",
    "stored_dependencies",
    "undeclared_parents",
    "use_dependencies",
    "write_dependencies",
]
