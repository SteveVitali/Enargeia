"""F-055 (D-SEM01B-8, D-SEM02A-5): the shared transport refuses request bodies over 16 KiB. As a
client encodes them, the journey's one-edge mapping proposal (about 5.0 KB), its joinability
proposal (about 4.9 KB) and an extension draft with a three-predicate signature (about 3.7 KB) fit;
each mapping edge adds about 2.3 KB, so a proposal of five edges (about 14.3 KB) fits and one of
six (about 16.6 KB) is refused by the transport before any handler runs (nothing is recorded). The
transport is not changed here (D-SEM01C-6 records the measurement)."""

from __future__ import annotations

import copy
import json
from typing import Any

from engine.workbench.settings import DATA_UPLOAD_MAX_MEMORY_SIZE
from tests.engine.workbench.semantic_proposals.support import (
    MAPPINGS,
    ProposalRouteWorld,
    context_body,
)
from tests.support.ontology import permits
from tests.support.semantic_proposals import extension_body


def wire_size(world: ProposalRouteWorld, body: Any) -> int:
    sent = {"context": context_body(world.tenant, "semantic proposals"), "input": body}
    return len(json.dumps(sent).encode())  # as the test client encodes it


def _edges(world: ProposalRouteWorld, count: int) -> dict[str, Any]:
    body = world.world.mapping_body()
    edge = body["edges"][0]
    body["edges"] = [dict(copy.deepcopy(edge), edge_id=f"edge-{i}") for i in range(count)]
    return body


def test_realistic_proposal_commands_fit(proposal_routes: ProposalRouteWorld) -> None:
    world = proposal_routes
    sizes = {
        "mapping": wire_size(world, world.world.mapping_body()),
        "mapping-5": wire_size(world, _edges(world, 5)),
        "join": wire_size(world, world.world.join_body()),
        "extension": wire_size(world, extension_body(proposed_signature=permits())),
    }
    assert all(size < DATA_UPLOAD_MAX_MEMORY_SIZE for size in sizes.values()), sizes
    response, _, _, _ = world.command("sem_c04_4", _edges(world, 5))
    assert response.status_code == 202, response.content


def test_a_mapping_over_the_transport_limit_is_refused_before_any_handler(
    proposal_routes: ProposalRouteWorld,
) -> None:
    world = proposal_routes
    body = _edges(world, 6)
    assert wire_size(world, body) > DATA_UPLOAD_MAX_MEMORY_SIZE
    response, _, _, _ = world.command("sem_c04_4", body)
    assert response.status_code == 400, response.content
    assert world.json(MAPPINGS)["items"] == []
