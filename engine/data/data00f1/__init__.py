"""DATA00F1: the exact shared immutable data fixture factory.

Materializes the packet's exact 30-record synthetic fixture corpus from three
SHA-256-pinned fixture documents, through the sole FUND02 codec and DATA00F0's composed
schema registry/validator. ``FixtureFactory`` produces immutable ``FixtureRecord``
handles (deep copies out; nothing shared or mutable escapes). ``FixtureResolver``
resolves every versioned/native reference inside the bodies by complete identity
against the injected accepted-C202 registry and the fixture registries.
``a3_binding`` applies the approved A3 fixed binding to E201 record 150 only.

Static fixture production only: a clean corpus is not semantic validity, runtime
authority or eligibility — those stay with the named sole owners.
"""

from .a3 import (
    A3_EXCLUDED,
    A3_FIELDS,
    A3_METADATA,
    A3_OPERATION,
    A3Binding,
    a3_binding,
)
from .factory import (
    FixtureCorpus,
    FixtureFactory,
    FixtureRecord,
    f1_fixture,
)
from .problems import FixtureError, Problem
from .resolver import (
    AcceptedRegistryLike,
    FixtureResolver,
    RefError,
    ResolutionReport,
    ResolvedRef,
)
from .selections import A3_SELECTOR, F1_SELECTIONS, Selection
from .sources import (
    D201F,
    D202F,
    E201,
    F1_DOCUMENTS,
    REPO_ROOT,
    FixtureDocument,
)

__all__ = [
    "A3_EXCLUDED",
    "A3_FIELDS",
    "A3_METADATA",
    "A3_OPERATION",
    "A3_SELECTOR",
    "D201F",
    "D202F",
    "E201",
    "F1_DOCUMENTS",
    "F1_SELECTIONS",
    "REPO_ROOT",
    "A3Binding",
    "AcceptedRegistryLike",
    "FixtureCorpus",
    "FixtureDocument",
    "FixtureError",
    "FixtureFactory",
    "FixtureRecord",
    "FixtureResolver",
    "Problem",
    "RefError",
    "ResolutionReport",
    "ResolvedRef",
    "Selection",
    "a3_binding",
    "f1_fixture",
]
