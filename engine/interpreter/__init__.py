"""The pure typed operator and interpreted-program runtime: the D202 value algebra
(``ValueResult`` states, native states, three-valued conditions) and the bounded postorder
interpreter of validated C202 IR.

Exact decimals and rational conversions, Gregorian dates under pinned tz database rules (unknown
zones stay local), pinned Unicode normalization and pinned CRS/pipeline geometry, ordered native
keys, codebooks and join frame semantics. Every operator it runs is named by an exact operator
registry version of the one rule registry (``engine.semantic_rules``): it is never a second
operator registry, compiler or selector parser. No operator opens a network connection, a file, a
database or a clock, calls a model or runs user code; every table it consults is pinned and
passed in. Internal library: nothing is mounted, routed, granted or installed here (ADR-195).
"""

from .bindings import RecordedRules
from .conditions import ConditionOutcome, decode_condition_parameters, evaluate_condition_parameters
from .dates import parse_date
from .decimals import parse_decimal, plain_decimal
from .evaluation import BoundExpression, Evaluated, Interpreter, Trace, version_ref
from .frame import AdmittedRecord, ExecutionFrame, admitted_record, execution_frame
from .joins import JoinedPair, JoinOutcome, JoinRecord, deduplicate_witnesses, join_frame
from .keys import encode_key
from .logic import compare, is_moment, kleene_and, kleene_not, kleene_or
from .pinned import interpreter_unicode_tables, zone_rules
from .programs import ProgramRun, ProgramValue, run_program
from .records import (
    NO_COMPILED_PROGRAMS,
    Authority,
    CompiledPrograms,
    CrsDefinition,
    PinnedInputs,
    Pipeline,
    RuleSource,
    RuntimeRefusal,
    StepBudget,
    UnicodeTables,
    ZoneRules,
)
from .units import convert_unit
from .values import (
    Alternative,
    Conflict,
    Failure,
    Lineage,
    NativeNonpresent,
    NullLiteral,
    Present,
    Result,
    SubjectHandle,
    value_result,
    value_result_problems,
)
from .vocabulary import BROAD_RELATIONS

__all__ = [
    "BROAD_RELATIONS",
    "NO_COMPILED_PROGRAMS",
    "AdmittedRecord",
    "Alternative",
    "Authority",
    "BoundExpression",
    "CompiledPrograms",
    "ConditionOutcome",
    "Conflict",
    "CrsDefinition",
    "Evaluated",
    "ExecutionFrame",
    "Failure",
    "Interpreter",
    "JoinOutcome",
    "JoinRecord",
    "JoinedPair",
    "Lineage",
    "NativeNonpresent",
    "NullLiteral",
    "PinnedInputs",
    "Pipeline",
    "Present",
    "ProgramRun",
    "ProgramValue",
    "RecordedRules",
    "Result",
    "RuleSource",
    "RuntimeRefusal",
    "StepBudget",
    "SubjectHandle",
    "Trace",
    "UnicodeTables",
    "ZoneRules",
    "admitted_record",
    "compare",
    "convert_unit",
    "decode_condition_parameters",
    "deduplicate_witnesses",
    "encode_key",
    "evaluate_condition_parameters",
    "execution_frame",
    "interpreter_unicode_tables",
    "is_moment",
    "join_frame",
    "kleene_and",
    "kleene_not",
    "kleene_or",
    "parse_date",
    "parse_decimal",
    "plain_decimal",
    "run_program",
    "value_result",
    "value_result_problems",
    "version_ref",
    "zone_rules",
]
