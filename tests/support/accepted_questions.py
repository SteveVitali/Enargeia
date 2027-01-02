"""Accepted assertions in memory, as ``engine.reconciliation`` reads them, for the reader's tests,
its routes and the browser server. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef, encode
from engine.reconciliation import (
    AcceptedQuestions,
    Attached,
    PredicateFacts,
    Question,
    Row,
    Unread,
)
from engine.semantic_acceptance import AcceptedAssertion, AssertionIdentity
from engine.semantic_eligibility import StoredControls
from engine.semantic_rules import freeze

from .canonical_commits import FixtureUse, available_witness
from .normalization import AT, Asked
from .reconciliation import ONE, proposal, text
from .release_holds import NO_HOLDS
from .semantic_eligibility import TENANT, FakeConnection

Doc = dict[str, Any]
CAUSE: Final = "superseded"


def question_id(tenant: str, body: Mapping[str, Any]) -> str:
    named = [tenant, body["subject"], body["predicate"], body["valid_extent"]]
    return hashlib.sha256(encode(named)).hexdigest()


@dataclass
class Held:
    """One accepted assertion of a tenant, in a group of its own unless it names another's."""

    tenant: str
    row: Row
    body: Doc

    @property
    def accepted(self) -> AcceptedAssertion:
        digest = hashlib.sha256(encode([self.row.identity.assertion_id, self.body])).hexdigest()
        envelope = freeze({"proposal": self.body, "record_digest": digest})
        return AcceptedAssertion(self.row.identity, self.body["effect_id"], self.row.scope_id,
                                 self.row.sequence, "lossless", envelope)  # fmt: skip


@dataclass
class Questions(Asked):
    """``QuestionRecords`` in memory, the latest accepted last. A group named in ``unreadable`` is
    refused, as one whose stored rows contradict each other."""

    held: list[Held] = field(default_factory=list)
    observations: dict[str, Doc] = field(default_factory=dict)
    attachments: list[tuple[str, Attached]] = field(default_factory=list)
    broken: set[str] = field(default_factory=set)  # attachments whose rows do not agree
    corrections: set[str] = field(default_factory=set)
    unreadable: set[str] = field(default_factory=set)
    known: PredicateFacts | None = ONE
    marks: dict[str, int] = field(default_factory=dict)  # a scope's last commit, if a later one
    forgotten: set[str] = field(default_factory=set)  # scopes whose commits' requirements are gone

    def accept(
        self, name: str, value: str = "Issued", *, scope: str = "A", version: str = "1",
        tenant: str = TENANT, use: str | None = None, group: str | None = None,
        **members: Any,
    ) -> str:  # fmt: skip
        """Accept the assertion ``name`` with the next sequence of ``scope``, under the use
        ``use`` (its own: ``use-<name>``). Returns the ID of its question."""
        body = proposal() | {"value": text(value)}
        body["current_policy_binding"]["f1_evaluation"]["id"] = use or f"use-{name}"
        observation = f"observation-{name}"
        body["support"][0]["observation_ref"]["id"] = observation
        self.observe(observation)
        body |= members
        sequence = 1 + self.high_water(None, [scope])[scope]
        question = Question(question_id(tenant, body), body["subject"], body["predicate"],
                            body["valid_extent"])  # fmt: skip
        row = Row(question, AssertionIdentity(name, version), scope, sequence,
                  group or f"group-{name}-{version}", body["current_policy_binding"],
                  None, None)  # fmt: skip
        self.held.append(Held(tenant, row, body))
        return row.question_id

    def observe(self, name: str, origin: str | None = None, resource: str = "r") -> None:
        self.observations[name] = {
            "id": name, "origin_observation_id": origin,
            "resource_ref": {"id": resource, "version": "1"},
        }  # fmt: skip

    def attach(self, name: str, assertion: str, *observed: str) -> None:
        """Accept the attachment ``name`` of the observations with the next commit, under a use of
        its own (``use-<name>``)."""
        held = next(h for h in self.held if h.row.identity.assertion_id == assertion)
        for observation in observed:
            if observation not in self.observations:
                self.observe(observation)
        scope = held.row.scope_id
        body = {"observation_refs": [{"kind": "C201.NativeObservationV2", "id": o}
                                     for o in observed]}  # fmt: skip
        ref = VersionRef("SupportAttachment", name, "1", "b" * 64)
        sequence = 1 + self.high_water(None, [scope])[scope]
        use: Doc = proposal()["current_policy_binding"]
        use["f1_evaluation"]["id"] = f"use-{name}"
        attached = Attached(ref, held.accepted.ref, scope, sequence, freeze(body), (freeze(use),))
        self.attachments.append((held.tenant, attached))

    def close(self, name: str) -> None:
        held = next(h for h in self.held if h.row.identity.assertion_id == name)
        scope = held.row.scope_id
        at = 1 + self.high_water(None, [scope])[scope]
        held.row = replace(held.row, closed_at=at, cause=CAUSE)

    # --- what the reader asks -------------------------------------------------------------------

    def _rows(self, tenant: str, holds: Callable[[Held], bool], most: int) -> list[Row]:
        found = [h.row for h in reversed(self.held) if h.tenant == tenant and holds(h)]
        return found[:most]

    def listed(self, conn: Any, tenant_id: str, only: str | None, most: int) -> Sequence[Row]:
        def named(held: Held) -> bool:
            body, row = held.body, held.row
            ids = (body["subject"]["id"], body["predicate"]["id"], row.identity.assertion_id,
                   row.question_id)  # fmt: skip
            return only is None or only in ids

        found: Sequence[Row] = self.ask("listed", lambda: self._rows(tenant_id, named, most))
        return found

    def versions(
        self, conn: Any, tenant_id: str, assertion_id: str, most: int
    ) -> Sequence[Row]:  # fmt: skip
        return self._rows(tenant_id, lambda h: h.row.identity.assertion_id == assertion_id, most)

    def question(self, conn: Any, tenant_id: str, question_id: str) -> Question | None:
        def answer() -> Question | None:
            named = (h.row.question for h in self.held
                     if (h.tenant, h.row.question_id) == (tenant_id, question_id))  # fmt: skip
            return next(named, None)

        found: Question | None = self.ask("question", answer)
        return found

    def beside(
        self, conn: Any, tenant_id: str, question: Question, cut: Mapping[str, int] | None,
        most: int,
    ) -> Sequence[Row]:  # fmt: skip
        def named(held: Held) -> bool:
            scope = held.row.scope_id
            by = cut is None or scope not in cut or held.row.sequence <= cut[scope]
            same = held.body["predicate"]["id"] == question.predicate["id"]
            return by and same and held.body["subject"] == question.subject

        found: Sequence[Row] = self.ask("beside", lambda: self._rows(tenant_id, named, most))
        return found

    def facts(self, conn: Any, question: Question) -> PredicateFacts | None:
        return self.known

    def group(self, conn: Any, tenant_id: str, group_id: str) -> Sequence[AcceptedAssertion]:
        self.asked.append(f"group {group_id}")
        if group_id in self.unreadable:
            raise CommitRefusal("accepted_group_incomplete", "unavailable", group_id)
        return [h.accepted for h in self.held if h.row.group_id == group_id]

    def observation(self, conn: Any, tenant_id: str, observation_id: str) -> Doc | None:
        return self.observations.get(observation_id)

    def corrected(self, conn: Any, tenant_id: str, observation_ids: Sequence[str]) -> set[str]:
        return self.corrections & set(observation_ids)

    def attached(
        self, conn: Any, tenant_id: str, assertions: Sequence[AcceptedAssertion],
        cut: Mapping[str, int], most: int,
    ) -> tuple[Attached | Unread, ...]:  # fmt: skip
        named = {a.ref for a in assertions}
        found: tuple[Attached | Unread, ...] = self.ask("attached", lambda: tuple(
            Unread("attachment_rows_differ", a.ref.id, a.scope_id, a.uses)
            if a.ref.id in self.broken else a
            for t, a in self.attachments if t == tenant_id and a.assertion in named
            and a.sequence <= cut.get(a.scope_id, 0)
        )[:most])  # fmt: skip
        return found

    def coherent(self, conn: Any, cut: Mapping[str, int]) -> bool | None:
        """As D201 judges it: no future commit, and an atomic group whole or not at all."""
        if set(cut) & self.forgotten:
            return None
        inside = {h.row.group_id for h in self.held
                  if h.row.sequence <= cut.get(h.row.scope_id, 0)}  # fmt: skip
        whole = all(h.row.sequence <= cut.get(h.row.scope_id, 0)
                    for h in self.held if h.row.group_id in inside)  # fmt: skip
        return whole and all(n <= self.high_water(conn, [s])[s] for s, n in cut.items())

    def high_water(self, conn: Any, scope_ids: Iterable[str]) -> dict[str, int]:
        marks = dict.fromkeys(scope_ids, 0)
        used = [(h.row.scope_id, n) for h in self.held
                for n in (h.row.sequence, h.row.closed_at or 0)]  # fmt: skip
        used += [(a.scope_id, a.sequence) for _, a in self.attachments]
        for scope, sequence in (*used, *self.marks.items()):
            if scope in marks:
                marks[scope] = max(marks[scope], sequence)
        return marks

    def times(self, conn: Any, cuts: Iterable[tuple[str, int]]) -> dict[tuple[str, int], datetime]:
        return {cut: AT + timedelta(minutes=cut[1]) for cut in cuts}


@dataclass
class QuestionWorld:
    """The reader over ``records``, with the fixture's use gate and control."""

    records: Questions = field(default_factory=Questions)
    use: FixtureUse = field(default_factory=FixtureUse)
    dependence: Any = None
    policies: Any = None
    witness: Any = available_witness
    holds: Any = NO_HOLDS
    conn: Any = field(default_factory=FakeConnection)

    def reader(self) -> AcceptedQuestions:
        generations: Any = SimpleNamespace()
        controls = StoredControls(self.witness, generations)
        return AcceptedQuestions(
            self.records, self.use, controls, self.holds, self.dependence, self.policies
        )
