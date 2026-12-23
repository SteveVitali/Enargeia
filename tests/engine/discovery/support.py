"""Shared builders of the discovery tests: the C201 oracle over the discovery definitions, a
source that runs a hook while a read is in flight, and campaign revision and control helpers.

``oracle()`` is the one schema validator over the one registry extended with the C201 definitions
this library decodes or builds that the registry does not hold (``Campaign``, ``FrontierEntry``,
``MetadataObservation`` and their nested definitions): an independent check of the closed decoder
and the document builders, never a second production validator (as for the catalog, ADR-136 §2;
D-DISC01A-8).
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from functools import cache
from typing import Any

from engine.codec import load_pinned_json
from engine.discovery import Fetched, FetchRequest
from engine.schemas import C201, SchemaValidator, Selection, json_instance, schema_registry
from tests.support.admission import REALM, TENANT
from tests.support.discovery import DiscoveryWorld, FixtureSource
from tests.support.paths import REPO_ROOT

DEFINITIONS = (
    "Campaign",
    "FrontierEntry",
    "MetadataObservation",
    "FieldObservation",
    "BudgetBinding",
    "BudgetDimension",
    "UseEvaluationRef",
    "Clock",
)


@cache
def c201_defs() -> dict[str, Any]:
    raw = (REPO_ROOT / C201.path).read_bytes()
    document: dict[str, Any] = json_instance(load_pinned_json(raw, C201.sha256, C201.path))
    defs: dict[str, Any] = document["$defs"]
    return defs


@cache
def oracle() -> SchemaValidator:
    registered = schema_registry()
    missing = []
    for name in DEFINITIONS:
        try:
            registered.require(C201.uri, f"/$defs/{name}", version=C201.version, digest=C201.sha256)
        except Exception:
            missing.append(name)
    registry = registered.extend(
        "DISCOVERY-TEST-ORACLE", [Selection(C201, f"/$defs/{name}") for name in missing]
    )
    return SchemaValidator(registry)


def oracle_valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        instance, C201.uri, f"/$defs/{definition}", version=C201.version, digest=C201.sha256
    )
    return result.valid


class HookedSource(FixtureSource):
    """The synthetic portal, calling ``on_read(request, reads so far)`` after each answer (before
    the step commits it): a pause, revision, cancellation or expiry made while a read is in
    flight."""

    on_read: Callable[[FetchRequest, int], None] | None = None

    def fetch(self, request: FetchRequest) -> Fetched:
        answer = super().fetch(request)
        if self.on_read is not None:
            self.on_read(request, len(self.reads))
        return answer


def hooked(world: DiscoveryWorld) -> HookedSource:
    """Replace the world's source by a ``HookedSource`` over the same pages."""
    source = HookedSource(world.source.pages)
    world.source = world.campaigns.source = source
    return source


def revise(world: DiscoveryWorld, campaign_id: str, **changes: Any) -> Any:
    """Revise the campaign at its exact head with ``changes`` to its recorded document."""
    head = world.head(campaign_id)
    body = copy.deepcopy(dict(head.document))
    body.update(changes)
    world.keys += 1
    return world.campaigns.revise(REALM, campaign_id, body, "operator", f"cmd-{world.keys}",
                                  world.tick(), tenant_id=TENANT)  # fmt: skip


def control(world: DiscoveryWorld, campaign_id: str, action: str, **kwargs: Any) -> Any:
    world.keys += 1
    return world.campaigns.control(
        REALM, campaign_id, action, world.head(campaign_id).ref, "operator",
        f"cmd-{world.keys}", world.tick(), tenant_id=TENANT, **kwargs,
    )  # fmt: skip
