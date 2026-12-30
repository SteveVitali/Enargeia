"""The scenario and cost readout wire documents: their E201 ``ResourceState`` and refs.

A scenario's state names its exact head (``EconomicScenario`` ref) and offers one action, a new
version under the caller's exact permission (``e201_economicscenario_propose`` with
``expected_previous`` set to that head), and links to the head's readout. A readout's state names
the readout and keeps naming what it lacks: ``whole_cost_unknown`` while any category is unpriced
or any line is unknown, ``scenario_not_actual`` for a scenario readout (no line of it is a
receipt or a measurement), and first the omissions its producer disclosed beside it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.economics import ScenarioState

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import E201, action, wire_time

ROLE: Final = "economic scenario author"


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    version, digest = raw.get("version"), raw.get("digest")
    return Ref(
        str(raw.get("schema_uri", E201)),
        str(raw["kind"]),
        str(raw["id"]),
        None if version is None else str(version),
        None if digest is None else str(digest),
    )


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def scenario_state(
    state: ScenarioState, grant: GrantScope, operations: Catalog, now: datetime
) -> dict[str, Any]:
    head = state.head
    return {
        "ref": wire_ref(head.ref).wire(),
        "etag": f'"{str(head.ref["digest"])[:32]}-{head.ref["version"]}"',
        "lifecycle": "current",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [],
        "actions": [action(operations, grant, "e201_economicscenario_propose", None, ROLE)],
        "links": [_link("cost_readout", "e201_cost_inspect", str(head.readout_ref["id"]))],
    }


def readout_state(
    ref: Mapping[str, Any],
    document: Mapping[str, Any],
    grant: GrantScope,
    now: datetime,
    *,
    scenario_id: str | None,
    omissions: Sequence[str] = (),
) -> dict[str, Any]:
    omissions = list(omissions)
    if not document["whole_cost_known"]:
        omissions.append("whole_cost_unknown")
    if document["basis"] == "scenario":
        omissions.append("scenario_not_actual")
    links = [] if scenario_id is None else [
        _link("scenario", "e201_economicscenario_inspect", scenario_id)
    ]  # fmt: skip
    return {
        "ref": wire_ref(ref).wire(),
        "etag": f'"{ref["id"]}"',
        "lifecycle": document["basis"],
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": [],
        "links": links,
    }
