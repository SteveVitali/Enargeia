"""The interpreter: a bounded postorder walk of validated C202 IR over an execution frame.

**Bind.** An expression is validated by the one schema validator (C202 ``IRExpression``) and
walked by the rule owner's bounded typed walk (``engine.semantic_rules.value_citations``: the
expression bounds, structural selectors and the native-subject handle rule), then every operator it
uses must be bound by the evaluation's operator registry version (exactly that registry, read and
judged current through the ``RuleSource`` seam), every grammar, conversion, codebook and transform
it cites must resolve exactly to a current recorded transform of its own operator whose meaning
the node restates (precision, zone basis, invalid and unknown behaviour, units and basis), and
every condition rule a ``case`` cites must resolve to a current condition rule, bound the same way.
Grammars, conversions, zones, Unicode tables and CRSs are checked at bind; nothing is evaluated
until the whole expression is bound. A bind failure is a ``RuntimeRefusal``: no value at all.

**Evaluate.** Each node is evaluated once, children first; its expression identity is its canonical
JSON pointer. A ``read`` yields the admitted native cell (present, or its preserved nonpresent
state), a ``literal`` its exact typed value (a number as its exact decimal, ``null`` as the program
constant ``null_literal``). Unary transforms receive present values only: a nonpresent, invalid,
unknown, abstained or conflicting input propagates unchanged, and a ``null_literal`` input is
unknown. ``case`` evaluates its condition once: true runs ``then``, false runs ``else``, unknown or
error abstains without running either, and every consulted condition operand enters the result's
lineage. Conditions are three-valued (``logic``). Model invocations are the C202 gateway's, never
a pure operator: here they abstain. ``StepBudget`` bounds the walk and cancellation stops it with
nothing produced.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Final

from engine.schemas import C202, InstanceError, schema_validator
from engine.semantic_rules import (
    RuleRefusal,
    exact_number,
    freeze,
    parse_selector,
    plain,
    same,
    value_citations,
)

from .codebooks import lookup_code
from .dates import bind_zone, parse_date
from .decimals import Parsed, check_grammar, parse_decimal, plain_decimal
from .frame import ExecutionFrame
from .geometry import bind_geometry, native_geometry, normalize_geometry
from .keys import key_payload
from .logic import compare, kleene_and, kleene_not, kleene_or
from .records import PinnedInputs, RuleSource, RuntimeRefusal, StepBudget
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


def version_ref(ref: Doc) -> dict[str, Any]:
    """The D201 ``VersionRef`` of an exact artifact (kind, ID, version, digest)."""
    return {name: ref[name] for name in ("kind", "id", "version", "digest")}


@dataclass(frozen=True, slots=True)
class _Bound:
    """What one node is bound to: its registry entry and, for a transform, its configuration and
    pinned tables; for a ``case``, its condition rule's expression."""

    entry: Doc = field(repr=False)
    config: Doc | None = field(default=None, repr=False)
    pinned: Any = field(default=None, repr=False)
    condition: Doc | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class BoundExpression:
    """A validated expression bound to exact operators, rules, transforms and pinned tables."""

    expression: Doc = field(repr=False)
    pointer: str
    nodes: Mapping[str, _Bound] = field(repr=False)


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
    try:
        checked = schema_validator().validate(
            plain(expression),
            C202.uri,
            f"/$defs/{definition}",
            version=C202.version,
            digest=C202.sha256,
        )
    except InstanceError:
        raise RuntimeRefusal("invalid", "expression_not_json", pointer) from None
    if not checked.valid:
        raise RuntimeRefusal("invalid", "expression_schema_invalid", pointer)


class Interpreter:
    """One evaluation context: an exact operator registry version, the recorded rules and
    transforms it reads, the pinned tables and the step budget (module docstring)."""

    def __init__(
        self,
        rules: RuleSource,
        registry_ref: Doc,
        pinned: PinnedInputs,
        budget: StepBudget,
    ) -> None:
        registry = rules.registry(registry_ref, "/operator_registry_ref")
        self.registry_ref = freeze(plain(registry_ref))
        self._operators: Mapping[str, Doc] = {str(e["op"]): e for e in registry["operators"]}
        self._rules = rules
        self._pinned = pinned
        self._budget = budget

    # --- bind -----------------------------------------------------------------------------

    def bind(self, expression: Doc, pointer: str = "") -> BoundExpression:
        """``expression`` validated and bound (module docstring, "Bind")."""
        validate_c202(expression, "IRExpression", pointer)
        try:
            citations = value_citations(expression, pointer)
        except RuleRefusal as error:
            raise _refused(error) from None
        self._rules.judge(citations)
        nodes: dict[str, _Bound] = {}
        self._bind_value(expression, pointer, nodes, 0)
        return BoundExpression(freeze(plain(expression)), pointer, freeze(nodes))

    def _entry(self, op: str, pointer: str) -> Doc:
        entry = self._operators.get(op)
        if entry is None:
            raise RuntimeRefusal("invalid", "operator_not_bound", pointer)
        return entry

    def _transform(self, node: Doc, op: str, pointer: str) -> Doc:
        member = _TRANSFORM_REF[op]
        body = self._rules.transform(node[member], op, f"{pointer}/{member}")
        if body["operator"] != op:
            raise RuntimeRefusal("invalid", "transform_operator_mismatch", f"{pointer}/{member}")
        if not same(body["operator_contract_ref"], self._entry(op, pointer)["contract_ref"]):
            # the transform's contract is the one this evaluation's registry version binds
            raise RuntimeRefusal("invalid", "transform_contract_not_bound", f"{pointer}/{member}")
        config: Doc = body["config"]
        parameters = config.get("parameters", config)
        for own, theirs in _AGREEMENT.get(op, ()):
            if node[own] != parameters[theirs]:
                raise RuntimeRefusal("invalid", "parameter_disagrees", f"{pointer}/{own}")
        return config

    def _bind_value(self, node: Doc, pointer: str, nodes: dict[str, _Bound], depth: int) -> None:
        op = str(node["op"])
        entry = self._entry(op, pointer)
        bound = _Bound(entry)
        if op == "parse_decimal":
            config = self._transform(node, op, pointer)
            check_grammar(config["parameters"], f"{pointer}/grammar_ref")
            bound = _Bound(entry, config["parameters"])
        elif op == "parse_date":
            config = self._transform(node, op, pointer)
            zone = bind_zone(config["parameters"], self._pinned, f"{pointer}/grammar_ref")
            bound = _Bound(entry, config["parameters"], zone)
        elif op == "convert_unit":
            config = self._transform(node, op, pointer)
            check_conversion(node, config["parameters"], pointer)
            bound = _Bound(entry, config["parameters"])
        elif op == "lookup_codebook":
            bound = _Bound(entry, self._transform(node, op, pointer))
        elif op == "normalize_text":
            config = self._transform(node, op, pointer)
            bound = _Bound(entry, config, bind_text(config, self._pinned, pointer))
        elif op == "normalize_geometry":
            config = self._transform(node, op, pointer)
            bound = _Bound(entry, config, bind_geometry(config, self._pinned, pointer))
        elif op == "case":
            at = f"{pointer}/condition_rule_ref"
            rule = self._rules.condition(node["condition_rule_ref"], at)
            expression: Doc = rule["body"]["expression"]
            self._bind_condition(expression, f"{at}/body/expression", nodes, depth + 1)
            bound = _Bound(entry, condition=expression)
        nodes[pointer] = bound
        for member in _CHILDREN.get(op, ()):
            self._bind_value(node[member], f"{pointer}/{member}", nodes, depth + 1)
        for member in ("components", "inputs"):
            for i, child in enumerate(node.get(member, ()) if op != "literal" else ()):
                self._bind_value(child, f"{pointer}/{member}/{i}", nodes, depth + 1)

    def _bind_condition(
        self, node: Doc, pointer: str, nodes: dict[str, _Bound], depth: int
    ) -> None:
        op = str(node["op"])
        nodes[pointer] = _Bound(self._entry(op, pointer))
        if op in ("all", "any"):
            for i, child in enumerate(node["conditions"]):
                self._bind_condition(child, f"{pointer}/conditions/{i}", nodes, depth + 1)
        elif op == "not":
            self._bind_condition(node["condition"], f"{pointer}/condition", nodes, depth + 1)
        else:
            for member in ("left", "right", "input"):
                if member in node:
                    self._bind_value(node[member], f"{pointer}/{member}", nodes, depth + 1)

    # --- evaluate -------------------------------------------------------------------------

    def bind_condition(self, rule_ref: Doc, pointer: str) -> BoundExpression:
        """The current condition rule ``rule_ref`` names, its expression bound like a ``case``
        condition (a mapping edge's ``condition_rule_refs``)."""
        rule = self._rules.condition(rule_ref, pointer)
        expression: Doc = rule["body"]["expression"]
        at = f"{pointer}/body/expression"
        nodes: dict[str, _Bound] = {}
        self._bind_condition(expression, at, nodes, 0)
        return BoundExpression(freeze(plain(expression)), at, freeze(nodes))

    def holds(self, bound: BoundExpression, frame: ExecutionFrame) -> tuple[Truth, Lineage]:
        """The three-valued value of a bound condition over ``frame`` and the lineage of every
        operand it consulted."""
        return self._condition(bound, bound.expression, bound.pointer, frame, Trace())

    def evaluate(self, bound: BoundExpression, frame: ExecutionFrame) -> Evaluated:
        """The value of a bound expression over ``frame`` (module docstring, "Evaluate")."""
        trace = Trace()
        result = self._value(bound, bound.expression, bound.pointer, frame, trace)
        return Evaluated(result, trace)

    def _step(self, pointer: str, trace: Trace) -> None:
        if self._budget.cancelled():
            raise RuntimeRefusal("cancelled", "evaluation_cancelled", pointer)
        trace.steps += 1
        if trace.steps > self._budget.max_nodes:
            raise RuntimeRefusal("exhausted", "step_budget_exhausted", pointer)

    def _value(
        self, bound: BoundExpression, node: Doc, pointer: str, frame: ExecutionFrame, trace: Trace
    ) -> Result:
        self._step(pointer, trace)
        op = str(node["op"])
        binding = bound.nodes[pointer]
        result = self._operate(bound, node, op, binding, pointer, frame, trace)
        trace.visited.append(pointer)
        return stamped(result, version_ref(binding.entry["implementation_ref"]))

    def _operate(
        self,
        bound: BoundExpression,
        node: Doc,
        op: str,
        binding: _Bound,
        pointer: str,
        frame: ExecutionFrame,
        trace: Trace,
    ) -> Result:
        if op == "read":
            return read_selector(str(node["selector"]), frame, pointer)
        if op == "literal":
            return literal_value(node["value"], pointer)
        if op == "abstain":
            return Failure(ABSTAINED, str(node["reason"]))
        if op in MODEL_OPERATORS:
            return Failure(ABSTAINED, "model_gateway_unavailable", MODEL_OWNER)
        if op == "case":
            return self._case(bound, node, binding, pointer, frame, trace)
        if op == "compose_key":
            parts = [
                self._value(bound, c, f"{pointer}/components/{i}", frame, trace)
                for i, c in enumerate(node["components"])
            ]
            return _compose(parts, node)
        child = self._value(bound, node["input"], f"{pointer}/input", frame, trace)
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
        bound: BoundExpression,
        node: Doc,
        binding: _Bound,
        pointer: str,
        frame: ExecutionFrame,
        trace: Trace,
    ) -> Result:
        expression = binding.condition
        if expression is None:
            raise RuntimeRefusal("invalid", "case_not_bound", pointer)
        at = f"{pointer}/condition_rule_ref/body/expression"
        value, control = self._condition(bound, expression, at, frame, trace)
        if value == TRUE:
            chosen = self._value(bound, node["then"], f"{pointer}/then", frame, trace)
        elif value == FALSE:
            chosen = self._value(bound, node["else"], f"{pointer}/else", frame, trace)
        else:
            reason = "condition_error" if value == ERROR else "condition_unknown"
            return Failure(ABSTAINED, reason, lineage=control)
        return with_lineage(chosen, control)

    def _condition(
        self, bound: BoundExpression, node: Doc, pointer: str, frame: ExecutionFrame, trace: Trace
    ) -> tuple[Truth, Lineage]:
        """A C202 ``ConditionExpression`` (every operand is evaluated and recorded: conservative
        control lineage, never short-circuit underreporting)."""
        self._step(pointer, trace)
        op = str(node["op"])
        value: Truth
        if op in ("all", "any"):
            parts = [
                self._condition(bound, c, f"{pointer}/conditions/{i}", frame, trace)
                for i, c in enumerate(node["conditions"])
            ]
            combine = kleene_and if op == "all" else kleene_or
            value, lineage = combine(p[0] for p in parts), Lineage().merge(*(p[1] for p in parts))
        elif op == "not":
            inner, lineage = self._condition(
                bound, node["condition"], f"{pointer}/condition", frame, trace
            )
            value = kleene_not(inner)
        elif op in ("eq", "not_equal"):
            left = self._value(bound, node["left"], f"{pointer}/left", frame, trace)
            right = self._value(bound, node["right"], f"{pointer}/right", frame, trace)
            value, lineage = compare(op, left, right), left.lineage.merge(right.lineage)
        else:
            operand = self._value(bound, node["input"], f"{pointer}/input", frame, trace)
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
    """A program literal's exact typed value: text, boolean, an exact decimal (never a host
    float: a binary float is accepted only when its exact value is its shortest decimal form),
    or the program constant ``null``."""
    if value is None:
        return NullLiteral()
    if type(value) is str:
        return Present(text_payload(value))
    if type(value) is bool:
        return Present(freeze({"kind": "literal", "literal": {"kind": "boolean", "value": value}}))
    number = Decimal(value) if type(value) is int else exact_number(value)
    if number is None or (type(value) is float and Decimal(repr(value)) != number):
        raise RuntimeRefusal("invalid", "inexact_literal", f"{pointer}/value")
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
        notes: tuple[Doc, ...] = (
            diagnostic("axis_swapped", "input axis order yx stated as xy", lineage),
        )
        payload = freeze({"kind": "geometry", "geometry": plain(outcome.geometry)})
        return Present(payload, lineage=lineage, diagnostics=notes if outcome.swapped else ())
    text = text_of(child)
    if text is None:
        return Failure(INVALID, "input_not_text", lineage=lineage)
    if not valid_unicode(text):
        return Failure(INVALID, "invalid_encoding", lineage=lineage)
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
        cell_ref = lineage.selectors[0] if lineage.selectors else "program_literal"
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
