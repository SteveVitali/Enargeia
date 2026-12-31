"""What the accepted assertions about one question say together (09 §4.3): a pure function.

``judge`` takes the assertions a reader may be told of, and whether one that counts is missing.
In this order:

1. ``conflict``: only one value can hold and two different ones are asserted, or a value is
   asserted and denied, for a time that is known. More evidence never takes that away, so a missing
   assertion does not change the answer.
2. ``unavailable``: an assertion that counts could not be read or may not be told of. What the
   others say would look surer than it is. Under a scoped authority, an assertion whose sources
   nobody could read is one of these: it may be the authority's own.
3. ``unknown``: something that matters is undecided (``REASONS``), or nobody asserts a value.
4. ``supported_set`` for a predicate that takes many values, else ``supported_single``.

How many assertions state a value, and which came last, changes nothing. Values are compared only
as ``values`` can compare them. An assertion over another valid extent is never counted here. No
rule can tell yet whether two extents overlap (D-RES01B-4), so where it could contradict the
answer, the answer is unknown.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from engine.codec import CodecError, VersionRef, encode
from engine.semantic_rules import freeze, plain

from .dependence import Assignment, grouped
from .policy import AUTHORITATIVE, PRESERVE, ScopedAuthority
from .records import (
    Alternative,
    Judgement,
    PredicateFacts,
    Question,
    State,
    Statement,
    require,
    value_of,
)
from .values import SILENT, Comparison, compared, native_state, one_time

IDENTITY: Final = frozenset({"identity", "candidate"})  # decided by RES02A, never here
ALTERNATIVES_MAX: Final = 128  # different values of one question that are compared

REASONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "values_differ": "only one value can hold and different ones are asserted",
        "value_denied": "a value is asserted and denied",
        "evidence_unavailable": "not everything that counts can be used for an answer",
        "support_corrected": "an observation attached as later support was corrected since",
        "nothing_asserted": "no assertion states a value that holds",
        "too_many_values": "there are more values than are compared",
        "valid_time_unknown": "values differ, and whether they hold at one time is unknown",
        "values_not_comparable": "nobody can say whether two stated values are the same",
        "multiplicity_unknown": "whether the predicate takes one value or many is not registered",
        "polarity_unknown": "an assertion does not say whether its value holds",
        "value_unknown": "a source has a value that it does not give",
        "contrary_evidence_undecided": "an assertion cites evidence against itself",
        "evidence_corrected": "an observation that an assertion rests on was corrected since",
        "conflict_stated": "an assertion was accepted as part of a conflict",
        "retraction_not_applied": "a retraction was accepted and nothing was closed by it",
        "other_valid_extent_undecided": "another value holds for a time that cannot be compared",
        "identity_not_decided_here": "the predicate states an identity or a candidate",
        "policy_unknown": "which reconciliation policy holds is unknown",
        "authority_silent": "the scoped authority states no value",
        "dissent_kept": "what sources outside the scoped authority say is kept beside the answer",
        "other_predicate_version": "the same predicate has assertions under another version",
        "source_without_value": "a source says that it has no value",
        "anomalies_stated": "an assertion carries an anomaly code",
        "independence_unknown": "nobody states that the groups are independent",
        "dependence_not_assessed": "nobody assessed which sources copy each other",
    }
)


@dataclass(frozen=True, slots=True)
class Beside:
    """What else is accepted of the same subject and predicate: over other extents of the same
    predicate version, and whether another version has any."""

    other_extents: tuple[Statement, ...] = ()
    other_version: bool = False


def judge(
    question: Question, statements: Sequence[Statement], facts: PredicateFacts, *,
    policy: ScopedAuthority | str | None = PRESERVE,
    assignments: Sequence[Assignment] | None = None,
    beside: Beside | None = None, missing: bool = False, also: Sequence[str] = (),
) -> Judgement:  # fmt: skip
    """The judgement of ``statements``, every one about ``question`` (module docstring).
    ``assignments`` ``None``: nobody assessed the dependence. ``policy`` ``None``: unknown, so no
    strategy is known to be the right one. ``also``: reasons the caller knows of that decide
    nothing."""
    known = policy is None or type(policy) is ScopedAuthority or policy == PRESERVE
    require(known, "reconciliation_policy_unsupported", "invalid")
    ordered = sorted(statements, key=_order)
    beside = beside or Beside()
    authority = policy if isinstance(policy, ScopedAuthority) else None
    if authority is not None and not _applies(authority, question, facts):
        authority = None
    # nobody can say whether one of these is the authority's: it is neither its word nor dissent
    unread = [s for s in ordered if authority is not None and s.resources is None]
    said = [s for s in ordered if authority is None or _speaks(authority, s)]
    found = _Found(said, facts, question)
    placed = {s.ref for s in (*said, *unread)}
    others = _Found([s for s in ordered if s.ref not in placed], facts, question)
    undecided, conflicts, notes = found.undecided(), found.conflicts(), found.notes()
    if policy is None or (authority is not None and not said and not unread):
        undecided.append("policy_unknown" if policy is None else "authority_silent")
        notes += conflicts
        conflicts = []
    if any(_may_contradict(found, s, facts) for s in _distinct(beside.other_extents)):
        undecided.append("other_valid_extent_undecided")
    if others.statements:
        notes.append("dissent_kept")
    if others.uncounted:
        notes.append("too_many_values")
    if beside.other_version:
        notes.append("other_predicate_version")
    groups = grouped(ordered, assignments or ())
    if len(groups) > 1:
        notes.append("independence_unknown")
    if assignments is None or any(s.origins is None for s in ordered):
        notes.append("dependence_not_assessed")
    notes += also
    state, decisive = _state(found, facts, conflicts, undecided, missing=missing or bool(unread))
    return Judgement(
        state=state, alternatives=found.alternatives(others), denied=refs(found.denials),
        groups=groups, reasons=tuple(dict.fromkeys((*decisive, *notes))),
        policy=PRESERVE if authority is None else AUTHORITATIVE,
        dissent=(*others.alternatives(found), *others.others()),
    )  # fmt: skip


def _state(
    found: _Found, facts: PredicateFacts, conflicts: list[str], undecided: list[str], *,
    missing: bool,
) -> tuple[State, list[str]]:  # fmt: skip
    """The first state of the module docstring that holds, and every reason that is open."""
    held_back = ["evidence_unavailable"] if missing else []
    reasons = [*conflicts, *held_back, *undecided]
    if conflicts:
        return "conflict", reasons
    if missing:
        return "unavailable", reasons
    if undecided or not found.values:
        return "unknown", reasons or ["nothing_asserted"]
    return ("supported_set" if facts.multiplicity == "many" else "supported_single"), []


class _Found:
    """The values that ``statements`` assert and deny."""

    def __init__(
        self, statements: Sequence[Statement], facts: PredicateFacts, question: Question
    ) -> None:
        self.statements, self.facts = statements, facts
        self.dated = one_time(question.valid_extent)
        stating = [s for s in statements if s.body["operation"] != "retract" and _present(s)]
        self.denials = [s for s in stating if s.body["polarity"] == "denies"]
        self.values: list[list[Statement]] = []  # the assertions of each value, never empty
        self.uncounted: list[Statement] = []
        for statement in stating:
            if statement.body["polarity"] == "asserts":
                self._add(statement)
        self.pairs = {
            (i, j): _compared(a[0], b[0])
            for j, b in enumerate(self.values)
            for i, a in enumerate(self.values[:j])
        }
        self.denied = {
            (i, d): _compared(value[0], denial)
            for i, value in enumerate(self.values)
            for d, denial in enumerate(self.denials[:ALTERNATIVES_MAX])
        }

    def _add(self, statement: Statement) -> None:
        for value in self.values:
            if _compared(value[0], statement) == "same":
                value.append(statement)
                return
        if len(self.values) < ALTERNATIVES_MAX:
            self.values.append([statement])
        else:
            self.uncounted.append(statement)

    def conflicts(self) -> list[str]:
        """What cannot hold together over one time that is known."""
        if not self.dated:
            return []
        one, found = self.facts.multiplicity == "one", []
        if one and "different" in self.pairs.values():
            found.append("values_differ")
        if "same" in self.denied.values():
            found.append("value_denied")
        return found

    def undecided(self) -> list[str]:
        """Why nobody can say yet what holds, whatever does not conflict."""
        bodies = [s.body for s in self.statements]
        one, several = self.facts.multiplicity == "one", len(self.values) > 1
        apart = (one and several) or "same" in self.denied.values()
        found = {
            "too_many_values": bool(self.uncounted) or len(self.denials) > ALTERNATIVES_MAX,
            "valid_time_unknown": apart and not self.dated,
            "values_not_comparable": (one and "undecided" in self.pairs.values())
            or "undecided" in self.denied.values(),
            "multiplicity_unknown": several and self.facts.multiplicity == "unknown",
            "polarity_unknown": any(b["polarity"] == "unknown" for b in bodies),
            "value_unknown": any(native_state(b) not in {*SILENT, "present"} for b in bodies),
            "contrary_evidence_undecided": any(b["contrary"] for b in bodies),
            "evidence_corrected": any(s.corrected for s in self.statements),
            "conflict_stated": any(b["conflict_group"] is not None for b in bodies),
            "retraction_not_applied": any(b["operation"] == "retract" for b in bodies),
            "identity_not_decided_here": self.facts.relation_semantics in IDENTITY,
        }
        return [code for code, holds in found.items() if holds]

    def notes(self) -> list[str]:
        """What a reader should know that decides nothing."""
        bodies = [s.body for s in self.statements]
        found = {
            "source_without_value": any(native_state(b) in SILENT for b in bodies),
            "anomalies_stated": any(b["anomaly_codes"] for b in bodies),
        }
        return [code for code, holds in found.items() if holds]

    def alternatives(self, beside: _Found) -> tuple[Alternative, ...]:
        """Each value, with every assertion that states or denies it, ``beside`` it too."""
        one = self.facts.multiplicity == "one"
        found = []
        for i, value in enumerate(self.values):
            against = [s for d, s in enumerate(self.denials) if self.denied.get((i, d)) == "same"]
            against += [s for s in beside.denials if _compared(value[0], s) == "same"]
            if one:
                rivals = [v for j, v in enumerate(self.values)
                          if self.pairs.get((min(i, j), max(i, j))) == "different"]  # fmt: skip
                rivals += [v for v in beside.values if _compared(value[0], v[0]) == "different"]
                against += [s for rival in rivals for s in rival]
            against.sort(key=_order)
            found.append(Alternative(freeze(value_of(value[0].body)), refs(value), refs(against)))
        return tuple(found)

    def others(self) -> tuple[Alternative, ...]:
        """What every assertion that ``values`` does not hold says of the value it names: it
        asserts one too many, denies it, or leaves it undecided (an unknown polarity, a
        retraction, a cell that holds none)."""
        listed = {s.ref for value in self.values for s in value}
        denies, uncounted = set(refs(self.denials)), set(refs(self.uncounted))
        found = []
        for s in self.statements:
            value, one = freeze(value_of(s.body)), (s.ref,)
            if s.ref in uncounted:
                found.append(Alternative(value, one))
            elif s.ref in denies:
                found.append(Alternative(value, (), one))
            elif s.ref not in listed:
                found.append(Alternative(value, (), (), one))
        return tuple(found)


def refs(statements: Iterable[Statement]) -> tuple[VersionRef, ...]:
    return tuple(s.ref for s in statements)


def _order(statement: Statement) -> tuple[str, str]:
    return statement.ref.id, statement.ref.version


def _present(statement: Statement) -> bool:
    return native_state(statement.body) == "present"


def _compared(left: Statement, right: Statement) -> Comparison:
    return compared(left.body, right.body)


def _applies(authority: ScopedAuthority, question: Question, facts: PredicateFacts) -> bool:
    """Whether the authority is for exactly this question: field, domain and period."""
    named = question.predicate["id"], question.predicate["version"]
    try:
        period = encode(plain(authority.valid_extent)) == encode(plain(question.valid_extent))
    except CodecError:
        return False
    return period and authority.predicate == named and authority.subject_type == facts.subject_type


def _speaks(authority: ScopedAuthority, statement: Statement) -> bool:
    """Whether every source the assertion rests on is known and a named one."""
    return bool(statement.resources) and statement.resources <= authority.resources  # type: ignore[operator]


def _distinct(statements: Iterable[Statement]) -> list[Statement]:
    """One of those that say exactly the same: a series over many extents repeats itself."""
    found: dict[object, Statement] = {}
    for s in statements:
        found.setdefault(s.saying or s.ref, s)
    return list(found.values())


def _may_contradict(found: _Found, other: Statement, facts: PredicateFacts) -> bool:
    """Whether ``other``, over another extent, would leave the answer in doubt if the two times
    meet. It would not where it says the same or says nothing."""
    if other.body["operation"] == "retract" or native_state(other.body) in SILENT:
        return False
    if not _present(other) or other.body["polarity"] == "unknown":
        return True
    against = [_compared(value[0], other) for value in found.values]
    if other.body["polarity"] == "denies":
        return any(c != "different" for c in against)
    return facts.multiplicity != "many" and any(c != "same" for c in against)


__all__ = ["ALTERNATIVES_MAX", "REASONS", "Beside", "judge", "refs"]
