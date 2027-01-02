"""Fixture answers to what a release asks of open repairs (``ReleaseHolds``)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

Named = tuple[str, str, str]


@dataclass(frozen=True)
class FixtureHolds:
    """``rule`` says of a thing whether it is held; as ``Held.blocks`` does."""

    rule: Callable[[Named], Any]

    def held(self, conn: Any, tenant_id: str) -> FixtureHolds:
        return self

    def blocks(self, node: Named, domain: str | None = None) -> Any:
        return self.rule(node)


NO_HOLDS = FixtureHolds(lambda node: False)
