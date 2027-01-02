"""Whether two assertions state the same value, a different one, or whether nobody can say; and
whether two values over one valid extent are known to be of one time.

The one exact comparison is ``engine.interpreter.compare``. This module only decides which stated
values it may be asked about. Nothing is converted, normalized or guessed:

* a value under another unit, currency or quantity scope is not comparable;
* a native value has its meaning from its mapping, so two of them are compared only under one
  mapping: the same letter in two code systems is not the same statement. Two codes differ only
  when the meaning of both is documented: nobody knows what an unresolved one says;
* two entity anchors that differ may still be one real entity. Deciding that is identity
  resolution, which is not made here;
* a typed native value, geometry, time or identifier that differs in a member which only qualifies
  it is not comparable.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final, Literal

from engine.codec import CodecError, encode
from engine.interpreter import Present, compare, is_moment
from engine.semantic_rules import freeze, plain

from .records import Doc, value_of

Comparison = Literal["same", "different", "undecided"]
_VERDICT: Final[Mapping[str, Comparison]] = {"true": "same", "false": "different"}
# a source's own word that it has no value there, which denies nothing
SILENT: Final = frozenset(
    {"explicit_null", "empty_string", "source_omitted", "not_in_schema", "xml_nil"}
)
_COMPARED_LITERALS: Final = frozenset({"text", "decimal", "boolean", "temporal"})


def native_state(body: Doc) -> str:
    """``present``, or why the native cell of the value holds none."""
    value = body["value"]
    if body["object"] is None and value["kind"] == "inherited_native":
        native = value["value"]
        if native["kind"] == "NativeValue":
            return str(native["cell"]["state"])
        if native["kind"] == "QuantityValue" and native["decimal_value"] is None:
            return "unknown"
    return "present"


def compared(left: Doc, right: Doc) -> Comparison:
    """How the values of two assertions with a present value compare (module docstring)."""
    if (left["object"] is None) != (right["object"] is None):
        return "undecided"
    a, b = value_of(left), value_of(right)
    if left["object"] is not None:
        return "same" if _alike(a, b) else "undecided"
    if a["kind"] != b["kind"]:
        return "undecided"
    if a["kind"] == "geometry":
        return "same" if _alike(a, b) else "undecided"
    if a["kind"] == "literal":
        return _literals(a["literal"], b["literal"])
    if plain(left["mapping_ref"]) != plain(right["mapping_ref"]):
        return "undecided"
    return _native(a["value"], b["value"])


def one_time(extent: Doc) -> bool:
    """Whether two values that both hold over ``extent`` are known to hold at one time. So they are
    at one moment, and in a state's period whose two ends are known and apart: between them both
    hold. In a point of a coarser precision (a day, a year), in a change window and where an end is
    unknown, one may follow the other."""
    if extent["shape"] == "point":
        return is_moment(extent)
    states = extent["lower_state"], extent["upper_state"]
    if extent["shape"] != "state_interval" or not set(states) <= {"known", "unbounded"}:
        return False
    if "unbounded" in states:
        return True
    lower, upper = (_at(plain(extent[end])) for end in ("lower", "upper"))
    return compare("lt", lower, upper) == "true"


def _at(point: Any) -> Present:
    """One end of an extent as the interpreter compares it."""
    extent = {
        "shape": "point", "lower": point, "upper": point, "lower_state": "known",
        "upper_state": "known", "bounds": "closed_point", "uncertainty_reason": None,
    }  # fmt: skip
    return Present(freeze({"kind": "literal", "literal": {"kind": "temporal", "value": extent}}))


def _alike(left: Any, right: Any) -> bool:
    """Whether both are one exact document. A binary float has no exact text: never alike."""
    try:
        return encode(left) == encode(right)
    except CodecError:
        return False


def _asked(left: dict[str, Any], right: dict[str, Any]) -> Comparison:
    return _VERDICT.get(compare("eq", Present(freeze(left)), Present(freeze(right))), "undecided")


def _literals(left: dict[str, Any], right: dict[str, Any]) -> Comparison:
    if left["kind"] == right["kind"] == "temporal" and _alike(left, right):
        extent = left["value"]
        known = "unknown" not in (extent["shape"], extent["lower_state"], extent["upper_state"])
        return "same" if known else "undecided"  # two unknown times are not one time
    if left["kind"] == right["kind"] and left["kind"] in _COMPARED_LITERALS:
        return _asked({"kind": "literal", "literal": left}, {"kind": "literal", "literal": right})
    if _alike(left, right):
        return "same"
    if left["kind"] == right["kind"] == "concept":
        # two revisions of one concept may have one meaning; two concepts are two codes
        return "different" if left["id"] != right["id"] else "undecided"
    return "undecided"


def _native(left: dict[str, Any], right: dict[str, Any]) -> Comparison:
    """Two typed native values under one mapping. Which cell of its record each was read from does
    not belong to what it says."""
    if left["kind"] != right["kind"]:
        return "undecided"
    if left["kind"] == "NativeValue":
        cells = ({"kind": "inherited_native", "value": v} for v in (left, right))
        return _asked(*cells)
    a, b = ({k: v for k, v in x.items() if k != "native_cell_ref"} for x in (left, right))
    if a.get("unknowns") or b.get("unknowns"):
        return "undecided"
    if left["kind"] == "QuantityValue":
        amounts = [x.pop("decimal_value") for x in (a, b)]
        if a["parse_state"] != "valid" or not _alike(a, b):
            return "undecided"
        texts = ({"kind": "decimal", "value": t, "unit": None, "currency": None,
                  "quantity_scope": None} for t in amounts)  # fmt: skip
        return _asked(*({"kind": "literal", "literal": t} for t in texts))
    if _alike(a, b):
        return "same"
    if left["kind"] == "CodeValue":
        codes = [x.pop("code") for x in (a, b)]
        documented = a["meaning_state"] == "documented" and _alike(a, b)
        return "different" if documented and codes[0] != codes[1] else "undecided"
    return "undecided"


__all__ = ["SILENT", "Comparison", "compared", "native_state", "one_time"]
