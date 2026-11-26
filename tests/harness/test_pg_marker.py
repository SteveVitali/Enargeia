"""A test that reaches the PostgreSQL server must carry the ``pg`` marker, so the offline subset
(``-m "not pg"``) never runs a database test by accident. The root conftest's collection hook
fails the session on any such test; these cases drive its rule with stand-in items."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from tests.support.postgres import SERVER_FIXTURES, unmarked_server_tests


@dataclass
class Item:
    """The two things the rule reads from a collected item."""

    nodeid: str
    fixturenames: list[str]
    markers: set[str] = field(default_factory=set)

    def get_closest_marker(self, name: str) -> object | None:
        return name if name in self.markers else None


@pytest.mark.parametrize(
    ("item", "rejected"),
    [
        pytest.param(Item("direct", ["pg_cluster"]), True, id="direct-pg-cluster"),
        pytest.param(Item("dsn", ["pg_dsn"]), True, id="direct-pg-dsn"),
        pytest.param(
            Item("layered", ["storage_db", "pg_cluster", "pg_dsn"]), True, id="through-a-fixture"
        ),
        pytest.param(Item("marked", ["pg_cluster", "pg_dsn"], {"pg"}), False, id="marked"),
        pytest.param(Item("offline", ["tmp_path"]), False, id="offline"),
    ],
)
def test_the_rule_rejects_exactly_unmarked_server_tests(item: Item, rejected: bool) -> None:
    assert unmarked_server_tests([item]) == ([item.nodeid] if rejected else [])


def test_the_server_fixtures_are_the_harness_roots() -> None:
    """Every database fixture depends on one of these, so the closure check covers them all."""
    assert {"pg_dsn", "pg_cluster"} == SERVER_FIXTURES


def test_every_collected_server_test_is_marked(request: pytest.FixtureRequest) -> None:
    """The live session itself passed the hook: no collected item is an unmarked server test."""
    assert unmarked_server_tests(request.session.items) == []
