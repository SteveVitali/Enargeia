"""The codec's declared nesting bound (``MAX_NESTING_DEPTH``) leaves wide headroom over every
committed document a landed consumer parses: the D201 contracts and fixtures (the codec's own
conformance sources), the C202 review-journey source, the D202 contracts and every document the
schema registry registers.

Moved here from the codec tests: it depends on the consumers' document tables, not on the codec.
See ADR-022 §3.
"""

from __future__ import annotations

from typing import Any

from engine.codec import canonical_json as cjson
from engine.codec import conformance
from engine.codec.canonical_json import MAX_NESTING_DEPTH
from engine.schemas import D202
from engine.synthetic import review_journey
from tests.support.paths import REPO_ROOT
from tests.support.schemas import CLOSURE_DOCUMENTS


def _depth(value: Any) -> int:
    best, stack = 0, [(value, 0)]
    while stack:
        node, level = stack.pop()
        if isinstance(node, dict | list):
            level += 1
            best = max(best, level)
            stack.extend(
                (child, level) for child in (node.values() if isinstance(node, dict) else node)
            )
    return best


def test_the_bound_covers_every_committed_document_a_landed_consumer_parses() -> None:
    """Each document parses with engine-cjson/1 and nests at most a quarter of the bound."""
    paths = {
        conformance.D201_CONTRACTS_PATH,
        conformance.D201_FIXTURES_PATH,
        review_journey.C202_SOURCE.path,
        D202.path,
        *(document.path for document in CLOSURE_DOCUMENTS),
    }
    for path in sorted(paths):
        data = (REPO_ROOT / path).read_bytes()
        assert _depth(cjson.parse(data)) <= MAX_NESTING_DEPTH // 4, path  # wide headroom
