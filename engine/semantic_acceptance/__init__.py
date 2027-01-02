"""Semantic acceptance (DATA02D; canonical §11.3-§11.5; ADR-285): the one act that accepts the
proposals of a semantic change, over the canonical transaction and its landed owners.

* ``act``: ``SemanticAcceptance.commit``, the order of one acceptance;
* ``activation_row``: the stored activation equals the eligible one, member by member;
* ``accepted_rows``, ``index_rows``, ``projection``: the accepted versions, the index rows derived
  from them with the receipt of each, and the one place that decides what an index can hold;
* ``registry_entries``: the entries of the registry that a projection asks for, its other input;
* ``dependencies``, ``claims``: what an accepted assertion rests on, its rows, and what a lineage
  manifest may say of it and of anything accepted before;
* ``envelopes``: the exact D201 ``AcceptedAssertionEnvelope`` read back from those rows;
* ``use_gate``: the kernel's current-use gate over the one policy evaluator;
* ``content_rows``: how the owner of another content category writes its rows in the same act;
* ``owners``: what landed owners answer for the assertion handler.

Django-free and checkout-only: no route, worker, grant or shipped construction. It writes no
activation and closes no assertion, so a change that would replace one is refused. An accepted
assertion is a recorded claim with its evidence, never a verified fact.
"""

from .accepted_content import ChangeContent, Proposed, change_content
from .act import SemanticAcceptance
from .content_rows import ContentRows
from .dependencies import (
    REFINES,
    ROLES,
    Dependency,
    as_stored,
    body_dependencies,
    edge_problem,
    has_cycle,
    key_of,
    stated_dependencies,
    stated_digests,
    subject_key,
    undeclared_parents,
    use_dependencies,
)
from .envelopes import (
    accepted_lineage,
    read_accepted,
    read_accepted_assertion,
    stated_retention,
)
from .index_rows import (
    HELD,
    INDEX_COLUMNS,
    INDEX_JOINS,
    NOT_PROJECTED,
    IndexedAssertion,
    index_row_operators,
    index_row_state,
    project_again,
    semantic_digest,
)
from .owners import OntologySignatures, StoredAssertions, StoredEvidence, StoredHandles
from .projection import VERSION as PROJECTION_VERSION
from .projection import asked_entry, found_absent
from .records import (
    ASSERTION,
    AcceptedAssertion,
    AcceptedChange,
    AssertionIdentity,
    storable_id,
)
from .registry_entries import PREDICATE, RECORD, RegistryEntry, registered
from .use_gate import PolicyUseGate, RecordedUse, RecordedUses, ReviewedUses

__all__ = [
    "ASSERTION",
    "HELD",
    "INDEX_COLUMNS",
    "INDEX_JOINS",
    "NOT_PROJECTED",
    "PREDICATE",
    "PROJECTION_VERSION",
    "RECORD",
    "REFINES",
    "ROLES",
    "AcceptedAssertion",
    "AcceptedChange",
    "AssertionIdentity",
    "ChangeContent",
    "ContentRows",
    "Dependency",
    "IndexedAssertion",
    "OntologySignatures",
    "PolicyUseGate",
    "Proposed",
    "RecordedUse",
    "RecordedUses",
    "RegistryEntry",
    "ReviewedUses",
    "SemanticAcceptance",
    "StoredAssertions",
    "StoredEvidence",
    "StoredHandles",
    "accepted_lineage",
    "as_stored",
    "asked_entry",
    "body_dependencies",
    "change_content",
    "edge_problem",
    "found_absent",
    "has_cycle",
    "index_row_operators",
    "index_row_state",
    "key_of",
    "project_again",
    "read_accepted",
    "read_accepted_assertion",
    "registered",
    "semantic_digest",
    "stated_dependencies",
    "stated_digests",
    "stated_retention",
    "storable_id",
    "subject_key",
    "undeclared_parents",
    "use_dependencies",
]
