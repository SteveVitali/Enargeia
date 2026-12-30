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

A named batch is a whole frame only when its reader says ``complete_in_frame``; the request must
also name every member. An observation that an accepted correction supersedes, in whatever batch
the correction is, is admitted and known as corrected: ``emission`` maps none of it. A request for
both the corrected and the correcting one is refused; any other correction is judged for no use,
scope or base here, so nothing is said of it: neither its ID nor how many there are.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import Cut
from engine.native_acceptance import BATCH_KIND, OBSERVATION_KIND, BatchInspection
from engine.native_handles import HANDLE_KIND, Attachment, HandleView
from engine.semantic_eligibility import EligibilityRefusal, require_scope
from engine.semantic_rules import plain

from .documents import EXECUTION, earliest_instant, instant
from .ports import NativeRecords
from .records import Connection, Doc, NormalizationRefusal, asked, document, known, require, texts

EXTRACT, STORE = "extract", "store"
NOT_ASSERTED = "not_asserted_by_native_layer"
# What the batch reader says of a named batch's own frame (``read_native_batch``).
WHOLE, PARTIAL = "complete_in_frame", "partial"
# A native key that names one record of its frame, and a handle that continues one record. Every
# other word (conflicting, missing, unresolved, unheard of) lets its observation support no pair.
SOUND_KEYS: Final = ("candidate_unique_in_frame", "documented_key", "duplicate_identical")
SOUND_CONTINUITY: Final = ("candidate", "source_scoped")
SUPERSEDED: Final = "observation_superseded"


@dataclass(frozen=True, slots=True)
class Admitted:
    """One admitted observation: its exact body, its accepted batch, its bound subject and that
    handle's continuity, whether the source corrected it since (``superseded``: no value of it is
    current, and it witnesses no pair) and, once it is placed, the C202 ``Scope`` it falls in."""

    observation_id: str
    batch_id: str
    body: Doc = field(repr=False)
    binding: Doc = field(repr=False)
    continuity: str
    superseded: bool = False
    placed: Doc | None = field(default=None, repr=False)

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

    @property
    def clock_unreadable(self) -> bool:
        """Whether a bound of its clock is stated in a form nobody here can read as a time."""
        clock = self.body["observation_clock"]
        stated = (b for b in (clock["lower"], clock["upper"]) if b is not None)
        return any(earliest_instant(b) is None for b in stated)

    @property
    def unjoinable(self) -> str | None:
        """Why it can support no pair, whatever its key cell says."""
        if self.body["key_status"] not in SOUND_KEYS:
            return f"native_key_{self.body['key_status']}"
        if self.continuity not in SOUND_CONTINUITY:
            return f"native_handle_{self.continuity}"
        return None

    def within(self, scope: Doc) -> bool:
        """Whether its placement lies within ``scope``, as the scope's owner compares them; one
        nobody placed lies within none."""
        if self.placed is None:
            return False
        try:
            require_scope(self.placed, scope, "/scope")
        except EligibilityRefusal:
            return False
        return True


@dataclass(frozen=True, slots=True)
class Admission:
    """``whole_batches``: the request names every member of every batch it names; ``partial``: the
    named batches whose own acquisition is not a whole frame."""

    admitted: tuple[Admitted, ...]
    withheld: tuple[str, ...]
    whole_batches: bool
    partial: tuple[str, ...]

    @property
    def gap(self) -> str | None:
        """Why the declared frame is not whole, or ``None``: a second match may be missing."""
        if self.withheld or not self.whole_batches:
            return "join_frame_incomplete"
        return f"join_batch_partial:{self.partial[0]}" if self.partial else None

    @property
    def complete(self) -> bool:
        return self.gap is None


def _permitted(binding: Mapping[str, Any], act: str, pointer: str) -> None:
    evaluation = binding["f1_evaluation"]
    stated = (binding["gate_act"], evaluation["request_scope"]["act"], evaluation["result"])
    require(stated == (act, act, "permit"), "forbidden", f"{act}_not_permitted", pointer)


def covers(use: Doc, observation: Doc) -> bool:
    """Whether the derive use names the observation's exact resource version, the field policy of
    each of its cells and every jurisdiction it was extracted from (one that names none is covered
    by no use)."""
    scope = use["f1_evaluation"]["request_scope"]
    came = observation["policy_binding"]["f1_evaluation"]["request_scope"]
    policies = [plain(cell["policy_ref"]) for cell in observation["fields"].values()]
    return (
        plain(observation["resource_ref"]) in plain(scope["resource_versions"])
        and all(p in plain(scope["field_policy_versions"]) for p in policies)
        and bool(came["source_jurisdictions"])
        and set(came["source_jurisdictions"]) <= set(scope["source_jurisdictions"])
    )


def admit(conn: Connection, native: NativeRecords, tenant_id: str, request: Doc) -> Admission:
    execution = request["execution_request"]
    base = {c["scope_id"]: c["sequence"] for c in request["base_snapshot"]}
    inferred = instant(execution["inference_at"], f"{EXECUTION}/inference_at")
    coherent = known(
        lambda: native.coherent(conn, tuple(base.items())), bool, "base_snapshot_unknown",
        "/base_snapshot",
    )  # fmt: skip
    require(coherent, "stale", "base_snapshot_not_coherent", "/base_snapshot")
    found: dict[str, tuple[str, Doc]] = {}
    partial = [
        ref["id"]
        for i, ref in enumerate(execution["native_batch_refs"])
        if not _batch(conn, native, tenant_id, ref["id"], i, base, inferred, found)
    ]
    for i, name in enumerate(execution["observation_ids"]):
        # before any correction is looked up: whether one links to an ID no named batch holds is
        # not the request's to learn
        require(name in found, "absent", "observation_not_in_batch",
                f"{EXECUTION}/observation_ids/{i}")  # fmt: skip
    superseded = _superseded(conn, native, tenant_id, execution["observation_ids"], found)
    bindings = {b["observation_id"]: b for b in execution["native_subject_bindings"]}
    admitted: list[Admitted] = []
    withheld: list[str] = []
    for i, name in enumerate(execution["observation_ids"]):
        pointer = f"{EXECUTION}/observation_ids/{i}"
        batch_id, body = found[name]
        _observation(name, body, inferred, pointer)
        continuity = _subject(
            conn, native, tenant_id, Admitted(name, batch_id, body, bindings[name], ""), base,
            inferred,
        )  # fmt: skip
        item = Admitted(name, batch_id, body, bindings[name], continuity, name in superseded)
        if covers(execution["current_policy_binding"], body):
            admitted.append(item)
        else:
            withheld.append(name)
    whole = set(found) == set(execution["observation_ids"])
    return Admission(tuple(admitted), tuple(withheld), whole, tuple(partial))


def _superseded(
    conn: Connection, native: NativeRecords, tenant_id: str, names: Sequence[str],
    found: Mapping[str, tuple[str, Doc]],
) -> set[str]:  # fmt: skip
    """The named observations that have an accepted correction, in a named batch or in any other the
    native owner knows. Both ends of one, through any chain, may not be mapped by one run. Nothing
    else of a correction leaves here: nobody judged it for this run, so not even how many there are
    may be told (canonical section 8)."""
    pointer = f"{EXECUTION}/observation_ids"
    stored = known(
        lambda: native.corrections(conn, tenant_id, tuple(names)), (tuple, list),
        "corrections_unknown", pointer,
    )  # fmt: skip
    pairs = [
        (name, body["supersedes_native_observation_id"])
        for name, (_, body) in found.items()
        if body["supersedes_native_observation_id"] is not None
    ]
    for pair in stored:
        exact = type(pair) in (tuple, list) and len(pair) == 2 and texts(*pair)
        require(exact, "unavailable", "corrections_unknown", pointer)
        pairs.append((pair[0], pair[1]))
    later: dict[str, set[str]] = {}
    for correction, corrected in pairs:
        later.setdefault(corrected, set()).add(correction)
    for name in names:
        reached = [name]
        for at in reached:  # grows while it is read: each correction's own corrections
            reached += [n for n in sorted(later.get(at, ())) if n not in reached]
        for correction in reached[1:]:
            require(correction not in names, "invalid", SUPERSEDED,
                    f"{pointer}/{correction}")  # fmt: skip
    return {name for name in names if name in later}


def _batch(
    conn: Connection, native: NativeRecords, tenant_id: str, batch_id: str, i: int,
    base: Mapping[str, int], inferred: Any, found: dict[str, tuple[str, Doc]],
) -> bool:  # fmt: skip
    """Whether the batch is a whole frame, once each of its members is ``found``."""
    pointer = f"{EXECUTION}/native_batch_refs/{i}"
    held = asked(lambda: native.batch(conn, tenant_id, batch_id), "native_batch_unknown", pointer)
    if held is None:
        raise NormalizationRefusal("absent", "native_batch_absent", pointer)
    require(type(held) is BatchInspection and texts(held.scope_id), "unavailable",
            "native_batch_unknown", pointer)  # fmt: skip
    read = document(
        lambda: held.document, "native_batch_unknown", pointer, "native_batch_too_large"
    )
    batch, sidecar, completeness = read["batch"], read["store_binding"], read.get("completeness")
    require(completeness in (WHOLE, PARTIAL), "unavailable", "batch_completeness_unknown", pointer)
    require((batch["kind"], batch["id"]) == (BATCH_KIND, batch_id), "invalid",
            "native_batch_differs", pointer)  # fmt: skip
    require(held.scope_id in base, "stale", "batch_scope_not_in_base", "/base_snapshot")
    accepted = instant(batch["accepted_at"], pointer)
    require(accepted <= inferred, "invalid", "inference_precedes_acceptance", pointer)
    decided = (sidecar["batch_id"], sidecar["acceptance_decision_ref"])
    require(decided == (batch_id, batch["acceptance_decision_ref"]), "invalid",
            "acceptance_binding_differs", pointer)  # fmt: skip
    _permitted(sidecar["policy_binding"], STORE, pointer)
    for body in read["observations"]:
        require(body["id"] not in found, "invalid", "observation_in_two_batches", pointer)
        require(body["resource_epoch"] == batch["resource_epoch"], "invalid",
                "resource_epoch_differs", pointer)  # fmt: skip
        require(body["profile_ref"] == batch["contract_ref"], "invalid", "native_stream_differs",
                pointer)  # fmt: skip
        found[body["id"]] = (batch_id, body)
    require([b["id"] for b in read["observations"]] == batch["observation_refs"], "invalid",
            "native_batch_differs", pointer)  # fmt: skip
    return bool(completeness == WHOLE)


def _observation(name: str, body: Doc, inferred: Any, pointer: str) -> None:
    require((body["kind"], body["id"]) == (OBSERVATION_KIND, name), "invalid",
            "native_observation_differs", pointer)  # fmt: skip
    require(body["canonical_semantics_status"] == NOT_ASSERTED, "invalid",
            "native_layer_asserts_meaning", pointer)  # fmt: skip
    _permitted(body["policy_binding"], EXTRACT, pointer)
    require(instant(body["interpretation_created_at"], pointer) <= inferred, "invalid",
            "inference_precedes_extraction", pointer)  # fmt: skip
    for bound in (body["observation_clock"]["lower"], body["observation_clock"]["upper"]):
        if bound is None:
            continue
        require(texts(bound), "invalid", "not_an_instant", pointer)
        first = earliest_instant(bound)  # one nobody can read is told of (``clock_unreadable``)
        require(first is None or first <= inferred, "invalid", "inference_precedes_capture",
                pointer)  # fmt: skip


def _subject(
    conn: Connection, native: NativeRecords, tenant_id: str, item: Admitted,
    base: Mapping[str, int], inferred: Any,
) -> str:  # fmt: skip
    """The continuity of the registered handle, once every link to it holds."""
    pointer = f"{EXECUTION}/native_subject_bindings/{item.observation_id}"
    subject, observation = item.subject_id, item.body
    view = asked(lambda: native.handle(conn, tenant_id, subject), "native_handle_unknown", pointer)
    if view is None:
        raise NormalizationRefusal("absent", "native_handle_absent", pointer)
    require(_exact(view), "unavailable", "native_handle_unknown", pointer)
    require(view.verified is True, "unavailable", "native_handle_not_exact", pointer)
    body = document(view.body, "native_handle_unknown", pointer)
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
    registered = document(
        lambda: native.binding(conn, subject, item.observation_id), "subject_binding_unknown",
        pointer,
    )  # fmt: skip
    require(registered == plain(item.binding), "invalid", "subject_binding_differs", pointer)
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
    return str(body["continuity"])


def _exact(view: object) -> bool:
    """A handle view whose every compared member is exactly of its type."""
    if type(view) is not HandleView or type(view.attachments) is not tuple:
        return False
    return (
        texts(view.source_record_id, view.scope_id)
        and type(view.created_sequence) is int
        and all(
            type(a) is Attachment
            and texts(a.observation_id, a.batch_id, a.scope_id)
            and type(a.sequence) is int
            for a in view.attachments
        )
    )


def _commit(view: HandleView, body: Doc, base: Mapping[str, int], pointer: str) -> None:
    require((body["kind"], body["id"]) == (HANDLE_KIND, view.source_record_id), "invalid",
            "native_handle_differs", pointer)  # fmt: skip
    cut: Cut = (view.scope_id, view.created_sequence)
    require(cut[1] > 0, "invalid", "handle_not_committed", pointer)
    stated = body["created_commit"]
    require((stated["scope_id"], stated["sequence"]) == cut, "invalid", "created_commit_differs",
            pointer)  # fmt: skip
    require(base.get(cut[0], 0) >= cut[1], "stale", "registration_not_in_base", "/base_snapshot")
