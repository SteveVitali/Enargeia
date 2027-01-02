"""Typed value results (D202 ``ValueResult``) and their lineage.

A result is exactly one of: a ``Present`` typed value (a D202 ``ValuePayload``: an inherited
native typed value, a derived literal or a geometry), a ``NativeNonpresent`` preserved native
state, a typed ``Failure`` (``invalid`` parse, ``unknown`` meaning, ``abstained``), a ``Conflict``
keeping every alternative with its support, or the program constant ``NullLiteral`` (never a
claim that the source supplied null). Unknown is never zero, false, unbounded or negative: no
constructor here turns one state into another.

``SubjectHandle`` is the trusted native-subject binding a ``read`` of ``$source_record`` yields:
it may be compared or preserved, never rendered as a value payload or fed to a deriving operator.

Every result carries its lineage (the exact input refs and selectors that materially entered it,
condition operands included), the operator that produced it (``operator_ref``, the registry
entry's implementation) and its diagnostics. ``value_result`` renders the D202 document;
``value_result_problems`` checks what the schema cannot (a structural pass is not a semantic pass).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Final

from engine.codec import encode
from engine.semantic_rules import freeze, plain

from .records import RuntimeRefusal
from .vocabulary import (
    ABSTAINED,
    CONFLICT,
    INVALID,
    NATIVE_NONPRESENT,
    NONPRESENT_STATES,
    NULL_LITERAL,
    OWNER,
    PRESENT,
    UNKNOWN,
    FailureState,
)

Doc = Mapping[str, Any]
_SEVERITIES: Final = ("information", "warning", "blocking")


def frozen(value: Any) -> Doc:
    """An immutable view of a plain JSON document."""
    view: Doc = freeze(value)
    return view


def _key(value: Any) -> bytes:
    return encode(plain(value))


@dataclass(frozen=True, slots=True)
class Lineage:
    """The exact input refs (D201 ``LogicalRef``s) and selectors that entered a result, each
    once, in first-seen order."""

    input_refs: tuple[Doc, ...] = ()
    selectors: tuple[str, ...] = ()

    def merge(self, *others: Lineage) -> Lineage:
        refs = list(self.input_refs)
        seen = {_key(r) for r in refs}
        selectors = list(self.selectors)
        for other in others:
            for ref in other.input_refs:
                if _key(ref) not in seen:
                    seen.add(_key(ref))
                    refs.append(ref)
            selectors.extend(s for s in other.selectors if s not in selectors)
        return Lineage(tuple(refs), tuple(selectors))


def lineage_of(results: Iterable[Result]) -> Lineage:
    return Lineage().merge(*(r.lineage for r in results))


def diagnostic(
    code: str,
    reason: str,
    lineage: Lineage = Lineage(),
    *,
    severity: str = "information",
    next_action: str | None = None,
    owner: str = OWNER,
) -> Doc:
    """One D202 ``Diagnostic``: what happened, why, who owns it and what the inputs were."""
    if severity not in _SEVERITIES:
        raise ValueError(severity)
    return frozen(
        {
            "code": code,
            "reason": reason,
            "owner": owner,
            "input_refs": [plain(r) for r in lineage.input_refs],
            "selectors": list(lineage.selectors),
            "severity": severity,
            "next_action": next_action,
        }
    )


@dataclass(frozen=True, slots=True)
class _Base:
    lineage: Lineage = field(default=Lineage(), kw_only=True)
    operator_ref: Doc | None = field(default=None, kw_only=True, repr=False)
    diagnostics: tuple[Doc, ...] = field(default=(), kw_only=True, repr=False)


@dataclass(frozen=True, slots=True)
class Present(_Base):
    """A present typed value: ``value`` is a D202 ``ValuePayload`` (frozen)."""

    value: Doc = field(repr=False)
    state: str = field(default=PRESENT, init=False)


@dataclass(frozen=True, slots=True)
class NativeNonpresent(_Base):
    """A preserved native nonpresent state (never guessed source absence)."""

    native_state: str
    reason: str
    state: str = field(default=NATIVE_NONPRESENT, init=False)

    def __post_init__(self) -> None:
        if self.native_state not in NONPRESENT_STATES or not self.reason:
            raise ValueError(f"not a native nonpresent state: {self.native_state!r}")


@dataclass(frozen=True, slots=True)
class Failure(_Base):
    """An ``invalid`` parse, an ``unknown`` meaning or an ``abstained`` operator, with its owner."""

    state: FailureState
    reason: str
    owner: str = OWNER

    def __post_init__(self) -> None:
        if self.state not in (INVALID, UNKNOWN, ABSTAINED) or not self.reason or not self.owner:
            raise ValueError(f"not a failure: {self.state!r}")


@dataclass(frozen=True, slots=True)
class Alternative:
    value: Doc = field(repr=False)
    support_refs: tuple[Doc, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Conflict(_Base):
    """Incompatible alternatives, each with its support: never a selected first value."""

    alternatives: tuple[Alternative, ...]
    reason: str
    state: str = field(default=CONFLICT, init=False)

    def __post_init__(self) -> None:
        distinct = {_key(a.value) for a in self.alternatives}
        if len(distinct) < 2 or len(distinct) != len(self.alternatives) or not self.reason:
            raise ValueError("a conflict keeps at least two distinct alternatives")
        if any(not a.support_refs for a in self.alternatives):
            raise ValueError("every alternative of a conflict keeps its support")


@dataclass(frozen=True, slots=True)
class NullLiteral(_Base):
    """The program constant ``null`` (origin ``program_literal``)."""

    state: str = field(default=NULL_LITERAL, init=False)


@dataclass(frozen=True, slots=True)
class SubjectHandle(_Base):
    """The trusted native-subject binding (C202 ``NativeSubjectBinding``) of the observation."""

    binding: Doc = field(repr=False)
    state: str = field(default=PRESENT, init=False)


Result = Present | NativeNonpresent | Failure | Conflict | NullLiteral | SubjectHandle


def with_lineage(result: Result, lineage: Lineage) -> Result:
    """``result`` with ``lineage`` merged in (control lineage is added, never replaced)."""
    return replace(result, lineage=result.lineage.merge(lineage))


def stamped(result: Result, operator_ref: Doc) -> Result:
    """``result`` produced by the operator ``operator_ref`` (a D201 ``VersionRef``)."""
    return replace(result, operator_ref=freeze(plain(operator_ref)))


def failure(
    state: FailureState, reason: str, lineage: Lineage = Lineage(), owner: str = OWNER
) -> Failure:
    return Failure(state, reason, owner, lineage=lineage)


def is_value(result: Result) -> bool:
    """Whether ``result`` holds a value an operator may consume (present, not a handle)."""
    return isinstance(result, Present)


def text_of(result: Result) -> str | None:
    """The exact text a present result states: a text literal, or a present native string cell
    (its native value, never its representation); else ``None``."""
    if not isinstance(result, Present):
        return None
    value = result.value
    if value["kind"] == "literal" and value["literal"]["kind"] == "text":
        text: str = value["literal"]["value"]
        return text
    cell = native_cell(result)
    if cell is not None and cell["native_type"] == "string" and type(cell["native_value"]) is str:
        native: str = cell["native_value"]
        return native
    return None


def native_cell(result: Result) -> Doc | None:
    """The admitted F2 native cell a present inherited native value carries, else ``None``."""
    if not isinstance(result, Present):
        return None
    value = result.value
    if value["kind"] != "inherited_native" or value["value"].get("kind") != "NativeValue":
        return None
    cell: Doc = value["value"]["cell"]
    return cell if cell.get("state") == "present" else None


def text_payload(text: str) -> Doc:
    return frozen({"kind": "literal", "literal": {"kind": "text", "value": text}})


def native_payload(cell: Doc) -> Doc:
    return frozen(
        {"kind": "inherited_native", "value": {"kind": "NativeValue", "cell": plain(cell)}}
    )


def value_result(result: Result) -> dict[str, Any]:
    """The D202 ``ValueResult`` document of ``result`` (plain JSON). A result no operator stamped
    and a native-subject handle are not renderable: ``RuntimeRefusal("invalid", ...)``."""
    if result.operator_ref is None:
        raise RuntimeRefusal("invalid", "result_not_stamped")
    common: dict[str, Any] = {
        "input_refs": [plain(r) for r in result.lineage.input_refs],
        "selectors": list(result.lineage.selectors),
        "operator_ref": plain(result.operator_ref),
        "diagnostics": [plain(d) for d in result.diagnostics],
    }
    body: dict[str, Any]
    if isinstance(result, SubjectHandle):
        raise RuntimeRefusal("invalid", "source_handle_not_payload")
    if isinstance(result, Present):
        body = {"state": PRESENT, "value": plain(result.value)}
    elif isinstance(result, NativeNonpresent):
        body = {"state": NATIVE_NONPRESENT, "native_state": result.native_state}
        body["reason"] = result.reason
    elif isinstance(result, Failure):
        body = {"state": result.state, "reason": result.reason, "owner": result.owner}
    elif isinstance(result, Conflict):
        body = {
            "state": CONFLICT,
            "alternatives": [
                {"value": plain(a.value), "support_refs": [plain(r) for r in a.support_refs]}
                for a in result.alternatives
            ],
            "reason": result.reason,
        }
    else:
        body = {"state": NULL_LITERAL, "value": None, "origin": "program_literal"}
    return body | common


def value_result_problems(document: Doc) -> list[str]:
    """What a schema-valid D202 ``ValueResult`` document states that the value algebra forbids
    (empty when none): a present value holding a nonpresent native cell, a nonpresent or failed
    result carrying a value, a conflict with repeated or single alternatives, a null literal that
    is not a program literal, or a diagnostic naming an input the result does not cite (it could
    disclose a restricted input)."""
    problems: list[str] = []
    state = document.get("state")
    if state == PRESENT:
        value = document.get("value") or {}
        inner = value.get("value") if isinstance(value, Mapping) else None
        if (
            isinstance(inner, Mapping)
            and inner.get("kind") == "NativeValue"
            and inner.get("cell", {}).get("state") != "present"
        ):
            problems.append("present_value_holds_nonpresent_cell")
    elif state in (NATIVE_NONPRESENT, INVALID, UNKNOWN, ABSTAINED) and "value" in document:
        problems.append("nonpresent_result_carries_value")
    elif state == CONFLICT:
        alternatives = document.get("alternatives") or []
        if len({_key(a.get("value")) for a in alternatives}) != len(alternatives):
            problems.append("conflict_alternatives_repeat")
        if len(alternatives) < 2:
            problems.append("conflict_needs_alternatives")
    elif state == NULL_LITERAL and document.get("origin") != "program_literal":
        problems.append("null_literal_not_program_literal")
    cited = {_key(r) for r in document.get("input_refs", ())}
    for diagnostic_doc in document.get("diagnostics", ()):
        if any(_key(r) not in cited for r in diagnostic_doc.get("input_refs", ())):
            problems.append("diagnostic_cites_uncited_input")
    return problems


def payloads_differ(values: Sequence[Doc]) -> bool:
    return len({_key(v) for v in values}) > 1
