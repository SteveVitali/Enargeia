"""Assertions about one question, built from the landed fixture proposal (D202 example 12), and
owners a test can answer for. Synthetic only."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.codec import VersionRef
from engine.reconciliation.dependence import CAPTURE, Assignment, Node
from engine.reconciliation.judgement import judge
from engine.reconciliation.records import Judgement, PredicateFacts, Question, Statement

from .canonical_content import d202_example

Doc = dict[str, Any]
PRECISION: Final = {4: "year", 7: "month", 10: "day"}


def point(literal: str) -> Doc:
    """The D201 ``Point`` of a date, or of a moment (``2026-05-01T12:00:00Z``)."""
    if "T" in literal:
        return {"domain": "instant", "literal": literal, "precision": "second",
                "timezone_basis": None}  # fmt: skip
    return {"domain": "date", "literal": literal, "precision": PRECISION[len(literal)],
            "timezone_basis": None}  # fmt: skip


def period(lower: str | None, upper: str | None, **members: Any) -> Doc:
    """The D201 ``Extent`` of a state that holds from ``lower`` until ``upper``, if known."""
    ends = lower, upper
    states = ["unknown" if end is None else "known" for end in ends]
    values = [None if end is None else point(end) for end in ends]
    reason = "an end is not documented" if None in ends else None
    return {
        "shape": "state_interval", "lower": values[0], "upper": values[1],
        "lower_state": states[0], "upper_state": states[1], "bounds": "[)",
        "uncertainty_reason": reason,
    } | members  # fmt: skip


def at(literal: str) -> Doc:
    """The D201 ``Extent`` of one point of time, as precise as ``literal``."""
    return period(literal, literal, shape="point", bounds="closed_point")


YEAR: Final[Doc] = period("2026-01-01", "2027-01-01")
UNDATED: Final[Doc] = {
    "shape": "unknown", "lower": None, "upper": None, "lower_state": "unknown",
    "upper_state": "unknown", "bounds": "unknown", "uncertainty_reason": "not documented",
}  # fmt: skip
ONE: Final = PredicateFacts("one", "literal", "Permit")
MANY: Final = PredicateFacts("many", "literal", "Permit")
EVIDENCE: Final = (VersionRef("CopyEvidence", "evidence-1", "1", "e" * 64),)


def decimal(text: str, **members: Any) -> Doc:
    literal = {"kind": "decimal", "value": text, "unit": None, "currency": None,
               "quantity_scope": None} | members  # fmt: skip
    return {"kind": "literal", "literal": literal}


def text(value: str) -> Doc:
    return {"kind": "literal", "literal": {"kind": "text", "value": value}}


def proposal() -> Doc:
    """The fixture's status proposal, over a time that is known and without an anomaly."""
    body: Doc = copy.deepcopy(d202_example(12)["instance"]["emission_batch"]["proposals"][0])
    return body | {"valid_extent": YEAR, "anomaly_codes": []}


def statement(
    name: str, value: Doc | None = None, *, origin: str | None = None,
    resource: str | None = "r", selector: str = "/fields/status", **members: Any,
) -> Statement:  # fmt: skip
    """The assertion ``name`` of ``value``, read from the capture ``origin`` (its own)."""
    body = proposal()
    if value is not None:
        body["value"] = value
    body["support"][0]["observation_ref"]["id"] = f"observation-{name}"
    body["support"][0]["selector"] = selector
    return Statement(
        VersionRef("AssertionVersion", name, "1", "a" * 64), "A", 1, body | members,
        {f"observation-{name}": origin or f"capture-{name}"},
        None if resource is None else frozenset({resource}),
    )  # fmt: skip


def question(**members: Any) -> Question:
    body = proposal() | members
    return Question("question-1", body["subject"], body["predicate"], body["valid_extent"])


def judged(*statements: Statement, facts: PredicateFacts = ONE, **options: Any) -> Judgement:
    extent = statements[0].body["valid_extent"] if statements else YEAR
    return judge(question(valid_extent=extent), statements, facts, **options)


def copied(child: str, parent: str, **members: Any) -> Assignment:
    """``capture-<child>`` was copied from ``capture-<parent>``."""
    ref = VersionRef("DependenceAssignment", f"{child}-{parent}", "1", "d" * 64)
    ends = Node(CAPTURE, f"capture-{child}"), Node(CAPTURE, f"capture-{parent}")
    return Assignment(ref, "copy_of", *ends, EVIDENCE, ("A", 1), **members)


def names(refs: tuple[VersionRef, ...]) -> list[str]:
    return [r.id for r in refs]


def said(judgement: Judgement) -> dict[str, tuple[list[str], list[str]]]:
    """Each alternative by its literal's text: who supports it and who contradicts it."""
    return {
        str(a.value["literal"]["value"]): (names(a.support), names(a.contrary))
        for a in judgement.alternatives
    }


@dataclass
class Answers:
    """An owner that gives ``answer`` to every question, or raises it."""

    answer: Any = None
    asked: list[Any] = field(default_factory=list)

    def _give(self, *asked: Any) -> Any:
        self.asked.append(asked)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def assignments(self, conn: Any, tenant: str, nodes: Any, cut: Mapping[str, int]) -> Any:
        return self._give(nodes, dict(cut))

    def policy(self, conn: Any, tenant: str, question: Any, cut: Mapping[str, int]) -> Any:
        return self._give(question, dict(cut))
