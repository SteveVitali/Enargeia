"""DATA00F1 — the exact shared immutable data fixture factory.

Owns exact static schema registration use, body materialization, reference and hash conformance
of the 30 selected data fixture records (the DATA00F1 companion), and the approved A3 fixed
consumption binding of ``E201-backend-fixture-state.json#/records/150``:

* ``build_corpus(fixture)``: the 30 records from the SHA-256-pinned committed sources, each
  checked for existence, exact body (per-record pin; both parsed views agree), its own identity
  under its owner's FUND02 rule, its declared schema through exactly ``schema_validator()``, and
  every reference over the declared registries (``resolution``), with the C202 registry taken from
  SEM00F's loaded fixture, which the caller passes in (this package never imports SEM00F);
* ``inventory_problems(expected, corpus)``: a caller's selection list must be exactly the pinned
  corpus in order with typed-equal bodies;
* ``a3.prepare_a3_inputs(corpus)``: the exact wrapper verified against its whole-body digest, the
  four fixed current fields and their complete transitive current reference closure;
  ``a3.resolve_historical_scope_vector`` is always unavailable.

Consumers use the SEM00F/FUND02/DATA00F0 owners through this package; there is no second codec,
loader, registry or validator here. Static fixture conformance only: the records' current
semantic owners validate them and run their transactions; nothing here is runtime eligibility,
current authority, source or human truth, an approval or a handler success.
"""

from __future__ import annotations

from . import a3, corpus, factory, resolution, sources
from .a3 import (
    A3GenerationInputs,
    A3HistoricalUnavailable,
    A3PreparationError,
    prepare_a3_inputs,
    resolve_historical_scope_vector,
)
from .corpus import CORPUS, CorpusSpec, IdentityRule, SchemaAssignment
from .factory import (
    EXPECTED_UNRESOLVED,
    QUALIFICATION,
    CorpusRecord,
    FixtureCorpus,
    FixtureFactoryRefusal,
    Problem,
    build_corpus,
    inventory_problems,
)
from .resolution import REGISTRY_ORDER, ReferenceResolver, Resolution, ResolutionStatus
from .sources import SOURCE_DOCUMENTS, FixtureSourceError

__all__ = [
    "CORPUS",
    "EXPECTED_UNRESOLVED",
    "QUALIFICATION",
    "REGISTRY_ORDER",
    "SOURCE_DOCUMENTS",
    "A3GenerationInputs",
    "A3HistoricalUnavailable",
    "A3PreparationError",
    "CorpusRecord",
    "CorpusSpec",
    "FixtureCorpus",
    "FixtureFactoryRefusal",
    "FixtureSourceError",
    "IdentityRule",
    "Problem",
    "ReferenceResolver",
    "Resolution",
    "ResolutionStatus",
    "SchemaAssignment",
    "a3",
    "build_corpus",
    "corpus",
    "factory",
    "inventory_problems",
    "prepare_a3_inputs",
    "resolution",
    "resolve_historical_scope_vector",
    "sources",
]
