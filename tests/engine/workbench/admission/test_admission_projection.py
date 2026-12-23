"""The candidate projection: a retired candidate offers no use review or proposal (its
activation decision, which may suspend, stays), and a link is never truncated (ADR-141 §§3, 6)."""

from __future__ import annotations

from engine.workbench.admission import projection
from tests.engine.workbench.admission.support import CANDIDATES
from tests.support.source_catalog import REALM


def test_a_retired_candidate_offers_no_use_review_or_proposal(admission_world) -> None:
    world = admission_world
    candidate = world.create_candidate()
    world.base.catalog.retire_object(
        REALM, candidate, world.base.head(candidate), ({"kind": "retirement-note"},), "author",
        "cmd-retire", world.base.tick(), tenant_id=world.tenant(),
    )  # fmt: skip
    state = world.json(f"{CANDIDATES}/{candidate}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert actions["c201_ui06_5"] == ("blocked", "record_retired")
    assert actions["c201_ui06_6"] == ("blocked", "record_retired")
    assert actions["c201_ui06_7"] == ("available", None)


def test_an_over_long_link_is_withheld_never_cut() -> None:
    omissions: list[str] = []
    long_id = "r" * (projection.LINK_LIMIT + 1)
    links = projection._kept(
        [projection._link("history", "c201_ui06_3", "c1"),
         projection._link("version", "e201_authoring_read", long_id)],
        omissions,
    )  # fmt: skip
    assert links == [{"rel": "history", "operation_id": "c201_ui06_3", "resource_id": "c1"}]
    assert omissions == [projection.LINK_WITHHELD]
    assert projection._link("r" * (projection.LINK_LIMIT + 1), "c201_ui06_3", "c1") is None
