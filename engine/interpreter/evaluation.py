"""The interpreter: a bounded postorder walk of validated C202 IR over an execution frame.

**Bind.** An expression is validated by the one schema validator (C202 ``IRExpression``; an exact
codec number token is checked by its place and kept exact) and walked by the rule owner's bounded
typed walk (``engine.semantic_rules.value_citations``: the expression bounds, structural selectors
and the native-subject handle rule), then every operator it uses must be bound by the evaluation's
operator registry version (exactly that registry, read and judged current through the
``RuleSource`` seam), every grammar, conversion, codebook and transform it cites must resolve
exactly to a current recorded transform of its own operator whose meaning the node restates
(precision, zone basis, invalid and unknown behaviour, units and basis), and every condition rule a
``case`` cites must resolve to a current condition rule, bound the same way. Each distinct condition
rule is bound once per ``bind`` (a rule cited many times is shared, never re-bound per citation).
Grammars, conversions, zones, Unicode tables, CRSs and every program literal (exact, at most
``MAX_NUMBER_DIGITS`` digits, in every branch) are checked at bind; nothing is evaluated until the
whole expression is bound. Binding counts one step per bound node against the run's step budget and
asks for cancellation before each; nesting across citations deeper than ``MAX_COMPOSED_DEPTH`` nodes
or ``MAX_CITATION_DEPTH`` citations is refused ``exhausted`` (never an interpreter stack overflow).
A bind failure is a ``RuntimeRefusal``: no value at all.

A caller's structure is checked before anything copies it: a cycle, or nesting deeper than the one
validator's ``MAX_NESTING_DEPTH`` containers, is ``invalid expression_not_json`` (never a
``RecursionError``).

**Sealed bindings.** A ``BoundExpression`` is made only by ``bind``/``bind_condition`` and sealed by
identity to the interpreter that made it (so to its exact registry version): through the public
API it cannot be constructed, copied, pickled or changed (Python's slot descriptors and private
names are not a security boundary), and ``evaluate``/``holds`` refuse any other one ``invalid``
(``expression_not_bound_here``). A binding keeps every judgment it rested on in the order bind
made it (the registry version, the expression's citations, then each transform and condition rule
read in walk order); each evaluation first replays that list in that order through one shared
currentness walk (``RuleSource.rejudge``), so it gives the refusal a fresh bind would give: what no
longer holds is ``stale``, unknown authority ``unavailable``. The replay is charged to the run's
budget: one step per record and citation it judged (the run's own registry version, judged at
every call, is the call's fixed cost and is not charged). ``bind`` judges the registry again too,
so an interpreter whose registry went stale binds nothing more.

**Evaluate.** Each node is evaluated once, children first; its expression identity is its canonical
JSON pointer. A ``read`` yields the admitted native cell (present, or its preserved nonpresent
state), a ``literal`` its exact typed value (a number as its exact decimal, ``null`` as the program
constant ``null_literal``). Unary transforms receive present values only: a nonpresent, invalid,
unknown, abstained or conflicting input propagates unchanged, and a ``null_literal`` input is
unknown. ``case`` evaluates its condition once: true runs ``then``, false runs ``else``, unknown or
error abstains without running either, and every consulted condition operand enters the result's
lineage. Conditions are three-valued (``logic``). Model invocations are the C202 gateway's, never
a pure operator: here they abstain.

**Budget.** One ``Interpreter`` is one run: its ``StepBudget`` bounds every bind, evaluate and
holds call it makes together (``max_nodes`` steps in all: bound and evaluated nodes and re-judged
records and citations), and cancellation stops it with nothing produced.
"""

from __future__ import annotations

import weakref
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Final, NoReturn, final

from engine.codec import JsonNumber, encode
from engine.schemas import C202, InstanceError, schema_validator
from engine.semantic_rules import (
    MAX_CITATION_DEPTH,
    MAX_NUMBER_DIGITS,
    RuleRefusal,
    exact_number,
    freeze,
    number_digits,
    parse_selector,
    plain,
    same,
    value_citations,
)

from .codebooks import lookup_code
from .dates import bind_zone, parse_date
from .decimals import Parsed, check_grammar, parse_decimal, plain_decimal
from .frame import ExecutionFrame, require_tree, shape_view
from .geometry import bind_geometry, native_geometry, normalize_geometry
from .keys import key_payload
from .logic import compare, kleene_and, kleene_not, kleene_or
from .records import Authority, PinnedInputs, RuleSource, RuntimeRefusal, StepBudget
from .text import bind_text, normalize_text, valid_unicode
from .units import check_conversion, convert_unit
from .values import (
    Conflict,
    Failure,
    Lineage,
    NativeNonpresent,
    NullLiteral,
    Present,
    Result,
    SubjectHandle,
    diagnostic,
    frozen,
    native_cell,
    native_payload,
    stamped,
    text_of,
    text_payload,
    with_lineage,
)
from .vocabulary import (
    ABSTAINED,
    ERROR,
    FALSE,
    INVALID,
    MAX_COMPOSED_DEPTH,
    MODEL_OPERATORS,
    MODEL_OWNER,
    TRUE,
    UNKNOWN,
    UNKNOWN_TRUTH,
    Truth,
)

Doc = Mapping[str, Any]
# The node members that restate the meaning of the recorded transform they bind (a node never
# silently overrides its grammar, conversion or codebook).
_AGREEMENT: Final = {
    "parse_decimal": (("invalid_behavior", "on_invalid"),),
    "parse_date": (
        ("precision", "precision"),
        ("timezone_basis", "timezone_basis"),
        ("invalid_behavior", "on_invalid"),
    ),
    "lookup_codebook": (("unknown_behavior", "unknown_behavior"),),
}
_TRANSFORM_REF: Final = {
    "parse_decimal": "grammar_ref",
    "parse_date": "grammar_ref",
    "convert_unit": "conversion_rule_ref",
    "lookup_codebook": "codebook_ref",
    "normalize_text": "transform_rule_ref",
    "normalize_geometry": "transform_rule_ref",
}
_CHILDREN: Final = {
    "preserve_native": ("input",),
    "parse_decimal": ("input",),
    "parse_date": ("input",),
    "convert_unit": ("input",),
    "lookup_codebook": ("input",),
    "normalize_text": ("input",),
    "normalize_geometry": ("input",),
    "case": ("then", "else"),
}
_CASE_CONDITION: Final = "/condition_rule_ref/body/expression"
_VALUE: Final = "value"
_CONDITION: Final = "condition"


def version_ref(ref: Doc) -> dict[str, Any]:
    """The D201 ``VersionRef`` of an exact artifact (kind, ID, version, digest)."""
    return {name: ref[name] for name in ("kind", "id", "version", "digest")}


def _ref_key(ref: Doc) -> bytes:
    return encode(plain(ref))


@dataclass(frozen=True, slots=True)
class _Bound:
    """What one node is bound to: its registry entry and, for a transform, its configuration and
    pinned tables; for a ``case``, its bound condition rule; for a ``literal``, its value."""

    entry: Doc = field(repr=False)
    config: Doc | None = field(default=None, repr=False)
    pinned: Any = field(default=None, repr=False)
    rule: _BoundRule | None = field(default=None, repr=False)
    value: Result | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class _BoundRule:
    """One bound expression tree: its nodes keyed by their pointer relative to its root (``""``),
    the operators of its whole closure (cited rules included), its height in nodes and the
    citation hops below it."""

    expression: Doc = field(repr=False)
    nodes: Mapping[str, _Bound] = field(repr=False)
    operators: frozenset[str]
    height: int
    hops: int


@dataclass(slots=True)
class _BindState:
    """One ``bind`` call: each distinct condition rule bound once, and every judgment the binding
    rests on in the order it was made (each distinct record once, at its first read)."""

    rules: dict[bytes, _BoundRule] = field(default_factory=dict)
    acts: list[Authority] = field(default_factory=list)
    judged: set[tuple[str, bytes]] = field(default_factory=set)

    def judged_now(self, act: Authority) -> None:
        key = (act.act, b"" if act.ref is None else _ref_key(act.ref))
        if act.act == "citations" or key not in self.judged:
            self.judged.add(key)
            self.acts.append(act)


@final
class _Meter:
    """The steps one run has spent. Only ``_spend`` advances it: the meter refuses attribute
    assignment and deletion, so the public API cannot reset a run's budget (re-review NIT-6)."""

    __slots__ = ("_spent",)
    _spent: int

    def __init__(self) -> None:
        object.__setattr__(self, "_spent", 0)

    def __init_subclass__(cls, **_: Any) -> None:
        raise TypeError("a run's meter is not extensible")

    @property
    def spent(self) -> int:
        return self._spent

    def __setattr__(self, name: str, value: Any) -> NoReturn:
        raise TypeError("a run's spent steps are not assignable")

    def __delattr__(self, name: str) -> NoReturn:
        raise TypeError("a run's spent steps are not assignable")

    def __copy__(self) -> NoReturn:
        raise TypeError("a run's meter is one run")

    def __deepcopy__(self, memo: Any) -> NoReturn:
        raise TypeError("a run's meter is one run")

    def __reduce_ex__(self, protocol: Any) -> NoReturn:
        raise TypeError("a run's meter is one run")


def _spend(meter: _Meter, steps: int) -> int:
    """Advance ``meter`` by ``steps`` (never negative) and return what the run has spent."""
    if type(steps) is not int or steps < 0:
        raise TypeError("a run spends a non-negative whole number of steps")
    spent = meter.spent + steps
    object.__setattr__(meter, "_spent", spent)
    return spent


def _sealed_only(*_: Any, **__: Any) -> NoReturn:
    raise TypeError("a BoundExpression is sealed to the interpreter that bound it")


@final
class BoundExpression:
    """A validated expression bound to exact operators, rules, transforms and pinned tables,
    sealed by identity to the interpreter that bound it (module docstring)."""

    __slots__ = ("__weakref__", "_authority", "_base", "_kind", "_root")
    _root: _BoundRule
    _base: str
    _kind: str
    _authority: tuple[Authority, ...]

    def __init__(self, *_: Any, **__: Any) -> None:
        _sealed_only()

    def __init_subclass__(cls, **_: Any) -> None:
        _sealed_only()

    @classmethod
    def _seal(
        cls, root: _BoundRule, base: str, kind: str, authority: tuple[Authority, ...]
    ) -> BoundExpression:
        bound: BoundExpression = object.__new__(cls)
        for name, value in (
            ("_root", root),
            ("_base", base),
            ("_kind", kind),
            ("_authority", authority),
        ):
            object.__setattr__(bound, name, value)
        return bound

    def __setattr__(self, name: str, value: Any) -> NoReturn:
        _sealed_only()

    def __delattr__(self, name: str) -> NoReturn:
        _sealed_only()

    def __copy__(self) -> NoReturn:
        _sealed_only()

    def __deepcopy__(self, memo: Any) -> NoReturn:
        _sealed_only()

    def __reduce_ex__(self, protocol: Any) -> NoReturn:
        _sealed_only()

    def __reduce__(self) -> NoReturn:
        _sealed_only()

    @property
    def expression(self) -> Doc:
        return self._root.expression

    @property
    def pointer(self) -> str:
        return self._base

    @property
    def operators(self) -> frozenset[str]:
        """Every operator the bound closure runs (cited condition rules included)."""
        return self._root.operators

    def __repr__(self) -> str:
        return f"BoundExpression({self._kind} at {self._base!r})"


@dataclass(slots=True)
class Trace:
    """The expression pointers one evaluation visited, in postorder, and how many steps it took
    (a step is one expression or condition node)."""

    visited: list[str] = field(default_factory=list)
    steps: int = 0


@dataclass(frozen=True, slots=True)
class Evaluated:
    result: Result
    trace: Trace


def _refused(error: RuleRefusal) -> RuntimeRefusal:
    kind = error.kind if error.kind in ("absent", "invalid", "stale", "unavailable") else "invalid"
    return RuntimeRefusal(kind, error.code, error.pointer)


def validate_c202(expression: Any, definition: str, pointer: str) -> None:
    require_tree(expression, "expression_not_json", pointer)
    try:
        checked = schema_validator().validate(
            shape_view(plain(expression)),
            C202.uri,
            f"/$defs/{definition}",
            version=C202.version,
            digest=C202.sha256,
        )
    except InstanceError:
        raise RuntimeRefusal("invalid", "expression_not_json", pointer) from None
    if not checked.valid:
        raise RuntimeRefusal("invalid", "expression_schema_invalid", pointer)


@final
class Interpreter:
    """One run: an exact operator registry version, the recorded rules and transforms it reads,
    the pinned tables and the step budget every call shares (module docstring)."""

    __slots__ = ("_budget", "_issued", "_meter", "_operators", "_pinned", "_registry_ref", "_rules")
    _budget: StepBudget
    _issued: weakref.WeakValueDictionary[int, BoundExpression]
    _meter: _Meter
    _operators: Mapping[str, Doc]
    _pinned: PinnedInputs
    _registry_ref: Doc
    _rules: RuleSource

    def __init__(
        self,
        rules: RuleSource,
        registry_ref: Doc,
        pinned: PinnedInputs,
        budget: StepBudget,
    ) -> None:
        require_tree(registry_ref, "reference_not_json", "/operator_registry_ref")
        registry = rules.registry(registry_ref, "/operator_registry_ref")
        for name, value in (
            ("_registry_ref", freeze(plain(registry_ref))),
            ("_operators", {str(e["op"]): e for e in registry["operators"]}),
            ("_rules", rules),
            ("_pinned", pinned),
            ("_budget", budget),
            ("_meter", _Meter()),
            ("_issued", weakref.WeakValueDictionary()),
        ):
            object.__setattr__(self, name, value)

    def __init_subclass__(cls, **_: Any) -> None:
        raise TypeError("the interpreter is not extensible")

    def __setattr__(self, name: str, value: Any) -> NoReturn:
        raise TypeError("an interpreter's run state is not assignable")

    def __delattr__(self, name: str) -> NoReturn:
        raise TypeError("an interpreter's run state is not assignable")

    def __copy__(self) -> NoReturn:
        raise TypeError("an interpreter is one run")

    def __deepcopy__(self, memo: Any) -> NoReturn:
        raise TypeError("an interpreter is one run")

    def __reduce_ex__(self, protocol: Any) -> NoReturn:
        raise TypeError("an interpreter is one run")

    @property
    def registry_ref(self) -> Doc:
        return self._registry_ref

    @property
    def steps(self) -> int:
        """The steps this run has spent (every bind, evaluate and holds call, and every record
        and citation an evaluation re-judged)."""
        return self._meter.spent

    # --- the run's budget and authority -------------------------------------------------------

    def _charge(self, pointer: str, steps: int = 1) -> None:
        if self._budget.cancelled():
            raise RuntimeRefusal("cancelled", "evaluation_cancelled", pointer)
        if _spend(self._meter, steps) > self._budget.max_nodes:
            raise RuntimeRefusal("exhausted", "step_budget_exhausted", pointer)

    def _charge_judged(self, act: Authority, judged: int) -> None:
        """One step per record or citation a replay judged (the registry act is the call's fixed
        cost: module docstring)."""
        if act.act != "registry" and judged > 0:
            self._charge(act.pointer, judged)

    def _registry_current(self) -> None:
        self._rules.registry(self._registry_ref, "/operator_registry_ref")

    def _seal(self, root: _BoundRule, base: str, kind: str, state: _BindState) -> BoundExpression:
        bound = BoundExpression._seal(root, base, kind, tuple(state.acts))
        self._issued[id(bound)] = bound
        return bound

    def _registry_act(self) -> Authority:
        return Authority("registry", "/operator_registry_ref", self._registry_ref)

    def _unsealed(self, bound: Any, kind: str) -> BoundExpression:
        """``bound`` when this interpreter bound it as ``kind`` and its authority still holds
        (replayed in bind's order, charged: module docstring)."""
        if type(bound) is not BoundExpression or self._issued.get(id(bound)) is not bound:
            raise RuntimeRefusal("invalid", "expression_not_bound_here")
        if bound._kind != kind:
            raise RuntimeRefusal("invalid", "bound_kind_mismatch", bound._base)
        self._rules.rejudge(bound._authority, self._charge_judged)
        return bound

    # --- bind ---------------------------------------------------------------------------------

    def bind(self, expression: Doc, pointer: str = "") -> BoundExpression:
        """``expression`` validated and bound (module docstring, "Bind")."""
        state = _BindState()
        self._registry_current()
        state.judged_now(self._registry_act())
        validate_c202(expression, "IRExpression", pointer)
        try:
            citations = value_citations(expression, pointer)
        except RuleRefusal as error:
            raise _refused(error) from None
        self._rules.judge(citations)
        state.judged_now(Authority("citations", pointer, citations=tuple(citations)))
        frozen_expression: Doc = freeze(plain(expression))
        root = self._bind_root(frozen_expression, pointer, state, _VALUE, 0, 0)
        return self._seal(root, pointer, _VALUE, state)

    def bind_condition(self, rule_ref: Doc, pointer: str) -> BoundExpression:
        """The current condition rule ``rule_ref`` names, its expression bound like a ``case``
        condition (a mapping edge's ``condition_rule_refs``)."""
        state = _BindState()
        self._registry_current()
        state.judged_now(self._registry_act())
        require_tree(rule_ref, "expression_not_json", pointer)
        root = self._bind_rule(rule_ref, pointer, state, 0, 0)
        return self._seal(root, f"{pointer}/body/expression", _CONDITION, state)

    def _bind_root(
        self, expression: Doc, base: str, state: _BindState, kind: str, depth: int, hops: int
    ) -> _BoundRule:
        nodes: dict[str, _Bound] = {}
        walk = self._bind_value if kind == _VALUE else self._bind_condition
        height, below = walk(expression, base, "", nodes, state, depth, hops)
        operators = frozenset(str(b.entry["op"]) for b in nodes.values()).union(
            *(b.rule.operators for b in nodes.values() if b.rule is not None)
        )
        return _BoundRule(expression, freeze(nodes), operators, height, below)

    def _bind_rule(
        self, rule_ref: Doc, at: str, state: _BindState, depth: int, hops: int
    ) -> _BoundRule:
        """The condition rule ``rule_ref`` names, bound once per bind call and shared."""
        if hops >= MAX_CITATION_DEPTH:
            raise RuntimeRefusal("exhausted", "citation_depth_exhausted", at)
        key = _ref_key(rule_ref)
        known = state.rules.get(key)
        if known is not None:
            if depth + known.height > MAX_COMPOSED_DEPTH:
                raise RuntimeRefusal("exhausted", "nesting_depth_exhausted", at)
            if hops + 1 + known.hops > MAX_CITATION_DEPTH:
                raise RuntimeRefusal("exhausted", "citation_depth_exhausted", at)
            return known
        rule = self._rules.condition(rule_ref, at)
        state.judged_now(Authority("condition", at, freeze(plain(rule_ref))))
        expression: Doc = freeze(plain(rule["body"]["expression"]))
        bound = self._bind_root(
            expression, f"{at}/body/expression", state, _CONDITION, depth, hops + 1
        )
        state.rules[key] = bound
        return bound

    def _entry(self, op: str, pointer: str) -> Doc:
        entry = self._operators.get(op)
        if entry is None:
            raise RuntimeRefusal("invalid", "operator_not_bound", pointer)
        return entry

    def _transform(self, node: Doc, op: str, pointer: str, state: _BindState) -> Doc:
        member = _TRANSFORM_REF[op]
        at = f"{pointer}/{member}"
        body = self._rules.transform(node[member], op, at)
        state.judged_now(Authority("transform", at, freeze(plain(node[member])), op))
        if body["operator"] != op:
            raise RuntimeRefusal("invalid", "transform_operator_mismatch", at)
        if not same(body["operator_contract_ref"], self._entry(op, pointer)["contract_ref"]):
            # the transform's contract is the one this evaluation's registry version binds
            raise RuntimeRefusal("invalid", "transform_contract_not_bound", at)
        config: Doc = body["config"]
        parameters = config.get("parameters", config)
        for own, theirs in _AGREEMENT.get(op, ()):
            if node[own] != parameters[theirs]:
                raise RuntimeRefusal("invalid", "parameter_disagrees", f"{pointer}/{own}")
        return config

    def _enter(self, pointer: str, depth: int) -> None:
        if depth > MAX_COMPOSED_DEPTH:
            raise RuntimeRefusal("exhausted", "nesting_depth_exhausted", pointer)
        self._charge(pointer)

    def _bind_value(
        self,
        node: Doc,
        base: str,
        key: str,
        nodes: dict[str, _Bound],
        state: _BindState,
        depth: int,
        hops: int,
    ) -> tuple[int, int]:
        """Bind one value node; its subtree's height in nodes and citation hops below it."""
        pointer = base + key
        self._enter(pointer, depth + 1)
        op = str(node["op"])
        entry = self._entry(op, pointer)
        bound = _Bound(entry)
        height, below = 1, 0
        if op == "literal":
            bound = _Bound(entry, value=literal_value(node["value"], pointer))
        elif op == "parse_decimal":
            config = self._transform(node, op, pointer, state)
            check_grammar(config["parameters"], f"{pointer}/grammar_ref")
            bound = _Bound(entry, config["parameters"])
        elif op == "parse_date":
            config = self._transform(node, op, pointer, state)
            zone = bind_zone(config["parameters"], self._pinned, f"{pointer}/grammar_ref")
            bound = _Bound(entry, config["parameters"], zone)
        elif op == "convert_unit":
            config = self._transform(node, op, pointer, state)
            check_conversion(node, config["parameters"], pointer)
            bound = _Bound(entry, config["parameters"])
        elif op == "lookup_codebook":
            bound = _Bound(entry, self._transform(node, op, pointer, state))
        elif op == "normalize_text":
            config = self._transform(node, op, pointer, state)
            bound = _Bound(entry, config, bind_text(config, self._pinned, pointer))
        elif op == "normalize_geometry":
            config = self._transform(node, op, pointer, state)
            bound = _Bound(entry, config, bind_geometry(config, self._pinned, pointer))
        elif op == "case":
            rule = self._bind_rule(
                node["condition_rule_ref"], f"{pointer}/condition_rule_ref", state, depth + 1, hops
            )
            bound = _Bound(entry, rule=rule)
            height, below = 1 + rule.height, 1 + rule.hops
        nodes[key] = bound
        children: list[tuple[str, Doc]] = [(f"/{m}", node[m]) for m in _CHILDREN.get(op, ())]
        if op != "literal":
            for member in ("components", "inputs"):
                children.extend((f"/{member}/{i}", c) for i, c in enumerate(node.get(member, ())))
        for child, value in children:
            h, b = self._bind_value(value, base, key + child, nodes, state, depth + 1, hops)
            height, below = max(height, 1 + h), max(below, b)
        return height, below

    def _bind_condition(
        self,
        node: Doc,
        base: str,
        key: str,
        nodes: dict[str, _Bound],
        state: _BindState,
        depth: int,
        hops: int,
    ) -> tuple[int, int]:
        pointer = base + key
        self._enter(pointer, depth + 1)
        op = str(node["op"])
        nodes[key] = _Bound(self._entry(op, pointer))
        height, below = 1, 0
        walks: list[tuple[str, Doc, bool]] = []
        if op in ("all", "any"):
            walks = [(f"/conditions/{i}", c, True) for i, c in enumerate(node["conditions"])]
        elif op == "not":
            walks = [("/condition", node["condition"], True)]
        else:
            walks = [(f"/{m}", node[m], False) for m in ("left", "right", "input") if m in node]
        for child, value, is_condition in walks:
            walk = self._bind_condition if is_condition else self._bind_value
            h, b = walk(value, base, key + child, nodes, state, depth + 1, hops)
            height, below = max(height, 1 + h), max(below, b)
        return height, below

    # --- evaluate -----------------------------------------------------------------------------

    def holds(self, bound: BoundExpression, frame: ExecutionFrame) -> tuple[Truth, Lineage]:
        """The three-valued value of a bound condition over ``frame`` and the lineage of every
        operand it consulted."""
        sealed = self._unsealed(bound, _CONDITION)
        root = sealed._root
        return self._condition(root, sealed._base, "", root.expression, frame, Trace())

    def evaluate(self, bound: BoundExpression, frame: ExecutionFrame) -> Evaluated:
        """The value of a bound expression over ``frame`` (module docstring, "Evaluate")."""
        sealed = self._unsealed(bound, _VALUE)
        root = sealed._root
        trace = Trace()
        result = self._value(root, sealed._base, "", root.expression, frame, trace)
        return Evaluated(result, trace)

    def _step(self, pointer: str, trace: Trace) -> None:
        self._charge(pointer)
        trace.steps += 1

    def _value(
        self, scope: _BoundRule, base: str, key: str, node: Doc, frame: ExecutionFrame, trace: Trace
    ) -> Result:
        pointer = base + key
        self._step(pointer, trace)
        op = str(node["op"])
        binding = scope.nodes[key]
        result = self._operate(scope, base, key, node, op, binding, frame, trace)
        trace.visited.append(pointer)
        return stamped(result, version_ref(binding.entry["implementation_ref"]))

    def _operate(
        self,
        scope: _BoundRule,
        base: str,
        key: str,
        node: Doc,
        op: str,
        binding: _Bound,
        frame: ExecutionFrame,
        trace: Trace,
    ) -> Result:
        pointer = base + key
        if op == "read":
            return read_selector(str(node["selector"]), frame, pointer)
        if op == "literal":
            if binding.value is None:
                raise RuntimeRefusal("invalid", "literal_not_bound", pointer)
            return binding.value
        if op == "abstain":
            return Failure(ABSTAINED, str(node["reason"]))
        if op in MODEL_OPERATORS:
            return Failure(ABSTAINED, "model_gateway_unavailable", MODEL_OWNER)
        if op == "case":
            return self._case(scope, base, key, node, binding, frame, trace)
        if op == "compose_key":
            parts = [
                self._value(scope, base, f"{key}/components/{i}", c, frame, trace)
                for i, c in enumerate(node["components"])
            ]
            return _compose(parts, node)
        child = self._value(scope, base, f"{key}/input", node["input"], frame, trace)
        if op == "preserve_native":
            if native_cell(child) is not None or isinstance(
                child, (NativeNonpresent, SubjectHandle)
            ):
                return child
            return Failure(ABSTAINED, "not_native_input", lineage=child.lineage)
        held = propagated(child)
        if held is not None:
            return held
        return _transform(op, node, binding, child)

    def _case(
        self,
        scope: _BoundRule,
        base: str,
        key: str,
        node: Doc,
        binding: _Bound,
        frame: ExecutionFrame,
        trace: Trace,
    ) -> Result:
        pointer = base + key
        rule = binding.rule
        if rule is None:
            raise RuntimeRefusal("invalid", "case_not_bound", pointer)
        at = pointer + _CASE_CONDITION
        value, control = self._condition(rule, at, "", rule.expression, frame, trace)
        if value == TRUE:
            chosen = self._value(scope, base, f"{key}/then", node["then"], frame, trace)
        elif value == FALSE:
            chosen = self._value(scope, base, f"{key}/else", node["else"], frame, trace)
        else:
            reason = "condition_error" if value == ERROR else "condition_unknown"
            return Failure(ABSTAINED, reason, lineage=control)
        return with_lineage(chosen, control)

    def _condition(
        self, scope: _BoundRule, base: str, key: str, node: Doc, frame: ExecutionFrame, trace: Trace
    ) -> tuple[Truth, Lineage]:
        """A C202 ``ConditionExpression`` (every operand is evaluated and recorded: conservative
        control lineage, never short-circuit underreporting)."""
        pointer = base + key
        self._step(pointer, trace)
        op = str(node["op"])
        value: Truth
        if op in ("all", "any"):
            parts = [
                self._condition(scope, base, f"{key}/conditions/{i}", c, frame, trace)
                for i, c in enumerate(node["conditions"])
            ]
            combine = kleene_and if op == "all" else kleene_or
            value, lineage = combine(p[0] for p in parts), Lineage().merge(*(p[1] for p in parts))
        elif op == "not":
            inner, lineage = self._condition(
                scope, base, f"{key}/condition", node["condition"], frame, trace
            )
            value = kleene_not(inner)
        elif op in ("eq", "not_equal"):
            left = self._value(scope, base, f"{key}/left", node["left"], frame, trace)
            right = self._value(scope, base, f"{key}/right", node["right"], frame, trace)
            value, lineage = compare(op, left, right), left.lineage.merge(right.lineage)
        else:
            operand = self._value(scope, base, f"{key}/input", node["input"], frame, trace)
            value, lineage = presence(op, operand), operand.lineage
        trace.visited.append(pointer)
        return value, lineage


def presence(op: str, operand: Result) -> Truth:
    """``is_present``: true for a present value, false for a native nonpresent state or the null
    constant, unknown otherwise. ``is_known``: true for any known state (present, native
    nonpresent, the null constant), false for invalid, unknown, abstained or conflict."""
    known = isinstance(operand, (Present, SubjectHandle, NativeNonpresent, NullLiteral))
    if op == "is_known":
        return TRUE if known else FALSE
    if isinstance(operand, (Present, SubjectHandle)):
        return TRUE
    return FALSE if known else UNKNOWN_TRUTH


def propagated(child: Result) -> Result | None:
    """What a unary transform returns without running: the child's own nonpresent, failed or
    conflicting state unchanged, an unknown for the null constant; ``None`` for a present value."""
    if isinstance(child, (NativeNonpresent, Failure, Conflict)):
        return child
    if isinstance(child, NullLiteral):
        return Failure(UNKNOWN, "null_literal_input", lineage=child.lineage)
    if isinstance(child, SubjectHandle):
        return Failure(UNKNOWN, "source_handle_input", lineage=child.lineage)
    return None


def read_selector(selector: str, frame: ExecutionFrame, pointer: str) -> Result:
    """The admitted cell a selector names (module docstring of ``frame``)."""
    try:
        parsed = parse_selector(selector, f"{pointer}/selector")
    except RuleRefusal as error:
        raise _refused(error) from None
    alias = parsed.alias or frame.default_alias
    record = None if alias is None else frame.records.get(alias)
    if record is None:
        return Failure(UNKNOWN, "alias_not_admitted", lineage=Lineage((), (selector,)))
    lineage = Lineage((record.input_ref,), (selector,))
    if parsed.handle:
        subject = frame.subject
        if subject is None or subject["observation_id"] != record.input_ref["id"]:
            return Failure(UNKNOWN, "source_subject_not_bound", lineage=lineage)
        return SubjectHandle(binding=subject, lineage=lineage)
    cell = record.cells.get(parsed.target)
    if cell is None:
        return Failure(UNKNOWN, "selector_not_admitted", lineage=lineage)
    if cell["state"] == "present":
        return Present(native_payload(cell), lineage=lineage)
    reason = cell["reason"] or f"native state {cell['state']}"
    return NativeNonpresent(str(cell["state"]), str(reason), lineage=lineage)


def literal_value(value: Any, pointer: str) -> Result:
    """A program literal's exact typed value: text, boolean, an exact decimal of at most
    ``MAX_NUMBER_DIGITS`` digits as the rule owner counts them (an ``int``; a codec
    ``JsonNumber`` by its exact value, the codec's canonical number keeping no written scale; a
    host binary float only when its exact value is its shortest decimal form), or the program
    constant ``null``. An inexact number is ``inexact_literal``; any other host value (a
    ``Decimal`` included: never a JSON token) is ``literal_type_unsupported``, at bind."""
    if value is None:
        return NullLiteral()
    if type(value) is str:
        return Present(text_payload(value))
    if type(value) is bool:
        return Present(freeze({"kind": "literal", "literal": {"kind": "boolean", "value": value}}))
    number: Decimal | None = None
    if type(value) is int:
        # bounded before any conversion: an int beyond the bound is never expanded to digits
        number = Decimal(value) if abs(value) < 10**MAX_NUMBER_DIGITS else None
        if number is None:
            raise RuntimeRefusal("invalid", "literal_number_unbounded", f"{pointer}/value")
    elif type(value) is JsonNumber:
        number = exact_number(value)
    elif type(value) is float:
        number = exact_number(value)
        if number is not None and Decimal(repr(value)) != number:
            number = None
    else:
        raise RuntimeRefusal("invalid", "literal_type_unsupported", f"{pointer}/value")
    if number is None:
        raise RuntimeRefusal("invalid", "inexact_literal", f"{pointer}/value")
    if number_digits(number) > MAX_NUMBER_DIGITS:
        raise RuntimeRefusal("invalid", "literal_number_unbounded", f"{pointer}/value")
    return Present(decimal_payload(plain_decimal(number), None, None))


def decimal_payload(value: str, unit: str | None, scope: str | None) -> Doc:
    literal = {"kind": "decimal", "value": value, "unit": unit, "currency": None}
    return frozen({"kind": "literal", "literal": literal | {"quantity_scope": scope}})


def _compose(parts: Sequence[Result], node: Doc) -> Result:
    lineage = Lineage().merge(*(p.lineage for p in parts))
    texts: list[str] = []
    for part in parts:
        text = text_of(part)
        if text is None:
            reason = (
                "key_component_not_text" if isinstance(part, Present) else "key_component_missing"
            )
            return Failure(ABSTAINED, reason, lineage=lineage)
        if not valid_unicode(text):
            return Failure(INVALID, "invalid_encoding", lineage=lineage)
        texts.append(text)
    return Present(key_payload(texts, node["namespace_ref"], node["epoch_ref"]), lineage=lineage)


def _failed(parsed: Parsed, behaviour: str, lineage: Lineage) -> Result:
    reason = str(parsed.reason)
    if behaviour == "retain_unparsed":
        note = diagnostic("retained_unparsed", f"parse failed ({reason}); input retained", lineage)
        return Failure(INVALID, reason, lineage=lineage, diagnostics=(note,))
    return Failure(ABSTAINED, reason, lineage=lineage)


def _notes(parsed: Parsed, lineage: Lineage) -> tuple[Doc, ...]:
    return tuple(diagnostic(code, reason, lineage) for code, reason in parsed.notes)


def _transform(op: str, node: Doc, binding: _Bound, child: Result) -> Result:
    """A unary transform of a present value."""
    lineage = child.lineage
    if op == "convert_unit":
        value = child.value if isinstance(child, Present) else None
        literal = value["literal"] if value is not None and value["kind"] == "literal" else None
        if literal is None or literal["kind"] != "decimal":
            return Failure(ABSTAINED, "input_not_decimal", lineage=lineage)
        config = binding.config or {}
        converted = convert_unit(literal, config)
        if converted.value is None:
            return Failure(ABSTAINED, str(converted.reason), lineage=lineage)
        payload = decimal_payload(converted.value, config["target_unit"], literal["quantity_scope"])
        return Present(payload, lineage=lineage, diagnostics=_notes(converted, lineage))
    if op == "normalize_geometry":
        value = child.value if isinstance(child, Present) else None
        source: Doc | None = None
        if value is not None and value["kind"] == "geometry":
            source = value["geometry"]
        elif (text := text_of(child)) is not None and native_cell(child) is not None:
            source, why = native_geometry(text, str((binding.config or {})["geometry_role"]))
            if source is None:
                return Failure(INVALID, str(why), lineage=lineage)
        if source is None:
            return Failure(ABSTAINED, "input_not_geometry", lineage=lineage)
        outcome = normalize_geometry(source, binding.pinned)
        if outcome.geometry is None:
            return Failure(
                INVALID if outcome.state == INVALID else ABSTAINED,
                str(outcome.reason),
                lineage=lineage,
            )
        notes: tuple[Doc, ...] = ()
        if outcome.swapped:
            notes += (diagnostic("axis_swapped", "input axis order yx stated as xy", lineage),)
        if outcome.crs_order_differs:
            reason = "the declared input axis order is not the source CRS's stated axis order"
            notes += (diagnostic("axis_order_not_crs_order", reason, lineage, severity="warning"),)
        payload = freeze({"kind": "geometry", "geometry": plain(outcome.geometry)})
        return Present(payload, lineage=lineage, diagnostics=notes)
    text = text_of(child)
    if text is None or not valid_unicode(text):
        reason = "input_not_text" if text is None else "invalid_encoding"
        if op in ("parse_decimal", "parse_date"):  # the node's declared invalid behaviour
            return _failed(Parsed(None, reason), str(node["invalid_behavior"]), lineage)
        return Failure(INVALID, reason, lineage=lineage)
    config = binding.config or {}
    if op == "parse_decimal":
        parsed = parse_decimal(text, config)
        if parsed.value is None:
            return _failed(parsed, str(node["invalid_behavior"]), lineage)
        return Present(
            decimal_payload(parsed.value, None, None),
            lineage=lineage,
            diagnostics=_notes(parsed, lineage),
        )
    if op == "parse_date":
        dated = parse_date(text, config, binding.pinned)
        if dated.extent is None:
            if dated.state == INVALID:
                return _failed(Parsed(None, dated.reason), str(node["invalid_behavior"]), lineage)
            return Failure(ABSTAINED, str(dated.reason), lineage=lineage)
        literal = {"kind": "temporal", "value": plain(dated.extent)}
        return Present(freeze({"kind": "literal", "literal": literal}), lineage=lineage)
    if op == "lookup_codebook":
        # only a genuine native cell's code is ever kept as a native code: its own selector comes
        # first in its lineage (control lineage is merged after it, never instead of it)
        cell_ref = lineage.selectors[0] if native_cell(child) is not None else None
        found = lookup_code(
            text, config, node["codebook_ref"], str(node["unknown_behavior"]), cell_ref
        )
        if found.payload is None:
            return Failure(ABSTAINED, str(found.reason), lineage=lineage)
        notes = ()
        if found.unmapped:
            notes = (diagnostic("unmapped_code", str(found.reason), lineage),)
        return Present(found.payload, lineage=lineage, diagnostics=notes)
    normalized = normalize_text(text, config, binding.pinned)
    return Present(text_payload(normalized), lineage=lineage)
