"""Semantic acceptance (DATA02D; canonical §11.3-§11.5; ADR-285): the one act that accepts the
proposals of a semantic change, over the canonical transaction and its landed owners.

* ``act``: ``SemanticAcceptance.commit``, the order of one acceptance;
* ``activation_row``: the stored activation equals the eligible one, member by member;
* ``accepted_rows``, ``projection``: the assertion rows and what their index can hold;
* ``envelopes``: the exact D201 ``AcceptedAssertionEnvelope`` read back from those rows;
* ``use_gate``: the kernel's current-use gate over the one policy evaluator;
* ``content_rows``: how the owner of another content category writes its rows in the same act;
* ``owners``: what landed owners answer for the assertion handler.

Django-free and checkout-only: no route, worker, grant or shipped construction. It writes no
activation and closes no assertion, so a change that would replace one is refused. An accepted
assertion is a recorded claim with its evidence, never a verified fact.
"""

from .accepted_content import Proposed
from .act import SemanticAcceptance
from .content_rows import ContentRows
from .envelopes import read_accepted, read_accepted_assertion, stated_retention
from .owners import OntologySignatures, StoredAssertions, StoredEvidence, StoredHandles
from .records import ASSERTION, AcceptedAssertion, AcceptedChange, AssertionIdentity
from .use_gate import PolicyUseGate, RecordedUse, RecordedUses, ReviewedUses

__all__ = [
    "ASSERTION",
    "AcceptedAssertion",
    "AcceptedChange",
    "AssertionIdentity",
    "ContentRows",
    "OntologySignatures",
    "PolicyUseGate",
    "Proposed",
    "RecordedUse",
    "RecordedUses",
    "ReviewedUses",
    "SemanticAcceptance",
    "StoredAssertions",
    "StoredEvidence",
    "StoredHandles",
    "read_accepted",
    "read_accepted_assertion",
    "stated_retention",
]
