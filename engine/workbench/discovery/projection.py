"""The C201-UI05/UI07 read shapes: a campaign's E201 ``ResourceState`` and ``HistoryEntry`` values,
a catalog object's metadata freshness state, and a metadata check draft's ``ResourceState`` and
``AuthoredDocument``.

A campaign is its tenant's own record (another tenant's is absent, never shown), so every read
here is the owning tenant's; the documents are deep copies, never the registry's own values.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.discovery import (
    CAMPAIGN_SCHEMA,
    CHECK_SCHEMA,
    OBSERVATION_SCHEMA,
    CampaignEvent,
    CampaignState,
    CampaignVersion,
    CheckVersion,
    Observation,
)
from engine.security import DigestKey
from engine.use_policy import parse_time

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

OWNER_ROLE: Final = "catalog operator"
WITHHELD_OPERATION: Final = "withheld"
CAMPAIGN_ACTIONS: Final = (
    "c201_ui05_5", "c201_ui05_6", "c201_ui05_7", "c201_ui05_8", "c201_ui05_9",
)  # fmt: skip
_REVISABLE: Final = frozenset({"draft", "ready", "paused", "blocked"})


def campaign_ref(version: CampaignVersion) -> Ref:
    """The E201 ``Ref`` of a campaign version."""
    return Ref(CAMPAIGN_SCHEMA, str(version.ref["kind"]), version.campaign_id, version.number,
               version.digest)  # fmt: skip


def check_ref(version: CheckVersion) -> Ref:
    return Ref(CHECK_SCHEMA, "MetadataCheckDraft", version.artifact_id, version.number,
               version.digest)  # fmt: skip


def etag(state: CampaignState) -> str:
    head = state.head
    return f'"{state.campaign_id}.{head.number}.{head.digest[:16]}"'


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id[:256]}


def _blocked(operation_id: str, state: str, open_iteration: bool) -> str | None:
    """Why the campaign's ``operation_id`` cannot run in ``state`` (``None``: it can)."""
    if operation_id == "c201_ui05_5":
        return None if state in _REVISABLE else f"campaign_{state}"
    if operation_id == "c201_ui05_6":
        return None if state == "ready" else (
            "budget_execution_disabled" if state == "blocked" else f"campaign_{state}"
        )  # fmt: skip
    if operation_id == "c201_ui05_7":
        return None if state in ("ready", "running", "blocked") else f"campaign_{state}"
    if operation_id == "c201_ui05_8":
        return None if state == "paused" else f"campaign_{state}"
    return None if state != "cancelled" else "campaign_cancelled"


def campaign_state(
    state: CampaignState,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
    candidates: tuple[str, ...],
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one campaign for its own tenant."""
    head = state.head
    lifecycle = str(head.document["state"])
    prerequisite = [campaign_ref(head)]
    actions = [
        action(catalog, grant, op, _blocked(op, lifecycle, state.open_iteration is not None),
               OWNER_ROLE, prerequisite)
        for op in CAMPAIGN_ACTIONS
    ]  # fmt: skip
    links = [
        _link("history", "c201_ui05_3", state.campaign_id),
        _link("frontier", "c201_ui05_10", state.campaign_id),
        *(_link(f"iteration_{i.state}", "c201_ui05_10", i.iteration_id) for i in state.iterations),
        *(_link("candidate", "c201_ui01_2", c) for c in candidates),
    ]
    omissions = ["iteration_running"] if state.open_iteration is not None else []
    return {
        "ref": campaign_ref(head).wire(),
        "etag": etag(state),
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": actions,
        "links": links[:1000],
    }


def campaign_document(version: CampaignVersion) -> dict[str, Any]:
    document: dict[str, Any] = copy.deepcopy(dict(version.document))
    return document


def history(
    state: CampaignState,
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> list[dict[str, Any]]:
    """The campaign's events as E201 ``HistoryEntry`` values, in order."""
    by_number = {v.number: v for v in state.versions}
    return [_entry(e, by_number, receipt, reader, key) for e in state.events]


def _entry(
    event: CampaignEvent,
    versions: Mapping[str, CampaignVersion],
    receipt: Callable[[str], str | None],
    reader: GrantScope,
    key: DigestKey,
) -> dict[str, Any]:
    def ref(raw: Mapping[str, Any] | None) -> dict[str, str] | None:
        version = None if raw is None else versions.get(str(raw["version"]))
        return None if version is None else campaign_ref(version).wire()

    return {
        "sequence": event.sequence,
        "at": wire_time(event.at),
        "actor_display": actor_display(event.actor_id, reader, key),
        "action": event.action[:256],
        "before_ref": ref(event.before),
        "after_ref": ref(event.after),
        "operation_id": receipt(event.command_id) or WITHHELD_OPERATION,
        "evidence_refs": [dict(r) for r in event.basis],
        "outstanding_obligation_refs": [],
    }


def freshness_state(
    observation: Observation,
    chain_length: int,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of a catalog object's latest metadata observation: lifecycle
    ``current`` while every current field is within its check contract, ``stale`` once one is
    due, ``unknown`` when no field is current; its omissions say why a 304 renewed nothing."""
    fields = observation.document["fields"]
    current = [f for f in fields if f["freshness"] == "current_for_check_contract"]
    due = [f for f in current if parse_time(f["next_due_at"]) <= now]
    lifecycle = "unknown" if not current else ("stale" if due else "current")
    omissions = [*observation.omissions, *(["check_due"] if due else [])]
    ref = Ref(OBSERVATION_SCHEMA, "MetadataObservation", observation.observation_id)
    return {
        "ref": ref.wire(),
        "etag": f'"{observation.observation_id}.{chain_length}"',
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": [action(catalog, grant, "c201_ui07_2", None, OWNER_ROLE)],
        "links": [_link("catalog_object", "c201_ui01_2", observation.object_id)],
    }


def observation_document(observation: Observation) -> dict[str, Any]:
    document: dict[str, Any] = copy.deepcopy(dict(observation.document))
    return document


def check_state(
    versions: tuple[CheckVersion, ...], grant: GrantScope, catalog: Catalog, now: datetime
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of a metadata check draft (lifecycle ``draft``)."""
    head = versions[-1]
    return {
        "ref": check_ref(head).wire(),
        "etag": f'"{head.artifact_id}.{head.number}.{head.digest[:16]}"',
        "lifecycle": "draft",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [],
        "actions": [action(catalog, grant, "c201_ui07_2", None, OWNER_ROLE, [check_ref(head)])],
        "links": [
            _link("version", "e201_authoring_read", f"{v.artifact_id}@{v.number}") for v in versions
        ],
    }


def check_document(
    version: CheckVersion, previous: CheckVersion | None, reader: GrantScope, key: DigestKey
) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one metadata check draft version."""
    return {
        "kind": "MetadataCheckDraft",
        "artifact_ref": check_ref(version).wire(),
        "body": copy.deepcopy(dict(version.body)),
        "created_at": wire_time(version.at),
        "author_id": actor_display(version.author, reader, key),
        "previous_ref": None if previous is None else check_ref(previous).wire(),
    }
