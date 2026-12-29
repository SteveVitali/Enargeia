"""The closed decoder of the effective ``MilestoneProtocolV1`` (O207 with the O208 overlay;
PROOF03A, ADR-238).

``decode_milestone_protocol`` accepts exactly the pinned members of the effective O207
``MilestoneProtocolV1`` (the O208 overlay adds its required ``business_protocol``) and of every
definition it names: O207 ``MilestoneProtocolV1Ref``, ``IdentityScope``, ``SourcePopulation`` and
``Threshold``; O208 ``BusinessProtocol``; C202 ``Scope`` and ``ArtifactRef``; E201
``StudyProtocolRef`` and ``VersionedRef``; D202 ``TypeRef``/``Extent``/``PredicateRef`` (D201's
``TypeRef``, ``Extent``, ``PredicateRef``, ``Id`` and ``Point``). It returns a private plain copy
or raises ``DesignRefusal("invalid", <code>, <pointer>)`` at the first offending member, as the
package's other closed decoders do (``documents``). A threshold value is kept as its exact number
(``int`` or ``Decimal``; null stays null: an undecided threshold is a draft, never zero,
unlimited or adopted). A ``date-time`` is an RFC 3339 instant with an offset. The tests check this
decoder against the one schema validator over a registry extended with the effective
definitions (the production registry is not extended, as for the E201 kinds). The relational
rules (MP-AUTHOR) are ``milestone_rules``; nothing here defaults any value.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from .documents import _DIGEST, _Reader
from .study_documents import _instant, _number
from .vocabulary import (
    D201_ID_MAX,
    E201,
    EXCLUSION_APPLIES_TO,
    EXTENT_BOUNDS,
    EXTENT_SHAPES,
    EXTENT_STATES,
    FORBIDDEN_SUBSTITUTES,
    IDENTITY_CLAIM,
    LIST_MAX,
    LONG,
    MILESTONE_KIND,
    O207,
    POINT_DOMAINS,
    POINT_PRECISIONS,
    POPULATION_RELATIONSHIPS,
    POPULATION_ROLES,
    PROTOCOL_KIND,
    REQUIRED_COST_STAGES,
    THRESHOLD_DIRECTIONS,
    THRESHOLD_DUTIES,
    THRESHOLD_METRICS,
)

_R: Final = _Reader()

PROTOCOL_MEMBERS: Final = (
    "name",
    "version",
    "expected_previous",
    "scope",
    "freeze_at",
    "draft_study_ref",
    "resolution_study_ref",
    "draft_frame_ref",
    "resolution_frame_ref",
    "draft_metric_policy_ref",
    "resolution_metric_policy_ref",
    "draft_truth_rubric_ref",
    "resolution_truth_rubric_ref",
    "supported_source_classes",
    "identity_scope",
    "source_populations",
    "thresholds",
    "budget_profile_refs",
    "baseline_task_policy_refs",
    "system_draft_task_policy_refs",
    "input_exclusion_policy",
    "j01_oracle_ref",
    "business_extension_obligation_ref",
    "current_dependency_refs",
    "business_protocol",
)
_REF: Final = ("schema_uri", "kind", "id", "version", "digest")
_ARTIFACT: Final = ("id", "version", "kind", "schema_version", "digest")
_SCOPE: Final = (
    "task_kind",
    "family_ids",
    "source_refs",
    "jurisdictions",
    "representation_versions",
    "relation_class",
    "consequence_class",
    "population_ref",
)
_IDENTITY: Final = (
    "entity_type",
    "identity_criterion",
    "temporal_regime",
    "valid_scope",
    "relation",
    "population_ids",
    "identity_claim",
    "forbidden_substitutes",
)
_POPULATION: Final = (
    "population_id",
    "source_ref",
    "population_manifest_ref",
    "native_grain",
    "origin_group",
    "dependence_group",
    "lineage_evidence_refs",
    "role",
    "relationship_to_other_populations",
)
_THRESHOLD: Final = (
    "duty",
    "metric",
    "unit",
    "direction",
    "value",
    "metric_policy_ref",
    "metric_policy_index",
)
_EXCLUSION: Final = ("completed_target_answer_forbidden", "applies_to", "exposure_manifest_ref")
_BUSINESS: Final = (
    "relation",
    "study_ref",
    "frame_ref",
    "split_ref",
    "opportunity_manifest_ref",
    "rubric_ref",
    "metric_policy_ref",
    "profile_refs",
    "baseline_ref",
    "budget_profile_refs",
    "required_cost_stages",
)
_RELATION: Final = (
    "predicate",
    "subject_type",
    "object_type",
    "meaning",
    "temporal_scope",
    "limits",
)
# The kind each typed business ref must name (``allOf`` VersionedRef + a one-member kind enum).
_BUSINESS_KINDS: Final = {
    "frame_ref": "FrameDraft",
    "split_ref": "EvaluationSplitPolicy",
    "opportunity_manifest_ref": "EvaluationOpportunityManifest",
    "rubric_ref": "EvaluationRubric",
    "metric_policy_ref": "EvaluationMetricPolicy",
}


def _long(value: Any, pointer: str) -> str:
    return _R.text(value, pointer, LONG)


def _open(value: Any, pointer: str) -> str:
    """A C202 string: non-empty, no declared maximum."""
    return _R.text(value, pointer, None)


def _digest(value: Any, pointer: str) -> str:
    text = _R.text(value, pointer, None)
    if not _DIGEST.fullmatch(text):
        raise _R.fail(pointer, "pattern")
    return text


def versioned_ref(value: Any, pointer: str, kind: str | None = None) -> dict[str, str]:
    """An E201 ``VersionedRef`` (all five members; ``kind``: the one kind it must name)."""
    got = _R.obj(value, pointer, _REF)
    out = {name: _R.text(got[name], f"{pointer}/{name}") for name in _REF[:4]}
    out["digest"] = _digest(got["digest"], f"{pointer}/digest")
    if kind is not None and out["kind"] != kind:
        raise _R.fail(f"{pointer}/kind", "enum")
    return out


def _pinned_ref(value: Any, pointer: str, schema_uri: str, kind: str) -> dict[str, str]:
    """A ref whose schema URI and kind are constants (E201 ``StudyProtocolRef``, O207
    ``MilestoneProtocolV1Ref``)."""
    got = _R.obj(value, pointer, _REF)
    _R.const(got["schema_uri"], f"{pointer}/schema_uri", schema_uri)
    _R.const(got["kind"], f"{pointer}/kind", kind)
    return {
        "schema_uri": schema_uri,
        "kind": kind,
        "id": _R.text(got["id"], f"{pointer}/id"),
        "version": _R.text(got["version"], f"{pointer}/version"),
        "digest": _digest(got["digest"], f"{pointer}/digest"),
    }


def milestone_ref(value: Any, pointer: str) -> dict[str, str]:
    """An O207 ``MilestoneProtocolV1Ref``."""
    return _pinned_ref(value, pointer, O207, MILESTONE_KIND)


def _study_ref(value: Any, pointer: str) -> dict[str, str]:
    return _pinned_ref(value, pointer, E201, PROTOCOL_KIND)


def artifact_ref(value: Any, pointer: str) -> dict[str, str]:
    """A C202 ``ArtifactRef`` (no declared string maxima)."""
    got = _R.obj(value, pointer, _ARTIFACT)
    out = {name: _open(got[name], f"{pointer}/{name}") for name in _ARTIFACT[:4]}
    out["digest"] = _digest(got["digest"], f"{pointer}/digest")
    return {name: out[name] for name in _ARTIFACT}


def _array(
    value: Any, pointer: str, item: Callable[[Any, str], Any], *, minimum: int, maximum: int | None
) -> list[Any]:
    return _R.array(value, pointer, item, minimum=minimum, maximum=maximum)


def _scope(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _SCOPE)
    out = {
        "task_kind": _open(got["task_kind"], f"{pointer}/task_kind"),
        "family_ids": _array(got["family_ids"], f"{pointer}/family_ids", _open, minimum=1,
                             maximum=None),
        "source_refs": _array(got["source_refs"], f"{pointer}/source_refs", artifact_ref,
                              minimum=0, maximum=None),
        "jurisdictions": _array(got["jurisdictions"], f"{pointer}/jurisdictions", _open,
                                minimum=0, maximum=None),
        "representation_versions": _array(
            got["representation_versions"], f"{pointer}/representation_versions", _open,
            minimum=0, maximum=None,
        ),
        "relation_class": _open(got["relation_class"], f"{pointer}/relation_class"),
        "consequence_class": _open(got["consequence_class"], f"{pointer}/consequence_class"),
        "population_ref": artifact_ref(got["population_ref"], f"{pointer}/population_ref"),
    }  # fmt: skip
    return {name: out[name] for name in _SCOPE}


def _d201_id(value: Any, pointer: str) -> str:
    return _R.text(value, pointer, D201_ID_MAX)


def _id_version(value: Any, pointer: str) -> dict[str, str]:
    """D201 ``TypeRef`` / ``PredicateRef``: ``{id, version}``, each a D201 ``Id``."""
    got = _R.obj(value, pointer, ("id", "version"))
    return {
        "id": _d201_id(got["id"], f"{pointer}/id"),
        "version": _d201_id(got["version"], f"{pointer}/version"),
    }


def _point(value: Any, pointer: str) -> dict[str, Any] | None:
    if value is None:
        return None
    got = _R.obj(value, pointer, ("domain", "literal", "precision", "timezone_basis"))
    basis = got["timezone_basis"]
    return {
        "domain": _R.enum(got["domain"], f"{pointer}/domain", POINT_DOMAINS),
        "literal": _open(got["literal"], f"{pointer}/literal"),
        "precision": _R.enum(got["precision"], f"{pointer}/precision", POINT_PRECISIONS),
        "timezone_basis": None if basis is None else _d201_id(basis, f"{pointer}/timezone_basis"),
    }


def _extent(value: Any, pointer: str) -> dict[str, Any]:
    names = (
        "shape", "lower", "upper", "lower_state", "upper_state", "bounds", "uncertainty_reason",
    )  # fmt: skip
    got = _R.obj(value, pointer, names)
    reason = got["uncertainty_reason"]
    out = {
        "shape": _R.enum(got["shape"], f"{pointer}/shape", EXTENT_SHAPES),
        "lower": _point(got["lower"], f"{pointer}/lower"),
        "upper": _point(got["upper"], f"{pointer}/upper"),
        "lower_state": _R.enum(got["lower_state"], f"{pointer}/lower_state", EXTENT_STATES),
        "upper_state": _R.enum(got["upper_state"], f"{pointer}/upper_state", EXTENT_STATES),
        "bounds": _R.enum(got["bounds"], f"{pointer}/bounds", EXTENT_BOUNDS),
        "uncertainty_reason": None
        if reason is None
        else _d201_id(reason, f"{pointer}/uncertainty_reason"),
    }
    return {name: out[name] for name in names}


def _identity_scope(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _IDENTITY)
    out = {
        "entity_type": _id_version(got["entity_type"], f"{pointer}/entity_type"),
        "identity_criterion": _long(got["identity_criterion"], f"{pointer}/identity_criterion"),
        "temporal_regime": _long(got["temporal_regime"], f"{pointer}/temporal_regime"),
        "valid_scope": _extent(got["valid_scope"], f"{pointer}/valid_scope"),
        "relation": _id_version(got["relation"], f"{pointer}/relation"),
        "population_ids": _array(got["population_ids"], f"{pointer}/population_ids", _long,
                                 minimum=2, maximum=LIST_MAX),
        "identity_claim": _R.const(got["identity_claim"], f"{pointer}/identity_claim",
                                   IDENTITY_CLAIM),
        "forbidden_substitutes": _R.const(
            got["forbidden_substitutes"], f"{pointer}/forbidden_substitutes",
            list(FORBIDDEN_SUBSTITUTES),
        ),
    }  # fmt: skip
    return {name: out[name] for name in _IDENTITY}


def _versioned_refs(value: Any, pointer: str, *, minimum: int) -> list[dict[str, str]]:
    return _array(value, pointer, versioned_ref, minimum=minimum, maximum=LIST_MAX)


def _artifact_refs(value: Any, pointer: str) -> list[dict[str, str]]:
    return _array(value, pointer, artifact_ref, minimum=1, maximum=LIST_MAX)


def _population(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _POPULATION)
    out = {
        "population_id": _long(got["population_id"], f"{pointer}/population_id"),
        "source_ref": versioned_ref(got["source_ref"], f"{pointer}/source_ref"),
        "population_manifest_ref": versioned_ref(
            got["population_manifest_ref"], f"{pointer}/population_manifest_ref"
        ),
        "native_grain": _long(got["native_grain"], f"{pointer}/native_grain"),
        "origin_group": _long(got["origin_group"], f"{pointer}/origin_group"),
        "dependence_group": _long(got["dependence_group"], f"{pointer}/dependence_group"),
        "lineage_evidence_refs": _versioned_refs(
            got["lineage_evidence_refs"], f"{pointer}/lineage_evidence_refs", minimum=1
        ),
        "role": _R.enum(got["role"], f"{pointer}/role", POPULATION_ROLES),
        "relationship_to_other_populations": _R.enum(
            got["relationship_to_other_populations"],
            f"{pointer}/relationship_to_other_populations",
            POPULATION_RELATIONSHIPS,
        ),
    }
    return {name: out[name] for name in _POPULATION}


def _threshold(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _THRESHOLD)
    number = got["value"]
    out = {
        "duty": _R.enum(got["duty"], f"{pointer}/duty", THRESHOLD_DUTIES),
        "metric": _R.enum(got["metric"], f"{pointer}/metric", THRESHOLD_METRICS),
        "unit": _long(got["unit"], f"{pointer}/unit"),
        "direction": _R.enum(got["direction"], f"{pointer}/direction", THRESHOLD_DIRECTIONS),
        # null is an undecided threshold: kept null (a draft), never read as zero or unlimited.
        "value": None if number is None else _number(number, f"{pointer}/value", at_least=0),
        "metric_policy_ref": versioned_ref(
            got["metric_policy_ref"], f"{pointer}/metric_policy_ref"
        ),
        "metric_policy_index": _R.integer(
            got["metric_policy_index"], f"{pointer}/metric_policy_index", 0
        ),
    }
    return {name: out[name] for name in _THRESHOLD}


def _exclusion(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _EXCLUSION)
    return {
        "completed_target_answer_forbidden": _R.const(
            got["completed_target_answer_forbidden"],
            f"{pointer}/completed_target_answer_forbidden",
            True,
        ),
        "applies_to": _R.const(got["applies_to"], f"{pointer}/applies_to",
                               list(EXCLUSION_APPLIES_TO)),
        "exposure_manifest_ref": versioned_ref(
            got["exposure_manifest_ref"], f"{pointer}/exposure_manifest_ref"
        ),
    }  # fmt: skip


def _relation(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _RELATION)

    def pair(member: str) -> dict[str, str]:
        found = _R.obj(got[member], f"{pointer}/{member}", ("id", "version"))
        return {
            "id": _long(found["id"], f"{pointer}/{member}/id"),
            "version": _long(found["version"], f"{pointer}/{member}/version"),
        }

    out = {
        "predicate": pair("predicate"),
        "subject_type": pair("subject_type"),
        "object_type": pair("object_type"),
        "meaning": _long(got["meaning"], f"{pointer}/meaning"),
        "temporal_scope": _long(got["temporal_scope"], f"{pointer}/temporal_scope"),
        "limits": _array(got["limits"], f"{pointer}/limits", _long, minimum=1, maximum=LIST_MAX),
    }
    return {name: out[name] for name in _RELATION}


def _business(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _BUSINESS)
    out: dict[str, Any] = {
        "relation": _relation(got["relation"], f"{pointer}/relation"),
        "study_ref": _study_ref(got["study_ref"], f"{pointer}/study_ref"),
    }
    for member, kind in _BUSINESS_KINDS.items():
        out[member] = versioned_ref(got[member], f"{pointer}/{member}", kind)
    out["profile_refs"] = _artifact_refs(got["profile_refs"], f"{pointer}/profile_refs")
    out["baseline_ref"] = versioned_ref(got["baseline_ref"], f"{pointer}/baseline_ref")
    out["budget_profile_refs"] = _artifact_refs(
        got["budget_profile_refs"], f"{pointer}/budget_profile_refs"
    )
    out["required_cost_stages"] = _R.const(
        got["required_cost_stages"], f"{pointer}/required_cost_stages", list(REQUIRED_COST_STAGES)
    )
    return {name: out[name] for name in _BUSINESS}


def decode_milestone_protocol(value: Any) -> dict[str, Any]:
    """The closed effective ``MilestoneProtocolV1`` (module docstring)."""
    got = _R.obj(value, "", PROTOCOL_MEMBERS)
    previous = got["expected_previous"]
    out: dict[str, Any] = {
        "name": _long(got["name"], "/name"),
        "version": _long(got["version"], "/version"),
        "expected_previous": None if previous is None else milestone_ref(
            previous, "/expected_previous"
        ),
        "scope": _scope(got["scope"], "/scope"),
        "freeze_at": _instant(got["freeze_at"], "/freeze_at"),
        "draft_study_ref": _study_ref(got["draft_study_ref"], "/draft_study_ref"),
        "resolution_study_ref": _study_ref(got["resolution_study_ref"], "/resolution_study_ref"),
    }  # fmt: skip
    for member in (
        "draft_frame_ref",
        "resolution_frame_ref",
        "draft_metric_policy_ref",
        "resolution_metric_policy_ref",
        "draft_truth_rubric_ref",
        "resolution_truth_rubric_ref",
    ):
        out[member] = versioned_ref(got[member], f"/{member}")
    out["supported_source_classes"] = _array(
        got["supported_source_classes"], "/supported_source_classes", _long, minimum=1,
        maximum=LIST_MAX,
    )  # fmt: skip
    out["identity_scope"] = _identity_scope(got["identity_scope"], "/identity_scope")
    out["source_populations"] = _array(
        got["source_populations"], "/source_populations", _population, minimum=2, maximum=LIST_MAX
    )
    out["thresholds"] = _array(
        got["thresholds"], "/thresholds", _threshold, minimum=1, maximum=LIST_MAX
    )
    for member in ("budget_profile_refs", "baseline_task_policy_refs",
                   "system_draft_task_policy_refs"):  # fmt: skip
        out[member] = _artifact_refs(got[member], f"/{member}")
    out["input_exclusion_policy"] = _exclusion(
        got["input_exclusion_policy"], "/input_exclusion_policy"
    )
    out["j01_oracle_ref"] = versioned_ref(got["j01_oracle_ref"], "/j01_oracle_ref")
    out["business_extension_obligation_ref"] = versioned_ref(
        got["business_extension_obligation_ref"], "/business_extension_obligation_ref"
    )
    out["current_dependency_refs"] = _versioned_refs(
        got["current_dependency_refs"], "/current_dependency_refs", minimum=1
    )
    out["business_protocol"] = _business(got["business_protocol"], "/business_protocol")
    return {name: out[name] for name in PROTOCOL_MEMBERS}
