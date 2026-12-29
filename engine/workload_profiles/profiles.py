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
  and selectors are unique.

``occurrence_identity`` answers how a captured row is identified. Without a key qualification it
is ``observation_local``: the accepted observation plus the source row locator, continuity
``unknown``, no recurrent distinct-occurrence count and no refresh deduplication. A qualified key
must cite its evidence, name exactly the plan's candidate components in order and bind the
qualified row discriminator to a source selector (never a binding slot). A content hash, latest
timestamp, source row order or composite chosen after the results is refused. Nothing here admits
a source or reads a row.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from engine.ontology import ContractRef, Problem

from .registry_rows import Reader, RegistryRows, WorkloadError
from .vocabulary import (
    BINDING_SLOT_PREFIX,
    CONTINUITY_UNKNOWN,
    DOCUMENTARY_BINDING,
    LITERAL,
    NATIVE_TYPES,
    NATIVE_VALUE_KINDS,
    OBSERVATION_LOCAL,
    PLAN_STATE,
    QUALIFIED_KEY,
    REFUSED_IDENTITY_BASES,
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


def profile_problems(plan: ProfilePlan, rows: RegistryRows, pointer: str = "") -> list[Problem]:
    """Every problem of ``plan`` against the registry ``rows`` (module docstring)."""
    out: list[Problem] = []
    selectors: set[str] = set()
    subjects: set[str] = set()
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
        subjects.add(row.subject_type)
        if row.target_type is not None or row.relation_semantics != LITERAL:
            out.append(Problem(f"{p}/predicate", "field_predicate_not_literal"))
        if row.value_kind not in NATIVE_VALUE_KINDS.get(f.native_type, frozenset()):
            out.append(Problem(f"{p}/native_type", "native_type_value_kind"))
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
    """A source-established key: the exact candidate components, the qualified row
    discriminator's source selector (when the plan requires one) and the cited evidence of
    uniqueness, nulls, collisions and reuse. Verifying the evidence is its producer's act."""

    components: tuple[str, ...]
    discriminator_selector: str | None
    evidence_refs: tuple[ContractRef, ...]
    basis: str = QUALIFIED_KEY


@dataclass(frozen=True, slots=True)
class OccurrenceIdentity:
    kind: str
    continuity: str
    components: tuple[str, ...]
    recurrent_counts: bool
    refresh_dedupe: bool
    evidence_refs: tuple[ContractRef, ...] = ()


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
    if not qualification.evidence_refs or any(
        type(ref) is not ContractRef or not ref.versioned for ref in qualification.evidence_refs
    ):
        raise IdentityRefusal("key_evidence_missing")
    if qualification.components != plan.candidate_key_components:
        raise IdentityRefusal("key_components_differ")
    selector = qualification.discriminator_selector
    if plan.requires_row_discriminator:
        if selector is None:
            raise IdentityRefusal("row_discriminator_unbound")
        if type(selector) is not str or not selector or selector.startswith(BINDING_SLOT_PREFIX):
            raise IdentityRefusal("row_discriminator_not_source_selector")
    elif selector is not None:
        raise IdentityRefusal("row_discriminator_not_in_plan")
    return OccurrenceIdentity(
        QUALIFIED_KEY,
        "source_scoped",
        plan.candidate_key_components,
        True,
        True,
        qualification.evidence_refs,
    )


def required_bindings(plan: ProfilePlan) -> tuple[str, ...]:
    """The selectors a path needs bound before compilation: every ``required_for_path`` field
    and, when the candidate key names it, the qualified row discriminator slot."""
    names = tuple(f.candidate_selector for f in plan.fields if f.required_for_path)
    return (*names, ROW_DISCRIMINATOR_SLOT) if plan.requires_row_discriminator else names


def profile_plans(members: Sequence[object]) -> tuple[ProfilePlan, ...]:
    """Decode each plan in order, locating problems at ``/x_profiles/<i>``."""
    return tuple(decode_profile(m, f"/x_profiles/{i}") for i, m in enumerate(members))
