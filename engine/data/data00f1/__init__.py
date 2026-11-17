"""DATA00F1 — the exact shared immutable data fixture factory (static, offline, synthetic).

* ``load_corpus(realm="synthetic-fixture")``: the 30 selected records (``CORPUS_SELECTIONS``, the
  DATA00F1 companion order) produced from the SHA-256-pinned original bytes of E201 fixture state,
  D201 and D202 fixtures, all-or-nothing. Each ``FixtureRecord`` keeps the whole original node
  (``value()``; an E201 wrapper entire), its declared identity verified with FUND02 (E201
  ``whole_body`` fixture codec, a registry addition's declared codec, the D201 logical-artifact
  profile) and, where the source declares a registered schema, a structural pass through DATA00F0's
  ``f0_validator`` (``schema_result``). ``corpus_problems`` is the complete ordered oracle.
* ``FixtureResolver``: exact typed-reference resolution (C202 via SEM00F's loaded fixture, passed
  in; D201 registry additions and corrections; E201 records by whole-body hash), transitive,
  missing/conflict/unsupported refused.
* ``prepare_generation(corpus, fixture, operation="arch_c04_4")``: the approved A3 binding for the
  E201 ``/records/150`` wrapper (``GENERATION_BINDING``): the complete wrapper and whole-body
  digest, the four fixed current fields and their fully resolved closure, and the binding's
  static identity equalities.
  ``historical_resolution(..., selector="/body/scope_vector")`` is always
  ``HistoricalUnavailable`` (missing ``fixture-content/1``; no substitute).

Static fixture production only: never runtime eligibility, source truth, human truth, current
approval or authorization; each record's named current semantic owner keeps every current check
(ADR-022). The package never imports SEM00F, opens a database or reaches the network.
"""

from __future__ import annotations

from . import factory, generation, resolver, selections, sources
from .factory import (
    QUALIFICATION,
    SYNTHETIC_REALM,
    FixtureCorpus,
    FixtureFactoryError,
    FixtureRealmError,
    FixtureRecord,
    corpus_problems,
    load_corpus,
    load_corpus_bytes,
)
from .generation import (
    GENERATION_BINDING,
    GenerationBinding,
    GenerationBindingError,
    GenerationInput,
    GenerationPreparationError,
    HistoricalUnavailable,
    generation_problems,
    historical_problems,
    historical_resolution,
    prepare_generation,
)
from .resolver import (
    RESOLUTION_ORDER,
    ClosureError,
    FixtureResolver,
    ResolutionError,
    Resolved,
    reference_kind,
    references,
)
from .selections import (
    CORPUS_SELECTIONS,
    KEY_ORDER_RELAXED,
    NO_SOURCE_SCHEMA,
    UNREGISTERED,
    FixtureSelection,
    SchemaTarget,
)
from .sources import (
    D201_FIXTURES,
    D202_FIXTURES,
    E201_JOURNEYS,
    E201_STATE,
    FIXTURE_DOCUMENTS,
    FixtureDocument,
    FixtureSourceError,
    ParsedDocument,
    parse_document,
)

__all__ = [
    "CORPUS_SELECTIONS",
    "D201_FIXTURES",
    "D202_FIXTURES",
    "E201_JOURNEYS",
    "E201_STATE",
    "FIXTURE_DOCUMENTS",
    "GENERATION_BINDING",
    "KEY_ORDER_RELAXED",
    "NO_SOURCE_SCHEMA",
    "QUALIFICATION",
    "RESOLUTION_ORDER",
    "SYNTHETIC_REALM",
    "UNREGISTERED",
    "ClosureError",
    "FixtureCorpus",
    "FixtureDocument",
    "FixtureFactoryError",
    "FixtureRealmError",
    "FixtureRecord",
    "FixtureResolver",
    "FixtureSelection",
    "FixtureSourceError",
    "GenerationBinding",
    "GenerationBindingError",
    "GenerationInput",
    "GenerationPreparationError",
    "HistoricalUnavailable",
    "ParsedDocument",
    "ResolutionError",
    "Resolved",
    "SchemaTarget",
    "corpus_problems",
    "factory",
    "generation",
    "generation_problems",
    "historical_problems",
    "historical_resolution",
    "load_corpus",
    "load_corpus_bytes",
    "parse_document",
    "prepare_generation",
    "reference_kind",
    "references",
    "resolver",
    "selections",
    "sources",
]
