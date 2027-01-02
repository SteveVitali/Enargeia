"""The D203 semantic bodies: the execution journey's artifacts and their imports, selected exactly
and checked, for the journey's execution oracle adapter.

* ``build_semantic_artifacts(contracts)``, with the review journey the caller loaded: the shared
  evidence class and codec, the 59 semantic bodies (``/artifacts``) and the 22 imported ones
  (``/imports``) of the SHA-256-pinned ``D203-execution-journey.json``, each checked against its
  registered schema, its recomputed identity, the static rules of the owner of its kind
  (``engine.semantic_rules``, ``semantic_knowledge``, ``semantic_proposals``,
  ``semantic_programs``, ``task_configuration``) and the relations of the review, evaluation,
  promotion and activation chain;
* ``selection_problems``: the same checks over a caller's selection (what a changed body,
  reference, rule or decision is held to);
* ``SemanticArtifacts.oracle_problems``: the exact original member as the oracle, the only judge
  of the members in ``ORACLE_ONLY``;
* ``SOURCE_CONFLICTS`` and ``UNRESOLVED_IN_SOURCE``: what the owners refuse of the committed
  bodies, and what those name without a body. A build carries exactly these and vouches for none.

The native members belong to ``engine.synthetic.native_starting_state``, the execution members to
the execution oracle adapter. Static fixture conformance only: no review, evaluation, promotion or
activation recorded here is current approval, execution, authority or truth (ADR-276). A
checkout-only capability.
"""

from __future__ import annotations

from .checks import CHECKS, ORACLE_ONLY
from .factory import (
    SEMANTIC_ARTIFACTS_QUALIFICATION,
    SemanticArtifacts,
    build_semantic_artifacts,
    selection_problems,
)
from .findings import SOURCE_CONFLICTS, UNRESOLVED_IN_SOURCE
from .other_producers import OTHER_PRODUCER_REFS
from .owners import LEGS
from .source import ARTIFACT_ROWS, IMPORT_ROWS, OWNED_SELECTORS

__all__ = [
    "ARTIFACT_ROWS",
    "CHECKS",
    "IMPORT_ROWS",
    "LEGS",
    "ORACLE_ONLY",
    "OTHER_PRODUCER_REFS",
    "OWNED_SELECTORS",
    "SEMANTIC_ARTIFACTS_QUALIFICATION",
    "SOURCE_CONFLICTS",
    "UNRESOLVED_IN_SOURCE",
    "SemanticArtifacts",
    "build_semantic_artifacts",
    "selection_problems",
]
