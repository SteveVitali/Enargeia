"""The closed vocabulary of typed rules, transforms and pinned operator registries.

Kinds, schema URIs and enumerations are the contracts' own (C202 ``SemanticRule``,
``TransformRule`` and ``OperatorRegistryVersion``; the operator table of 09 §4.2, whose rows are
the ``op`` values of the C202 ``IRExpression``, ``ConditionExpression`` and ``EmissionRule``
definitions). Nothing here names an executable: an operator is a closed name bound to exact
reviewed contract and implementation artifacts by a registry version, and no operator, rule or
transform is ever run by this package (ADR-185).
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from engine.schemas import C202

C202_SCHEMA: Final = C202.uri
C202_VERSION: Final = C202.version
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"

RULE_KIND: Final = "SemanticRule"
TRANSFORM_KIND: Final = "TransformRule"
REGISTRY_KIND: Final = "OperatorRegistryVersion"
KINDS: Final = (RULE_KIND, TRANSFORM_KIND, REGISTRY_KIND)
SCHEMA_URI: Final = MappingProxyType({kind: f"{C202_SCHEMA}#/$defs/{kind}" for kind in KINDS})

# The value operators of the C202 IRExpression (09 §4.2 rows read ... abstain).
VALUE_OPERATORS: Final = (
    "read",
    "literal",
    "preserve_native",
    "parse_decimal",
    "parse_date",
    "convert_unit",
    "lookup_codebook",
    "compose_key",
    "case",
    "model_extract",
    "model_classify",
    "abstain",
    "normalize_text",
    "normalize_geometry",
)
# The typed three-valued operators of the C202 ConditionExpression.
CONDITION_OPERATORS: Final = ("eq", "not_equal", "is_present", "is_known", "all", "any", "not")
# The emitting operators of the C202 EmissionRule (09 §4.2 emit_assertion, emit_native_relation).
EMISSION_OPERATORS: Final = ("emit_assertion", "emit_native_relation")
# Every operator a registry version may bind: the closed IR, never SQL, Python, shell or network.
OPERATORS: Final = (*VALUE_OPERATORS, *CONDITION_OPERATORS, *EMISSION_OPERATORS)
# The explicit model invocations: never deterministic (C202 "SemanticProgram.deterministic is true
# iff no stochastic/model-dependent node exists"); every other operator is a pure operator.
MODEL_OPERATORS: Final = ("model_extract", "model_classify")

# The TransformRule operators and the closed parameter variant each one takes (C202 config kinds).
TRANSFORM_OPERATORS: Final = (
    "normalize_text",
    "normalize_geometry",
    "parse_date",
    "parse_decimal",
    "convert_unit",
    "lookup_codebook",
    "compose_key",
)
CONFIG_OF: Final = MappingProxyType(
    {
        "normalize_text": "text",
        "normalize_geometry": "geometry",
        "lookup_codebook": "lookup",
        "parse_decimal": "decimal",
        "parse_date": "date",
        "convert_unit": "unit",
        "compose_key": "key",
    }
)
NORMALIZATION_FORMS: Final = ("NFC", "NFD", "NFKC", "NFKD", "none")
CASE_MODES: Final = ("preserve", "unicode_casefold")
WHITESPACE: Final = ("preserve", "trim", "collapse")
AXIS_ORDERS: Final = ("xy", "yx")
LOOKUP_RELATIONS: Final = (
    "equivalent_in_scope",
    "source_narrower_than_target",
    "source_broader_than_target",
    "approximate",
    "no_supported_mapping",
)
DECIMAL_SEPARATORS: Final = (".", ",")
GROUP_SEPARATORS: Final = (".", ",", " ")
GROUPINGS: Final = ("none", "groups_of_three")
SIGNS: Final = ("leading_minus", "leading_plus_minus", "parentheses_or_leading_minus")
DECIMAL_ROUNDING: Final = ("half_even", "half_up", "toward_zero", "floor", "ceiling")
UNIT_ROUNDING: Final = ("exact_only", *DECIMAL_ROUNDING)
ON_INVALID: Final = ("abstain", "retain_unparsed")
KEY_NATIVE_TYPES: Final = ("string", "integer_literal")
KEY_MAX_COMPONENTS: Final = 1024
DATE_FORMATS: Final = (
    "YYYY-MM-DD",
    "YYYY-MM",
    "YYYY",
    "YYYY-MM-DDTHH:mm:ss",
    "YYYY-MM-DDTHH:mm:ss.SSS",
    "YYYY-MM-DDTHH:mm:ssZ",
    "YYYY-MM-DDTHH:mm:ss.SSSZ",
    "DD/MM/YYYY",
    "MM/DD/YYYY",
)
DATE_MAX_FORMATS: Final = 1024
PRECISIONS: Final = ("day", "month", "year", "local_datetime", "instant")
TIMEZONE_BASES: Final = ("documented", "unknown", "not_applicable")
# The finest precision each date format can state (a declared precision no format reaches would
# invent it: "Year/month/day remain their precision, never invented UTC midnight", 09 §4.2).
FORMAT_PRECISION: Final = MappingProxyType(
    {
        "YYYY-MM-DD": "day",
        "YYYY-MM": "month",
        "YYYY": "year",
        "YYYY-MM-DDTHH:mm:ss": "local_datetime",
        "YYYY-MM-DDTHH:mm:ss.SSS": "local_datetime",
        "YYYY-MM-DDTHH:mm:ssZ": "instant",
        "YYYY-MM-DDTHH:mm:ss.SSSZ": "instant",
        "DD/MM/YYYY": "day",
        "MM/DD/YYYY": "day",
    }
)
# Coarse to fine; ``instant`` is a ``local_datetime`` with an offset or a documented zone.
PRECISION_ORDER: Final = ("year", "month", "day", "local_datetime", "instant")

# SemanticRule body kinds.
RULE_BODIES: Final = (
    "condition",
    "native_preservation",
    "evidence_selector",
    "valid_extent",
    "null_policy",
    "ambiguity_policy",
    "multiplicity_policy",
)
# The trusted scoped native-subject handle a ``read`` may name (C202 NativeSubjectBinding: "$source_
# record resolves only this binding; model/rule cannot invent an entity or derive identity").
SOURCE_HANDLE: Final = "$source_record"

# The bound of every interpreted expression (C202: "All recursive IR evaluation is depth/node/
# record bounded"): the contracts name no number, so these are readings for the operator
# (ADR-185 §4, D-SEM02A-4). The schema validator separately refuses nesting deeper than 128.
MAX_EXPRESSION_DEPTH: Final = 32
MAX_EXPRESSION_NODES: Final = 1024
# The bound of every JSON number a body holds: at most this many decimal digits in its exact plain
# expansion (``1e4000`` is 4001 digits: refused at decode, never stored or served; a reading for the
# operator, ADR-186 §3, D-SEM02A-4).
MAX_NUMBER_DIGITS: Final = 64
# The bound of every chain of records of this owner one record rests on (its citation depth: 1 for
# a record citing no record of this owner, else one more than the deepest record it cites, a
# transform's binding registry versions included). C202's "depth/node/record bounded" names no
# number; a record past it is refused ``citation_too_deep`` at create, so every read re-judges at
# most this many records deep (a reading for the operator, ADR-187, D-SEM02A-4).
MAX_CITATION_DEPTH: Final = 32

ARTIFACT_REF_MEMBERS: Final = ("id", "version", "kind", "schema_version", "digest")
VERSION_REF_MEMBERS: Final = ("kind", "id", "version", "digest")
VERSION_REF_TEXT_MAX: Final = 512
