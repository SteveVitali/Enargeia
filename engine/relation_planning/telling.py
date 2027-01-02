"""Who may be told of a relation plan (ADR-313).

A plan names records: both subjects, the observations it rests on and its contract. It may be told
while the contract is current for its owner, every ``derive`` use that its facts were read under is
current in its scope, and no open repair holds a record it names. ``UsesNow`` asks the last two; it
is the one statement of both, and a repair holds what the causal graph never heard of. The answer
is judged twice, as every read of accepted records is: from the snapshot, and again once the reader
is about to be told. Where nobody can say, nobody is told.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from engine.canonical_commits import UseGate
from engine.normalization import ReleaseHolds, UsesNow, Verdict, every, last_pass
from engine.semantic_eligibility import ObservedControl, StoredControls

from .plans import Plan, RelationPlans
from .records import Connection, Node, Use

Clock = Callable[[Connection], datetime]


@dataclass(frozen=True, slots=True)
class PlanRelease:
    """The judge of both readings."""

    plans: RelationPlans
    use: UseGate | None
    controls: StoredControls
    holds: ReleaseHolds | None

    def seen(
        self, conn: Connection, realm: str, tenant_id: str, plans: Iterable[Plan], now: datetime
    ) -> dict[str, Verdict]:  # fmt: skip
        """By the stored rows of the caller's snapshot."""
        uses = self._pass(conn, tenant_id, now, False, {})
        return {p.plan_id: self._told(uses, realm, p) for p in plans}

    def released(
        self, conn: Connection, realm: str, tenant_id: str, plans: Sequence[Plan], clock: Clock
    ) -> tuple[dict[str, Verdict], datetime]:
        """By the current witness and a clock read last; with the moment it was judged at."""
        last = self._last(conn, tenant_id, [u for p in plans for u in p.uses], clock)
        return {p.plan_id: self._told(last, realm, p) for p in plans}, last.now

    def may_use(
        self, conn: Connection, tenant_id: str, uses: Sequence[Use], nodes: Sequence[Node],
        clock: Clock,
    ) -> Verdict:  # fmt: skip
        """Whether a plan over these records may be recorded now."""
        return _stands(self._last(conn, tenant_id, uses, clock), uses, nodes)

    def standing(
        self, conn: Connection, tenant_id: str, uses: Sequence[Use], nodes: Sequence[Node],
        now: datetime,
    ) -> Verdict:  # fmt: skip
        """The same at a moment that is already fixed, as that of a canonical transaction."""
        scopes: dict[str, ObservedControl | None] = {}
        last = last_pass(lambda: self._pass(conn, tenant_id, now, True, scopes),
                         (use.scope_id for use in uses))  # fmt: skip
        return every([*(last.current(u.binding, u.scope_id) for u in uses),
                      *map(last.free, nodes)])  # fmt: skip

    def _last(self, conn: Connection, tenant_id: str, uses: Sequence[Use], clock: Clock) -> UsesNow:
        scopes: dict[str, ObservedControl | None] = {}
        return last_pass(
            lambda: self._pass(conn, tenant_id, clock(conn), True, scopes),
            (use.scope_id for use in uses),
        )

    def _pass(
        self, conn: Connection, tenant_id: str, now: datetime, witnessed: bool,
        scopes: dict[str, ObservedControl | None],
    ) -> UsesNow:  # fmt: skip
        return UsesNow(self.use, self.controls, self.holds, conn, tenant_id, now, witnessed, scopes)

    def _told(self, uses: UsesNow, realm: str, plan: Plan) -> Verdict:
        contract = self.plans.contract_current(realm, plan, uses.now)
        return every([contract, _stands(uses, plan.uses, plan.nodes)])


def _stands(uses: UsesNow, named: Sequence[Use], nodes: Sequence[Node]) -> Verdict:
    return every([*(uses.current(u.binding, u.scope_id) for u in named), *map(uses.free, nodes)])


__all__ = ["Clock", "PlanRelease"]
