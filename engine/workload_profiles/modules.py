"""The NYC type modules (D203 ``/x_module_templates/1`` ``nyc-first-h2`` and ``/2``
``nyc-first-h3``): template conformance, their authoring into the one ontology registry and the
module-family check the registry runs on every version of them.

A template is an exact E201 ``OntologyVersion`` (decoded by the registry's own
``decode_module_version``) whose references are declared synthetic ``KnowledgeDefinition``
refs: they do not claim a deployed registry or evidence capture, and the ontology registry
refuses them as they stand (its reference conventions, ADR-122 §2).

``template_problems`` checks a template against the registry rows: every type and predicate is
the row's, with its definition, endpoints, multiplicity and value kind (``conformance_problems``,
which also judges an authored version through ``template_view``); a module declares only
source-record types of its own families and holds every predicate whose subject is one of them;
physical entity types are never redeclared; and each synthetic reference is the row's own
placeholder (``identity-<type>``, ``time-<temporal_role>``, ``evidence-<predicate>``), so a
swapped clock or evidence placeholder is named.

``author_module`` is the real authoring step (D203 §3). It replaces each synthetic reference
with the immutable owner reference the caller supplies in ``AuthoringBindings``, and nothing
else; nothing is defaulted (ADR-234 §2, ADR-235 §§1-3, 5):

* a type's identity policy is the caller's ``IdentityPolicy`` ref, whose id must be the row's
  pinned identity scope (``source_occurrence`` for every NYC source-record type:
  ``identity_grain_differs_from_row``);
* a predicate's clock is the caller's ``TemporalPolicy`` declared for the row's temporal role
  (``clocks``, keyed by role: ``clock_unbound``; binding a ``time-`` placeholder without its role
  is ``clock_bound_without_role``); its evidence requirement is the caller's
  ``EvidenceRequirement`` ref for exactly that predicate's placeholder id;
* a type of the module becomes its unversioned ``OntologyType`` ref; a source-record type of
  another NYC module (the H2 footprint a H3 permit references) becomes the exact versioned ref
  into the registered module the caller names, which must be the module whose template declares
  it; a reused physical entity type (``Building``, ``Parcel``: action
  ``reuse_existing_B201_type_with_exact_registry_version``) binds only to the exact B201 registry
  version the caller names (``b201``), never to another module. Each is listed in
  ``dependency_refs``: the dependency closure is stated, never assumed.

``authored_problems`` re-derives the authoring to show that a version is exactly the template
under its bindings and, given the registry's resolver, that every dependency type is the row's
(its grain and definition: a ``Building`` redeclared as a native record elsewhere is refused).
``workload_module_check`` is the one shared check: the registry runs it on every create and revise
of the NYC module ids once ``register_workload_checks`` has registered it, so the library and the
ONT-REG routes judge a version alike. Registering a module never admits a source, activates a
profile or writes a storage row.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final

from engine.ontology import (
    E201_CONTRACTS,
    EVIDENCE_REQUIREMENT_KIND,
    IDENTITY_POLICY_KIND,
    TEMPORAL_POLICY_KIND,
    TYPE_KIND,
    VERSION_KIND,
    ContractRef,
    DependencyTypes,
    ModuleFamilyCheck,
    ModuleVersion,
    OntologyRegistry,
    Problem,
    decode_module_version,
    type_ref_id,
)

from .registry_rows import RegistryRows, WorkloadError, decode_registry
from .source import MODULE_SELECTORS, PREDICATES_SELECTOR, TYPES_SELECTOR, workload_members
from .vocabulary import (
    ENTITY,
    EVIDENCE_PLACEHOLDER,
    IDENTITY_PLACEHOLDER,
    LINK_VALUE_KINDS,
    SOURCE_RECORD,
    TIME_PLACEHOLDER,
)

WORKLOAD_FAMILY: Final = "nyc-first-workload"


class AuthoringRefusal(WorkloadError):
    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__(problems[0].code)
        self.code = problems[0].code
        self.problems = tuple(problems)


@dataclass(frozen=True, slots=True)
class AuthoringBindings:
    """The owner references that replace a template's synthetic ones (module docstring).

    ``policies`` maps each exact synthetic identity, evidence or plan ref to its owner ref;
    ``clocks`` maps each temporal role to the owner ``TemporalPolicy`` declared for it;
    ``dependencies`` maps a source-record type the module uses but does not declare to the exact
    ``OntologyVersion`` ref of the registered NYC module declaring it; ``b201`` is the exact
    ``OntologyVersion`` ref of the B201 registry version whose entity types are reused."""

    policies: Mapping[ContractRef, ContractRef] = field(default_factory=dict)
    dependencies: Mapping[str, ContractRef] = field(default_factory=dict)
    clocks: Mapping[str, ContractRef] = field(default_factory=dict)
    b201: ContractRef | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "policies", MappingProxyType(dict(self.policies)))
        object.__setattr__(self, "dependencies", MappingProxyType(dict(self.dependencies)))
        object.__setattr__(self, "clocks", MappingProxyType(dict(self.clocks)))


@dataclass(frozen=True, slots=True)
class _Contract:
    rows: RegistryRows
    templates: tuple[ModuleVersion, ...]

    def template(self, module_id: str) -> ModuleVersion | None:
        return next((t for t in self.templates if t.module_id == module_id), None)

    def declaring_module(self, type_id: str) -> str | None:
        return next((t.module_id for t in self.templates if t.type(type_id) is not None), None)


def _pinned() -> _Contract:
    """The pinned rows and templates, decoded from fresh copies of the owned members."""
    members = workload_members()
    return _Contract(
        decode_registry(members[TYPES_SELECTOR], members[PREDICATES_SELECTOR]),
        module_templates([members[s] for s in MODULE_SELECTORS]),
    )


def module_templates(members: Sequence[object]) -> tuple[ModuleVersion, ...]:
    """The templates decoded by the registry's closed ``OntologyVersion`` decoder."""
    return tuple(decode_module_version(m) for m in members)


# --- conformance ----------------------------------------------------------------------------


def conformance_problems(version: ModuleVersion, rows: RegistryRows) -> list[Problem]:
    """Every disagreement of ``version``'s types and predicates with the registry ``rows``. Type
    references are read by type id (a template's own form; ``template_view`` gives an authored
    version that form)."""
    out: list[Problem] = []
    own = {t.type_id for t in version.type_signatures}
    for i, t in enumerate(version.type_signatures):
        p = f"/type_signatures/{i}"
        row = rows.type(t.type_id)
        if row is None:
            out.append(Problem(f"{p}/type_id", "type_not_in_registry"))
            continue
        if row.type_class != SOURCE_RECORD:
            out.append(Problem(f"{p}/type_id", "entity_type_redeclared"))
        if row.family not in version.horizon_ids:
            out.append(Problem(f"{p}/type_id", "type_family_outside_module"))
        if row.definition != t.definition:
            out.append(Problem(f"{p}/definition", "type_definition_differs"))
    held: set[str] = set()
    for i, s in enumerate(version.predicate_signatures):
        p = f"/predicate_signatures/{i}"
        held.add(s.predicate_id)
        prow = rows.predicate(s.predicate_id)
        if prow is None:
            out.append(Problem(f"{p}/predicate_id", "predicate_not_in_registry"))
            continue
        target = None if s.object_type_ref is None else s.object_type_ref.id
        for name, ok in (
            ("definition", prow.definition == s.definition),
            ("subject_type_ref", prow.subject_type == s.subject_type_ref.id),
            ("object_type_ref", prow.target_type == target),
            ("cardinality", prow.multiplicity == s.cardinality),
            (
                "literal_type",
                prow.value_kind == s.literal_type
                if s.literal_type is not None
                else prow.value_kind in LINK_VALUE_KINDS,
            ),
        ):
            if not ok:
                out.append(Problem(f"{p}/{name}", f"{name}_differs_from_registry"))
    for listed in rows.predicates:
        if listed.subject_type in own and listed.id not in held:
            out.append(Problem("/predicate_signatures", "predicate_missing_from_module"))
    return out


def placeholder_problems(template: ModuleVersion, rows: RegistryRows) -> list[Problem]:
    """Every synthetic reference of ``template`` that is not its row's own placeholder."""
    out: list[Problem] = []
    for i, t in enumerate(template.type_signatures):
        if t.identity_policy_ref.id != f"{IDENTITY_PLACEHOLDER}{t.type_id}":
            out.append(Problem(f"/type_signatures/{i}/identity_policy_ref",
                               "identity_placeholder_differs"))  # fmt: skip
    for i, s in enumerate(template.predicate_signatures):
        p = f"/predicate_signatures/{i}"
        prow = rows.predicate(s.predicate_id)
        if prow is None:
            continue
        if s.temporal_policy_ref.id != f"{TIME_PLACEHOLDER}{prow.temporal_role}":
            out.append(Problem(f"{p}/temporal_policy_ref", "temporal_role_differs_from_registry"))
        if s.evidence_requirement_ref.id != f"{EVIDENCE_PLACEHOLDER}{s.predicate_id}":
            out.append(Problem(f"{p}/evidence_requirement_ref", "evidence_placeholder_differs"))
    return out


def template_problems(template: ModuleVersion, rows: RegistryRows) -> list[Problem]:
    """Every disagreement between ``template`` and the registry ``rows`` (module docstring)."""
    return conformance_problems(template, rows) + placeholder_problems(template, rows)


def template_view(version: ModuleVersion) -> ModuleVersion:
    """``version`` with every ``OntologyType`` ref named by its bare type id (the template's form),
    so ``conformance_problems`` judges an authored version's own types and predicates."""
    document = version.document()

    def bare(ref: Any) -> Any:
        if type(ref) is dict and ref.get("kind") == TYPE_KIND and "/" in str(ref.get("id")):
            return {**ref, "id": str(ref["id"]).split("/", 1)[1]}
        return ref

    for row in document["type_signatures"]:
        row["parent_type_refs"] = [bare(r) for r in row["parent_type_refs"]]
    for row in document["predicate_signatures"]:
        row["subject_type_ref"] = bare(row["subject_type_ref"])
        row["object_type_ref"] = bare(row["object_type_ref"])
    return decode_module_version(document)


# --- authoring ------------------------------------------------------------------------------


def _scope_ref(ref: ContractRef, kind: str, identifier: str) -> bool:
    return (ref.schema_uri, ref.kind, ref.id) == (E201_CONTRACTS, kind, identifier)


def _author(
    template: ModuleVersion, bindings: AuthoringBindings, contract: _Contract
) -> tuple[dict[str, Any], list[Problem]]:
    out: list[Problem] = []
    rows = contract.rows
    own = {t.type_id for t in template.type_signatures}
    used: dict[str, ContractRef] = {}

    def type_ref(ref: ContractRef, pointer: str) -> dict[str, Any]:
        if ref.id in own:
            return {"schema_uri": E201_CONTRACTS, "kind": TYPE_KIND,
                    "id": type_ref_id(template.module_id, ref.id)}  # fmt: skip
        row = rows.type(ref.id)
        named = bindings.dependencies.get(ref.id)
        if row is not None and row.type_class == ENTITY:
            module = bindings.b201
            if module is None or not module.versioned:
                out.append(Problem(pointer, "b201_registry_unbound"))
                return ref.to_json()
            if named is not None and named != module:
                out.append(Problem(pointer, "entity_type_not_b201"))
                return ref.to_json()
        else:
            module = named
            if module is None or not module.versioned:
                out.append(Problem(pointer, "type_unbound"))
                return ref.to_json()
            if module.id != contract.declaring_module(ref.id):
                out.append(Problem(pointer, "source_type_module_differs"))
                return ref.to_json()
        used.setdefault(module.id, module)
        return ContractRef(
            E201_CONTRACTS, TYPE_KIND, type_ref_id(module.id, ref.id), module.version,
            module.digest,
        ).to_json()  # fmt: skip

    def bound(ref: ContractRef, pointer: str) -> Any:
        owner = bindings.policies.get(ref)
        if owner is None:
            out.append(Problem(pointer, "synthetic_ref_unbound"))
            return ref.to_json()
        return owner.to_json()

    document = template.document()
    for i, t in enumerate(template.type_signatures):
        p = f"/type_signatures/{i}"
        row = document["type_signatures"][i]
        row["parent_type_refs"] = [
            type_ref(r, f"{p}/parent_type_refs/{j}") for j, r in enumerate(t.parent_type_refs)
        ]
        row["identity_policy_ref"] = bound(t.identity_policy_ref, f"{p}/identity_policy_ref")
        owner = bindings.policies.get(t.identity_policy_ref)
        trow = rows.type(t.type_id)
        if (
            owner is not None
            and trow is not None
            and not _scope_ref(owner, IDENTITY_POLICY_KIND, trow.identity_scope_kind)
        ):
            out.append(Problem(f"{p}/identity_policy_ref", "identity_grain_differs_from_row"))
    roles: set[str] = set()
    for i, s in enumerate(template.predicate_signatures):
        p = f"/predicate_signatures/{i}"
        row = document["predicate_signatures"][i]
        row["subject_type_ref"] = type_ref(s.subject_type_ref, f"{p}/subject_type_ref")
        if s.object_type_ref is not None:
            row["object_type_ref"] = type_ref(s.object_type_ref, f"{p}/object_type_ref")
        prow = rows.predicate(s.predicate_id)
        if prow is None:
            out.append(Problem(f"{p}/predicate_id", "predicate_not_in_registry"))
            continue
        role = prow.temporal_role
        roles.add(role)
        if s.temporal_policy_ref.id != f"{TIME_PLACEHOLDER}{role}":
            out.append(Problem(f"{p}/temporal_policy_ref", "temporal_role_differs_from_registry"))
        if s.temporal_policy_ref in bindings.policies:
            out.append(Problem(f"{p}/temporal_policy_ref", "clock_bound_without_role"))
        clock = bindings.clocks.get(role)
        if clock is None:
            out.append(Problem(f"{p}/temporal_policy_ref", "clock_unbound"))
        elif (clock.schema_uri, clock.kind) != (E201_CONTRACTS, TEMPORAL_POLICY_KIND):
            out.append(Problem(f"{p}/temporal_policy_ref", "clock_kind"))
        else:
            row["temporal_policy_ref"] = clock.to_json()
        row["evidence_requirement_ref"] = bound(
            s.evidence_requirement_ref, f"{p}/evidence_requirement_ref"
        )
        evidence = bindings.policies.get(s.evidence_requirement_ref)
        if evidence is not None and not _scope_ref(
            evidence, EVIDENCE_REQUIREMENT_KIND, f"{EVIDENCE_PLACEHOLDER}{s.predicate_id}"
        ):
            out.append(Problem(f"{p}/evidence_requirement_ref", "evidence_requirement_differs"))
    for role in sorted(set(bindings.clocks) - roles):
        out.append(Problem("/predicate_signatures", f"clock_role_unused:{role}"))
    for i in range(len(template.dependency_refs)):
        # A template's dependencies would be synthetic too: the closure is the caller's.
        out.append(Problem(f"/dependency_refs/{i}", "template_dependency_declared"))
    document["dependency_refs"] = [m.to_json() for m in used.values()]
    document["compatibility_plan_ref"] = bound(
        template.compatibility_plan_ref, "/compatibility_plan_ref"
    )
    return document, out


def author_module(template: ModuleVersion, bindings: AuthoringBindings) -> dict[str, Any]:
    """The template with every synthetic reference replaced by its owner reference
    (``AuthoringRefusal`` listing every unbound or inexact one)."""
    document, out = _author(template, bindings, _pinned())
    if out:
        raise AuthoringRefusal(out)
    return document


def authored_version(template: ModuleVersion, bindings: AuthoringBindings) -> ModuleVersion:
    """``author_module`` decoded by the registry's own decoder, ready for its ``create``."""
    return decode_module_version(author_module(template, bindings))


def dependency_problems(
    version: ModuleVersion, resolve: DependencyTypes, rows: RegistryRows
) -> list[Problem]:
    """Every dependency type ``version`` names whose registered type is not the row's: its grain
    (the identity policy id is the row's identity scope) or its definition. A dependency or type
    that does not resolve is the registry's own refusal (``signature_problems``)."""
    out: list[Problem] = []
    dependencies = {d.id: d for d in version.dependency_refs}

    def check(ref: ContractRef | None, pointer: str) -> None:
        if ref is None or ref.kind != TYPE_KIND or not ref.versioned or "/" not in ref.id:
            return
        module_id, type_id = ref.id.split("/", 1)
        dependency = dependencies.get(module_id)
        target = None if dependency is None else resolve(dependency)
        found = None if target is None else target.type(type_id)
        row = rows.type(type_id)
        if found is None or row is None:
            return
        if not _scope_ref(found.identity_policy_ref, IDENTITY_POLICY_KIND,
                          row.identity_scope_kind):  # fmt: skip
            out.append(Problem(pointer, "dependency_grain_differs_from_row"))
        if found.definition != row.definition:
            out.append(Problem(pointer, "dependency_definition_differs_from_row"))

    for i, t in enumerate(version.type_signatures):
        for j, r in enumerate(t.parent_type_refs):
            check(r, f"/type_signatures/{i}/parent_type_refs/{j}")
    for i, s in enumerate(version.predicate_signatures):
        check(s.subject_type_ref, f"/predicate_signatures/{i}/subject_type_ref")
        check(s.object_type_ref, f"/predicate_signatures/{i}/object_type_ref")
    return out


def _authored(
    template: ModuleVersion,
    authored: ModuleVersion,
    bindings: AuthoringBindings,
    resolve: DependencyTypes | None,
    contract: _Contract,
) -> list[Problem]:
    expected, out = _author(template, bindings, contract)
    if out:
        return out
    # A revision keeps the template's meaning; its version and parent are the registry's.
    document = authored.document()
    expected["version"], expected["parent_ref"] = document["version"], document["parent_ref"]
    if document != expected:
        return [Problem("/", "authored_differs_from_template")]
    return [] if resolve is None else dependency_problems(authored, resolve, contract.rows)


def authored_problems(
    template: ModuleVersion,
    authored: ModuleVersion,
    bindings: AuthoringBindings,
    resolve: DependencyTypes | None = None,
) -> list[Problem]:
    """Whether ``authored`` is exactly ``template`` under ``bindings`` (empty when it is) and,
    given the registry's ``resolve``, whether every dependency type is the row's."""
    return _authored(template, authored, bindings, resolve, _pinned())


def inferred_bindings(
    template: ModuleVersion, version: ModuleVersion, b201: ContractRef | None, rows: RegistryRows
) -> tuple[AuthoringBindings | None, list[Problem]]:
    """The bindings under which ``version`` would be ``template``: each synthetic ref mapped to
    the owner ref at its positions (one owner ref per synthetic ref, one clock per temporal role),
    each non-own source-record type to the module ``version`` names, every reused entity type to
    ``b201`` (``None`` and problems when ``version`` is not the template's shape)."""
    out: list[Problem] = []
    t_types, v_types = template.type_signatures, version.type_signatures
    t_preds, v_preds = template.predicate_signatures, version.predicate_signatures
    if [t.type_id for t in t_types] != [t.type_id for t in v_types] or [
        s.predicate_id for s in t_preds
    ] != [s.predicate_id for s in v_preds]:
        return None, [Problem("/", "authored_differs_from_template")]
    policies: dict[ContractRef, ContractRef] = {}
    clocks: dict[str, ContractRef] = {}
    dependencies: dict[str, ContractRef] = {}

    def put(table: dict[Any, ContractRef], key: Any, value: ContractRef, pointer: str,
            code: str) -> None:  # fmt: skip
        if table.setdefault(key, value) != value:
            out.append(Problem(pointer, code))

    def depend(t_ref: ContractRef | None, v_ref: ContractRef | None, pointer: str) -> None:
        if t_ref is None or v_ref is None or v_ref.kind != TYPE_KIND or "/" not in v_ref.id:
            return
        module_id, _ = v_ref.id.split("/", 1)
        if module_id == version.module_id:
            return
        module = ContractRef(E201_CONTRACTS, VERSION_KIND, module_id, v_ref.version, v_ref.digest)
        row = rows.type(t_ref.id)
        if row is not None and row.type_class == ENTITY:
            if module != b201:
                out.append(Problem(pointer, "entity_type_not_b201"))
            return
        put(dependencies, t_ref.id, module, pointer, "binding_inconsistent")

    for i, (t, v) in enumerate(zip(t_types, v_types, strict=True)):
        p = f"/type_signatures/{i}"
        put(policies, t.identity_policy_ref, v.identity_policy_ref, f"{p}/identity_policy_ref",
            "binding_inconsistent")  # fmt: skip
        for j, (tr, vr) in enumerate(zip(t.parent_type_refs, v.parent_type_refs, strict=False)):
            depend(tr, vr, f"{p}/parent_type_refs/{j}")
    for i, (s, w) in enumerate(zip(t_preds, v_preds, strict=True)):
        p = f"/predicate_signatures/{i}"
        put(policies, s.evidence_requirement_ref, w.evidence_requirement_ref,
            f"{p}/evidence_requirement_ref", "binding_inconsistent")  # fmt: skip
        prow = rows.predicate(s.predicate_id)
        if prow is not None:
            put(clocks, prow.temporal_role, w.temporal_policy_ref, f"{p}/temporal_policy_ref",
                "clock_differs_within_role")  # fmt: skip
        depend(s.subject_type_ref, w.subject_type_ref, f"{p}/subject_type_ref")
        depend(s.object_type_ref, w.object_type_ref, f"{p}/object_type_ref")
    put(policies, template.compatibility_plan_ref, version.compatibility_plan_ref,
        "/compatibility_plan_ref", "binding_inconsistent")  # fmt: skip
    return AuthoringBindings(policies, dependencies, clocks, b201), out


def workload_module_check(b201: ContractRef | None) -> ModuleFamilyCheck:
    """The NYC module-family check (module docstring): ``b201`` is the exact B201 registry
    version whose entity types the NYC modules reuse (``None``: none named, so a module reusing
    one is refused). The registry calls it under its own lock with its resolver."""
    contract = _pinned()

    def check(version: ModuleVersion, resolve: DependencyTypes) -> list[Problem]:
        template = contract.template(version.module_id)
        if template is None:
            return [Problem("/module_id", "module_not_in_family")]
        out = template_problems(template, contract.rows)
        out += conformance_problems(template_view(version), contract.rows)
        inferred, problems = inferred_bindings(template, version, b201, contract.rows)
        out += problems
        if inferred is not None and not problems:
            out += _authored(template, version, inferred, resolve, contract)
        return out

    return check


def register_workload_checks(registry: OntologyRegistry, *, b201: ContractRef | None) -> None:
    """Register the NYC module-family check for the NYC module ids into ``registry`` (once,
    before any NYC module is registered: ``RegistryRefusal`` otherwise)."""
    contract = _pinned()
    registry.register_family_check(
        WORKLOAD_FAMILY, tuple(t.module_id for t in contract.templates),
        workload_module_check(b201),
    )  # fmt: skip
