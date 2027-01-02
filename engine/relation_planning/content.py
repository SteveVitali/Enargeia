"""The ``relation_plans`` of accepted content (ADR-312 §4): ``RelationHandler`` judges them inside
the canonical transaction, ``RelationRows`` keeps them.

An accepted plan is the record of why an edge was accepted; the edge is its ``effect``, and the one
writer of assertions writes that from ``assertion_effects``. So each plan must be a recorded one
that is supported again now, and its effect must be exactly one assertion of the same change, owned
by the same scope. A candidate, an abstention, a contradiction and a plan without an effect never
enter accepted content.

Who stages a change need not come through ``PlanApplication``, so what that shows is shown here
again, inside the transaction: nothing else of the plan's question is open or accepted, in this
process and in the stored rows of the owning scope, whose lock the kernel holds; and the uses that
the plan's facts were read under are current and no open repair holds a record that it names. The
act itself asks the use of the assertion (``AssertionHandler``, the same binding in the same scope)
and asks no repair: that one use is not asked twice (ADR-314 §7).

No contract table holds a plan: it is kept as an artifact and bound to its
commit (canonical §11.3, ``accepted_artifact`` "binds ... plans ... to actual commits").
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.canonical_commits import (
    ChangeProposal,
    CommitRefusal,
    Disposition,
    accept_artifact,
    store_artifact,
)
from engine.canonical_content import ContentContext, ContentItem, Judgement
from engine.codec import VersionRef, encode
from engine.schemas import D202
from engine.semantic_acceptance import Proposed, stated_retention
from engine.semantic_eligibility import PredicateOwners
from engine.semantic_proposals import ProposalRefusal
from engine.semantic_rules import plain

from .applying import CATEGORY
from .plans import RelationPlans
from .questions import ACCEPTED, QUESTION, question_of
from .records import PLAN, Connection, Doc, Node, Use
from .telling import PlanRelease

PRODUCER: Final = "engine.relation_planning"
ASSERTIONS: Final = "assertion_effects"
_STORED: Final = (
    b"SELECT a.body, a.digest, c.knowledge_sequence FROM engine_p2.accepted_artifact c"
    b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
    b" WHERE c.scope_id = %s AND c.kind = %s AND c.artifact_id = %s AND c.version = %s"
)
_ACCEPTED: Final = (
    b"SELECT c.artifact_id FROM engine_p2.accepted_artifact c"
    b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
    b" WHERE c.scope_id = %s AND c.kind = %s AND " + QUESTION + b" = %s::jsonb LIMIT 1"
)
_DISPOSITIONS: Final[Mapping[str, Disposition]] = {
    "stale": "stale", "conflict": "conflict", "forbidden": "forbidden", "invalid": "invalid",
}  # fmt: skip


def _require(holds: bool, code: str, disposition: Disposition, detail: str = "") -> None:
    if not holds:
        raise CommitRefusal(code, disposition, detail)


@dataclass(frozen=True, slots=True)
class RelationHandler:
    """The ``ContentHandler`` of relation plans (module docstring). ``realm``: the installer's."""

    handler: VersionRef
    release: PlanRelease
    realm: str
    predicates: PredicateOwners

    @property
    def plans(self) -> RelationPlans:
        return self.release.plans

    @property
    def category(self) -> str:
        return CATEGORY

    def judge(
        self, conn: Connection, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        effects = {i.body["effect_id"]: plain(i.body) for i in context.union.of(ASSERTIONS)}
        owners = dict[str, str]()
        for item in items:
            body = plain(item.body)
            name, effect = str(body["artifact"]["id"]), body["effect"]
            owner = self.predicates.owner(body["predicate"])
            self._require_recorded(conn, context, body, owner)
            _require(effect is not None, "plan_without_effect", "invalid", name)
            effect_id = effect["effect_id"]
            _require(effects.get(effect_id) == effect, "plan_effect_differs", "invalid", name)
            if owner is None:
                raise CommitRefusal("predicate_owner_unregistered", "unavailable", name)
            asked = encode(question_of(body)).decode()
            held = conn.execute(_ACCEPTED, (owner, PLAN, asked)).fetchone()
            _require(held is None, ACCEPTED, "conflict", name)
            owners[item.key] = owner
        return Judgement(owners)

    def _require_recorded(
        self, conn: Connection, context: ContentContext, body: dict[str, Any], owner: str | None
    ) -> None:
        name = str(body["artifact"]["id"])
        found = self.plans.recorded(self.realm, body["artifact"], tenant_id=context.tenant_id)
        if found is None or found.body() != body:
            raise CommitRefusal("plan_unrecorded", "invalid", name)
        effect: Doc = body["effect"] or {}
        own = owner, effect.get("current_policy_binding")  # asked by the act itself

        def may_use(uses: Sequence[Use], nodes: Sequence[Node]) -> bool | None:
            asked = [u for u in uses if (u.scope_id, plain(u.binding)) != own]
            return self.release.standing(conn, context.tenant_id, asked, nodes, context.now)

        try:
            self.plans.require_current(self.realm, found, context.now, may_use)
        except ProposalRefusal as refusal:
            disposition = _DISPOSITIONS.get(refusal.kind, "unavailable")
            raise CommitRefusal(refusal.code, disposition, name) from None


@dataclass(frozen=True, slots=True)
class RelationRows:
    """The ``ContentRows`` of relation plans: one artifact each, bound to the plan's commit."""

    @property
    def category(self) -> str:
        return CATEGORY

    def activations(
        self, conn: Connection, items: Sequence[Mapping[str, Any]], tenant_id: str
    ) -> list[Mapping[str, Any]]:
        """A plan rests on the activation of its effect."""
        return [item["effect"]["activation_ref"] for item in items]

    def write(
        self, conn: Connection, item: Mapping[str, Any], commit: tuple[str, int],
        change: ChangeProposal,
    ) -> None:  # fmt: skip
        row = conn.execute(b"SELECT clock_timestamp()").fetchone()
        if row is None:
            raise CommitRefusal("clock_unavailable", "unavailable")
        try:
            stored = store_artifact(
                conn, commit[0], plain(item), producer=PRODUCER,
                producer_ref=change.references["validator_version"].to_json(),
                retention_ref=stated_retention(change.body(), commit[0])[0], recorded_at=row[0],
                schema=D202,
            )  # fmt: skip
            _require(accept_artifact(conn, stored) == commit, "plan_commit", "unavailable")
        except psycopg.errors.UniqueViolation:
            raise CommitRefusal("identifier_conflict", "conflict", "a plan is stored") from None
        except (psycopg.IntegrityError, psycopg.DataError) as error:
            name = type(error).__name__
            raise CommitRefusal("accepted_row_refused", "invalid", name) from None

    def require_written(
        self, conn: Connection, items: Sequence[Proposed], commits: Mapping[str, int],
        tenant_id: str,
    ) -> None:  # fmt: skip
        for item in items:
            ref = item.body["artifact"]
            named = (item.scope_id, PLAN, ref["id"], ref["version"])
            row = conn.execute(_STORED, named).fetchone()
            exact = row is not None and (plain(row[0]), row[1], row[2]) == (
                plain(item.body), ref["digest"], commits.get(item.scope_id)
            )  # fmt: skip
            _require(exact, "plan_rows_differ", "unavailable", str(ref["id"]))


__all__ = ["RelationHandler", "RelationRows"]
