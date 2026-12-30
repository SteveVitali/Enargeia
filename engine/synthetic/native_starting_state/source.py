"""The pinned D203 execution journey and the native starting-state selections taken from it.

The pinned bytes and their loader are ``engine.synthetic.execution_journey``'s.
``OWNED_SELECTORS`` are the twelve top-level members this factory owns, in the journey's own
member order: the shared ``/evidence_class`` and ``/codec`` and the ten native starting-state
members (source document and registry, native observations, the accepted batch, native handles
and subject bindings, the parent packet, the consumer receipt, the policy authority and the
locators). The semantic fixture factory owns ``/artifacts`` and ``/imports`` and the execution
oracle adapter owns the other eight members (``OTHER_PRODUCER_SELECTORS``);
nothing here selects, copies or replaces them.
"""

from __future__ import annotations

from typing import Final

from engine.synthetic.execution_journey import JourneySourceError

# The journey's one source refusal, under this state's public name.
StartingStateSourceError = JourneySourceError

# The members this factory owns, in the journey's member order (packet companion selections).
OWNED_SELECTORS: Final = (
    "/evidence_class",
    "/codec",
    "/source_document",
    "/source_registry",
    "/native_observations",
    "/accepted_batch",
    "/native_handles",
    "/bindings",
    "/parent_packet",
    "/consumer_receipt_boundary",
    "/policy_authority",
    "/locators",
)
# The members the other two journey producers own (never read here).
OTHER_PRODUCER_SELECTORS: Final = {
    "semantic fixture factory": ("/artifacts", "/imports"),
    "execution oracle adapter": (
        "/execution_request",
        "/independent_expected_reference_labels",
        "/emission_batch",
        "/accepted_assertions",
        "/source_link_index_rows",
        "/source_subject_rows",
        "/correction",
        "/forbidden_effects",
    ),
}
