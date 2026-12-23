"""The deterministic initial rank (C201 §6): due rechecks before known enumeration before new
candidates, except that new candidates take their explicit exploration share so refresh never
starves discovery; inside a tier the cell and then the origin with the fewest steps go first; every
input is written into the explanation."""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.discovery import Frontier, FrontierLimits
from tests.support.use_policy import T0


def _frontier(share: float, entries: list[tuple[str, int, str]]) -> Frontier:
    counter = iter(range(1000))
    limits = FrontierLimits(5, 5, 50, share, share == 0, {})
    frontier = Frontier("it", limits, lambda prefix: f"{prefix}-{next(counter):03d}")
    for locator, tier, cell in entries:
        frontier.insert_start(locator, seed_id="s", cell={"id": cell}, reason="r", tier=tier,
                              candidate_kind=None, route_ref={}, at=T0)  # fmt: skip
    frontier.claim_fence("job", 1)
    return frontier


def _order(frontier: Frontier) -> list[str]:
    taken = []
    while (view := frontier.select(T0)) is not None:
        frontier.lease(view.entry_id, "job", 1)
        frontier.block(view.entry_id, "terminal", "taken")
        taken.append(view.locator)
    return taken


def _tiers(share: float) -> list[str]:
    known = [(f"https://k.test/{i}", 2, "c") for i in range(3)]
    new = [(f"https://n.test/{i}", 3, "c") for i in range(3)]
    return [locator.split("/")[2][0] for locator in _order(_frontier(share, known + new))]


@pytest.mark.parametrize(
    ("share", "expected"),
    [(0.5, "nknknk"), (0.25, "nkkknn"), (1.0, "nnnkkk")],
)
def test_new_candidates_take_their_exploration_share(share: float, expected: str) -> None:
    assert "".join(_tiers(share)) == expected


def test_without_exploration_known_enumeration_goes_first() -> None:
    known = [(f"https://k.test/{i}", 2, "c") for i in range(2)]
    frontier = _frontier(0, [("https://n.test/0", 3, "c"), *known])
    assert _order(frontier) == ["https://k.test/0", "https://k.test/1", "https://n.test/0"]


def test_a_due_recheck_goes_before_enumeration() -> None:
    frontier = _frontier(0.5, [("https://k.test/0", 2, "c"), ("https://r.test/0", 0, "c")])
    assert _order(frontier)[0] == "https://r.test/0"


def test_steps_are_fair_across_cells_then_origins() -> None:
    entries = [("https://a.test/1", 2, "big"), ("https://a.test/2", 2, "big"),
               ("https://b.test/1", 2, "big"), ("https://c.test/1", 2, "small")]  # fmt: skip
    assert _order(_frontier(0.5, entries)) == [
        "https://a.test/1", "https://c.test/1", "https://b.test/1", "https://a.test/2",
    ]  # fmt: skip


def test_an_entry_not_yet_due_is_not_selected() -> None:
    frontier = _frontier(0.5, [("https://k.test/0", 2, "c")])
    view = frontier.view(frontier.views()[0].entry_id)
    assert view is not None
    frontier._entries[view.entry_id].next_eligible_at = T0 + timedelta(hours=1)  # fault seam
    assert frontier.select(T0) is None


def test_the_explanation_names_every_rank_input() -> None:
    frontier = _frontier(0.5, [("https://k.test/0", 2, "cell-a")])
    view = frontier.select(T0)
    assert view is not None
    assert view.explanation == (
        "tier 2 (known enumeration); cell cell-a had 0 prior steps; origin https://k.test had 0;"
        " exploration 0 of 0 steps against share 0.5"
    )
