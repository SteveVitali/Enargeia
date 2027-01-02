"""Workload-profile test support: fixture owner references, a synthetic B201 physical module, the
pinned D203 profile-case oracle and fixture admission owners.

Every reference here is an engineered stand-in for the owner a real authoring step would cite: each
NYC type's identity policy is bound to the D201 identity scope its row pins
(``IdentityPolicy/source_occurrence``), each evidence requirement to its own placeholder id, each
temporal role to the ``unknown`` clock (only because a test must bind something; no owner chose
it) and the compatibility plan to an initial version. ``b201_physical()`` is a synthetic stand-in
for the B201 registry version declaring ``Building`` and ``Parcel`` with their rows' grain
(``real_world_candidate``) and definitions, so the reused entity types resolve; ``NycModules``
registers the NYC module-family check naming it. ``FixtureOwners`` answers each admission guard
with a fixture receipt bound to its guard, realm, tenant and profile when its case says so. None of
these is current-control, source, review or evaluation evidence.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Final

from engine.codec import load_pinned_views, resolve_pointer
from engine.ontology import (
    E201_CONTRACTS,
    ContractRef,
    ModuleVersion,
    OntologyRegistry,
    decode_module_version,
)
from engine.workload_profiles import (
    AdmissionReceipt,
    AuthoringBindings,
    authored_version,
    load_workload,
    register_workload_checks,
)

from .paths import REPO_ROOT

T0: Final = datetime(2026, 12, 1, tzinfo=UTC)
D203_FIXTURES: Final = "docs/design/engine-phase2/D203-fixtures.json"
D203_FIXTURES_SHA256: Final = "5c9ed07c39abd9b43e3ebdbfb0dd6ef837b69ef04e694d10a26a2186b8fe6c3b"
DIGEST: Final = "ab" * 32


def ref(kind: str, identifier: str, version: str | None = None) -> ContractRef:
    return ContractRef(E201_CONTRACTS, kind, identifier, version,
                       None if version is None else DIGEST)  # fmt: skip


def b201_physical() -> ModuleVersion:
    """A synthetic B201 registry version holding the reused ``Building`` and ``Parcel`` entity
    types at their rows' grain and definitions."""
    rows = load_workload().rows
    grain = ref("IdentityPolicy", "real_world_candidate").to_json()
    return decode_module_version(
        {
            "module_id": "b201-physical",
            "version": "1",
            "parent_ref": None,
            "horizon_ids": ["H2"],
            "type_signatures": [
                {
                    "type_id": t,
                    "definition": rows.type(t).definition,  # type: ignore[union-attr]
                    "parent_type_refs": [],
                    "identity_policy_ref": grain,
                }
                for t in ("Building", "Parcel")
            ],
            "predicate_signatures": [],
            "dependency_refs": [],
            "compatibility_plan_ref": ref("InitialVersion", "b201-physical").to_json(),
        }
    )


def fixture_policies(template: ModuleVersion) -> dict[ContractRef, ContractRef]:
    """Fixture owner refs for every synthetic identity, evidence and plan ref of ``template``."""
    rows = load_workload().rows
    out: dict[ContractRef, ContractRef] = {}
    for t in template.type_signatures:
        row = rows.type(t.type_id)
        scope = "source_occurrence" if row is None else row.identity_scope_kind
        out[t.identity_policy_ref] = ref("IdentityPolicy", scope)
    for s in template.predicate_signatures:
        out[s.evidence_requirement_ref] = ref("EvidenceRequirement", s.evidence_requirement_ref.id)
    out[template.compatibility_plan_ref] = ref("InitialVersion", template.module_id)
    return out


def fixture_clocks(template: ModuleVersion) -> dict[str, ContractRef]:
    """The fixture ``unknown`` clock for each temporal role ``template``'s predicates use."""
    rows = load_workload().rows
    roles = {rows.predicate(s.predicate_id).temporal_role  # type: ignore[union-attr]
             for s in template.predicate_signatures}  # fmt: skip
    return {role: ref("TemporalPolicy", "unknown") for role in sorted(roles)}


def bindings(
    template: ModuleVersion, b201: ContractRef | None = None, **dependencies: ContractRef
) -> AuthoringBindings:
    return AuthoringBindings(fixture_policies(template), dependencies, fixture_clocks(template),
                             b201)  # fmt: skip


class NycModules:
    """A registry with the synthetic B201 module, the NYC module-family check (naming it) and the
    authored NYC H2 module registered (``checked=False``: no family check, so a test can show
    what only the library check refuses)."""

    def __init__(
        self,
        realm: str = "synthetic",
        registry: OntologyRegistry | None = None,
        *,
        checked: bool = True,
    ) -> None:
        self.realm = realm
        self.registry = registry or OntologyRegistry()
        self.workload = load_workload()
        self.h2 = self.workload.template("nyc-first-h2")
        self.h3 = self.workload.template("nyc-first-h3")
        assert self.h2 is not None and self.h3 is not None
        self.b201 = self.registry.create(realm, b201_physical(), "author", "b201", T0).ref
        if checked:
            register_workload_checks(self.registry, b201=self.b201)
        self.h2_bindings = bindings(self.h2, self.b201)
        authored = authored_version(self.h2, self.h2_bindings)
        self.h2_ref = self.registry.create(realm, authored, "author", "h2", T0).ref
        self.h3_bindings = bindings(self.h3, NYCFootprintRecord=self.h2_ref)


def profile_cases() -> list[dict[str, Any]]:
    """The pinned ``/profile_cases`` oracle of ``D203-fixtures.json`` (SHA-256 checked)."""
    data = (REPO_ROOT / D203_FIXTURES).read_bytes()
    views = load_pinned_views(data, D203_FIXTURES_SHA256, D203_FIXTURES)
    cases = resolve_pointer(views.plain, "/profile_cases")
    return json.loads(json.dumps(cases))  # type: ignore[no-any-return]


class FixtureOwners:
    """Admission owners answering a fixture receipt for each guard the case marks true."""

    def __init__(self, case: Mapping[str, Any]) -> None:
        self.case = dict(case)
        self.asked: list[str] = []

    def receipt(
        self, guard: str, realm: str, tenant_id: str, profile_ref: ContractRef, now: datetime
    ) -> AdmissionReceipt | None:
        self.asked.append(guard)
        if not self.case[guard]:
            return None
        receipt = ref("OwnerReceipt", f"{guard}-{self.case['id']}", "1")
        return AdmissionReceipt(guard, realm, tenant_id, profile_ref, receipt)
