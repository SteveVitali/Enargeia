"""Closed decoders of the E201 ``EvaluationCharter`` and ``EvaluationRunRequest``.

Each decoder takes the original JSON value and returns a plain copy or raises ``RunRefusal``
(``invalid`` at the body pointer: a closed-schema failure is 422, as SP-AUTHOR's). Leaves are read
by the evaluation design's one field reader (``engine.evaluation_design.FIELDS``). Optional
members may be absent but never ``null`` (the contract has no null branch). A ``milestone_role``
and a ``milestone_protocol_ref`` come together or not at all (ADR-246 §2).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final

from engine.evaluation_design import FIELDS, DesignRefusal

from .records import RunRefusal
from .vocabulary import (
    E201,
    ENVIRONMENTS,
    MILESTONE_PROTOCOL_KIND,
    MILESTONE_ROLES,
    O207,
    STUDY_PROTOCOL_KIND,
    TRUTH_BASES,
)

_CHARTER_REQUIRED: Final = (
    "task_kind", "candidate_refs", "baseline_ref", "frame_ref", "split_manifest_ref",
    "metric_policy_ref", "oracle_ref", "reviewer_role", "budget_root_id", "truth_basis",
)  # fmt: skip
_RUN_REQUIRED: Final = (
    "charter_ref", "frame_ref", "split_manifest_ref", "arm_refs", "oracle_ref",
    "artifact_manifest_ref", "environment",
)  # fmt: skip
_OPTIONAL: Final = ("study_protocol_ref", "milestone_protocol_ref", "milestone_role")


def _typed_ref(schema: str, kind: str) -> Callable[[Any, str], dict[str, str]]:
    def read(value: Any, pointer: str) -> dict[str, str]:
        if type(value) is not dict or "version" not in value:
            raise FIELDS.fail(pointer, "type")
        out = FIELDS.ref(value, pointer)
        FIELDS.const(out["schema_uri"], f"{pointer}/schema_uri", schema)
        FIELDS.const(out["kind"], f"{pointer}/kind", kind)
        return out

    return read


_STUDY_REF: Final = _typed_ref(E201, STUDY_PROTOCOL_KIND)
_MILESTONE_REF: Final = _typed_ref(O207, MILESTONE_PROTOCOL_KIND)


def _closed(raw: Any, required: tuple[str, ...]) -> dict[str, Any]:
    if type(raw) is not dict:
        raise FIELDS.fail("", "type")
    for name in raw:
        if type(name) is not str or name not in (*required, *_OPTIONAL):
            raise FIELDS.fail(f"/{name}", "additional_property")
    for name in required:
        if name not in raw:
            raise FIELDS.fail(f"/{name}", "required")
    return raw


def _optional(got: Mapping[str, Any], out: dict[str, Any]) -> None:
    if "study_protocol_ref" in got:
        out["study_protocol_ref"] = _STUDY_REF(got["study_protocol_ref"], "/study_protocol_ref")
    if "milestone_protocol_ref" in got:
        out["milestone_protocol_ref"] = _MILESTONE_REF(
            got["milestone_protocol_ref"], "/milestone_protocol_ref"
        )
    if "milestone_role" in got:
        out["milestone_role"] = FIELDS.enum(
            got["milestone_role"], "/milestone_role", MILESTONE_ROLES
        )
    if ("milestone_role" in out) is not ("milestone_protocol_ref" in out):
        missing = "milestone_role" if "milestone_role" not in out else "milestone_protocol_ref"
        raise FIELDS.fail(f"/{missing}", "milestone_binding_incomplete")


def _decoded(read: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return read()
    except DesignRefusal as refusal:
        raise RunRefusal("invalid", refusal.code, refusal.pointer) from None


def decode_charter(raw: Any) -> dict[str, Any]:
    """The closed E201 ``EvaluationCharter`` (a baseline that is not a candidate, or a repeated
    candidate, is refused here: the charter's own arms are a set with its baseline in it)."""

    def read() -> dict[str, Any]:
        got = _closed(raw, _CHARTER_REQUIRED)
        out: dict[str, Any] = {
            "task_kind": FIELDS.text(got["task_kind"], "/task_kind"),
            "candidate_refs": FIELDS.array(
                got["candidate_refs"], "/candidate_refs", FIELDS.ref, minimum=2
            ),
        }
        for name in (
            "baseline_ref",
            "frame_ref",
            "split_manifest_ref",
            "metric_policy_ref",
            "oracle_ref",
        ):
            out[name] = FIELDS.ref(got[name], f"/{name}")
        out["reviewer_role"] = FIELDS.text(got["reviewer_role"], "/reviewer_role")
        out["budget_root_id"] = FIELDS.text(got["budget_root_id"], "/budget_root_id")
        out["truth_basis"] = FIELDS.enum(got["truth_basis"], "/truth_basis", TRUTH_BASES)
        _optional(got, out)
        keys = [_key(r) for r in out["candidate_refs"]]
        if len(set(keys)) != len(keys):
            raise FIELDS.fail("/candidate_refs", "candidate_duplicated")
        if _key(out["baseline_ref"]) not in keys:
            raise FIELDS.fail("/baseline_ref", "baseline_not_candidate")
        return out

    return _decoded(read)


def decode_run_request(raw: Any) -> dict[str, Any]:
    """The closed E201 ``EvaluationRunRequest`` (at least three arms, none repeated)."""

    def read() -> dict[str, Any]:
        got = _closed(raw, _RUN_REQUIRED)
        out: dict[str, Any] = {}
        for name in ("charter_ref", "frame_ref", "split_manifest_ref"):
            out[name] = FIELDS.ref(got[name], f"/{name}")
        out["arm_refs"] = FIELDS.array(got["arm_refs"], "/arm_refs", FIELDS.ref, minimum=3)
        for name in ("oracle_ref", "artifact_manifest_ref"):
            out[name] = FIELDS.ref(got[name], f"/{name}")
        out["environment"] = FIELDS.enum(got["environment"], "/environment", ENVIRONMENTS)
        _optional(got, out)
        keys = [_key(r) for r in out["arm_refs"]]
        if len(set(keys)) != len(keys):
            raise FIELDS.fail("/arm_refs", "arm_duplicated")
        return out

    return _decoded(read)


def _key(ref: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(str(ref.get(n)) for n in ("schema_uri", "kind", "id", "version", "digest"))


def ref_key(ref: Mapping[str, Any]) -> tuple[str, ...]:
    """An E201 ref's complete identity (all five members; an unversioned ref keeps two empty)."""
    return _key(ref)


def artifact_ref(ref: Mapping[str, Any]) -> dict[str, str]:
    """The C202 ``ArtifactRef`` of an E201 versioned ref (``schema_version`` ``1``: the C202
    shape the fixture bindings use for their E201-recorded inputs, ADR-246 §6)."""
    return {
        "id": str(ref["id"]),
        "version": str(ref["version"]),
        "kind": str(ref["kind"]),
        "schema_version": "1",
        "digest": str(ref["digest"]),
    }
