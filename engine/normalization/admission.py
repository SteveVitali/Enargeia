"""Native admission of one run: every requested observation, resolved again on every call.

For each named batch: the tenant's accepted ``NativeAcceptedBatchV2``, its members, its own
``store`` acceptance binding. For each observation: a member of exactly one named batch, extracted
under its own ``extract`` binding, stated by the native layer without canonical meaning. For each
``NativeSubjectBinding``: V2 observation -> ``source_subject`` -> native occurrence -> validated
``SourceRecordHandleV2`` body -> its actual positive commit -> the attachment of this observation
from this batch, with every scope and commit dominated by the request's base vector, and the
binding exactly the registered one and exactly what the record and handle say.

Whether the derive use covers an observation is judged per observation: one it does not cover is
**withheld** (counted, never processed), not the reason to run the rest under a wider permission.
A false reference, a missing registration or a wrong clock is no withholding: the run is refused.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from engine.canonical_commits import Cut
from engine.native_acceptance import BATCH_KIND, OBSERVATION_KIND
from engine.native_handles import HANDLE_KIND, HandleView
from engine.semantic_rules import plain

from .documents import EXECUTION, instant
from .ports import NativeRecords
from .records import Connection, Doc, asked, known, require

EXTRACT, STORE = "extract", "store"
NOT_ASSERTED = "not_asserted_by_native_layer"


@dataclass(frozen=True, slots=True)
class Admitted:
    """One admitted observation: its exact body, its accepted batch and its bound subject."""

    observation_id: str
    batch_id: str
    body: Doc = field(repr=False)
    binding: Doc = field(repr=False)

    @property
    def subject_id(self) -> str:
        return str(self.binding["source_subject"]["id"])

    @property
    def registered_type(self) -> str:
        return str(self.binding["registered_type"])

    @property
    def stream(self) -> tuple[str, str]:
        ref = self.body["profile_ref"]
        return str(ref["id"]), str(ref["version"])


@dataclass(frozen=True, slots=True)
class Admission:
    """``whole_batches``: the request names every member of every batch it names."""

    admitted: tuple[Admitted, ...]
    withheld: tuple[str, ...]
    whole_batches: bool

    @property
    def complete(self) -> bool:
        return self.whole_batches and not self.withheld


def _permitted(binding: Mapping[str, Any], act: str, pointer: str) -> None:
    evaluation = binding["f1_evaluation"]
    stated = (binding["gate_act"], evaluation["request_scope"]["act"], evaluation["result"])
    require(stated == (act, act, "permit"), "forbidden", f"{act}_not_permitted", pointer)


def covers(use: Doc, observation: Doc) -> bool:
    """Whether the derive use names the observation's exact resource version, the field policy of
    each of its cells and every jurisdiction it was extracted from."""
    scope = use["f1_evaluation"]["request_scope"]
    came = observation["policy_binding"]["f1_evaluation"]["request_scope"]
    policies = [plain(cell["policy_ref"]) for cell in observation["fields"].values()]
    return (
        plain(observation["resource_ref"]) in plain(scope["resource_versions"])
        and all(p in plain(scope["field_policy_versions"]) for p in policies)
        and set(came["source_jurisdictions"]) <= set(scope["source_jurisdictions"])
    )


def admit(conn: Connection, native: NativeRecords, tenant_id: str, request: Doc) -> Admission:
    execution = request["execution_request"]
    base = {c["scope_id"]: c["sequence"] for c in request["base_snapshot"]}
    inferred = instant(execution["inference_at"], f"{EXECUTION}/inference_at")
    coherent = asked(
        lambda: native.coherent(conn, tuple(base.items())), "base_snapshot_unknown",
        "/base_snapshot",
    )  # fmt: skip
    require(coherent is True, "stale", "base_snapshot_not_coherent", "/base_snapshot")
    found: dict[str, tuple[str, Doc]] = {}
    for i, ref in enumerate(execution["native_batch_refs"]):
        _batch(conn, native, tenant_id, ref["id"], i, base, inferred, found)
    bindings = {b["observation_id"]: b for b in execution["native_subject_bindings"]}
    admitted: list[Admitted] = []
    withheld: list[str] = []
    for i, name in enumerate(execution["observation_ids"]):
        pointer = f"{EXECUTION}/observation_ids/{i}"
        require(name in found, "absent", "observation_not_in_batch", pointer)
        batch_id, body = found[name]
        _observation(name, body, inferred, pointer)
        item = Admitted(name, batch_id, body, bindings[name])
        _subject(conn, native, tenant_id, item, base, inferred)
        if covers(execution["current_policy_binding"], body):
            admitted.append(item)
        else:
            withheld.append(name)
    for item in admitted:
        earlier = item.body["supersedes_native_observation_id"]
        require(earlier not in execution["observation_ids"], "invalid", "observation_superseded",
                f"{EXECUTION}/observation_ids/{item.observation_id}")  # fmt: skip
    whole = set(found) == set(execution["observation_ids"])
    return Admission(tuple(admitted), tuple(withheld), whole)


def _batch(
    conn: Connection, native: NativeRecords, tenant_id: str, batch_id: str, i: int,
    base: Mapping[str, int], inferred: Any, found: dict[str, tuple[str, Doc]],
) -> None:  # fmt: skip
    pointer = f"{EXECUTION}/native_batch_refs/{i}"
    held = asked(lambda: native.batch(conn, tenant_id, batch_id), "native_batch_unknown", pointer)
    if held is None:
        require(False, "absent", "native_batch_absent", pointer)
        return
    batch, sidecar = held.document["batch"], held.document["store_binding"]
    require((batch["kind"], batch["id"]) == (BATCH_KIND, batch_id), "invalid",
            "native_batch_differs", pointer)  # fmt: skip
    require(held.scope_id in base, "stale", "batch_scope_not_in_base", "/base_snapshot")
    accepted = instant(batch["accepted_at"], pointer)
    require(accepted <= inferred, "invalid", "inference_precedes_acceptance", pointer)
    decided = (sidecar["batch_id"], sidecar["acceptance_decision_ref"])
    require(decided == (batch_id, batch["acceptance_decision_ref"]), "invalid",
            "acceptance_binding_differs", pointer)  # fmt: skip
    _permitted(sidecar["policy_binding"], STORE, pointer)
    for body in held.document["observations"]:
        require(body["id"] not in found, "invalid", "observation_in_two_batches", pointer)
        require(body["resource_epoch"] == batch["resource_epoch"], "invalid",
                "resource_epoch_differs", pointer)  # fmt: skip
        found[body["id"]] = (batch_id, body)


def _observation(name: str, body: Doc, inferred: Any, pointer: str) -> None:
    require((body["kind"], body["id"]) == (OBSERVATION_KIND, name), "invalid",
            "native_observation_differs", pointer)  # fmt: skip
    require(body["canonical_semantics_status"] == NOT_ASSERTED, "invalid",
            "native_layer_asserts_meaning", pointer)  # fmt: skip
    _permitted(body["policy_binding"], EXTRACT, pointer)
    require(instant(body["interpretation_created_at"], pointer) <= inferred, "invalid",
            "inference_precedes_extraction", pointer)  # fmt: skip
    for bound in (body["observation_clock"]["lower"], body["observation_clock"]["upper"]):
        if bound is not None and "T" in bound:
            require(instant(bound, pointer) <= inferred, "invalid", "inference_precedes_capture",
                    pointer)  # fmt: skip


def _subject(
    conn: Connection, native: NativeRecords, tenant_id: str, item: Admitted,
    base: Mapping[str, int], inferred: Any,
) -> None:  # fmt: skip
    pointer = f"{EXECUTION}/native_subject_bindings/{item.observation_id}"
    subject, observation = item.subject_id, item.body
    view = asked(lambda: native.handle(conn, tenant_id, subject), "native_handle_unknown", pointer)
    if view is None:
        require(False, "absent", "native_handle_absent", pointer)
        return
    require(view.verified is True, "unavailable", "native_handle_not_exact", pointer)
    body = view.body()
    _commit(view, body, base, pointer)
    require(instant(body["created_at"], pointer) <= inferred, "invalid",
            "binding_precedes_registration", pointer)  # fmt: skip
    attached = [
        a
        for a in view.attachments
        if (a.observation_id, a.batch_id) == (item.observation_id, item.batch_id)
    ]
    require(bool(attached), "absent", "observation_not_attached", pointer)
    require(any(base.get(a.scope_id, 0) >= a.sequence for a in attached), "stale",
            "attachment_not_in_base", "/base_snapshot")  # fmt: skip
    registered = known(
        lambda: native.binding(conn, subject, item.observation_id), Mapping,
        "subject_binding_unknown", pointer,
    )  # fmt: skip
    require(plain(registered) == plain(item.binding), "invalid", "subject_binding_differs", pointer)
    stated = {
        "resource_epoch": (body["resource_epoch"], observation["resource_epoch"]),
        "namespace": (body["namespace"], observation["namespace"]),
        "ordered_key_values": (body["native_key_values"], observation["native_key_values"]),
        "registered_type": (body["record_kind"],),
        "native_grain": (observation["grain"],),
    }
    for member, values in stated.items():
        for value in values:
            require(plain(value) == plain(item.binding[member]), "invalid",
                    "subject_binding_differs", f"{pointer}/{member}")  # fmt: skip
    require(plain(body["resource_ref"]) == plain(observation["resource_ref"])
            and plain(body["native_key_fields"]) == plain(observation["native_key_fields"]),
            "invalid", "subject_of_another_record", pointer)  # fmt: skip


def _commit(view: HandleView, body: Doc, base: Mapping[str, int], pointer: str) -> None:
    require((body["kind"], body["id"]) == (HANDLE_KIND, view.source_record_id), "invalid",
            "native_handle_differs", pointer)  # fmt: skip
    cut: Cut = (view.scope_id, view.created_sequence)
    require(cut[1] > 0, "invalid", "handle_not_committed", pointer)
    stated = body["created_commit"]
    require((stated["scope_id"], stated["sequence"]) == cut, "invalid", "created_commit_differs",
            pointer)  # fmt: skip
    require(base.get(cut[0], 0) >= cut[1], "stale", "registration_not_in_base", "/base_snapshot")
