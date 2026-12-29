"""Closed decoding and identity of the evaluation design bodies.

The E201 contracts are not a registered schema document, so each E201 body this package records
is decoded here by a closed decoder of exactly its pinned members (the tests check every decoder
against the one ``schema_validator()`` over a registry extended with that definition, as ADR-178
§2 and ADR-182 did; the production registry is not extended). A decoder returns a private plain
copy or raises ``DesignRefusal("invalid", <code>, <pointer>)`` at the first offending member. A
NUL or a lone surrogate in any text is refused (the codec cannot hash a lone surrogate and the
durable store cannot hold a NUL). A non-integer number (a threshold, a confidence level) is kept
as the exact decimal it was written as (``exact_number``), never as ``repr(float)``.

Identity is the server's: ``digest_of(kind, id, version, body)`` is the ``logical-artifact/1``
digest of the owner record ``{artifact: {kind, id, version}, schema_uri: E201, document: body}``
and ``ref`` its E201 ``VersionedRef``.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Final, cast

from engine.codec import CodecError, JsonNumber, JsonValue, encode, owner_digest

from .records import DesignRefusal
from .vocabulary import (
    AGGREGATIONS,
    COMBINATIONS,
    CONFIDENCE_METHODS,
    CORRECTION_IDS,
    DIRECTIONS,
    E201,
    FIXED_ERROR_PRIORITY,
    GROUPING_DIMENSIONS,
    LIST_MAX,
    LONG,
    METRICS,
    PARTITIONS,
    QUERY_IDS,
    REASON_REQUIRED,
    RULE_OPERATORS,
    SHORT,
    TRUTH_BASES,
    TRUTH_VERDICTS,
    UNKNOWN_RULE,
    VERDICTS,
)

# Every pattern is applied with ``fullmatch`` (the one validator's ECMA-262 ``pattern`` never
# lets ``$`` match before a trailing newline, ADR-226 §3).
_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_INTEGER_DIGITS: Final = 4300
_VERSIONED: Final = ("schema_uri", "kind", "id", "version", "digest")
_UNVERSIONED: Final = ("schema_uri", "kind", "id")
_ARTIFACT: Final = ("id", "version", "kind", "schema_version", "digest")


def plain(value: Any) -> Any:
    """A private deep copy of a plain JSON value (mappings and sequences become dict/list)."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return value


def freeze(value: Any) -> Any:
    """An immutable view of a plain JSON value."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(freeze(v) for v in value)
    return value


def exact_number(value: Any) -> Decimal | int | None:
    """The exact value of a JSON number: an ``int`` as given, a codec ``JsonNumber`` or a
    ``Decimal`` as written, a binary float as its own exact value; ``None`` for a non-number
    (``bool`` included) or a non-finite value."""
    if type(value) is int:
        return value
    try:
        if type(value) is JsonNumber:
            number = value.as_decimal()
        elif type(value) is Decimal:
            number = value
        elif type(value) is float:
            number = Decimal(value)
        else:
            return None
    except CodecError:
        return None
    return number if number.is_finite() else None


def _hashable(value: Any) -> Any:
    if type(value) is float:
        return Decimal(value)
    if isinstance(value, Mapping):
        return {k: _hashable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_hashable(v) for v in value]
    return value


def digest_of(kind: str, identifier: str, version: str, body: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of one recorded version (module docstring)."""
    record = {
        "artifact": {"kind": kind, "id": identifier, "version": version},
        "schema_uri": E201,
        "document": _hashable(plain(body)),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def ref(kind: str, identifier: str, version: str, digest: str) -> dict[str, str]:
    """The E201 ``VersionedRef`` of a recorded version."""
    return {
        "schema_uri": E201,
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": digest,
    }


def content_digest(value: Any) -> str:
    """The SHA-256 of a derived value's canonical bytes under the sole codec."""
    return hashlib.sha256(encode(_hashable(plain(value)))).hexdigest()


def scoped_id(prefix: str, *parts: str) -> str:
    """An opaque record ID derived from the command identity (never from a name or URL)."""
    return f"{prefix}-{content_digest(['evaluation-design', prefix, *parts])[:24]}"


def same(left: Mapping[str, Any] | None, right: Mapping[str, Any] | None) -> bool:
    """Two E201 refs name the same exact version (all five members equal)."""
    if left is None or right is None:
        return False
    return all(left.get(n) is not None and left.get(n) == right.get(n) for n in _VERSIONED)


class _Reader:
    """The first refusal of a closed decode (``invalid`` at its pointer)."""

    @staticmethod
    def fail(pointer: str, code: str) -> DesignRefusal:
        return DesignRefusal("invalid", code, pointer or "/")

    def obj(self, value: Any, pointer: str, members: tuple[str, ...]) -> dict[str, Any]:
        if type(value) is not dict:
            raise self.fail(pointer, "type")
        for name in value:
            if type(name) is not str or name not in members:
                raise self.fail(f"{pointer}/{name}", "additional_property")
        for name in members:
            if name not in value:
                raise self.fail(f"{pointer}/{name}", "required")
        return value

    def text(self, value: Any, pointer: str, maximum: int | None = SHORT) -> str:
        if type(value) is not str:
            raise self.fail(pointer, "type")
        if not value or (maximum is not None and len(value) > maximum):
            raise self.fail(pointer, "length")
        if "\x00" in value:
            raise self.fail(pointer, "nul_character")
        if any("\ud800" <= c <= "\udfff" for c in value):
            raise self.fail(pointer, "lone_surrogate")
        return value

    def maybe_text(self, value: Any, pointer: str, maximum: int = SHORT) -> str | None:
        return None if value is None else self.text(value, pointer, maximum)

    def enum(self, value: Any, pointer: str, allowed: tuple[str, ...]) -> str:
        if type(value) is not str or value not in allowed:
            raise self.fail(pointer, "enum")
        return value

    def const(self, value: Any, pointer: str, expected: object) -> Any:
        if type(value) is not type(expected) or value != expected:
            raise self.fail(pointer, "const")
        return value

    def boolean(self, value: Any, pointer: str) -> bool:
        if type(value) is not bool:
            raise self.fail(pointer, "type")
        return value

    def integer(self, value: Any, pointer: str, minimum: int) -> int:
        """A JSON Schema ``integer``: an ``int``, or a number whose exact value is integral
        (``120.0`` is the integer 120, as the one validator judges it, ADR-226 §3); kept as
        the ``int``."""
        number = exact_number(value)
        if isinstance(number, Decimal):
            # An integral decimal beyond the interpreter's integer-string limit is no JSON
            # integer the one validator could read either.
            if number != number.to_integral_value() or number.adjusted() >= _INTEGER_DIGITS:
                raise self.fail(pointer, "type")
            number = int(number)
        if number is None:
            raise self.fail(pointer, "type")
        if number < minimum:
            raise self.fail(pointer, "minimum")
        return number

    def array(
        self,
        value: Any,
        pointer: str,
        item: Callable[[Any, str], Any],
        *,
        minimum: int = 0,
        maximum: int | None = None,
    ) -> list[Any]:
        if type(value) is not list:
            raise self.fail(pointer, "type")
        if len(value) < minimum:
            raise self.fail(pointer, "min_items")
        if maximum is not None and len(value) > maximum:
            raise self.fail(pointer, "max_items")
        return [item(member, f"{pointer}/{index}") for index, member in enumerate(value)]

    def ref(self, value: Any, pointer: str) -> dict[str, str]:
        """An E201 ``Ref`` (a ``VersionedRef`` or an ``UnversionedRef``)."""
        if type(value) is not dict:
            raise self.fail(pointer, "type")
        members = _VERSIONED if "version" in value or "digest" in value else _UNVERSIONED
        got = self.obj(value, pointer, members)
        out = {name: self.text(got[name], f"{pointer}/{name}") for name in members}
        if "digest" in out and not _DIGEST.fullmatch(out["digest"]):
            raise self.fail(f"{pointer}/digest", "pattern")
        return out

    def maybe_ref(self, value: Any, pointer: str) -> dict[str, str] | None:
        return None if value is None else self.ref(value, pointer)

    def refs(self, value: Any, pointer: str, maximum: int | None = None) -> list[dict[str, str]]:
        return self.array(value, pointer, self.ref, maximum=maximum)

    def texts(self, value: Any, pointer: str, maximum: int = SHORT) -> list[str]:
        return self.array(value, pointer, lambda v, p: self.text(v, p, maximum), maximum=LIST_MAX)

    def artifact_ref(self, value: Any, pointer: str) -> dict[str, str]:
        """A C202 ``ArtifactRef`` (strings without a length bound)."""
        got = self.obj(value, pointer, _ARTIFACT)
        out = {name: self.text(got[name], f"{pointer}/{name}", None) for name in _ARTIFACT}
        if not _DIGEST.fullmatch(out["digest"]):
            raise self.fail(f"{pointer}/digest", "pattern")
        return out


_R: Final = _Reader()
# The closed-body field reader, public for the other E201 evaluation decoders (the charter and
# run owner reuses it, never a second reader; ADR-246 §2).
FIELDS: Final = _R


def _decode(value: Any, pointer: str, members: tuple[str, ...]) -> dict[str, Any]:
    return _R.obj(value, pointer, members)


# --- the six authored kinds ----------------------------------------------------------------


def _head(got: dict[str, Any], pointer: str) -> dict[str, Any]:
    return {
        "name": _R.text(got["name"], f"{pointer}/name"),
        "version": _R.text(got["version"], f"{pointer}/version"),
        "expected_previous": _R.maybe_ref(got["expected_previous"], f"{pointer}/expected_previous"),
    }


_OPPORTUNITY: Final = (
    "opportunity_id",
    "source_refs",
    "family_id",
    "jurisdiction",
    "time_window",
    "entity_cluster",
    "document_family",
    "task_kind",
    "evidence_refs",
)


def _opportunity(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, _OPPORTUNITY)
    return {
        "opportunity_id": _R.text(got["opportunity_id"], f"{pointer}/opportunity_id"),
        "source_refs": _R.refs(got["source_refs"], f"{pointer}/source_refs", LIST_MAX),
        "family_id": _R.text(got["family_id"], f"{pointer}/family_id"),
        "jurisdiction": _R.text(got["jurisdiction"], f"{pointer}/jurisdiction"),
        "time_window": _R.text(got["time_window"], f"{pointer}/time_window"),
        "entity_cluster": _R.maybe_text(got["entity_cluster"], f"{pointer}/entity_cluster"),
        "document_family": _R.maybe_text(got["document_family"], f"{pointer}/document_family"),
        "task_kind": _R.text(got["task_kind"], f"{pointer}/task_kind"),
        "evidence_refs": _R.refs(got["evidence_refs"], f"{pointer}/evidence_refs", LIST_MAX),
    }


def decode_manifest(value: Any, pointer: str = "") -> dict[str, Any]:
    names = (
        "name",
        "version",
        "expected_previous",
        "opportunities",
        "frame_complete",
        "omitted_opportunity_refs",
    )
    got = _decode(value, pointer, names)
    return _head(got, pointer) | {
        "opportunities": _R.array(
            got["opportunities"], f"{pointer}/opportunities", _opportunity, maximum=LIST_MAX
        ),
        "frame_complete": _R.boolean(got["frame_complete"], f"{pointer}/frame_complete"),
        "omitted_opportunity_refs": _R.refs(
            got["omitted_opportunity_refs"], f"{pointer}/omitted_opportunity_refs", LIST_MAX
        ),
    }


def _dimension_value(value: Any, pointer: str) -> dict[str, str]:
    got = _decode(value, pointer, ("dimension", "value"))
    return {
        "dimension": _R.text(got["dimension"], f"{pointer}/dimension"),
        "value": _R.text(got["value"], f"{pointer}/value"),
    }


def _cell(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, ("cell_id", "dimension_values", "minimum_count", "required"))
    return {
        "cell_id": _R.text(got["cell_id"], f"{pointer}/cell_id"),
        "dimension_values": _R.array(
            got["dimension_values"],
            f"{pointer}/dimension_values",
            _dimension_value,
            maximum=LIST_MAX,
        ),
        "minimum_count": _R.integer(got["minimum_count"], f"{pointer}/minimum_count", 0),
        "required": _R.boolean(got["required"], f"{pointer}/required"),
    }


def decode_strata(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, ("name", "version", "expected_previous", "dimensions", "cells"))
    return _head(got, pointer) | {
        "dimensions": _R.texts(got["dimensions"], f"{pointer}/dimensions"),
        "cells": _R.array(got["cells"], f"{pointer}/cells", _cell, maximum=LIST_MAX),
    }


def _rule(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, ("field", "operator", "values", "reason"))
    return {
        "field": _R.text(got["field"], f"{pointer}/field"),
        "operator": _R.enum(got["operator"], f"{pointer}/operator", RULE_OPERATORS),
        "values": _R.texts(got["values"], f"{pointer}/values"),
        "reason": _R.text(got["reason"], f"{pointer}/reason", LONG),
    }


def decode_rules(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, ("name", "version", "expected_previous", "rules", "combination"))
    return _head(got, pointer) | {
        "rules": _R.array(got["rules"], f"{pointer}/rules", _rule, maximum=LIST_MAX),
        "combination": _R.enum(got["combination"], f"{pointer}/combination", COMBINATIONS),
    }


def _per_stratum(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, ("stratum_id", "minimum_count", "on_shortfall"))
    return {
        "stratum_id": _R.text(got["stratum_id"], f"{pointer}/stratum_id"),
        "minimum_count": _R.integer(got["minimum_count"], f"{pointer}/minimum_count", 0),
        "on_shortfall": _R.const(got["on_shortfall"], f"{pointer}/on_shortfall", "inconclusive"),
    }


def decode_minimum_sample(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, ("name", "version", "expected_previous", "per_stratum"))
    return _head(got, pointer) | {
        "per_stratum": _R.array(
            got["per_stratum"], f"{pointer}/per_stratum", _per_stratum, maximum=LIST_MAX
        ),
    }


def _level(value: Any, pointer: str) -> Decimal | int:
    number = exact_number(value)
    if number is None:
        raise _R.fail(pointer, "type")
    if not 0 < number < 1:
        raise _R.fail(pointer, "exclusive_range")
    return number


def decode_confidence(value: Any, pointer: str = "") -> dict[str, Any]:
    names = (
        "name",
        "version",
        "expected_previous",
        "method",
        "confidence_level",
        "grouping_dimensions",
        "resamples",
        "seed",
        "limitations",
    )
    got = _decode(value, pointer, names)
    resamples = got["resamples"]
    if resamples is not None:
        resamples = _R.integer(resamples, f"{pointer}/resamples", 1)
    return _head(got, pointer) | {
        "method": _R.enum(got["method"], f"{pointer}/method", CONFIDENCE_METHODS),
        "confidence_level": _level(got["confidence_level"], f"{pointer}/confidence_level"),
        "grouping_dimensions": _R.texts(
            got["grouping_dimensions"], f"{pointer}/grouping_dimensions"
        ),
        "resamples": resamples,
        "seed": _R.maybe_text(got["seed"], f"{pointer}/seed"),
        "limitations": _R.texts(got["limitations"], f"{pointer}/limitations", LONG),
    }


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


def _c202_scope(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, _SCOPE)

    def unbounded(v: Any, p: str) -> str:
        return _R.text(v, p, None)

    return {
        "task_kind": unbounded(got["task_kind"], f"{pointer}/task_kind"),
        "family_ids": _R.array(got["family_ids"], f"{pointer}/family_ids", unbounded, minimum=1),
        "source_refs": _R.array(got["source_refs"], f"{pointer}/source_refs", _R.artifact_ref),
        "jurisdictions": _R.array(got["jurisdictions"], f"{pointer}/jurisdictions", unbounded),
        "representation_versions": _R.array(
            got["representation_versions"], f"{pointer}/representation_versions", unbounded
        ),
        "relation_class": unbounded(got["relation_class"], f"{pointer}/relation_class"),
        "consequence_class": unbounded(got["consequence_class"], f"{pointer}/consequence_class"),
        "population_ref": _R.artifact_ref(got["population_ref"], f"{pointer}/population_ref"),
    }


def decode_promotion(value: Any, pointer: str = "") -> dict[str, Any]:
    names = (
        "name",
        "version",
        "expected_previous",
        "required_metric_ids",
        "required_strata_ids",
        "all_thresholds_required",
        "unknown_fails_claim",
        "independent_truth_required",
        "max_scope",
        "expires_after_seconds",
    )
    got = _decode(value, pointer, names)
    expires = got["expires_after_seconds"]
    if expires is not None:
        expires = _R.integer(expires, f"{pointer}/expires_after_seconds", 1)
    return _head(got, pointer) | {
        "required_metric_ids": _R.texts(
            got["required_metric_ids"], f"{pointer}/required_metric_ids"
        ),
        "required_strata_ids": _R.texts(
            got["required_strata_ids"], f"{pointer}/required_strata_ids"
        ),
        **{
            name: _R.const(got[name], f"{pointer}/{name}", True)
            for name in (
                "all_thresholds_required",
                "unknown_fails_claim",
                "independent_truth_required",
            )
        },
        "max_scope": _c202_scope(got["max_scope"], f"{pointer}/max_scope"),
        "expires_after_seconds": expires,
    }


# --- the five operation-owned kinds ---------------------------------------------------------

_FRAME: Final = (
    "target_definition",
    "opportunity_manifest_ref",
    "strata_policy_ref",
    "split_policy_ref",
    "sampling_seed",
    "inclusion_rules_ref",
    "exclusion_rules_ref",
    "query_ids",
    "correction_ids",
    "contamination_check_ref",
)
FRAME_REFS: Final = (
    "opportunity_manifest_ref",
    "strata_policy_ref",
    "split_policy_ref",
    "inclusion_rules_ref",
    "exclusion_rules_ref",
    "contamination_check_ref",
)


def decode_frame(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, _FRAME)
    out: dict[str, Any] = {
        "target_definition": _R.text(
            got["target_definition"], f"{pointer}/target_definition", LONG
        ),
        "sampling_seed": _R.text(got["sampling_seed"], f"{pointer}/sampling_seed"),
        "query_ids": _R.array(
            got["query_ids"], f"{pointer}/query_ids", lambda v, p: _R.enum(v, p, QUERY_IDS)
        ),
        "correction_ids": _R.array(
            got["correction_ids"],
            f"{pointer}/correction_ids",
            lambda v, p: _R.enum(v, p, CORRECTION_IDS),
        ),
    }
    for name in FRAME_REFS:
        out[name] = _R.ref(got[name], f"{pointer}/{name}")
    return {name: out[name] for name in _FRAME}


_LABEL: Final = (
    "opportunity_ref",
    "rubric_ref",
    "claim_ref",
    "verdict",
    "truth_basis",
    "evidence_refs",
    "contrary_refs",
    "supersedes_ref",
    "reviewer_authority_ref",
    "active_seconds",
    "original_truth_verdict",
    "uncertainty_reason",
)


def decode_label(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, _LABEL)
    truth = _R.enum(
        got["original_truth_verdict"], f"{pointer}/original_truth_verdict", TRUTH_VERDICTS
    )
    reason = _R.maybe_text(got["uncertainty_reason"], f"{pointer}/uncertainty_reason", LONG)
    if truth in REASON_REQUIRED and reason is None:
        raise _R.fail(f"{pointer}/uncertainty_reason", "type")
    out = {
        "opportunity_ref": _R.ref(got["opportunity_ref"], f"{pointer}/opportunity_ref"),
        "rubric_ref": _R.ref(got["rubric_ref"], f"{pointer}/rubric_ref"),
        "claim_ref": _R.ref(got["claim_ref"], f"{pointer}/claim_ref"),
        "verdict": _R.enum(got["verdict"], f"{pointer}/verdict", VERDICTS),
        "truth_basis": _R.enum(got["truth_basis"], f"{pointer}/truth_basis", TRUTH_BASES),
        "evidence_refs": _R.refs(got["evidence_refs"], f"{pointer}/evidence_refs"),
        "contrary_refs": _R.refs(got["contrary_refs"], f"{pointer}/contrary_refs"),
        "supersedes_ref": _R.maybe_ref(got["supersedes_ref"], f"{pointer}/supersedes_ref"),
        "reviewer_authority_ref": _R.ref(
            got["reviewer_authority_ref"], f"{pointer}/reviewer_authority_ref"
        ),
        "active_seconds": _R.integer(got["active_seconds"], f"{pointer}/active_seconds", 0),
        "original_truth_verdict": truth,
        "uncertainty_reason": reason,
    }
    return {name: out[name] for name in _LABEL}


_METRIC: Final = (
    "metric",
    "numerator_definition",
    "denominator_definition",
    "unit",
    "aggregation",
    "direction",
    "threshold",
    "unknown_rule",
    "stratum_refs",
)


def _threshold(value: Any, pointer: str) -> Decimal | int | None:
    if value is None:
        return None
    number = exact_number(value)
    if number is None:
        raise _R.fail(pointer, "type")
    return number


def _metric(value: Any, pointer: str) -> dict[str, Any]:
    got = _decode(value, pointer, _METRIC)
    out = {
        "metric": _R.enum(got["metric"], f"{pointer}/metric", METRICS),
        "numerator_definition": _R.text(
            got["numerator_definition"], f"{pointer}/numerator_definition", LONG
        ),
        "denominator_definition": _R.text(
            got["denominator_definition"], f"{pointer}/denominator_definition", LONG
        ),
        "unit": _R.text(got["unit"], f"{pointer}/unit"),
        "aggregation": _R.enum(got["aggregation"], f"{pointer}/aggregation", AGGREGATIONS),
        "direction": _R.enum(got["direction"], f"{pointer}/direction", DIRECTIONS),
        "threshold": _threshold(got["threshold"], f"{pointer}/threshold"),
        "unknown_rule": _R.const(got["unknown_rule"], f"{pointer}/unknown_rule", UNKNOWN_RULE),
        "stratum_refs": _R.refs(got["stratum_refs"], f"{pointer}/stratum_refs"),
    }
    return {name: out[name] for name in _METRIC}


METRIC_POLICY_REFS: Final = (
    "minimum_sample_policy_ref",
    "confidence_method_ref",
    "promotion_predicate_ref",
)


def decode_metric_policy(value: Any, pointer: str = "") -> dict[str, Any]:
    names = ("version", "metrics", *METRIC_POLICY_REFS, "fixed_error_priority", "author_can_lock")
    got = _decode(value, pointer, names)
    out: dict[str, Any] = {
        "version": _R.text(got["version"], f"{pointer}/version"),
        "metrics": _R.array(got["metrics"], f"{pointer}/metrics", _metric, minimum=1),
    }
    for name in METRIC_POLICY_REFS:
        out[name] = _R.ref(got[name], f"{pointer}/{name}")
    out["fixed_error_priority"] = _R.const(
        got["fixed_error_priority"], f"{pointer}/fixed_error_priority", FIXED_ERROR_PRIORITY
    )
    out["author_can_lock"] = _R.const(got["author_can_lock"], f"{pointer}/author_can_lock", False)
    return {name: out[name] for name in names}


def _assignment(value: Any, pointer: str) -> dict[str, str]:
    got = _decode(value, pointer, ("opportunity_id", "partition", "group_key"))
    return {
        "opportunity_id": _R.text(got["opportunity_id"], f"{pointer}/opportunity_id"),
        "partition": _R.enum(got["partition"], f"{pointer}/partition", PARTITIONS),
        "group_key": _R.text(got["group_key"], f"{pointer}/group_key"),
    }


def decode_split_policy(value: Any, pointer: str = "") -> dict[str, Any]:
    names = (
        "version",
        "grouping_dimensions",
        "must_be_disjoint",
        "freeze_before_candidate_run",
        "assignments",
    )
    got = _decode(value, pointer, names)
    return {
        "version": _R.text(got["version"], f"{pointer}/version"),
        "grouping_dimensions": _R.array(
            got["grouping_dimensions"],
            f"{pointer}/grouping_dimensions",
            lambda v, p: _R.enum(v, p, GROUPING_DIMENSIONS),
            minimum=1,
        ),
        "must_be_disjoint": _R.const(got["must_be_disjoint"], f"{pointer}/must_be_disjoint", True),
        "freeze_before_candidate_run": _R.const(
            got["freeze_before_candidate_run"], f"{pointer}/freeze_before_candidate_run", True
        ),
        "assignments": _R.array(
            got["assignments"], f"{pointer}/assignments", _assignment, maximum=LIST_MAX
        ),
    }


_RUBRIC: Final = (
    "version",
    "task_kind",
    "claim_type",
    "definition",
    "permitted_truth_bases",
    "support_rules",
    "contrary_rules",
    "unknown_rules",
    "positive_example_refs",
    "negative_example_refs",
    "required_independent_roles",
    "correction_invalidation_scope_ref",
)


def decode_rubric(value: Any, pointer: str = "") -> dict[str, Any]:
    got = _decode(value, pointer, _RUBRIC)

    def rules(name: str) -> list[str]:
        return _R.array(got[name], f"{pointer}/{name}", lambda v, p: _R.text(v, p, LONG))

    out = {
        "version": _R.text(got["version"], f"{pointer}/version"),
        "task_kind": _R.text(got["task_kind"], f"{pointer}/task_kind"),
        "claim_type": _R.text(got["claim_type"], f"{pointer}/claim_type"),
        "definition": _R.text(got["definition"], f"{pointer}/definition", LONG),
        "permitted_truth_bases": _R.array(
            got["permitted_truth_bases"],
            f"{pointer}/permitted_truth_bases",
            lambda v, p: _R.enum(v, p, TRUTH_BASES),
        ),
        "support_rules": rules("support_rules"),
        "contrary_rules": rules("contrary_rules"),
        "unknown_rules": rules("unknown_rules"),
        "positive_example_refs": _R.refs(
            got["positive_example_refs"], f"{pointer}/positive_example_refs"
        ),
        "negative_example_refs": _R.refs(
            got["negative_example_refs"], f"{pointer}/negative_example_refs"
        ),
        "required_independent_roles": _R.array(
            got["required_independent_roles"],
            f"{pointer}/required_independent_roles",
            lambda v, p: _R.text(v, p),
        ),
        "correction_invalidation_scope_ref": _R.ref(
            got["correction_invalidation_scope_ref"], f"{pointer}/correction_invalidation_scope_ref"
        ),
    }
    return {name: out[name] for name in _RUBRIC}


AUTHORED_DECODERS: Final = MappingProxyType(
    {
        "EvaluationOpportunityManifest": decode_manifest,
        "StrataPolicy": decode_strata,
        "EvaluationRuleSet": decode_rules,
        "MinimumSamplePolicy": decode_minimum_sample,
        "ConfidenceMethod": decode_confidence,
        "PromotionPredicate": decode_promotion,
    }
)
OWNED_DECODERS: Final = MappingProxyType(
    {
        "FrameDraft": decode_frame,
        "LabelDecision": decode_label,
        "EvaluationMetricPolicy": decode_metric_policy,
        "EvaluationSplitPolicy": decode_split_policy,
        "EvaluationRubric": decode_rubric,
    }
)
