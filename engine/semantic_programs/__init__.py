"""The closed IR compiler and IR registry of C202 interpreted programs: emission rules, pinned
dependency manifests, the compile act (``sem_c05_6``) recording an immutable ``SemanticProgram``
and its ``CompileRecord``, and the exact compiled-program seam the interpreted runtime binds.

Only ``interpreted_ir_v1`` is compiled or served; nothing here activates, evaluates, reviews,
calls a model or runs user code. In process: no database object, route or grant (the workbench
owner ``engine.workbench.semantic_programs`` mounts the SEM-C05 program operations; ADR-203).
"""

from .closure import (
    ARTIFACT_REF_KEYS,
    Closure,
    ClosureReader,
    ManifestIndex,
    body_refs,
    draft_closure,
    exact_key,
    is_artifact_ref,
    walk_closure,
)
from .compiler import (
    Compiler,
    Prepared,
    approved_joins,
    closure_is_stochastic,
    compile_roots,
    decode_request,
    has_model_node,
    project_program,
)
from .emissions import EmissionRuleRegistry
from .manifests import DependencyManifests, check_manifest
from .programs import COMPILE_OPERATION, ProgramState, SemanticPrograms, compile_record_body
from .records import (
    Compiled,
    CompilerTarget,
    CompilerTargets,
    Event,
    ProgramRefusal,
    Recorded,
    RefusalKind,
)
from .vocabulary import (
    CHECKS,
    COMPILABLE,
    COMPILE_KIND,
    COMPILE_REQUEST_MEMBERS,
    EMISSION_KIND,
    EXECUTION_MODE,
    LATER_KINDS,
    MANIFEST_KIND,
    PROGRAM_KIND,
    SCHEMA_URI,
)

__all__ = [
    "ARTIFACT_REF_KEYS",
    "CHECKS",
    "COMPILABLE",
    "COMPILE_KIND",
    "COMPILE_OPERATION",
    "COMPILE_REQUEST_MEMBERS",
    "EMISSION_KIND",
    "EXECUTION_MODE",
    "LATER_KINDS",
    "MANIFEST_KIND",
    "PROGRAM_KIND",
    "SCHEMA_URI",
    "Closure",
    "ClosureReader",
    "Compiled",
    "Compiler",
    "CompilerTarget",
    "CompilerTargets",
    "DependencyManifests",
    "EmissionRuleRegistry",
    "Event",
    "ManifestIndex",
    "Prepared",
    "ProgramRefusal",
    "ProgramState",
    "Recorded",
    "RefusalKind",
    "SemanticPrograms",
    "approved_joins",
    "body_refs",
    "check_manifest",
    "closure_is_stochastic",
    "compile_record_body",
    "compile_roots",
    "decode_request",
    "draft_closure",
    "exact_key",
    "has_model_node",
    "is_artifact_ref",
    "project_program",
    "walk_closure",
]
