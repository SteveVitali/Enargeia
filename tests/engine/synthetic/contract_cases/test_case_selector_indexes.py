"""The contract-case harness reports a case selector with a malformed array index as a body
problem of that case, inside its own ``PointerError`` handling: a superscript digit or an
over-long index never escapes as a bare ``ValueError``, and a non-ASCII digit never selects a
row. See ADR-109 (finding F-042, D-CODEORG03A-1).
"""

from __future__ import annotations

import pytest

from engine.schemas import schema_validator
from engine.synthetic.contract_cases import FixtureSchemaAssignment, evaluate_case

EXACT = {"rows": [{"instance": {}}, {"instance": {}}]}


@pytest.mark.parametrize(
    "index",
    [
        pytest.param(chr(0xB2), id="superscript-two"),
        pytest.param(chr(0x661), id="arabic-indic-one"),
        pytest.param("1" * 5000, id="5000-digits"),
    ],
)
def test_a_malformed_case_index_is_a_body_problem(index: str) -> None:
    """The case is reported (``body``: not in the exact parse) and no exception escapes."""
    assignment = FixtureSchemaAssignment(f"/rows/{index}", "0" * 64, {})  # type: ignore[arg-type]
    outcome = evaluate_case(assignment, {"instance": {}}, EXACT, schema_validator())  # type: ignore[arg-type]
    body = [p for p in outcome.problems if p.code == "body"]
    assert body and "not in the exact parse" in body[0].detail
