"""The body rules, role selection and pending decisions of a ``MilestoneProtocolV1`` (MP-AUTHOR
with O208 BR-PROOF's author phase; PROOF03A, ADR-238).

Pure functions over a decoded protocol (``milestone_documents``); the registry applies the rules
that need its records (exact study, frame, metric-policy and rubric versions, threshold binding,
cited evidence and cited owner references: ``EvaluationDesigns._author_milestone``).

* ``role_members(body, role)``: the protocol members ``x-milestone-study-roles`` binds for one
  role (``draft``, ``resolution``, ``business``), read by exact (dotted) path;
  ``role_of_task_kind``: the role a *stored* task kind selects (never a display text, a source
  type, an omission or a client flag).
* ``body_problems``: the relational rules a body carries on its own (each role its own frame;
  each threshold bound to its duty's own metric policy, once per duty and metric family and once
  per policy entry; unique source populations; the identity scope's populations declared and
  contributing). The first violation is refused at its pointer.
* ``threshold_problems``: each threshold equals its indexed entry of its role's frozen metric
  policy exactly (unit and direction; a decided value equals the entry's adopted threshold, so
  two rows of one family can never pick a more favourable entry; a null value stays undecided).
* ``undecided_thresholds``: every null threshold (a pending decision: the protocol stays a
  draft and the run of its duty is refused; never zero, unlimited or adopted).
* ``owned_elsewhere`` / ``lineage_evidence``: the references the registry hands to its
  ``CitedReferences`` and ``EvidenceAccess`` seams.

Nothing here defaults a threshold, budget, label, appointment or result.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .documents import exact_number, same
from .records import DesignRefusal
from .vocabulary import MILESTONE_ROLES

ROLES: Final = tuple(MILESTONE_ROLES)
_TASK_KINDS: Final = {str(spec["task_kind"]): role for role, spec in MILESTONE_ROLES.items()}


def role_of_task_kind(task_kind: object) -> str | None:
    """The milestone role a stored task kind selects (``None``: it selects none)."""
    return _TASK_KINDS.get(task_kind) if type(task_kind) is str else None


def member_pointer(path: Sequence[str]) -> str:
    return "/" + "/".join(path)


def role_members(body: Mapping[str, Any], role: str) -> dict[str, tuple[str, Mapping[str, Any]]]:
    """``{study|frame|metric|rubric: (pointer, ref)}`` of ``role`` in ``body``."""
    spec = MILESTONE_ROLES[role]
    out: dict[str, tuple[str, Mapping[str, Any]]] = {}
    for member in ("study", "frame", "metric", "rubric"):
        path: Sequence[str] = spec[member]
        node: Any = body
        for name in path:
            node = node[name]
        out[member] = (member_pointer(path), node)
    return out


def _fail(kind: str, code: str, pointer: str) -> DesignRefusal:
    return DesignRefusal(kind, code, pointer)  # type: ignore[arg-type]


def body_problems(body: Mapping[str, Any]) -> None:
    """Refuse the first relational violation the body carries on its own (module docstring)."""
    frames: dict[str, str] = {}
    for role in ROLES:
        pointer, ref = role_members(body, role)["frame"]
        if str(ref["id"]) in frames:
            # Each role binds its own frame (MP-AUTHOR "unique complete frame IDs").
            raise _fail("invalid", "frame_shared_by_roles", pointer)
        frames[str(ref["id"])] = role
    seen_family: set[tuple[str, str]] = set()
    seen_entry: set[tuple[str, int]] = set()
    for index, threshold in enumerate(body["thresholds"]):
        pointer = f"/thresholds/{index}"
        _, policy = role_members(body, str(threshold["duty"]))["metric"]
        if not same(threshold["metric_policy_ref"], policy):
            # A threshold binds only its own duty's frozen metric policy (x-milestone-study-roles
            # threshold_binding).
            raise _fail(
                "invalid", "threshold_policy_not_role_policy", f"{pointer}/metric_policy_ref"
            )
        family = (str(threshold["duty"]), str(threshold["metric"]))
        if family in seen_family:
            raise _fail("invalid", "threshold_duplicated", f"{pointer}/metric")
        seen_family.add(family)
        entry = (str(threshold["duty"]), int(threshold["metric_policy_index"]))
        if entry in seen_entry:
            # One policy entry cannot stand for two metric families (no favourable re-selection).
            raise _fail("invalid", "threshold_entry_reused", f"{pointer}/metric_policy_index")
        seen_entry.add(entry)
    populations: dict[str, Mapping[str, Any]] = {}
    for index, population in enumerate(body["source_populations"]):
        identifier = str(population["population_id"])
        if identifier in populations:
            raise _fail("invalid", "population_duplicated", f"/source_populations/{index}")
        populations[identifier] = population
    named: set[str] = set()
    for index, identifier in enumerate(body["identity_scope"]["population_ids"]):
        pointer = f"/identity_scope/population_ids/{index}"
        if identifier in named:
            raise _fail("invalid", "population_duplicated", pointer)
        named.add(identifier)
        found = populations.get(identifier)
        if found is None:
            raise _fail("invalid", "population_not_declared", pointer)
        if found["role"] != "contributing":
            # A truth-only population is not a contributing source population of the identity.
            raise _fail("invalid", "population_not_contributing", pointer)


def threshold_problems(body: Mapping[str, Any], policies: Mapping[str, Mapping[str, Any]]) -> None:
    """Refuse a threshold that differs from its indexed entry of its metric policy (``policies``:
    each duty's resolved metric-policy body)."""
    for index, threshold in enumerate(body["thresholds"]):
        pointer = f"/thresholds/{index}"
        metrics = policies[str(threshold["duty"])]["metrics"]
        position = int(threshold["metric_policy_index"])
        if position >= len(metrics):
            raise _fail("invalid", "threshold_entry_absent", f"{pointer}/metric_policy_index")
        entry = metrics[position]
        if entry["unit"] != threshold["unit"]:
            raise _fail("invalid", "threshold_unit_differs", f"{pointer}/unit")
        if entry["direction"] != threshold["direction"]:
            raise _fail("invalid", "threshold_direction_differs", f"{pointer}/direction")
        declared = threshold["value"]
        # A null value is an undecided milestone decision (a pending draft, never the policy's
        # value read in); a decided one is exactly the frozen policy's adopted value.
        if declared is not None and (
            entry["threshold"] is None or exact_number(entry["threshold"]) != exact_number(declared)
        ):
            raise _fail("invalid", "threshold_value_differs", f"{pointer}/value")


def undecided_thresholds(body: Mapping[str, Any], role: str | None = None) -> list[str]:
    """``threshold_undefined:<pointer>`` of every null threshold (of ``role`` only, when given)."""
    return [
        f"threshold_undefined:/thresholds/{index}/value"
        for index, threshold in enumerate(body["thresholds"])
        if threshold["value"] is None and (role is None or threshold["duty"] == role)
    ]


def owned_elsewhere(body: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """``(pointer, ref)`` of every reference the protocol cites to a record owned outside this
    package, in body order (the ``CitedReferences`` seam judges each; ``lineage_evidence_refs``
    are evidence and go to ``EvidenceAccess``: ``lineage_evidence``)."""
    found: list[tuple[str, Mapping[str, Any]]] = []

    def every(pointer: str, refs: Sequence[Mapping[str, Any]]) -> None:
        found.extend((f"{pointer}/{index}", ref) for index, ref in enumerate(refs))

    scope = body["scope"]
    every("/scope/source_refs", scope["source_refs"])
    found.append(("/scope/population_ref", scope["population_ref"]))
    for index, population in enumerate(body["source_populations"]):
        for member in ("source_ref", "population_manifest_ref"):
            found.append((f"/source_populations/{index}/{member}", population[member]))
    for member in ("budget_profile_refs", "baseline_task_policy_refs",
                   "system_draft_task_policy_refs"):  # fmt: skip
        every(f"/{member}", body[member])
    found.append(
        ("/input_exclusion_policy/exposure_manifest_ref",
         body["input_exclusion_policy"]["exposure_manifest_ref"])
    )  # fmt: skip
    for member in ("j01_oracle_ref", "business_extension_obligation_ref"):
        found.append((f"/{member}", body[member]))
    every("/current_dependency_refs", body["current_dependency_refs"])
    business = body["business_protocol"]
    every("/business_protocol/profile_refs", business["profile_refs"])
    found.append(("/business_protocol/baseline_ref", business["baseline_ref"]))
    every("/business_protocol/budget_profile_refs", business["budget_profile_refs"])
    return found


def lineage_evidence(body: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """``(pointer, ref)`` of every population's dependence and origin evidence."""
    return [
        (f"/source_populations/{index}/lineage_evidence_refs/{position}", ref)
        for index, population in enumerate(body["source_populations"])
        for position, ref in enumerate(population["lineage_evidence_refs"])
    ]


@dataclass(frozen=True, slots=True)
class MilestoneRoleInputs:
    """The exact present inputs of one milestone role a run, lock or read may bind (every ref an
    exact recorded version; ``thresholds``: the role's adopted rows, each non-null)."""

    protocol_ref: Mapping[str, Any]
    role: str
    task_kind: str
    study_ref: Mapping[str, Any]
    frame_ref: Mapping[str, Any]
    split_ref: Mapping[str, Any]
    opportunity_manifest_ref: Mapping[str, Any]
    rubric_ref: Mapping[str, Any]
    metric_policy_ref: Mapping[str, Any]
    thresholds: tuple[Mapping[str, Any], ...]
