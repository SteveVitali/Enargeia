"""The SEM-C06 wire documents: the E201 ``ResourceState`` of a task policy, a model program, a
prompt and a model, the E201 ``ModelInspection`` of a model, their E201 refs and their
immutable history.

A **task policy**'s state names its exact head and, as omissions, what no longer holds now
(expiry, budget, each model program's revalidation and processor permission: judged again at
every read) and whether paid dispatch is blocked. A **model program**'s and a **model**'s state
name its availability (``available``, ``disabled``, ``unknown``) and why, that the provider
revision is not reported, and that cost is unknown (no price is owned here). A revision of a
policy or program is a challenger: its state says ``challenger_of:<version>`` and
``assurance_not_inherited``. A **prompt**'s state names its head. Every action is the record's
revision. History is immutable, in order, each entry naming the operation that made it; another
principal is a tenant-scoped pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey
from engine.task_configuration import (
    E201_SCHEMA,
    POLICY_KIND,
    POLICY_SCHEMA_URI,
    PROGRAM_KIND,
    PROGRAM_SCHEMA_URI,
    PROMPT_KIND,
    Event,
    RecordState,
)

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

_SCHEMA_OF: Final = {
    POLICY_KIND: POLICY_SCHEMA_URI,
    PROGRAM_KIND: PROGRAM_SCHEMA_URI,
    PROMPT_KIND: E201_SCHEMA,
}
REVISE: Final = {POLICY_KIND: "sem_c06_11", PROGRAM_KIND: "sem_c06_16", PROMPT_KIND: "sem_c06_21"}
HISTORY: Final = {POLICY_KIND: "sem_c06_9", PROGRAM_KIND: "sem_c06_14", PROMPT_KIND: "sem_c06_19"}
_ROLE: Final = {
    POLICY_KIND: "semantic task author",
    PROGRAM_KIND: "model configuration author",
    PROMPT_KIND: "model configuration author",
}
RECEIPTS_SHOWN: Final = 1000


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a recorded E201 ``Ref`` or of a C202 ``ArtifactRef`` of a kind this
    owner records; any other kind is refused (503: no schema URI is invented for it)."""
    if "schema_uri" in raw:
        version, digest = raw.get("version"), raw.get("digest")
        return Ref(
            str(raw["schema_uri"]),
            str(raw["kind"]),
            str(raw["id"]),
            None if version is None else str(version),
            None if digest is None else str(digest),
        )
    schema = _SCHEMA_OF.get(str(raw.get("kind")))
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, str(raw["kind"]), str(raw["id"]), str(raw["version"]), str(raw["digest"]))


def etag(state: RecordState) -> str:
    return f'"{str(state.head.ref["digest"])[:32]}-{len(state.events)}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def challenger(state: RecordState) -> list[str]:
    """A revision of a policy or program is a challenger version: no assurance is inherited."""
    if state.kind == PROMPT_KIND or len(state.versions) < 2:
        return []
    return [f"challenger_of:{state.versions[-2].version}", "assurance_not_inherited"]


def program_omissions(state: RecordState, reasons: Sequence[str]) -> list[str]:
    """A program head's omissions: why it is not available, that it is a challenger, that cost
    is unknown and how far its provider revision is evidenced: not reported, or reported by its
    author but never yet matched by a receipt of this version (``declared_not_observed``)."""
    body = state.head.document()
    omissions = [*reasons, *challenger(state), "cost_unknown"]
    if body["provider_revision_state"] != "reported":
        omissions.append(f"provider_revision:{body['provider_revision_state']}")
    elif not any(
        r.document()["reported_revision"] == body["resolved_provider_version"]
        and r.document()["change_status"] == "same_observable_identity"
        for r in own_receipts(state)
    ):
        omissions.append("provider_revision:declared_not_observed")
    return omissions


def policy_availability(held: Sequence[str]) -> str:
    """An expired policy is ``unavailable``; any other omission that no longer holds is
    ``partial``."""
    if "policy_expired" in held:
        return "unavailable"
    return "partial" if held else "available"


def program_availability(judged: str, omitted: Sequence[str]) -> str:
    """A disabled program is ``unavailable``; unknown authority or an omitted receipt is
    ``partial``."""
    if judged == "disabled":
        return "unavailable"
    return "partial" if judged != "available" or omitted else "available"


def own_receipts(state: RecordState) -> list[Any]:
    """The receipts observed of the head version (another version's are not its own)."""
    return [
        r
        for r in state.receipts
        if r.document()["model_program_ref"]["version"] == (state.head.version)
    ]


def resource_state(
    state: RecordState,
    grant: GrantScope,
    operations: Catalog,
    now: datetime,
    *,
    lifecycle: str,
    omissions: Sequence[str],
    links: Sequence[dict[str, str]] = (),
    availability: str = "available",
) -> dict[str, Any]:
    return {
        "ref": wire_ref(state.head.ref).wire(),
        "etag": etag(state),
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": availability,
        "omissions": list(omissions),
        "actions": [action(operations, grant, REVISE[state.kind], None, _ROLE[state.kind])],
        "links": [_link("history", HISTORY[state.kind], state.record_id), *links],
    }


def inspection(state: RecordState, availability: str) -> tuple[dict[str, Any], list[str]]:
    """The E201 ``ModelInspection`` of a program's head: its configuration, the newest
    observations of that version (at most ``RECEIPTS_SHOWN``; older ones are an omission, and
    another version's are never listed: ``receipts_of_other_versions:<n>``), its availability,
    an unknown cost and no assurance (evaluation is not this owner's)."""
    receipts = [r.document() for r in own_receipts(state)]
    omitted = ["receipts_truncated"] if len(receipts) > RECEIPTS_SHOWN else []
    others = len(state.receipts) - len(receipts)
    if others:
        omitted.append(f"receipts_of_other_versions:{others}")
    document = {
        "program": state.head.document(),
        "observable_receipts": receipts[-RECEIPTS_SHOWN:],
        "availability": availability,
        "cost_state": "unknown",
        "assurance_refs": [],
    }
    return document, omitted


def history(events: Sequence[Event], reader: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order."""
    entries = []
    for event in events:
        before = None if event.before is None else wire_ref(event.before).wire()
        after = None if event.after is None else wire_ref(event.after).wire()
        entries.append(
            {
                "sequence": event.sequence,
                "at": wire_time(event.at),
                "actor_display": actor_display(event.actor_id, reader, key),
                "action": event.action,
                "before_ref": before,
                "after_ref": after,
                "operation_id": event.operation_id,
                "evidence_refs": [wire_ref(e).wire() for e in event.evidence],
                "outstanding_obligation_refs": [],
            }
        )
    return entries
