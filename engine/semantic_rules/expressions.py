"""The typed walk of a condition rule's interpreted expression (C202 ``ConditionExpression`` over
``IRExpression``), after the one validator accepted its shape.

Nothing is evaluated: the walk only bounds the expression (``MAX_EXPRESSION_DEPTH`` nested
expressions, ``MAX_EXPRESSION_NODES`` nodes; C202 "All recursive IR evaluation is depth/node/record
bounded"), names every exact reference it makes with the slot's typed expectation (a
``normalize_text``/``normalize_geometry`` node's ``transform_rule_ref`` is a recorded
TransformRule of that operator, a ``case`` node's ``condition_rule_ref`` a recorded condition
rule; a ``parse_decimal``/``parse_date`` grammar, a ``convert_unit`` conversion rule and a
``lookup_codebook`` codebook bind a recorded TransformRule of that operator when they name one, else
a pinned artifact; a key namespace and epoch and a model node's program, policy and result schema
are pinned artifacts) and refuses a trusted native-subject handle (``$source_record``) fed to any
operator that would derive a value from it: "a rule/model cannot invent an identity" (C202
``NativeSubjectBinding``). Comparing or preserving a handle is not deriving one. Every selector is
parsed structurally (``parse_selector``), never matched as text: one this owner cannot classify,
a path into the handle and a pointer holding its text are refused (ADR-186 §2), here and in every
other member that names a selector (``require_selector``: key components, extent endpoints,
evidence selectors).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from .records import Citation, RuleRefusal
from .vocabulary import MAX_EXPRESSION_DEPTH, MAX_EXPRESSION_NODES, SOURCE_HANDLE

# Each value operator's nested expressions: (member, is a list).
_CHILDREN: Final = {
    "preserve_native": (("input", False),),
    "parse_decimal": (("input", False),),
    "parse_date": (("input", False),),
    "convert_unit": (("input", False),),
    "lookup_codebook": (("input", False),),
    "normalize_text": (("input", False),),
    "normalize_geometry": (("input", False),),
    "compose_key": (("components", True),),
    "case": (("then", False), ("else", False)),
    "model_extract": (("inputs", True),),
    "model_classify": (("inputs", True),),
}
# Each value operator's references and their slots (``Citation`` slots).
_REFS: Final = {
    "parse_decimal": (("grammar_ref", "bound:parse_decimal"),),
    "parse_date": (("grammar_ref", "bound:parse_date"),),
    "convert_unit": (("conversion_rule_ref", "bound:convert_unit"),),
    "lookup_codebook": (("codebook_ref", "bound:lookup_codebook"),),
    "normalize_text": (("transform_rule_ref", "transform:normalize_text"),),
    "normalize_geometry": (("transform_rule_ref", "transform:normalize_geometry"),),
    "compose_key": (("namespace_ref", "pinned"), ("epoch_ref", "pinned")),
    "case": (("condition_rule_ref", "condition_rule"),),
    "model_extract": (
        ("model_program_ref", "pinned"),
        ("task_policy_ref", "pinned"),
        ("result_schema_ref", "pinned"),
    ),
    "model_classify": (
        ("model_program_ref", "pinned"),
        ("task_policy_ref", "pinned"),
        ("result_schema_ref", "pinned"),
    ),
}
# The operators that derive a value from their inputs (a source handle may not feed one).
_DERIVING: Final = frozenset(
    {
        "parse_decimal",
        "parse_date",
        "convert_unit",
        "lookup_codebook",
        "normalize_text",
        "normalize_geometry",
        "compose_key",
        "model_extract",
        "model_classify",
    }
)
_CONDITIONS: Final = {
    "eq": (("left", False), ("right", False)),
    "not_equal": (("left", False), ("right", False)),
    "is_present": (("input", False),),
    "is_known": (("input", False),),
}


# A selector is ``[alias ":"] target``: an observation alias, then either the trusted handle
# (``$source_record``, exactly) or an RFC 6901 JSON pointer of at least one reference token. Any
# other text cannot be classified and is refused (``selector_malformed``), and so is a pointer that
# holds the handle's text anywhere (a path into the handle, or a name only a resolver could tell
# apart from it): ADR-186 §2.
_ALIAS: Final = re.compile(r"[A-Za-z][A-Za-z0-9_.-]*")
_POINTER: Final = re.compile(r"(?:/(?:[^/~]|~[01])*)+")


@dataclass(frozen=True, slots=True)
class Selector:
    """A parsed selector: its observation alias (``None``: none) and whether its target is the
    trusted handle (else ``target`` is a JSON pointer)."""

    alias: str | None
    target: str
    handle: bool


def parse_selector(selector: str, pointer: str) -> Selector:
    """``selector`` parsed (module comment above), else ``invalid`` ``selector_malformed`` at
    ``pointer``."""
    alias: str | None = None
    target = selector
    if type(selector) is not str:
        raise RuleRefusal("invalid", "selector_malformed", pointer)
    if not selector.startswith(("/", "$")):
        alias, colon, target = selector.partition(":")
        if not colon or _ALIAS.fullmatch(alias) is None:
            raise RuleRefusal("invalid", "selector_malformed", pointer)
    if target == SOURCE_HANDLE:
        return Selector(alias, target, True)
    if _POINTER.fullmatch(target) is None or SOURCE_HANDLE in target:
        raise RuleRefusal("invalid", "selector_malformed", pointer)
    return Selector(alias, target, False)


def is_source_handle(selector: str) -> bool:
    """Whether a selector names the trusted native-subject handle (``$source_record``, alone or
    after an observation alias: ``permit:$source_record``); a selector that cannot be classified
    names nothing (``parse_selector`` refuses it)."""
    try:
        return parse_selector(selector, "/").handle
    except RuleRefusal:
        return False


def require_selector(selector: str, pointer: str, *, handle: str | None) -> Selector:
    """``selector`` parsed; when it names the trusted handle, refused with ``handle`` (the
    member may not read the handle: a key component derives an identity from it, an extent
    endpoint a time, an evidence selector a cell), else returned."""
    parsed = parse_selector(selector, pointer)
    if parsed.handle and handle is not None:
        raise RuleRefusal("invalid", handle, pointer)
    return parsed


class _Walk:
    def __init__(self) -> None:
        self.nodes = 0
        self.citations: list[Citation] = []

    def count(self, pointer: str, depth: int) -> None:
        self.nodes += 1
        if depth > MAX_EXPRESSION_DEPTH:
            raise RuleRefusal("invalid", "expression_too_deep", pointer)
        if self.nodes > MAX_EXPRESSION_NODES:
            raise RuleRefusal("invalid", "expression_too_large", pointer)

    def value(self, node: Mapping[str, Any], pointer: str, depth: int, deriving: bool) -> None:
        self.count(pointer, depth)
        op = str(node["op"])
        if op == "read":
            here = f"{pointer}/selector"
            require_selector(
                node["selector"], here, handle="source_handle_derived" if deriving else None
            )
        for member, slot in _REFS.get(op, ()):
            self.citations.append(Citation(f"{pointer}/{member}", node[member], slot, node))
        feeds = deriving or op in _DERIVING  # a handle may not reach a deriving operator
        for member, many in _CHILDREN.get(op, ()):
            if many:
                for i, child in enumerate(node[member]):
                    self.value(child, f"{pointer}/{member}/{i}", depth + 1, feeds)
            else:
                self.value(node[member], f"{pointer}/{member}", depth + 1, feeds)

    def condition(self, node: Mapping[str, Any], pointer: str, depth: int) -> None:
        self.count(pointer, depth)
        op = str(node["op"])
        if op in ("all", "any"):
            for i, child in enumerate(node["conditions"]):
                self.condition(child, f"{pointer}/conditions/{i}", depth + 1)
        elif op == "not":
            self.condition(node["condition"], f"{pointer}/condition", depth + 1)
        else:
            for member, _ in _CONDITIONS[op]:
                self.value(node[member], f"{pointer}/{member}", depth + 1, False)


def condition_citations(expression: Mapping[str, Any], pointer: str) -> list[Citation]:
    """Every exact reference a validated ``ConditionExpression`` makes, after its bounds and its
    native-subject handles are checked (module docstring)."""
    walk = _Walk()
    walk.condition(expression, pointer, 1)
    return walk.citations


def value_citations(expression: Mapping[str, Any], pointer: str) -> list[Citation]:
    """Every exact reference a validated value ``IRExpression`` makes (a mapping edge's source
    expression, an emission's subject, value and target expressions), after the same bounds,
    structural selector parse and native-subject handle rule as a condition: a handle may be read
    or preserved but never fed to a deriving operator (ADR-188 §1)."""
    walk = _Walk()
    walk.value(expression, pointer, 1, False)
    return walk.citations


def value_selectors(expression: Mapping[str, Any]) -> list[str]:
    """Every selector a validated value ``IRExpression`` reads, in document order (the walk's
    children table; the expression is not evaluated)."""
    found: list[str] = []
    stack: list[Mapping[str, Any]] = [expression]
    while stack:
        node = stack.pop()
        if node.get("op") == "read":
            found.append(str(node["selector"]))
        children = _CHILDREN.get(str(node.get("op")), ())
        for member, many in reversed(children):
            if many:
                stack.extend(reversed(list(node[member])))
            else:
                stack.append(node[member])
    return found
