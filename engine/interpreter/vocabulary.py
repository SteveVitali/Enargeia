"""The closed vocabulary of the value runtime: result states, native states, truth values and the
owner name every typed failure carries.

The states are D202 ``ValueResult``'s own (``present``, ``native_nonpresent``, ``invalid``,
``unknown``, ``abstained``, ``conflict``, ``null_literal``); the native states are C201
``F2_NativeCell``'s eight. Nothing here names an executable: the operators themselves are
``engine.semantic_rules``'s closed vocabulary, bound to exact reviewed artifacts by a registry
version (the runtime evaluates only operators that registry names, ADR-195).
"""

from __future__ import annotations

from typing import Final, Literal

from engine.semantic_rules import MAX_EXPRESSION_DEPTH

# D202 ValueResult states.
PRESENT: Final = "present"
NATIVE_NONPRESENT: Final = "native_nonpresent"
INVALID: Final = "invalid"
UNKNOWN: Final = "unknown"
ABSTAINED: Final = "abstained"
CONFLICT: Final = "conflict"
NULL_LITERAL: Final = "null_literal"
FAILURE_STATES: Final = (INVALID, UNKNOWN, ABSTAINED)
STATES: Final = (PRESENT, NATIVE_NONPRESENT, *FAILURE_STATES, CONFLICT, NULL_LITERAL)
FailureState = Literal["invalid", "unknown", "abstained"]

# C201 F2_NativeCell states: ``present`` and the seven a D202 ``native_nonpresent`` result keeps.
NATIVE_STATES: Final = (
    "present",
    "explicit_null",
    "empty_string",
    "source_omitted",
    "not_in_schema",
    "policy_omitted",
    "unavailable",
    "xml_nil",
)
NONPRESENT_STATES: Final = NATIVE_STATES[1:]

# The owner a typed failure names when the runtime itself decided it (D202, the operator owner).
OWNER: Final = "D202"
# The C202 gateway owns explicit model invocations (never a pure operator).
MODEL_OWNER: Final = "C202"

# The values of a three-valued condition, plus a typed error (C202 condition rules carry
# ``unknown_result: unknown``; D202 ``ConditionParameters`` abstain on unknown and on error).
TRUE: Final = "true"
FALSE: Final = "false"
UNKNOWN_TRUTH: Final = "unknown"
ERROR: Final = "error"
Truth = Literal["true", "false", "unknown", "error"]

# The pure operators this runtime implements (every value operator of the C202 IRExpression but
# the two model invocations, which only the C202 gateway performs), the C202 ConditionExpression
# operators and the D202 ConditionParameters operators.
PURE_VALUE_OPERATORS: Final = (
    "read",
    "literal",
    "preserve_native",
    "parse_decimal",
    "parse_date",
    "convert_unit",
    "lookup_codebook",
    "compose_key",
    "case",
    "abstain",
    "normalize_text",
    "normalize_geometry",
)
MODEL_OPERATORS: Final = ("model_extract", "model_classify")
RULE_CONDITION_OPERATORS: Final = ("eq", "not_equal", "is_present", "is_known", "all", "any", "not")
PARAMETER_CONDITION_OPERATORS: Final = (
    "eq",
    "ne",
    "lt",
    "le",
    "gt",
    "ge",
    "is_native_state",
    "and",
    "or",
    "not",
)
ORDER_OPERATORS: Final = ("lt", "le", "gt", "ge")

# The deepest nesting a bound expression may reach across the condition rules it cites, in nodes
# (each recorded expression is at most ``MAX_EXPRESSION_DEPTH`` deep and each citation chain at
# most ``MAX_CITATION_DEPTH`` long; their composition is bounded here so the walk never exhausts
# the interpreter's stack: deeper is refused ``exhausted`` at bind).
MAX_COMPOSED_DEPTH: Final = 4 * MAX_EXPRESSION_DEPTH

# MappingEdge relations (C202 §3, §24; the mapping proposal owner's own reading, mirrored and
# pinned equal by a test): an unmapped relation has no target and abstains; a broad or approximate
# edge never emits its narrower target (only the source's own native value, source-qualified).
EMITTING_RELATIONS: Final = frozenset({"equivalent_in_scope", "source_narrower_than_target"})
BROAD_RELATIONS: Final = frozenset({"source_broader_than_target", "approximate"})
UNMAPPED_RELATIONS: Final = frozenset({"no_supported_mapping", "not_representable"})

# The ordered-key encoding of C202 ``Parameter_KeyParameters`` (length-delimited UTF-8, v1).
KEY_ENCODING: Final = "length_delimited_utf8_v1"
# The text the Unicode White_Space property names (PropList, stable since Unicode 6.3; checked
# against the pinned table at bind, never ``str.isspace``, which also admits U+001C..U+001F).
WHITE_SPACE: Final = frozenset(
    {
        *range(0x0009, 0x000E),
        0x0020,
        0x0085,
        0x00A0,
        0x1680,
        *range(0x2000, 0x200B),
        0x2028,
        0x2029,
        0x202F,
        0x205F,
        0x3000,
    }
)
