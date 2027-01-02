"""The C201, F2 and E201 documents of native acceptance, built from recorded state or decoded
closed (C201 R2; F2 §§4-5).

* Native cells, ``NativeObservationV2`` and its key status: every projected field kept as the
  source stated it (literal, type and state; a JSON number as its exact canonical text, since the
  strict parser keeps no lexical form), a nested value never coerced into a primitive, the key a
  lossless ordered tuple, duplicates kept and conflicts marked, never last-row-wins.
* ``NativeIntakeAdapterRecord`` of a new capture (no legacy input, no canonical authority).
* The parse manifest of one intake (``NativeIntakeExtraction``) and its C201 ``Ref``.
* ``CoverageAssessment``: independent transport, declared-frame, snapshot, population,
  comparison, absence and history verdicts of one run, each with its scope, denominator and
  evidence (an unknown denominator stays unknown).
* The F2 ``AcceptanceDecision`` and the ``NativeAcceptedBatchV2`` body.
* Closed decoders of the E201 ``NativeAcceptanceRequest``'s ``NativeAcceptancePolicyBinding``
  and of the E201 ``RebaselineDraft`` (field pointers for every problem).

``NativeObservationV2`` and ``NativeAcceptedBatchV2`` are validated by the one schema validator;
the other C201, F2 and E201 definitions are not in the production registry, so they are built
or decoded closed here and checked against the one validator over an extended registry in tests
(D-DISC03C-2).
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final, cast

from engine.codec import JsonNumber, JsonValue, encode, escape
from engine.schemas import C201, InstanceError, schema_validator

from .vocabulary import (
    ADAPTER_VERSION,
    BATCH_KIND,
    C201_SCHEMA,
    DECISION_KIND,
    EVALUATION_OWNER,
    EXTRACTION_KIND,
    OBSERVATION_KIND,
    PRODUCER,
)

# The claims an acceptance decision allows or blocks (F2 §5): what a consumer may state.
CLAIMS: Final = (
    "positive_observation",
    "comparable_frame",
    "not_observed_in_declared_view_only",
    "not_seen_during_sweep_only",
    "complete_absence",
    "real_world_cessation",
    "historical_completeness",
)
BINDING_MEMBERS: Final = ("batch_id", "acceptance_decision_ref", "policy_binding", "captured_at")
REBASELINE_MEMBERS: Final = (
    "name",
    "version",
    "expected_previous",
    "stream_ref",
    "previous_checkpoint_ref",
    "new_frame",
    "reason",
    "reconciliation_keys",
    "expected_missingness",
    "source_change_evidence",
    "max_partitions",
    "max_bytes",
)
FRAME_MEMBERS: Final = (
    "id",
    "kind",
    "selection_ref",
    "required_partition_ids",
    "optional_partition_ids",
    "expected_count",
    "count_basis_refs",
    "source_snapshot_token_ref",
    "observation_start",
    "observation_end",
)
FRAME_KINDS: Final = (
    "full_snapshot",
    "bounded_query",
    "sample",
    "mutable_sweep",
    "delta_interval",
    "document_page_set",
    "metadata_enumeration",
)
MISSINGNESS: Final = ("unknown", "documented_complete_frame", "partial")
# The C201 ``Digest.subject`` and ``EvidenceRef.kind`` values (closed decoding of a ``Frame``).
DIGEST_SUBJECTS: Final = (
    "original_bytes",
    "selected_projection",
    "extraction",
    "manifest",
    "schema",
    "contract",
    "safe_request_fingerprint",
)
EVIDENCE_KINDS: Final = (
    "policy_evidence",
    "metadata_observation",
    "source_observation",
    "evidence_object",
    "review_decision",
    "capability_observation",
)
MAX_FRAME_ITEMS: Final = 1000
_HEX: Final = frozenset("0123456789abcdef")
Problem = tuple[str, str]  # (JSON pointer, code)


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def content_digest(value: Any) -> str:
    """SHA-256 of a plain JSON value's canonical bytes under the one codec (the digest of a
    record this owner builds and names by a C201 ``Ref``)."""
    return hashlib.sha256(encode(cast(JsonValue, value))).hexdigest()


def c201_ref(
    kind: str, identifier: str, version: str, hex_digest: str, subject: str
) -> dict[str, Any]:
    """A C201 ``Ref`` (kind, id, version and a typed SHA-256 digest)."""
    return {
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": {"algorithm": "sha256", "hex": hex_digest, "subject": subject},
    }


def evidence_ref(evidence_id: str) -> dict[str, Any]:
    return {"kind": "evidence_object", "id": evidence_id, "locator_id": None}


def version_ref(document: Mapping[str, Any]) -> dict[str, str]:
    """The F2 ``VersionRef`` of a C201 ``Ref`` document."""
    return {"id": str(document["id"]), "version": str(document["version"])}


# --- native cells and observations ---------------------------------------------------------


def _cell(
    state: str,
    native_type: str,
    value: Any,
    parse: str,
    reason: str | None,
    policy: Mapping[str, str],
) -> dict[str, Any]:
    return {
        "state": state,
        "native_type": native_type,
        "native_value": value,
        "parse_state": parse,
        "representation_value": value,
        "precision": None,
        "timezone": None,
        "reason": reason,
        "policy_ref": dict(policy),
    }


_ABSENT: Final = object()


def cell(value: object, policy: Mapping[str, str]) -> dict[str, Any]:
    """The F2 ``NativeCell`` of one projected field as the strict parser returned it
    (``_ABSENT``: the row has no such member)."""
    if value is _ABSENT:
        return _cell(
            "source_omitted", "absent", None, "not_applicable", "absent from the source row", policy
        )
    if value is None:
        return _cell("explicit_null", "null", None, "not_applicable", None, policy)
    if type(value) is bool:
        return _cell("present", "boolean", value, "unparsed", "literal only", policy)
    if type(value) is str:
        if value == "":
            return _cell("empty_string", "string", "", "not_applicable", None, policy)
        return _cell(
            "present",
            "string",
            value,
            "unparsed",
            "literal only; no canonical meaning asserted",
            policy,
        )
    if type(value) is JsonNumber:
        text = encode(value).decode()
        integral = value.digits == "" or value.exponent >= len(value.digits) - 1
        return _cell(
            "present",
            "integer" if integral else "number",
            text,
            "unparsed",
            "exact canonical number text; the strict parser keeps no lexical form",
            policy,
        )
    # An object or array is no native primitive of a row projection: never coerced.
    return _cell(
        "unavailable",
        "absent",
        None,
        "not_applicable",
        "a nested value is not a native primitive of the projection",
        policy,
    )


def row_cells(row: Mapping[str, object], fields: Mapping[str, Mapping[str, str]]) -> dict[str, Any]:
    """Every projected field of ``row`` as a native cell (members outside the projection are
    withheld by it, never recorded)."""
    return {name: cell(row.get(name, _ABSENT), policy) for name, policy in fields.items()}


def key_values(
    cells: Mapping[str, Mapping[str, Any]], key_fields: Sequence[str]
) -> list[str] | None:
    """The lossless ordered native key tuple (``None``: a key field is absent, null, empty, nested
    or not projected; the key is then missing, never coerced)."""
    found: list[str] = []
    for name in key_fields:
        value = cells.get(name)
        if value is None or value["state"] != "present" or type(value["native_value"]) is not str:
            return None
        found.append(value["native_value"])
    return found


def key_statuses(
    keys: Sequence[list[str] | None], fields: Sequence[Mapping[str, Any]], documented: bool
) -> list[str]:
    """Each observation's C201 key status within its frame: a missing key is ``missing``; a key
    seen once is a candidate (or documented) key; a key seen more than once is
    ``duplicate_identical`` when every such row has identical cells, else ``conflicting`` (no
    last-row-wins: each row stays an observation)."""
    groups: dict[tuple[str, ...], list[int]] = {}
    for index, key in enumerate(keys):
        if key is not None:
            groups.setdefault(tuple(key), []).append(index)
    statuses: list[str] = []
    for key in keys:
        if key is None:
            statuses.append("missing")
            continue
        members = groups[tuple(key)]
        if len(members) == 1:
            statuses.append("documented_key" if documented else "candidate_unique_in_frame")
        elif all(fields[m] == fields[members[0]] for m in members):
            statuses.append("duplicate_identical")
        else:
            statuses.append("conflicting")
    return statuses


def observation(
    *,
    observation_id: str,
    run_id: str,
    evidence_id: str,
    row_locator: str,
    resource: Mapping[str, str],
    stream: Mapping[str, Any],
    key_fields: Sequence[str],
    key: list[str] | None,
    key_status: str,
    cells: Mapping[str, Any],
    profile: Mapping[str, Any],
    binding: Mapping[str, Any],
    extraction_ref: Mapping[str, Any],
    captured_at: datetime,
    interpreted_at: datetime,
    origin_id: str,
    supersedes: str | None,
    anomalies: Sequence[str],
) -> dict[str, Any]:
    """One C201 ``NativeObservationV2`` (native preservation only: no canonical semantics)."""
    instant = wire_time(captured_at)
    return {
        "kind": OBSERVATION_KIND,
        "id": observation_id,
        "run_id": run_id,
        "evidence_object_ref": evidence_id,
        "row_locator": row_locator,
        "resource_ref": dict(resource),
        "resource_epoch": str(stream["source_epoch"]),
        "namespace": str(stream["native_namespace"]),
        "native_key_fields": list(key_fields),
        "native_key_values": list(key or []),
        "key_status": key_status,
        "grain": str(profile["native_grain_statement"]),
        "fields": copy.deepcopy(dict(cells)),
        "profile_ref": version_ref(stream["ref"]),
        "parser_ref": version_ref(profile["parser_ref"]),
        "projection_ref": version_ref(profile["projection_ref"]),
        "observation_clock": {
            "native_value": None,
            "lower": instant,
            "upper": instant,
            "precision": "instant",
            "timezone": "UTC",
            "role": "actual_capture_interval",
            "evidence_refs": [evidence_id],
            "unknown_reason": None,
        },
        "source_clocks": [],
        "anomaly_refs": list(anomalies),
        "policy_binding": copy.deepcopy(dict(binding)),
        "native_preservation_profile_ref": copy.deepcopy(dict(profile["ref"])),
        "native_preservation_hash": {
            "algorithm": "sha256",
            "hex": content_digest(dict(cells)),
            "subject": "selected_projection",
        },
        "origin_observation_id": origin_id,
        "supersedes_native_observation_id": supersedes,
        "extraction_ref": copy.deepcopy(dict(extraction_ref)),
        "interpretation_created_at": wire_time(interpreted_at),
        "canonical_semantics_status": "not_asserted_by_native_layer",
    }


def adapter_record(
    *,
    adapter_id: str,
    observation_body: Mapping[str, Any],
    evaluation_id: str,
    created_at: datetime,
) -> dict[str, Any]:
    """The C201 ``NativeIntakeAdapterRecord`` of a new capture: no legacy input, every preserved
    field named, the current extract evaluation, no canonical authority."""
    return {
        "id": adapter_id,
        "adapter_version": ADAPTER_VERSION,
        "source_kind": "new_capture",
        "legacy_native_observation_id": None,
        "target_native_observation_id": str(observation_body["id"]),
        "origin_observation_id": str(observation_body["origin_observation_id"]),
        "native_preservation_profile_ref": copy.deepcopy(
            dict(observation_body["native_preservation_profile_ref"])
        ),
        "preserved_field_names": sorted(observation_body["fields"]),
        "legacy_semantic_mapping_ref": None,
        "legacy_semantic_mapping_disposition": "not_applicable_new_capture",
        "current_policy_evaluation": {
            "contract_owner": EVALUATION_OWNER,
            "id": evaluation_id,
            "evidence_locator": f"f1-use-evaluation:{evaluation_id}",
        },
        "created_at": wire_time(created_at),
        "changes_canonical_authority": False,
    }


def extraction_record(
    *,
    extraction_id: str,
    run_ref: tuple[str, str, str],
    evidence_ids: Sequence[str],
    profile_ref: Mapping[str, Any],
    evaluation_id: str,
    observation_ids: Sequence[str],
    supersedes: str | None,
    created_at: datetime,
) -> dict[str, Any]:
    """The parse manifest of one native intake, sealed with its own C201 ``Ref`` (``ref``: the
    logical digest of the record without it, subject ``extraction``)."""
    body = {
        "kind": EXTRACTION_KIND,
        "id": extraction_id,
        "version": "1",
        "run_ref": {"id": run_ref[0], "version": run_ref[1], "digest": run_ref[2]},
        "evidence_ids": list(evidence_ids),
        "native_preservation_profile_ref": copy.deepcopy(dict(profile_ref)),
        "extract_evaluation_id": evaluation_id,
        "observation_ids": list(observation_ids),
        "supersedes_extraction_id": supersedes,
        "producer_id": PRODUCER,
        "created_at": wire_time(created_at),
    }
    return body | {
        "ref": c201_ref(EXTRACTION_KIND, extraction_id, "1", content_digest(body), "extraction")
    }


# --- coverage ------------------------------------------------------------------------------


def verdict(
    status: str,
    scope: Mapping[str, Any],
    numerator: int | None,
    denominator: int | None,
    basis: str,
    reason: str,
    evidence: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    return {
        "status": status,
        "scope_ref": copy.deepcopy(dict(scope)),
        "numerator": numerator,
        "denominator": denominator,
        "denominator_basis": basis,
        "reason": reason,
        "evidence_refs": copy.deepcopy([dict(e) for e in evidence]),
        "assessor_id": PRODUCER,
    }


def _clock(moment: datetime, evidence: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "literal": wire_time(moment),
        "role": "observed",
        "precision": "fractional_second",
        "timezone": "UTC",
        "basis": "system_observation",
        "evidence_refs": copy.deepcopy([dict(e) for e in evidence]),
    }


def _history(
    scope: Mapping[str, Any],
    mode: str,
    bounds: tuple[datetime, datetime] | None,
    replay: str,
    evidence: Sequence[Mapping[str, Any]],
    limitation: str,
) -> dict[str, Any]:
    return {
        "scope_ref": copy.deepcopy(dict(scope)),
        "mode": mode,
        "earliest_bound": None if bounds is None else _clock(bounds[0], evidence),
        "latest_bound": None if bounds is None else _clock(bounds[1], evidence),
        "continuity": "discrete_observations" if bounds is not None else "unknown",
        "replay_level": replay,
        "evidence_refs": copy.deepcopy([dict(e) for e in evidence]),
        "unknown_owner_id": None if bounds is not None else PRODUCER,
        "limitation": limitation,
    }


def frame_kind(consistency: str) -> str:
    """The C201 ``Frame.kind`` of a refresh run's frozen frame: a whole declared universe is a
    full snapshot only when its consistency is proven; anything else is a mutable sweep."""
    return (
        "full_snapshot"
        if consistency in ("immutable_object", "source_snapshot_proven")
        else "mutable_sweep"
    )


def comparison_class(complete: bool, provable: bool, widened: bool, conflicting: bool) -> str:
    """The comparison eligibility of a run: ``comparable_frame`` only for a complete, provably
    consistent, unwidened frame with no conflicting key; a complete frame otherwise supports
    positive observations only; an incomplete one is blocked (C201 I06, I10)."""
    if not complete:
        return "blocked"
    if provable and not widened and not conflicting:
        return "comparable_frame"
    return "positive_observation_only"


def coverage_assessment(
    *,
    assessment_id: str,
    run: Any,  # an ``engine.acquisition.RunView``
    retention: Mapping[str, Any],
    evidence: Sequence[tuple[str, datetime]],
    retained: bool,
    rows: int,
    conflicting: bool,
    recorded_at: datetime,
) -> dict[str, Any]:
    """The C201 ``CoverageAssessment`` of ``run`` (module docstring)."""
    plan = run.plan
    required = [pid for pid in plan["partition_refs"]]
    states = {pid: state for pid, state, _ in run.partition_states}
    done = sum(1 for pid in required if states.get(pid) == "validated")
    complete = bool(required) and done == len(required)
    provable = run.consistency in ("immutable_object", "source_snapshot_proven")
    refs = [evidence_ref(e) for e, _ in evidence]
    scope = c201_ref("RunPlan", run.run_id, "1", run.digest, "manifest")
    times = sorted(at for _, at in evidence)
    bounds = (times[0], times[-1]) if times else None
    frame = {
        "id": str(plan["frame"]["id"]),
        "kind": frame_kind(run.consistency),
        "selection_ref": copy.deepcopy(scope),
        "required_partition_ids": list(required),
        "optional_partition_ids": [],
        "expected_count": None,
        "count_basis_refs": [],
        "source_snapshot_token_ref": None,
        "observation_start": None if bounds is None else wire_time(bounds[0]),
        "observation_end": None if bounds is None else wire_time(bounds[1]),
    }
    if complete:
        transport, declared = "complete_response", "complete_for_declared_frame"
    elif done:
        transport, declared = "partial", "partial"
    else:
        transport, declared = "failed", "failed"
    compared = comparison_class(complete, provable, run.widened, conflicting)
    absence = {
        "comparable_frame": "not_observed_in_declared_view_only",
        "positive_observation_only": "not_seen_during_sweep_only" if complete else "disabled",
        "blocked": "disabled",
    }[compared]
    if absence == "not_seen_during_sweep_only" and conflicting:
        absence = "disabled"
    partitions = (done, len(required), "exact")
    missing = [pid for pid in required if states.get(pid) != "validated"]
    why = (
        "every required partition validated"
        if complete
        else (f"required partitions not validated: {', '.join(missing)}")
    )
    return {
        "envelope": {
            "id": assessment_id,
            "schema_version": "1",
            "recorded_at": wire_time(recorded_at),
            "producer_id": PRODUCER,
            "retention_ref": copy.deepcopy(dict(retention)),
            "input_refs": copy.deepcopy(refs),
        },
        "run_id": run.run_id,
        "frame": frame,
        "transport": verdict(transport, scope, *partitions, why, refs),
        "declared_frame": verdict(declared, scope, *partitions, why, refs),
        "snapshot_consistency": verdict(
            run.consistency
            if run.consistency in ("immutable_object", "source_snapshot_proven", "mutable_sweep")
            else "unknown",
            scope,
            None,
            None,
            "not_applicable",
            "the run's recorded consistency basis"
            + ("; widened by recovery" if run.widened else ""),
            refs,
        ),
        "semantic_population": verdict(
            "resource_defined",
            scope,
            rows,
            None,
            "unknown",
            "rows observed in the stream's declared universe; the source declares no count",
            refs,
        ),
        "comparison": verdict(
            compared,
            scope,
            None,
            None,
            "not_applicable",
            {
                "comparable_frame": "a complete, provably consistent frame",
                "positive_observation_only": "complete, but its consistency is not proven or a "
                "native key conflicts",
                "blocked": why,
            }[compared],
            refs,
        ),
        "absence": verdict(
            absence,
            scope,
            None,
            None,
            "not_applicable",
            "the strongest absence the frame supports",
            refs,
        ),
        "extraction": verdict(
            "not_applicable",
            scope,
            None,
            None,
            "not_applicable",
            "row intake: no document pages",
            refs,
        ),
        "discovery": verdict(
            "not_applicable",
            scope,
            None,
            None,
            "not_applicable",
            "a known stream's refresh, not a discovery frontier",
            refs,
        ),
        "historical": _history(
            scope,
            "current_view",
            bounds,
            "unavailable",
            refs,
            "discrete captures of the current view; no change log",
        ),
        "as_published": _history(
            scope,
            "unknown",
            None,
            "unavailable",
            refs,
            "the source states no as-published snapshot",
        ),
        "retained_replay": _history(
            scope,
            "current_view",
            bounds,
            "original_bytes" if retained else "unavailable",
            refs,
            "replay of the retained captured bytes only"
            if retained
            else "a captured body is no longer retained",
        ),
    }


def decision_class(run_state: str, comparison: str, partitions: Sequence[str]) -> str:
    """The F2 decision a run's coverage supports: a staged run is accepted (comparable or as
    positive observations only); a run with a required partition quarantined is quarantined, a
    suspended run suspended, any other incomplete run rejected (never narrowed into a smaller
    success, C201 I06)."""
    if run_state == "staged":
        return "accept_comparable" if comparison == "comparable_frame" else "accept_observation"
    if run_state == "suspended":
        return "suspend"
    if "quarantined" in partitions:
        return "quarantine"
    return "reject"


def claims(decision: str, absence: str) -> tuple[list[str], list[str]]:
    """``(allowed, blocked)`` claims of a decision (``CLAIMS``; real-world cessation, complete
    absence and historical completeness are never allowed by native acceptance)."""
    allowed: list[str] = []
    if decision in ("accept_observation", "accept_comparable"):
        allowed.append("positive_observation")
    if decision == "accept_comparable":
        allowed.append("comparable_frame")
    if decision in ("accept_observation", "accept_comparable") and absence in CLAIMS:
        allowed.append(absence)
    return allowed, [c for c in CLAIMS if c not in allowed]


def decision_document(
    *,
    decision_id: str,
    run_id: str,
    batch_id: str,
    assessment_id: str,
    decision: str,
    allowed: Sequence[str],
    blocked: Sequence[str],
    reasons: Sequence[str],
    decided_at: datetime,
    expected_head: str | None,
    fence: int,
    binding: Mapping[str, Any],
    accepted_batch_id: str | None,
) -> dict[str, Any]:
    """One F2 ``AcceptanceDecision``."""
    return {
        "kind": DECISION_KIND,
        "id": decision_id,
        "run_id": run_id,
        "staged_batch_id": batch_id,
        "assessment_ref": assessment_id,
        "decision": decision,
        "allowed_claims": list(allowed),
        "blocked_claims": list(blocked),
        "reasons": list(reasons),
        "decision_owner": PRODUCER,
        "decided_at": wire_time(decided_at),
        "expected_prior_head": expected_head,
        "lease_fence": fence,
        "policy_binding": copy.deepcopy(dict(binding)),
        "accepted_batch_id": accepted_batch_id,
        "supersedes_decision_id": None,
    }


def batch_body(
    *,
    batch_id: str,
    stream_ref: Mapping[str, Any],
    epoch: str,
    frame_id: str,
    run_id: str,
    observations: Sequence[Mapping[str, Any]],
    decision_id: str,
    coverage_id: str,
    accepted_at: datetime,
    policy_epoch: int,
    prior_head: str | None,
    outbox_id: str,
) -> dict[str, Any]:
    """One C201 ``NativeAcceptedBatchV2`` (its manifest hash binds every member's identity and
    native preservation hash in order)."""
    manifest = [[o["id"], o["native_preservation_hash"]["hex"]] for o in observations]
    return {
        "kind": BATCH_KIND,
        "id": batch_id,
        "contract_ref": version_ref(stream_ref),
        "resource_epoch": epoch,
        "frame_ref": frame_id,
        "run_id": run_id,
        "manifest_hash": content_digest(manifest),
        "acceptance_decision_ref": decision_id,
        "observation_refs": [str(o["id"]) for o in observations],
        "coverage_ref": coverage_id,
        "accepted_at": wire_time(accepted_at),
        "policy_epoch": policy_epoch,
        "publication_idempotency_key": f"native-intake:{batch_id}",
        "prior_head": prior_head,
        "outbox_ref": outbox_id,
    }


def schema_problems(instance: Mapping[str, Any], definition: str) -> list[str]:
    """The one validator's problems of ``instance`` against a registered C201 definition."""
    try:
        result = schema_validator().validate(
            dict(instance),
            C201_SCHEMA,
            f"/$defs/{definition}",
            version=C201.version,
            digest=C201.sha256,
        )
    except InstanceError:
        return ["not_plain_json"]
    return [i.instance_path or "/" for i in result.issues]


# --- closed decoders -----------------------------------------------------------------------


class _Reader:
    def __init__(self) -> None:
        self.problems: list[Problem] = []

    def bad(self, pointer: str, code: str) -> None:
        self.problems.append((pointer or "/", code))

    def members(self, raw: object, pointer: str, names: Sequence[str]) -> dict[str, Any]:
        if type(raw) is not dict:
            self.bad(pointer, "object_expected")
            return {}
        for name in raw:
            if name not in names:
                self.bad(f"{pointer}/{escape(str(name))}", "unknown_member")
        for name in names:
            if name not in raw:
                self.bad(f"{pointer}/{escape(name)}", "required")
        return dict(raw)

    def text(self, value: object, pointer: str, maximum: int = 256) -> None:
        if type(value) is not str or not value or len(value) > maximum or "\x00" in value:
            self.bad(pointer, "text")

    def time(self, value: object, pointer: str) -> None:
        if type(value) is not str or parse_time(value) is None:
            self.bad(pointer, "date_time")

    def e201_ref(self, value: object, pointer: str, nullable: bool = False) -> None:
        if value is None and nullable:
            return
        got = self.members(value, pointer, ("schema_uri", "kind", "id", "version", "digest"))
        for name in ("schema_uri", "kind", "id", "version"):
            if name in got:
                self.text(got[name], f"{pointer}/{name}")
        digest = got.get("digest")
        if "digest" in got and not (
            type(digest) is str and len(digest) == 64 and set(digest) <= _HEX
        ):
            self.bad(f"{pointer}/digest", "pattern")

    def items(self, value: object, pointer: str, maximum: int) -> list[Any]:
        if type(value) is not list:
            self.bad(pointer, "array_expected")
            return []
        if len(value) > maximum:
            self.bad(pointer, "max_items")
        return list(value)


def parse_time(value: str) -> datetime | None:
    """An RFC 3339 instant with its offset (``None``: not one)."""
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def store_binding_problems(raw: object, pointer: str) -> list[Problem]:
    """The shape problems of a closed C201 ``NativeAcceptancePolicyBinding`` at ``pointer``: its
    four members, an F2 ``PolicyBinding`` the one validator accepts and an instant; that it binds
    the ``store`` act is the acceptance owner's semantic check (``wrong act``)."""
    reader = _Reader()
    got = reader.members(raw, pointer, BINDING_MEMBERS)
    for name in ("batch_id", "acceptance_decision_ref"):
        if name in got:
            reader.text(got[name], f"{pointer}/{name}", 512)
    if "captured_at" in got:
        reader.time(got["captured_at"], f"{pointer}/captured_at")
    if "policy_binding" in got:
        try:
            result = schema_validator().validate(
                got["policy_binding"],
                C201_SCHEMA,
                "/$defs/F2_PolicyBinding",
                version=C201.version,
                digest=C201.sha256,
            )
            for issue in result.issues:
                reader.bad(f"{pointer}/policy_binding{issue.instance_path}", "schema")
        except InstanceError:
            reader.bad(f"{pointer}/policy_binding", "not_plain_json")
    return reader.problems


def rebaseline_problems(raw: object, pointer: str) -> list[Problem]:
    """The shape problems of a closed E201 ``RebaselineDraft`` at ``pointer`` (its C201 ``Frame``
    included)."""
    reader = _Reader()
    got = reader.members(raw, pointer, REBASELINE_MEMBERS)
    for name in ("name", "version"):
        if name in got:
            reader.text(got[name], f"{pointer}/{name}")
    if "reason" in got:
        reader.text(got["reason"], f"{pointer}/reason", 4096)
    if "expected_previous" in got:
        reader.e201_ref(got["expected_previous"], f"{pointer}/expected_previous", nullable=True)
    for name in ("stream_ref", "previous_checkpoint_ref"):
        if name in got:
            reader.e201_ref(got[name], f"{pointer}/{name}")
    for index, key in enumerate(
        reader.items(got.get("reconciliation_keys", []), f"{pointer}/reconciliation_keys", 1000)
    ):
        reader.text(key, f"{pointer}/reconciliation_keys/{index}")
    for index, ref in enumerate(
        reader.items(
            got.get("source_change_evidence", []), f"{pointer}/source_change_evidence", 1000
        )
    ):
        reader.e201_ref(ref, f"{pointer}/source_change_evidence/{index}")
    if "expected_missingness" in got and got["expected_missingness"] not in MISSINGNESS:
        reader.bad(f"{pointer}/expected_missingness", "enum")
    for name in ("max_partitions", "max_bytes"):
        value = got.get(name)
        if name in got and (type(value) is not int or value < 1):
            reader.bad(f"{pointer}/{name}", "minimum")
    if "new_frame" in got:
        _frame(reader, got["new_frame"], f"{pointer}/new_frame")
    return reader.problems


def _frame(reader: _Reader, raw: object, pointer: str) -> None:
    got = reader.members(raw, pointer, FRAME_MEMBERS)
    if "id" in got:
        reader.text(got["id"], f"{pointer}/id", 512)
    if "kind" in got and got["kind"] not in FRAME_KINDS:
        reader.bad(f"{pointer}/kind", "enum")
    if "selection_ref" in got:
        ref = reader.members(
            got["selection_ref"], f"{pointer}/selection_ref", ("kind", "id", "version", "digest")
        )
        for name in ("kind", "id", "version"):
            if name in ref:
                reader.text(ref[name], f"{pointer}/selection_ref/{name}", 512)
        if "digest" in ref:
            digest = reader.members(
                ref["digest"], f"{pointer}/selection_ref/digest", ("algorithm", "hex", "subject")
            )
            if digest.get("algorithm", "sha256") != "sha256":
                reader.bad(f"{pointer}/selection_ref/digest/algorithm", "enum")
            if "subject" in digest and digest["subject"] not in DIGEST_SUBJECTS:
                reader.bad(f"{pointer}/selection_ref/digest/subject", "enum")
            hexed = digest.get("hex", "0" * 64)
            if not (type(hexed) is str and len(hexed) == 64 and set(hexed) <= _HEX):
                reader.bad(f"{pointer}/selection_ref/digest/hex", "pattern")
    for name in ("required_partition_ids", "optional_partition_ids"):
        values = reader.items(got.get(name, []), f"{pointer}/{name}", MAX_FRAME_ITEMS)
        for index, value in enumerate(values):
            reader.text(value, f"{pointer}/{name}/{index}", 512)
    count = got.get("expected_count")
    if "expected_count" in got and count is not None and (type(count) is not int or count < 0):
        reader.bad(f"{pointer}/expected_count", "minimum")
    if "count_basis_refs" in got:
        where = f"{pointer}/count_basis_refs"
        for index, item in enumerate(reader.items(got["count_basis_refs"], where, MAX_FRAME_ITEMS)):
            _evidence_ref(reader, item, f"{where}/{index}")
    token = got.get("source_snapshot_token_ref")
    if token is not None:
        _evidence_ref(reader, token, f"{pointer}/source_snapshot_token_ref")
    for name in ("observation_start", "observation_end"):
        if got.get(name) is not None:
            reader.time(got[name], f"{pointer}/{name}")


def _evidence_ref(reader: _Reader, raw: object, pointer: str) -> None:
    """A closed C201 ``EvidenceRef``: its kind, id and nullable locator id."""
    got = reader.members(raw, pointer, ("kind", "id", "locator_id"))
    if "kind" in got and got["kind"] not in EVIDENCE_KINDS:
        reader.bad(f"{pointer}/kind", "enum")
    if "id" in got:
        reader.text(got["id"], f"{pointer}/id", 512)
    if got.get("locator_id") is not None:
        reader.text(got["locator_id"], f"{pointer}/locator_id", 512)
