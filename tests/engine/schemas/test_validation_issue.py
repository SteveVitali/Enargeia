"""A ``ValidationIssue`` is an immutable value: copies, deep copies and pickles are equal, hash
alike and stay immutable, whether its alternatives were built eagerly or are still pending, and
it matches positionally in its dataclass field order.

See ADR-029.
"""

from __future__ import annotations

import copy
import pickle

import pytest

from engine.schemas import (
    SchemaValidator,
    ValidationIssue,
)
from tests.engine.schemas.support import (
    INVALID_LEAF,
    IR,
    ir_chain,
)
from tests.support.schemas import c202_entry


def _issues(validator: SchemaValidator) -> list[ValidationIssue]:
    """A directly built issue and a validation issue whose alternatives are still pending."""
    result = validator.validate_entry(ir_chain(3, INVALID_LEAF), c202_entry(validator, IR))
    lazy = result.issues[0]
    assert lazy._pending is not None  # alternatives not yet converted
    direct = ValidationIssue("/a", "/type", "type", "m", "urn:x#/$defs/A", "urn:x#/$defs/A/type")
    return [direct, lazy]


def test_validation_issues_copy_deepcopy_and_pickle_to_equal_values(
    composed_validator: SchemaValidator,
) -> None:
    """``copy``, ``deepcopy`` and ``pickle`` (both protocols) give equal, equally hashed,
    immutable issues with no pending alternatives. See ADR-029."""
    for issue in _issues(composed_validator):
        for twin in (
            copy.copy(issue),
            copy.deepcopy(issue),
            pickle.loads(pickle.dumps(issue)),
            pickle.loads(pickle.dumps(issue, protocol=0)),
        ):
            assert type(twin) is ValidationIssue
            assert twin == issue and hash(twin) == hash(issue) and repr(twin) == repr(issue)
            assert twin._pending is None
            with pytest.raises(AttributeError, match="immutable"):
                twin.message = "x"  # type: ignore[misc]


def test_validation_issues_match_positionally_in_dataclass_field_order(
    composed_validator: SchemaValidator,
) -> None:
    """``__match_args__`` is the dataclass's field order. See ADR-029."""
    assert ValidationIssue.__match_args__ == (
        "instance_path",
        "schema_path",
        "keyword",
        "message",
        "entry_uri",
        "keyword_location",
        "alternatives",
    )
    for issue in _issues(composed_validator):
        match issue:
            case ValidationIssue(path, schema_path, keyword, message, entry, location, alts):
                assert (path, schema_path, keyword, message, entry, location, alts) == (
                    issue.instance_path,
                    issue.schema_path,
                    issue.keyword,
                    issue.message,
                    issue.entry_uri,
                    issue.keyword_location,
                    issue.alternatives,
                )
            case _:
                pytest.fail("no positional match")
