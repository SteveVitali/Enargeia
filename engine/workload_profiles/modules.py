"""The NYC type modules (D203 ``/x_module_templates/1`` ``nyc-first-h2`` and ``/2``
``nyc-first-h3``): template conformance and their authoring into the one ontology registry.

A template is an exact E201 ``OntologyVersion`` (decoded by the registry's own
``decode_module_version``) whose references are declared synthetic ``KnowledgeDefinition``
refs: they do not claim a deployed registry or evidence capture, and the ontology registry
refuses them as they stand (its reference conventions, ADR-122 §2). ``template_problems`` checks a
template against the registry rows (every type and predicate is the row's, with its definition,
endpoints, multiplicity and value kind; a module declares only source-record types of its own
families and holds every predicate whose subject is one of them; physical entity types are never
redeclared).

``author_module`` is the real authoring step (D203 §3): it replaces each synthetic reference with
the immutable owner reference the caller supplies in ``AuthoringBindings``, and nothing else.

* Each identity, temporal and evidence policy and the compatibility plan is bound by the exact
  template ref to the owner's ref (an unbound one is ``synthetic_ref_unbound``; nothing is
  defaulted, so a temporal role is never mapped to a clock by this owner).
* A type of the module becomes its unversioned ``OntologyType`` ref; a type of another module
  (the H2 footprint a H3 permit references, a reused B201 ``Building`` or ``Parcel``) becomes the
  exact versioned ref into the registered module the caller names, which is listed in
  ``dependency_refs`` (``type_unbound`` otherwise): the dependency closure is stated, never assumed.

The authored document is registered only through ``OntologyRegistry.create`` (draft), whose
checks then judge it; ``authored_problems`` re-derives the authoring to show that a registered
version is exactly the template under its bindings. Registering a module never admits a source,
activates a profile or writes a storage row.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from engine.ontology import (
    E201_CONTRACTS,
    TYPE_KIND,
    ContractRef,
    ModuleVersion,
    Problem,
    decode_module_version,
    type_ref_id,
)

from .registry_rows import RegistryRows, WorkloadError
from .vocabulary import LINK_VALUE_KINDS, SOURCE_RECORD


class AuthoringRefusal(WorkloadError):
    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__(problems[0].code)
        self.code = problems[0].code
        self.problems = tuple(problems)


@dataclass(frozen=True, slots=True)
class AuthoringBindings:
    """The owner references that replace a template's synthetic ones (module docstring):
    ``policies`` maps each exact synthetic policy or plan ref to its owner ref; ``dependencies``
    maps a type id the module uses but does not declare to the exact ``OntologyVersion`` ref of
    the registered module declaring it."""

    policies: Mapping[ContractRef, ContractRef] = field(default_factory=dict)
    dependencies: Mapping[str, ContractRef] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "policies", MappingProxyType(dict(self.policies)))
        object.__setattr__(self, "dependencies", MappingProxyType(dict(self.dependencies)))


def module_templates(members: Sequence[object]) -> tuple[ModuleVersion, ...]:
    """The templates decoded by the registry's closed ``OntologyVersion`` decoder."""
    return tuple(decode_module_version(m) for m in members)


def template_problems(template: ModuleVersion, rows: RegistryRows) -> list[Problem]:
    """Every disagreement between ``template`` and the registry ``rows`` (module docstring)."""
    out: list[Problem] = []
    own = {t.type_id for t in template.type_signatures}
    for i, t in enumerate(template.type_signatures):
        p = f"/type_signatures/{i}"
        row = rows.type(t.type_id)
        if row is None:
            out.append(Problem(f"{p}/type_id", "type_not_in_registry"))
            continue
        if row.type_class != SOURCE_RECORD:
            out.append(Problem(f"{p}/type_id", "entity_type_redeclared"))
        if row.family not in template.horizon_ids:
            out.append(Problem(f"{p}/type_id", "type_family_outside_module"))
        if row.definition != t.definition:
            out.append(Problem(f"{p}/definition", "type_definition_differs"))
    held: set[str] = set()
    for i, s in enumerate(template.predicate_signatures):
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


def _bound(ref: ContractRef, pointer: str, bindings: AuthoringBindings, out: list[Problem]) -> Any:
    bound = bindings.policies.get(ref)
    if bound is None:
        out.append(Problem(pointer, "synthetic_ref_unbound"))
        return ref.to_json()
    return bound.to_json()


def author_module(template: ModuleVersion, bindings: AuthoringBindings) -> dict[str, Any]:
    """The template with every synthetic reference replaced by its owner reference
    (``AuthoringRefusal`` listing every unbound one)."""
    out: list[Problem] = []
    own = {t.type_id for t in template.type_signatures}
    used: dict[str, ContractRef] = {}

    def type_ref(ref: ContractRef, pointer: str) -> dict[str, str]:
        if ref.id in own:
            return {"schema_uri": E201_CONTRACTS, "kind": TYPE_KIND,
                    "id": type_ref_id(template.module_id, ref.id)}  # fmt: skip
        module = bindings.dependencies.get(ref.id)
        if module is None or not module.versioned:
            out.append(Problem(pointer, "type_unbound"))
            return ref.to_json()
        used.setdefault(module.id, module)
        return ContractRef(
            E201_CONTRACTS, TYPE_KIND, type_ref_id(module.id, ref.id), module.version,
            module.digest,
        ).to_json()  # fmt: skip

    document = template.document()
    for i, t in enumerate(template.type_signatures):
        p = f"/type_signatures/{i}"
        row = document["type_signatures"][i]
        row["parent_type_refs"] = [
            type_ref(r, f"{p}/parent_type_refs/{j}") for j, r in enumerate(t.parent_type_refs)
        ]
        row["identity_policy_ref"] = _bound(t.identity_policy_ref, f"{p}/identity_policy_ref",
                                            bindings, out)  # fmt: skip
    for i, s in enumerate(template.predicate_signatures):
        p = f"/predicate_signatures/{i}"
        row = document["predicate_signatures"][i]
        row["subject_type_ref"] = type_ref(s.subject_type_ref, f"{p}/subject_type_ref")
        if s.object_type_ref is not None:
            row["object_type_ref"] = type_ref(s.object_type_ref, f"{p}/object_type_ref")
        for name in ("temporal_policy_ref", "evidence_requirement_ref"):
            row[name] = _bound(getattr(s, name), f"{p}/{name}", bindings, out)
    for i in range(len(template.dependency_refs)):
        # A template's dependencies would be synthetic too: the closure is the caller's.
        out.append(Problem(f"/dependency_refs/{i}", "template_dependency_declared"))
    document["dependency_refs"] = [m.to_json() for m in used.values()]
    document["compatibility_plan_ref"] = _bound(
        template.compatibility_plan_ref, "/compatibility_plan_ref", bindings, out
    )
    if out:
        raise AuthoringRefusal(out)
    return document


def authored_version(template: ModuleVersion, bindings: AuthoringBindings) -> ModuleVersion:
    """``author_module`` decoded by the registry's own decoder, ready for its ``create``."""
    return decode_module_version(author_module(template, bindings))


def authored_problems(
    template: ModuleVersion, authored: ModuleVersion, bindings: AuthoringBindings
) -> list[Problem]:
    """Whether ``authored`` is exactly ``template`` under ``bindings`` (empty when it is)."""
    try:
        expected = author_module(template, bindings)
    except AuthoringRefusal as refusal:
        return list(refusal.problems)
    if authored.document() != expected:
        return [Problem("/", "authored_differs_from_template")]
    return []
