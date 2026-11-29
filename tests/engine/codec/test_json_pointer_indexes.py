"""An array index in a pointer is exactly RFC 6901's ``array-index``: ``0`` or an ASCII digit
``1``-``9`` followed by ASCII digits. Every other token under an array is a ``PointerError`` (or
the caller's ``error=`` subclass), never a bare ``ValueError``: a non-ASCII decimal digit, a
superscript, a fullwidth digit, a sign, a leading zero, and an index too long for ``int()``.
A well-formed index beyond the array is out of range without converting it. See ADR-109
(finding F-042, D-CODEORG03A-1).
"""

from __future__ import annotations

import pytest

from engine.codec import PointerError, resolve_pointer

DOCUMENT = {"a": list(range(12))}

MALFORMED = [
    pytest.param(chr(0xB2), id="superscript-two"),
    pytest.param(chr(0x661), id="arabic-indic-one"),
    pytest.param(chr(0x6F1), id="extended-arabic-indic-one"),
    pytest.param(chr(0xFF11), id="fullwidth-one"),
    pytest.param("1" + chr(0x660), id="ascii-then-arabic-zero"),
    pytest.param(chr(0x1D7CF), id="mathematical-bold-one"),
    pytest.param("01", id="leading-zero"),
    pytest.param("+1", id="sign"),
    pytest.param(" 1", id="leading-space"),
    pytest.param("1\n", id="trailing-line-feed"),
    pytest.param("", id="empty"),
    pytest.param("-", id="past-the-end"),
]


@pytest.mark.parametrize("token", MALFORMED)
def test_a_malformed_index_is_a_pointer_error(token: str) -> None:
    """Every token outside the ASCII grammar is refused as not an array index."""
    with pytest.raises(PointerError, match="is not an array index"):
        resolve_pointer(DOCUMENT, f"/a/{token}")


@pytest.mark.parametrize("token", MALFORMED)
def test_a_malformed_index_raises_the_callers_class(token: str) -> None:
    """The refusal is the ``error=`` class the caller passes, so its ``except`` still applies."""

    class OwnError(PointerError):
        pass

    with pytest.raises(OwnError):
        resolve_pointer(DOCUMENT, f"/a/{token}", error=OwnError)


@pytest.mark.parametrize("digits", [5, 4300, 4301, 5000, 100_000])
def test_a_long_well_formed_index_is_out_of_range(digits: int) -> None:
    """A canonical index longer than any index of the array is out of range, decided without
    ``int()`` (which refuses strings over 4300 digits with ``ValueError``)."""
    token = "1" * digits
    with pytest.raises(PointerError, match="out of range"):
        resolve_pointer(DOCUMENT, f"/a/{token}")


@pytest.mark.parametrize(("token", "value"), [("0", 0), ("1", 1), ("9", 9), ("10", 10),
                                              ("11", 11)])  # fmt: skip
def test_a_canonical_index_resolves(token: str, value: int) -> None:
    assert resolve_pointer(DOCUMENT, f"/a/{token}") == value


@pytest.mark.parametrize("token", ["12", "13", "99"])
def test_a_canonical_index_past_the_end_is_out_of_range(token: str) -> None:
    with pytest.raises(PointerError, match=f"index {token} out of range"):
        resolve_pointer(DOCUMENT, f"/a/{token}")


def test_a_digit_member_name_of_an_object_is_still_a_member() -> None:
    """The grammar applies to arrays only: an object member named by any string resolves."""
    document = {chr(0x661): "arabic", "01": "zero-one", "1" * 5000: "long"}
    for name in document:
        assert resolve_pointer(document, f"/{name}") == document[name]
