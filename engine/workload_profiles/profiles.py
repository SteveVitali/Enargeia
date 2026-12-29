"""The NYC source-occurrence profile plans (D203 §2, ``/x_profiles/0``-``/4``): their closed
decoder, their checks against the registry rows and the occurrence identity they permit.

A profile plan is a finite design template, never an admitted, reviewed or active profile:
``decode_profile`` refuses any state but ``planned_requires_admission_and_profile_production`` and
any field binding but the documentary candidate. Every original member is retained (grain,
candidate key, continuity, fields with their native type, role and predicate, admission tests,
notes), so the native meaning the source states survives as written.

``profile_problems`` checks a plan against the registry rows:

* every field predicate is a registered literal predicate, all of one subject type (the plan's
  occurrence type, a source-record type); a field whose predicate is ``null`` is a retained
  nonmapping field, never a path requirement;
* the field's native type may bind the predicate's value kind (``NATIVE_VALUE_KINDS``);
* a ``#binding:`` selector is a binding slot, not a publisher column; candidate key components
  and selectors are unique;
* against the pinned ``template`` (the D203 plan of the same id, ADR-236 §3): no two fields bind
  one multiplicity-``one`` predicate (``predicate_bound_twice``), and every predicate a required
  field of the template binds is still bound by a required field
  (``required_predicate_unbound:<predicate>``).

``occurrence_identity`` answers how a captured row is identified. Without a key qualification it
is ``observation_local``: the accepted observation plus the source row locator, continuity
``unknown``, no recurrent distinct-occurrence count and no refresh deduplication. A qualified key
names its exact profile version (a ``SemanticMappingProfile`` of the plan's id), its exact
resource (an F1 ``SourceResource`` version, ``RESOURCE_KIND``) and a non-blank epoch, cites an
exact evidence ref for each pinned candidate-key test, names exactly the plan's candidate
components in order and binds the qualified row discriminator to one plain
source column (never a binding slot, an expression, a key component or a refused basis such as
``source_row_order``); the identity keeps all of them. A content hash, latest timestamp, source
row order or composite chosen after the results is refused. Nothing here admits a source or reads
a row.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from engine.ontology import ContractRef, Problem

from .registry_rows import Reader, RegistryRows, WorkloadError
from .vocabulary import (
    BINDING_SLOT_PREFIX,
    CONTINUITY_UNKNOWN,
    DOCUMENTARY_BINDING,
    KEY_TESTS,
    LITERAL,
    NATIVE_TYPES,
    NATIVE_VALUE_KINDS,
    OBSERVATION_LOCAL,
    PLAN_STATE,
    PROFILE_KIND,
    QUALIFIED_KEY,
    REFUSED_IDENTITY_BASES,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    ROW_DISCRIMINATOR_SLOT,
    SOURCE_RECORD,
)

PROFILE_MEMBERS: Final = (
    "profile_id",
    "family",
    "resource_candidate",
    "state",
    "selected_grain",
    "candidate_key_components",
    "continuity",
    "fields",
    "admission_tests",
    "notes",
)
# A row discriminator is one plain source column name (never an expression such as a hash).
_SELECTOR: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
FIELD_MEMBERS: Final = (
    "candidate_selector",
    "semantic_role",
    "native_type",
    "predicate",
    "required_for_path",
    "binding_state",
)


@dataclass(frozen=True, slots=True)
class ProfileField:
    candidate_selector: str
    semantic_role: str
    native_type: str
    predicate: str | None
    required_for_path: bool
    binding_state: str

    @property
    def binding_slot(self) -> bool:
        """A ``#binding:`` selector: an unresolved semantic binding slot, not a column."""
        return self.candidate_selector.startswith(BINDING_SLOT_PREFIX)


@dataclass(frozen=True, slots=True)
class ProfilePlan:
    profile_id: str
    family: str
    resource_candidate: str
    state: str
    selected_grain: str
    candidate_key_components: tuple[str, ...]
    continuity: str
    fields: tuple[ProfileField, ...]
    admission_tests: tuple[str, ...]
    notes: tuple[str, ...]

    def field(self, selector: str) -> ProfileField | None:
        return next((f for f in self.fields if f.candidate_selector == selector), None)

    @property
    def requires_row_discriminator(self) -> bool:
        return ROW_DISCRIMINATOR_SLOT in self.candidate_key_components


def decode_profile(plain: object, pointer: str = "") -> ProfilePlan:
    """The closed D203 profile plan of a plain JSON instance (``WorkloadShapeError`` otherwise)."""
    r = Reader()
    got = r.members(plain, pointer, PROFILE_MEMBERS)
    fields = []
    for i, row in enumerate(r.items(got.get("fields"), f"{pointer}/fields")):
        p = f"{pointer}/fields/{i}"
        f = r.members(row, p, FIELD_MEMBERS)
        fields.append(
            ProfileField(
                r.text(f.get("candidate_selector"), f"{p}/candidate_selector"),
                r.text(f.get("semantic_role"), f"{p}/semantic_role"),
                r.enum(f.get("native_type"), f"{p}/native_type", NATIVE_TYPES),
                r.optional_text(f.get("predicate"), f"{p}/predicate"),
                r.flag(f.get("required_for_path"), f"{p}/required_for_path"),
                r.enum(f.get("binding_state"), f"{p}/binding_state", (DOCUMENTARY_BINDING,)),
            )
        )
    keys = r.texts(got.get("candidate_key_components"), f"{pointer}/candidate_key_components")
    if "candidate_key_components" in got and not keys:
        r.fail(f"{pointer}/candidate_key_components", "min_items")
    plan = ProfilePlan(
        r.text(got.get("profile_id"), f"{pointer}/profile_id"),
        r.text(got.get("family"), f"{pointer}/family"),
        r.text(got.get("resource_candidate"), f"{pointer}/resource_candidate"),
        r.enum(got.get("state"), f"{pointer}/state", (PLAN_STATE,)),
        r.text(got.get("selected_grain"), f"{pointer}/selected_grain"),
        keys,
        r.text(got.get("continuity"), f"{pointer}/continuity"),
        tuple(fields),
        r.texts(got.get("admission_tests"), f"{pointer}/admission_tests"),
        r.texts(got.get("notes"), f"{pointer}/notes"),
    )
    r.finish()
    return plan


def occurrence_type(plan: ProfilePlan, rows: RegistryRows) -> str | None:
    """The one subject type of the plan's field predicates (``None``: none or several)."""
    subjects = {
        row.subject_type
        for f in plan.fields
        if f.predicate is not None and (row := rows.predicate(f.predicate)) is not None
    }
    return next(iter(subjects)) if len(subjects) == 1 else None


def _required_predicates(plan: ProfilePlan) -> frozenset[str]:
    """The predicates ``plan`` binds by a ``required_for_path`` field."""
    return frozenset(f.predicate for f in plan.fields if f.required_for_path and f.predicate)


def profile_problems(
    plan: ProfilePlan, rows: RegistryRows, pointer: str = "", *, template: ProfilePlan
) -> list[Problem]:
    """Every problem of ``plan`` against the registry ``rows`` and its pinned ``template`` (the
    D203 plan of the same profile id; module docstring)."""
    out: list[Problem] = []
    if template.profile_id != plan.profile_id:
        out.append(Problem(f"{pointer}/profile_id", "template_profile_differs"))
    selectors: set[str] = set()
    subjects: set[str] = set()
    bound: dict[str, str] = {}
    for i, f in enumerate(plan.fields):
        p = f"{pointer}/fields/{i}"
        if f.candidate_selector in selectors:
            out.append(Problem(f"{p}/candidate_selector", "duplicate_selector"))
        selectors.add(f.candidate_selector)
        if f.predicate is None:
            if f.required_for_path:
                out.append(Problem(f"{p}/predicate", "required_field_unmapped"))
            continue
        row = rows.predicate(f.predicate)
        if row is None:
            out.append(Problem(f"{p}/predicate", "predicate_unregistered"))
            continue
        if f.predicate in bound and row.multiplicity == "one":
            # Two source fields for one single-valued predicate (ADR-236 §3).
            out.append(Problem(f"{p}/predicate", "predicate_bound_twice"))
        bound.setdefault(f.predicate, f.candidate_selector)
        subjects.add(row.subject_type)
        if row.target_type is not None or row.relation_semantics != LITERAL:
            out.append(Problem(f"{p}/predicate", "field_predicate_not_literal"))
        if row.value_kind not in NATIVE_VALUE_KINDS.get(f.native_type, frozenset()):
            out.append(Problem(f"{p}/native_type", "native_type_value_kind"))
    for name in sorted(_required_predicates(template) - _required_predicates(plan)):
        # A predicate the pinned plan's path requires keeps a required field (ADR-236 §3).
        out.append(Problem(f"{pointer}/fields", f"required_predicate_unbound:{name}"))
    if len(set(plan.candidate_key_components)) != len(plan.candidate_key_components):
        out.append(Problem(f"{pointer}/candidate_key_components", "duplicate_key_component"))
    if len(subjects) > 1:
        out.append(Problem(f"{pointer}/fields", "occurrence_type_ambiguous"))
    elif not subjects:
        out.append(Problem(f"{pointer}/fields", "occurrence_type_unknown"))
    elif rows.type_class(next(iter(subjects))) != SOURCE_RECORD:
        out.append(Problem(f"{pointer}/fields", "occurrence_type_not_source_record"))
    elif (found := rows.type(next(iter(subjects)))) is not None and found.family != plan.family:
        out.append(Problem(f"{pointer}/family", "family_differs_from_type"))
    return out


# --- occurrence identity --------------------------------------------------------------------


class IdentityRefusal(WorkloadError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class KeyQualification:
    """A source-established key of one exact profile version over one admitted resource epoch
    (ADR-235 §8): the exact candidate components, the qualified row discriminator's source
    selector (when the plan requires one) and the cited evidence of each pinned candidate-key test
    (``KEY_TESTS``: null, collision, multiplicity and reuse). Verifying the evidence, and that the
    selector is a column the admitted native schema declares, is its producer's act
    (D-PROOF01A-5)."""

    components: tuple[str, ...]
    discriminator_selector: str | None
    evidence: Mapping[str, ContractRef]
    profile_ref: ContractRef
    resource_ref: ContractRef
    epoch: str
    basis: str = QUALIFIED_KEY


@dataclass(frozen=True, slots=True)
class OccurrenceIdentity:
    kind: str
    continuity: str
    components: tuple[str, ...]
    recurrent_counts: bool
    refresh_dedupe: bool
    evidence_refs: tuple[ContractRef, ...] = ()
    discriminator_selector: str | None = None
    profile_ref: ContractRef | None = None
    resource_ref: ContractRef | None = None
    epoch: str | None = None


def _exact(ref: object) -> bool:
    return type(ref) is ContractRef and ref.versioned


def occurrence_identity(
    plan: ProfilePlan, qualification: KeyQualification | None
) -> OccurrenceIdentity:
    """How a captured row of ``plan`` is identified (``IdentityRefusal`` otherwise)."""
    if qualification is None:
        return OccurrenceIdentity(OBSERVATION_LOCAL, CONTINUITY_UNKNOWN, (), False, False)
    if qualification.basis in REFUSED_IDENTITY_BASES:
        raise IdentityRefusal(f"identity_basis_refused:{qualification.basis}")
    if qualification.basis != QUALIFIED_KEY:
        raise IdentityRefusal("identity_basis_unknown")
    evidence = qualification.evidence
    if not isinstance(evidence, Mapping) or not evidence:
        raise IdentityRefusal("key_evidence_missing")
    if set(evidence) != set(KEY_TESTS):
        raise IdentityRefusal("key_evidence_tests_differ")
    refs = tuple(evidence[test] for test in KEY_TESTS)
    if not all(_exact(ref) for ref in refs):
        raise IdentityRefusal("key_evidence_missing")
    profile = qualification.profile_ref
    if not _exact(profile) or profile.kind != PROFILE_KIND or profile.id != plan.profile_id:
        raise IdentityRefusal("qualification_profile_differs")
    resource = qualification.resource_ref
    if not _exact(resource):
        raise IdentityRefusal("qualification_resource_not_exact")
    if (resource.kind, resource.schema_uri) != (RESOURCE_KIND, RESOURCE_SCHEMA):
        raise IdentityRefusal("qualification_resource_kind")
    if type(qualification.epoch) is not str or not qualification.epoch:
        raise IdentityRefusal("qualification_epoch_missing")
    if not qualification.epoch.strip():
        raise IdentityRefusal("qualification_epoch_blank")
    if qualification.components != plan.candidate_key_components:
        raise IdentityRefusal("key_components_differ")
    selector = qualification.discriminator_selector
    if plan.requires_row_discriminator:
        if selector is None:
            raise IdentityRefusal("row_discriminator_unbound")
        if type(selector) is not str or not selector or selector.startswith(BINDING_SLOT_PREFIX):
            raise IdentityRefusal("row_discriminator_not_source_selector")
        if selector in REFUSED_IDENTITY_BASES or not _SELECTOR.fullmatch(selector):
            raise IdentityRefusal("row_discriminator_refused")
        if selector in plan.candidate_key_components:
            raise IdentityRefusal("row_discriminator_is_a_key_component")
    elif selector is not None:
        raise IdentityRefusal("row_discriminator_not_in_plan")
    return OccurrenceIdentity(
        QUALIFIED_KEY,
        "source_scoped",
        plan.candidate_key_components,
        True,
        True,
        refs,
        selector,
        profile,
        qualification.resource_ref,
        qualification.epoch,
    )


def required_bindings(plan: ProfilePlan) -> tuple[str, ...]:
    """The selectors a path needs bound before compilation: every ``required_for_path`` field
    and, when the candidate key names it, the qualified row discriminator slot."""
    names = tuple(f.candidate_selector for f in plan.fields if f.required_for_path)
    return (*names, ROW_DISCRIMINATOR_SLOT) if plan.requires_row_discriminator else names


def profile_plans(members: Sequence[object]) -> tuple[ProfilePlan, ...]:
    """Decode each plan in order, locating problems at ``/x_profiles/<i>``."""
    return tuple(decode_profile(m, f"/x_profiles/{i}") for i, m in enumerate(members))
