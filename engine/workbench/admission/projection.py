"""The C201-UI06 wire documents: a candidate's four axes, its admission history and proposals.

A candidate's E201 ``ResourceState`` keeps the four C201 §5 axes apart (AC1):

* ``lifecycle`` is the catalog **readiness** of the candidate's head;
* **health** is the catalog document's own ``health`` (and a ``health:<value>`` link to the
  catalog record); admission never changes it;
* **per-use admission** is one link per bound F1 resource version (``use_resource:<F1
  lifecycle>``), per use review (``use_review:<act>:<result>``), per admission proposal
  (``admission_proposal``, read through the authoring read) and per activated use
  (``reliance:<state>``, REQ-POL-0007), with the policy registry's current epoch
  (``f1_policy_epoch``: the epoch a use review must name);
* **evidence availability** is ``partial`` with the omission ``rows_not_acquired``: a candidate
  carries metadata only, and no read here returns a source row.

Another tenant reads the candidate's catalog document with its provenance withheld (the catalog's
own projection) and none of its admission records: the state omits them
(``admission_withheld``), the history is empty with the same omission, and every action is
``blocked`` (``record_of_another_tenant``, or ``platform_scope_required`` for a shared
candidate).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import (
    AdmissionEvent,
    CandidateAdmissionState,
    Cited,
    ProposalVersion,
    RecordVersion,
    Reliance,
    plain,
)
from engine.security import DigestKey
from engine.source_catalog import RecordState

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time
from ..source_catalog import catalog_wire as wire
from ..source_catalog import change_refusal

OWNER_ROLE: Final = "candidate admission"
ROWS_NOT_ACQUIRED: Final = "rows_not_acquired"
ADMISSION_WITHHELD: Final = "admission_withheld"
TRIAGE: Final = "c201_ui06_4"
COLLECTION_ACTIONS: Final = ("c201_ui06_5", "c201_ui06_6", "c201_ui06_7")
ACTIVATION: Final = "c201_ui06_7"


def ref(value: Cited) -> Ref:
    return Ref(value.schema_uri, value.kind, value.id, value.version, value.digest)


def etag(state: RecordState, admission: CandidateAdmissionState | None) -> str:
    """The candidate's transport head: changes with every catalog or admission event."""
    events = 0 if admission is None else len(admission.events)
    return f'"{state.record_id}.{len(state.events)}.{events}.{state.head.ref.digest[:16]}"'


LINK_WITHHELD: Final = "link_withheld"
LINK_LIMIT: Final = 256


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str] | None:
    """One E201 link, or ``None`` when a field exceeds the wire limit: never truncated (a cut
    identity would name another record); the caller omits it and says so (ADR-141 §6)."""
    if len(rel) > LINK_LIMIT or len(resource_id) > LINK_LIMIT:
        return None
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def _kept(links: list[dict[str, str] | None], omissions: list[str]) -> list[dict[str, str]]:
    kept = [link for link in links if link is not None]
    if len(kept) < len(links):
        omissions.append(LINK_WITHHELD)
    return kept


def candidate_state(
    state: RecordState,
    admission: CandidateAdmissionState | None,
    reliance: tuple[Reliance, ...],
    policy: tuple[int, Mapping[RecordVersion, str]] | None,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one candidate for the caller (module docstring)."""
    head = state.head
    blocked = change_refusal(state, grant) or ("record_retired" if state.retired else None)
    own = blocked is None or blocked == "record_retired"
    actions = [action(catalog, grant, TRIAGE, blocked, OWNER_ROLE, [wire(head.ref)])]
    shared = change_refusal(state, grant)
    # A retired candidate takes no further use review or proposal; its activation decision
    # stays (a rejection suspends its use: a narrowing).
    actions += [
        action(catalog, grant, op, shared or (blocked if op != ACTIVATION else None), OWNER_ROLE)
        for op in COLLECTION_ACTIONS
    ]
    links = [
        _link("history", "c201_ui06_3", state.record_id),
        _link("catalog_record", "c201_ui01_2", state.record_id),
        _link(f"health:{head.document['health']}", "c201_ui01_2", state.record_id),
    ]
    omissions = [ROWS_NOT_ACQUIRED]
    if not own:
        omissions += [ADMISSION_WITHHELD, "provenance_withheld"]
    elif admission is not None:
        lifecycle = {} if policy is None else policy[1]
        if policy is not None:
            links.append(_link("f1_policy_epoch", "c201_ui06_5", str(policy[0])))
        for version in admission.resources:
            stage = lifecycle.get(version, "unknown")
            links.append(_link(f"use_resource:{stage}", "c201_ui06_5",
                               f"{version.id}@{version.version}"))  # fmt: skip
        for review in admission.reviews:
            rel = f"use_review:{review.evaluation.act}:{review.evaluation.result}"
            links.append(_link(rel, "c201_ui06_5", review.evaluation.id))
        for artifact in dict.fromkeys(p.artifact_id for p in admission.proposals):
            links.append(_link("admission_proposal", "e201_authoring_read", artifact))
        for relied in reliance:
            links.append(_link(f"reliance:{relied.state}", "c201_ui06_7",
                               f"{relied.resource.id}@{relied.resource.version}"))  # fmt: skip
        if policy is None:
            omissions.append("policy_state_unavailable")
    kept = _kept(links, omissions)
    return {
        "ref": wire(head.ref).wire(),
        "etag": etag(state, admission),
        "lifecycle": str(head.document["readiness"]),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial",
        "omissions": sorted(set(omissions)),
        "actions": actions,
        "links": kept,
    }


def history(
    events: tuple[AdmissionEvent, ...],
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> list[dict[str, Any]]:
    """The candidate's admission events as E201 ``HistoryEntry`` values, in order."""
    return [
        {
            "sequence": event.sequence,
            "at": wire_time(event.at),
            "actor_display": actor_display(event.actor, reader, key),
            "action": event.action,
            "before_ref": None if event.before is None else ref(event.before).wire(),
            "after_ref": None if event.after is None else ref(event.after).wire(),
            "operation_id": receipt(event.command_id) or "withheld",
            "evidence_refs": [ref(c).wire() for c in event.basis],
            "outstanding_obligation_refs": [ref(c).wire() for c in event.remaining],
        }
        for event in events
    ]


def proposal_state(
    versions: tuple[ProposalVersion, ...],
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of an admission proposal (a draft: lifecycle ``draft``)."""
    head = versions[-1]
    prerequisite = [ref(head.ref)]
    omissions: list[str] = []
    links = _kept(
        [
            _link("candidate", "c201_ui06_2", head.candidate_id),
            *(
                _link("version", "e201_authoring_read", f"{v.artifact_id}@{v.number}")
                for v in versions
            ),
        ],
        omissions,
    )
    return {
        "ref": ref(head.ref).wire(),
        "etag": f'"{head.artifact_id}.{head.number}.{head.digest[:16]}"',
        "lifecycle": "draft",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": [
            action(catalog, grant, op, None, OWNER_ROLE, prerequisite)
            for op in ("c201_ui06_6", "c201_ui06_7")
        ],
        "links": links,
    }


def authored_document(
    version: ProposalVersion, reader: GrantScope, key: DigestKey
) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one admission proposal version."""
    return {
        "kind": version.ref.kind,
        "artifact_ref": ref(version.ref).wire(),
        "body": plain(version.body.document()),
        "created_at": wire_time(version.created_at),
        "author_id": actor_display(version.author, reader, key),
        "previous_ref": None if version.previous is None else ref(version.previous).wire(),
    }
