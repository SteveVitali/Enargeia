"""A ``$ref`` whose fragment holds a malformed array index is refused at registration inside the
registry's own ``PointerError`` handling: a non-ASCII digit is not an index (it once resolved to
an item), and a superscript digit or an over-long index is a registration problem, never a bare
``ValueError`` escaping registration. See ADR-109 (finding F-042, D-CODEORG03A-1).
"""

from __future__ import annotations

import pytest

from engine.schemas import SchemaRegistrationError, Selection, register
from tests.engine.schemas.support import synthetic_document


def _register(index: str) -> object:
    defs = {
        "A": {"anyOf": [{"type": "string"}, {"type": "integer"}]},
        "R": {"$ref": f"#/$defs/A/anyOf/{index}"},
    }
    document, sources = synthetic_document("idx", defs)
    selections = [Selection(document, "/$defs/A"), Selection(document, "/$defs/R")]
    return register("IDX", selections, sources=sources)


def test_a_canonical_index_registers() -> None:
    """Control: ``#/$defs/A/anyOf/1`` names a schema position and registers."""
    assert _register("1") is not None


@pytest.mark.parametrize(
    "index",
    [
        pytest.param(chr(0x661), id="arabic-indic-one"),
        pytest.param(chr(0xFF11), id="fullwidth-one"),
        pytest.param(chr(0xB2), id="superscript-two"),
        pytest.param("1" * 5000, id="5000-digits"),
        pytest.param("01", id="leading-zero"),
    ],
)
def test_a_malformed_ref_index_is_a_registration_problem(index: str) -> None:
    """The ``$ref`` is refused with ``SchemaRegistrationError`` naming the reference."""
    with pytest.raises(SchemaRegistrationError, match="anyOf"):
        _register(index)
