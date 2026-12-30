"""The D202 ``NormalizeRequest`` and ``NormalizeResult``: decoding and what their schema cannot say.

The request embeds the exact C202 ``ExecutionRequest``. Every control identity the two state twice
must agree; neither copy is ever chosen over the other (D202 x_required_semantic_checks/1). Its
fingerprint is recomputed under ``normalize-effect/1``, the codec's profile, before any lookup.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from engine.codec import CodecError, encode, owner_digest
from engine.evaluation_design import parse_instant
from engine.interpreter import value_result_problems
from engine.native_acceptance import BATCH_OWNER
from engine.schemas import D202, InstanceError, schema_validator
from engine.semantic_rules import freeze, plain, same

from .records import Doc, NormalizationRefusal, require

FINGERPRINT_PROFILE: Final = "normalize-effect/1"
EXECUTION: Final = "/execution_request"
FIRST_MAPPING: Final = "first_mapping"


def _schema_valid(value: Any, definition: str) -> bool:
    try:
        result = schema_validator().validate(
            value, D202.uri, f"/$defs/{definition}", version=D202.version, digest=D202.sha256
        )
    except InstanceError:
        return False
    return bool(result.valid)


def instant(value: str, pointer: str) -> Any:
    try:
        return parse_instant(value)
    except ValueError:
        raise NormalizationRefusal("invalid", "not_an_instant", pointer) from None


def _distinct(values: Sequence[Any], code: str, pointer: str) -> None:
    require(len(set(values)) == len(values), "invalid", code, pointer)


def decode_request(raw: Any) -> Doc:
    """A private immutable copy of a schema-valid, self-consistent ``NormalizeRequest``."""
    require(_schema_valid(raw, "NormalizeRequest"), "invalid", "request_malformed")
    request = plain(raw)
    execution = request["execution_request"]
    for left, right, code in (
        (request["root_budget_id"], execution["budget_root_id"], "root_budget_differs"),
        (request["cancellation_generation"], execution["current_control_generation"],
         "control_generation_differs"),
    ):  # fmt: skip
        require(left == right, "invalid", code, EXECUTION)
    try:
        fingerprint = owner_digest(FINGERPRINT_PROFILE, request).hex
    except (CodecError, ValueError):
        raise NormalizationRefusal("invalid", "request_malformed") from None
    require(request["request_fingerprint"] == fingerprint, "invalid", "fingerprint_differs",
            "/request_fingerprint")  # fmt: skip
    scopes = [cut["scope_id"] for cut in request["base_snapshot"]]
    require(bool(scopes) and scopes == sorted(set(scopes)), "invalid", "noncanonical_order",
            "/base_snapshot")  # fmt: skip
    batches, bindings = execution["native_batch_refs"], execution["native_subject_bindings"]
    for i, ref in enumerate(batches):
        require(ref["contract_owner"] == BATCH_OWNER, "invalid", "batch_owner_differs",
                f"{EXECUTION}/native_batch_refs/{i}")  # fmt: skip
    _distinct([b["id"] for b in batches], "batch_repeated", f"{EXECUTION}/native_batch_refs")
    _distinct(execution["observation_ids"], "observation_repeated", f"{EXECUTION}/observation_ids")
    bound = [b["observation_id"] for b in bindings]
    at = f"{EXECUTION}/native_subject_bindings"
    _distinct(bound, "binding_repeated", at)
    require(set(bound) == set(execution["observation_ids"]), "invalid", "binding_missing", at)
    for i, binding in enumerate(bindings):
        # an entity that happens to share the ID, or a parser's guess, is no native subject
        require(binding["source_subject"]["kind"] == "source_record", "invalid",
                "subject_not_native", f"{at}/{i}/source_subject")  # fmt: skip
    require(execution["mode"] == FIRST_MAPPING, "unavailable", "mode_unavailable",
            f"{EXECUTION}/mode")  # fmt: skip
    # a first mapping replaces nothing, so it expects no canonical head (D-RES01B-3)
    require(not request["expected_heads"], "invalid", "expected_heads_of_first_mapping",
            "/expected_heads")  # fmt: skip
    return freeze(request)  # type: ignore[no-any-return]


def check_result(request: Doc, result: Any) -> None:
    """Refuse a result that is not exactly this request's: the last act of a run, and the first
    of serving a recorded one."""
    require(_schema_valid(result, "NormalizeResult"), "invalid", "result_malformed", "/result")
    execution, batch = request["execution_request"], result["emission_batch"]
    held = {
        "result_fingerprint": result["request_fingerprint"] == request["request_fingerprint"],
        "result_run": result["run_id"] == request["run_id"],
        "result_request": batch["request_id"] == execution["request_id"],
        "result_program": same(batch["program_ref"], execution["program_ref"]),
        "result_activation": same(batch["activation_ref"], execution["activation_ref"]),
        "result_input_count": result["input_count"] == len(execution["observation_ids"]),
        "result_counters": batch["processed_observations"] + batch["withheld_observations"]
        == result["input_count"],
        "result_frame": not (
            batch["complete_in_declared_frame"] and batch["withheld_observations"]
        ),
        "result_values": not any(value_result_problems(v) for v in result["values"]),
    }
    effects = [p["effect_id"] for p in batch["proposals"]]
    held["result_effects"] = len(set(effects)) == len(effects)
    for proposal in batch["proposals"]:
        held["result_lineage"] = held.get("result_lineage", True) and (
            same(proposal["program_ref"], execution["program_ref"])
            and same(proposal["activation_ref"], execution["activation_ref"])
        )
    for code, holds in held.items():
        require(holds, "invalid", code, "/result")


def effect_identity(effect_key: str, observations: Sequence[str], rule: Doc, ordinal: int) -> str:
    """One assertion's identity: run effect, observations, emission rule, ordinal (canonical text,
    so no two tuples share one). A rerun gives the same; it never holds an attempt or a clock."""
    named = [rule["id"], rule["version"], rule["digest"]]
    return "assertion:" + encode([effect_key, list(observations), named, ordinal]).decode("utf-8")


def version_of(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The D201 ``VersionRef`` of a C201 or C202 artifact reference."""
    digest = ref["digest"]
    return {
        "kind": ref["kind"], "id": ref["id"], "version": ref["version"],
        "digest": digest["hex"] if isinstance(digest, Mapping) else digest,
    }  # fmt: skip
