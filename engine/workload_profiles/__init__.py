"""The NYC first-workload profile contribution (D203 §§2-3, PROOF01A): the source-occurrence
profile plans, the type and predicate registry rows, the H2/H3 type-module templates and their
authoring into the one ontology registry, the profile admission boundary, the source-record
relation envelope and the PLUTO LandUse candidate codebook.

Modules by responsibility:

* ``source``: the SHA-256-pinned ``D203-contracts.json`` members this owner reads (checkout-only);
* ``vocabulary``: the closed D201 storage domains and profile values;
* ``registry_rows``: the type/predicate rows, decoded closed and checked by registered class;
* ``profiles``: the plans, their field/key checks and the occurrence identity they permit;
* ``modules``: template conformance, ``author_module`` (owner refs replace synthetic ones) and
  the NYC module-family check the registry runs on every create and revise
  (``register_workload_checks``, ADR-235 §4);
* ``admission``: the guard-ordered admission outcome over owner receipts;
* ``source_links``: the ``SourceRecordHandle`` envelope of a source-record relation;
* ``codebook``: the LandUse codebook and its native reading.

``load_workload()`` decodes every member once and returns the immutable ``Workload``; its
``problems()`` lists every disagreement (empty for the pinned contract). Library only,
Django-free, layer ``workload_profiles -> ontology, schemas, codec, checkout``: it registers type
modules only through ``engine.ontology.OntologyRegistry`` and admits no source, activates no
profile, reads no row and writes no storage. See ADR-234 and ADR-235.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from engine.ontology import ModuleVersion, Problem

from .admission import (
    AdmissionOutcome,
    AdmissionOwners,
    AdmissionReceipt,
    AdmissionRefusal,
    admission_outcome,
)
from .codebook import CodeReading, LandUseCodebook, decode_land_use
from .modules import (
    WORKLOAD_FAMILY,
    AuthoringBindings,
    AuthoringRefusal,
    author_module,
    authored_problems,
    authored_version,
    conformance_problems,
    dependency_problems,
    inferred_bindings,
    module_templates,
    placeholder_problems,
    register_workload_checks,
    template_problems,
    template_view,
    workload_module_check,
)
from .profiles import (
    IdentityRefusal,
    KeyQualification,
    OccurrenceIdentity,
    ProfileField,
    ProfilePlan,
    decode_profile,
    occurrence_identity,
    occurrence_type,
    profile_plans,
    profile_problems,
    required_bindings,
)
from .registry_rows import (
    PredicateRow,
    RegistryRows,
    TypeRow,
    WorkloadError,
    WorkloadShapeError,
    decode_registry,
    registry_problems,
)
from .source import (
    D203_CONTRACTS_PATH,
    D203_CONTRACTS_SHA256,
    LAND_USE_SELECTOR,
    MODULE_SELECTORS,
    PREDICATES_SELECTOR,
    PROFILE_SELECTORS,
    TYPES_SELECTOR,
    WorkloadSourceError,
    workload_members,
)
from .source_links import HandleTypes, ResolvedHandle, source_link_problems
from .vocabulary import (
    ACTIVATION_STEPS,
    ADMISSION_GUARDS,
    ELIGIBLE,
    KEY_TESTS,
    PROFILE_KIND,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    UNAVAILABLE,
    UNCHECKED_STEPS,
)


@dataclass(frozen=True, slots=True)
class Workload:
    """The decoded first-workload contract."""

    profiles: tuple[ProfilePlan, ...]
    rows: RegistryRows
    templates: tuple[ModuleVersion, ...]
    land_use: LandUseCodebook

    def profile(self, profile_id: str) -> ProfilePlan | None:
        return next((p for p in self.profiles if p.profile_id == profile_id), None)

    def template(self, module_id: str) -> ModuleVersion | None:
        return next((t for t in self.templates if t.module_id == module_id), None)

    def problems(self) -> list[Problem]:
        out = registry_problems(self.rows)
        for i, plan in enumerate(self.profiles):
            out += profile_problems(plan, self.rows, f"{PROFILE_SELECTORS[i]}", template=plan)
        for selector, template in zip(MODULE_SELECTORS, self.templates, strict=True):
            out += [
                Problem(f"{selector}{p.pointer}", p.code)
                for p in template_problems(template, self.rows)
            ]
        return out


def decode_workload(members: dict[str, object]) -> Workload:
    """The ``Workload`` of the owned members (``WorkloadShapeError`` or the registry's
    ``ShapeError`` otherwise)."""
    return Workload(
        profile_plans([members[s] for s in PROFILE_SELECTORS]),
        decode_registry(members[TYPES_SELECTOR], members[PREDICATES_SELECTOR]),
        module_templates([members[s] for s in MODULE_SELECTORS]),
        decode_land_use(members[LAND_USE_SELECTOR]),
    )


def load_workload(root: Path | None = None) -> Workload:
    """The pinned contract's ``Workload`` (``root``: another checkout, for tests)."""
    return decode_workload(workload_members(root))


__all__ = [
    "ACTIVATION_STEPS",
    "ADMISSION_GUARDS",
    "D203_CONTRACTS_PATH",
    "D203_CONTRACTS_SHA256",
    "ELIGIBLE",
    "KEY_TESTS",
    "PROFILE_KIND",
    "RESOURCE_KIND",
    "RESOURCE_SCHEMA",
    "UNAVAILABLE",
    "UNCHECKED_STEPS",
    "WORKLOAD_FAMILY",
    "AdmissionOutcome",
    "AdmissionOwners",
    "AdmissionReceipt",
    "AdmissionRefusal",
    "AuthoringBindings",
    "AuthoringRefusal",
    "CodeReading",
    "HandleTypes",
    "IdentityRefusal",
    "KeyQualification",
    "LandUseCodebook",
    "OccurrenceIdentity",
    "PredicateRow",
    "ProfileField",
    "ProfilePlan",
    "RegistryRows",
    "ResolvedHandle",
    "TypeRow",
    "Workload",
    "WorkloadError",
    "WorkloadShapeError",
    "WorkloadSourceError",
    "admission_outcome",
    "author_module",
    "authored_problems",
    "authored_version",
    "conformance_problems",
    "decode_land_use",
    "decode_profile",
    "decode_registry",
    "decode_workload",
    "dependency_problems",
    "inferred_bindings",
    "load_workload",
    "module_templates",
    "occurrence_identity",
    "occurrence_type",
    "placeholder_problems",
    "profile_plans",
    "profile_problems",
    "register_workload_checks",
    "registry_problems",
    "required_bindings",
    "source_link_problems",
    "template_problems",
    "template_view",
    "workload_members",
    "workload_module_check",
]
