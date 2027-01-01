"""The ``relation_plans`` of accepted content (ADR-312 §4): ``RelationHandler`` judges them inside
the canonical transaction, ``RelationRows`` keeps them.

An accepted plan is the record of why an edge was accepted; the edge is its ``effect``, and the one
writer of assertions writes that from ``assertion_effects``. So each plan must be a recorded one
that is supported again now, and its effect must be exactly one assertion of the same change, owned
by the same scope. A candidate, an abstention, a contradiction and a plan without an effect never
enter accepted content. No contract table holds a plan: it is kept as an artifact and bound to its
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
from engine.codec import VersionRef
from engine.schemas import D202
from engine.semantic_acceptance import Proposed, stated_retention
from engine.semantic_eligibility import PredicateOwners
from engine.semantic_proposals import ProposalRefusal
from engine.semantic_rules import plain

from .applying import CATEGORY
from .plans import RelationPlans
from .records import PLAN, Connection

PRODUCER: Final = "engine.relation_planning"
ASSERTIONS: Final = "assertion_effects"
_STORED: Final = (
    b"SELECT a.body, a.digest, c.knowledge_sequence FROM engine_p2.accepted_artifact c"
    b" JOIN engine_p2.artifact_version a USING (scope_id, kind, artifact_id, version)"
    b" WHERE c.scope_id = %s AND c.kind = %s AND c.artifact_id = %s AND c.version = %s"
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
    plans: RelationPlans
    realm: str
    predicates: PredicateOwners

    @property
    def category(self) -> str:
        return CATEGORY

    def judge(
        self, conn: Connection, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        effects = {i.body["effect_id"]: plain(i.body) for i in context.union.of(ASSERTIONS)}
        owners, taken = dict[str, str](), set[str]()
        for item in items:
            body = plain(item.body)
            name, effect = str(body["artifact"]["id"]), body["effect"]
            self._require_recorded(context, body)
            _require(effect is not None, "plan_without_effect", "invalid", name)
            effect_id = effect["effect_id"]
            _require(effects.get(effect_id) == effect, "plan_effect_differs", "invalid", name)
            _require(effect_id not in taken, "plan_effect_repeated", "invalid", name)
            taken.add(effect_id)
            owner = self.predicates.owner(body["predicate"])
            if owner is None:
                raise CommitRefusal("predicate_owner_unregistered", "unavailable", name)
            owners[item.key] = owner
        return Judgement(owners)

    def _require_recorded(self, context: ContentContext, body: dict[str, Any]) -> None:
        name = str(body["artifact"]["id"])
        found = self.plans.recorded(self.realm, body["artifact"], tenant_id=context.tenant_id)
        if found is None or found.body() != body:
            raise CommitRefusal("plan_unrecorded", "invalid", name)
        try:
            self.plans.require_current(self.realm, found, context.now)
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
