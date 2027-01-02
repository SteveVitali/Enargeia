"""The D202 ``NormalizeRequest`` and ``NormalizeResult``: decoding and what their schema cannot say.

The request embeds the exact C202 ``ExecutionRequest``. Every control identity the two state twice
must agree; neither copy is ever chosen over the other (D202 x_required_semantic_checks/1). D202's
``NormalizeRequest`` root is not in the one schema registry (its members are), so the wrapper is
decoded here as a closed document and each member by the one validator (as ADR-161 did). Its
fingerprint is recomputed under ``normalize-effect/1``, the codec's profile, before any lookup.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from engine.codec import CodecError, encode, owner_digest
from engine.evaluation_design import content_digest, parse_instant
from engine.execution import scoped_ref
from engine.interpreter import value_result_problems
from engine.schemas import C202, D201, D202, InstanceError, SchemaDocument, schema_validator
from engine.semantic_rules import freeze, plain, same

from .records import Doc, NormalizationRefusal, require

FINGERPRINT_PROFILE: Final = "normalize-effect/1"
EXECUTION: Final = "/execution_request"
FIRST_MAPPING: Final = "first_mapping"


_MEMBERS: Final[Mapping[str, tuple[SchemaDocument, str]]] = {  # where D202 takes each from
    "request_fingerprint": (D202, "Digest"),
    "execution_request": (C202, "ExecutionRequest"),
    "base_snapshot": (D201, "KnowledgeVector"),
    "limits": (D202, "ExecutionLimits"),
}
_TEXTS: Final = ("run_id", "job_id", "cancellation_scope_id", "root_budget_id")
_COUNTS: Final[Mapping[str, int]] = {"fence": 1, "cancellation_generation": 0}


def _request_valid(raw: Any) -> bool:
    """Exactly the closed D202 ``NormalizeRequest``, in text a store can keep."""
    names = {"contract_type", "expected_heads", *_MEMBERS, *_TEXTS, *_COUNTS}
    if type(raw) is not dict or raw.keys() != names or raw["contract_type"] != "NormalizeRequest":
        return False
    heads = raw["expected_heads"]
    return (
        all(type(raw[n]) is str and raw[n] for n in _TEXTS)
        and all(type(raw[n]) is int and raw[n] >= low for n, low in _COUNTS.items())
        and type(heads) is list
        and all(_schema_valid(raw[n], *registered) for n, registered in _MEMBERS.items())
        and all(_schema_valid(h, D201, "ExpectedHead") for h in heads)
        and _without_nul(raw)
    )


def _without_nul(value: Any) -> bool:
    """No text of a schema-valid document, member names included, holds a NUL."""
    if type(value) is dict:
        return all(_without_nul(v) for pair in value.items() for v in pair)
    if type(value) is list:
        return all(map(_without_nul, value))
    return type(value) is not str or "\x00" not in value


def _schema_valid(value: Any, document: SchemaDocument, definition: str) -> bool:
    try:
        result = schema_validator().validate(
            value,
            document.uri,
            f"/$defs/{definition}",
            version=document.version,
            digest=document.sha256,
        )
    except InstanceError:
        return False
    return bool(result.valid)


def instant(value: str, pointer: str) -> Any:
    try:
        return parse_instant(value)
    except ValueError:
        raise NormalizationRefusal("invalid", "not_an_instant", pointer) from None


_OFFSET: Final = re.compile(r"T.*(Z|[+-][0-9]{2}:[0-9]{2})", re.ASCII)
_DATE: Final = re.compile(r"[0-9]{4}(-[0-9]{2}){0,2}", re.ASCII)
_EASTERNMOST: Final = "+14:00"


def stated_instant(bound: str) -> Any | None:
    """The instant a clock bound states with its own offset (RFC 3339 allows ``t`` and ``z``);
    ``None`` for a date or a local time, which is no instant."""
    text = bound.upper()
    if _OFFSET.search(text) is None:
        return None
    try:
        return parse_instant(text)
    except ValueError:
        return None


def earliest_instant(bound: str) -> Any | None:
    """The first instant a clock bound can name: the one it states, else the start of its date or
    its local time in the easternmost zone. A bound that is later than some moment read this way
    is later in every zone. ``None``: C201 allows any text there, and this one names no time that
    can be read."""
    text = bound.upper()
    if _DATE.fullmatch(text):
        text = text + "-01" * (2 - text.count("-")) + "T00:00:00"
    if _OFFSET.search(text) is None:
        text += _EASTERNMOST
    return stated_instant(text)


def _distinct(values: Sequence[Any], code: str, pointer: str) -> None:
    require(len(set(values)) == len(values), "invalid", code, pointer)


def decode_request(raw: Any) -> Doc:
    """A private immutable copy of a schema-valid, self-consistent ``NormalizeRequest``."""
    require(_request_valid(raw), "invalid", "request_malformed")
    request = plain(raw)
    execution = request["execution_request"]
    for left, right, code in (
        (request["root_budget_id"], execution["budget_root_id"], "root_budget_differs"),
        (request["cancellation_generation"], execution["current_control_generation"],
         "control_generation_differs"),
    ):  # fmt: skip
        require(left == right, "invalid", code, EXECUTION)
    try:
        # the profile refuses a base vector that is unsorted or names a scope twice
        fingerprint = owner_digest(FINGERPRINT_PROFILE, request).hex
    except (CodecError, ValueError):
        raise NormalizationRefusal("invalid", "request_malformed") from None
    require(request["request_fingerprint"] == fingerprint, "invalid", "fingerprint_differs",
            "/request_fingerprint")  # fmt: skip
    batches, bindings = execution["native_batch_refs"], execution["native_subject_bindings"]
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


def result_digest(result: Any) -> str:
    """The digest a run's exact result is recorded with, over the codec's canonical bytes."""
    return content_digest(result)


def valid_scope(value: Any) -> bool:
    """Whether ``value`` is a C202 ``Scope`` with every member stated."""
    return _schema_valid(value, C202, "Scope")


def check_result(request: Doc, result: Any) -> None:
    """Refuse a result that is not exactly this request's: the last act of a run, and the first
    of serving a recorded one."""
    require(
        _schema_valid(result, D202, "NormalizeResult"), "invalid", "result_malformed", "/result"
    )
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
    """One assertion's identity: run effect, observations, emission rule, ordinal, as the
    execution owner's injective reference (an assertion ID holds 512 octets). A rerun gives the
    same; it never holds an attempt or a clock."""
    named = encode([rule["id"], rule["version"], rule["digest"]]).decode("utf-8")
    witnesses = encode(list(observations)).decode("utf-8")
    return scoped_ref("assertion", effect_key, witnesses, named, str(ordinal))


def version_of(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The D201 ``VersionRef`` of a C201 or C202 artifact reference."""
    digest = ref["digest"]
    return {
        "kind": ref["kind"], "id": ref["id"], "version": ref["version"],
        "digest": digest["hex"] if isinstance(digest, Mapping) else digest,
    }  # fmt: skip
