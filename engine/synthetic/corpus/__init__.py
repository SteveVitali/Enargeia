"""The shared fixture corpus: 30 selected design-fixture records, materialized and checked, and the
generation inputs prepared from it.

* ``build_corpus(journey)``: the 30 records from the SHA-256-pinned committed sources, each checked
  for existence, exact body (per-record pin; both parsed views agree), its own identity under its
  owner's codec rule, its declared schema through exactly ``schema_validator()``, and every
  reference over the declared registries (``references``), with the C202 registry taken from the
  loaded review journey, which the caller passes in (this package never imports the journey);
  ``FixtureCorpus.passed`` holds only for the exact corpus the build sealed (``factory``);
* ``corpus_inventory_problems(expected, corpus)``: a caller's selection list must be exactly the
  pinned corpus in order with typed-equal bodies;
* ``prepare_generation_inputs(corpus)``: the exact A3 generation wrapper verified against its
  whole-body digest, the four fixed current fields and their complete transitive current
  reference closure; ``resolve_historical_scope_vector`` always raises
  ``HistoricalScopeUnavailable``.

The codec, the schema registry and validator, and the review journey are used through their own
packages: there is no second codec, loader, registry or validator here. Static fixture conformance
only: the records' current semantic owners validate them and run their transactions; nothing here
is runtime eligibility, current authority, source or human truth, an approval or a handler
success. A checkout-only capability (the sources are read through ``engine.checkout``).
"""

from __future__ import annotations

from .factory import (
    CORPUS_QUALIFICATION,
    EXPECTED_UNRESOLVED,
    CorpusProblem,
    CorpusRecord,
    FixtureCorpus,
    FixtureFactoryRefusal,
    build_corpus,
    corpus_inventory_problems,
)
from .generation_inputs import (
    GENERATION_INPUTS_QUALIFICATION,
    GenerationInputs,
    GenerationInputsError,
    HistoricalScopeUnavailable,
    prepare_generation_inputs,
    resolve_historical_scope_vector,
)
from .references import REGISTRY_ORDER, ReferenceResolver, Resolution, ResolutionStatus
from .sources import SOURCE_DOCUMENTS, CorpusSourceError
from .specs import CORPUS, CorpusSchemaAssignment, CorpusSpec, IdentityRule

__all__ = [
    "CORPUS",
    "CORPUS_QUALIFICATION",
    "EXPECTED_UNRESOLVED",
    "GENERATION_INPUTS_QUALIFICATION",
    "REGISTRY_ORDER",
    "SOURCE_DOCUMENTS",
    "CorpusProblem",
    "CorpusRecord",
    "CorpusSchemaAssignment",
    "CorpusSourceError",
    "CorpusSpec",
    "FixtureCorpus",
    "FixtureFactoryRefusal",
    "GenerationInputs",
    "GenerationInputsError",
    "HistoricalScopeUnavailable",
    "IdentityRule",
    "ReferenceResolver",
    "Resolution",
    "ResolutionStatus",
    "build_corpus",
    "corpus_inventory_problems",
    "prepare_generation_inputs",
    "resolve_historical_scope_vector",
]
