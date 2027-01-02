"""Fixture answers to what a release asks of open repairs (``ReleaseHolds``)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

Named = tuple[str, str, str]


@dataclass(frozen=True)
class FixtureHolds:
    """``rule`` says of a thing whether it is held, as ``Held.blocks`` does; ``named`` whether a
    repair names it in a scope, as ``Held.names`` does; ``nothing``, that no repair holds
    anything."""

    rule: Callable[[Named], Any]
    named: Callable[[Named, str], Any] = lambda node, scope_id: False
    nothing: Any = False

    def held(self, conn: Any, tenant_id: str) -> FixtureHolds:
        return self

    def blocks(self, node: Named, domain: str | None = None) -> Any:
        return self.rule(node)

    def names(self, node: Named, scope_id: str) -> Any:
        return self.named(node, scope_id)


NO_HOLDS = FixtureHolds(lambda node: False, nothing=True)
