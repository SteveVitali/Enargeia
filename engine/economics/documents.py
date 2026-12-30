"""The closed decoders of the E201 ``EconomicScenario`` and ``CostReadout`` and their owner rules.

``decode_economic_scenario`` and ``decode_cost_readout`` accept exactly the pinned members of the
two E201 definitions (and the shared ``Ref``: a ``VersionedRef`` or an ``UnversionedRef``): a
private plain copy, or ``EconomicsRefusal("invalid", <code>, <pointer>)`` at the first offending
member. Numbers are kept as their exact value (an ``int``, or the ``Decimal`` a codec
``JsonNumber``, a ``Decimal`` or a binary float exactly is), never rounded and never a float, so the
arithmetic of ``engine.economics.scenarios`` and ``engine.economics.accounting`` is exact. A
``date-time`` is an RFC 3339 instant with an offset (asserted here: the one validator treats
``format`` as an annotation).

Exact numbers (ADR-251 §1). Every sum, product and ratio of the package is a ``Fraction``; no
arithmetic runs in a ``Decimal`` context, so nothing rounds. A number is admitted only inside the
codec's numeric bound (``MAX_NUMERIC_TOKEN``: its last digit's place at least ``10^-4096``, its
first below ``10^4096``, at most 4096 digits; else ``number_out_of_range``), which is checked on
the written exponent before any fraction is built, so an exponent-form token such as
``1E-200000`` is refused at once. ``exact_value`` is the one reader of a library input: an ``int``
(never ``bool``) or a finite ``Decimal`` (never a float), non-negative unless the caller says
otherwise. ``exact_decimal`` is the one writer of a result: the finite decimal exactly equal to a
fraction, or ``None`` when none exists (a non-terminating ratio such as 1/3, which each caller
reports with its reason, never as zero), and ``number_out_of_range`` beyond the bound.

The relational rules JSON Schema does not state (``scenario_problems``, ``readout_problems``) are
the owner's (``x-economics-protocol``, the F201 E201 binding): one volume per dimension, every rate
joined to exactly one volume and never a second rate of the same stage and dimension nor a second
price per attempt of one stage (alternatives are separate scenarios, never rows of one), a semantic
rate on the packet's all-attempt volume (``attempted_task``, legacy ``semantic_tasks_month``) never
beside a second semantic rate, that volume never multiplied again, a price only with its currency,
an unknown rate never valued, a quoted or observed price only with its observation instant, founder
valuation only with its currency; and for a readout: one scenario branch at most, a receipt never
on a scenario line, one receipt on one line however its reference is spelled, subtotals per
currency equal to their lines (an actual amount without a receipt is not in them), every line of
unknown cost and every unreceipted actual amount disclosed by its stage in ``unpriced_categories``,
a whole cost only when it has lines and nothing is unpriced, and a cost per correct useful result
only over a known whole cost and a positive count. Nothing here defaults a price, rate, volume,
currency or cap: a null stays null.

What these rules do not establish (ADR-252). Any other volume counts what the caller declares: a
volume of every attempt under another name, or two alternatives over differently named volumes,
passes, because no structural check can read what a volume counts. A reference is decoded as a full
E201 ``Ref`` and never resolved: it may name nothing. A decoded ``whole_cost_known`` is therefore
the readout's own claim, which ``e201_cost_inspect`` does not serve. See ADR-250 to ADR-253.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any, Final

from engine.codec import MAX_NUMERIC_TOKEN, CodecError, JsonNumber

from .vocabulary import (
    ALL_ATTEMPT_DIMENSIONS,
    ATTEMPT_UNIT,
    E201,
    LINE_BASES,
    LIST_MAX,
    LONG,
    RATE_BASES,
    READOUT_BASES,
    SCENARIO_BASIS,
    SEMANTIC_STAGE,
    SHORT,
    STAGES,
)

Number = Decimal | int
_DATE_TIME: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})"
)
_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_VERSIONED: Final = ("schema_uri", "kind", "id", "version", "digest")
_UNVERSIONED: Final = ("schema_uri", "kind", "id")
# The interpreter's default integer-string limit: a longer integral decimal is no JSON integer.
_INTEGER_DIGITS: Final = 4300


class EconomicsRefusal(Exception):
    """A refused economics act: ``kind`` (``invalid``, ``conflict``, ``absent``, ``forbidden``,
    ``stale``), a closed ``code`` and, for a body member, its JSON pointer."""

    def __init__(self, kind: str, code: str, pointer: str | None = None) -> None:
        super().__init__(code if pointer is None else f"{code} at {pointer}")
        self.kind = kind
        self.code = code
        self.pointer = pointer


# The codec's numeric bound (ADR-251 §1): places and digit counts, and the integer and fraction
# sizes they allow. Integer comparisons only: a bounded value is never converted to text first.
_PLACES: Final = MAX_NUMERIC_TOKEN
_INT_BOUND: Final[int] = 10**MAX_NUMERIC_TOKEN
_FRACTION_BOUND: Final[int] = 10 ** (2 * MAX_NUMERIC_TOKEN)


def in_bounds(number: Number) -> bool:
    """Whether an ``int`` or finite ``Decimal`` lies inside the codec's numeric bound (module
    docstring). Only a decimal's written exponent and digit count are read."""
    if type(number) is int:
        return -_INT_BOUND < number < _INT_BOUND
    assert type(number) is Decimal and number.is_finite()
    parts = number.as_tuple()
    assert isinstance(parts.exponent, int)
    return (
        parts.exponent >= -_PLACES and number.adjusted() < _PLACES and len(parts.digits) <= _PLACES
    )


def exact_value(value: Any, what: str, *, minimum: int | None = 0) -> Fraction:
    """The exact value of one library input (module docstring): ``{what}_not_exact`` for anything
    but an ``int`` or a finite ``Decimal`` (a ``bool`` or a float included),
    ``number_out_of_range`` outside the codec bound, ``negative_{what}`` below ``minimum``."""
    if type(value) is not int and (type(value) is not Decimal or not value.is_finite()):
        raise EconomicsRefusal("invalid", f"{what}_not_exact")
    if not in_bounds(value):
        raise EconomicsRefusal("invalid", "number_out_of_range")
    if minimum is not None and value < minimum:
        raise EconomicsRefusal("invalid", f"negative_{what}")
    return Fraction(value)


def maybe_value(value: Any, what: str, *, minimum: int | None = 0) -> Fraction | None:
    return None if value is None else exact_value(value, what, minimum=minimum)


def exact_decimal(value: Fraction | Number) -> Decimal | None:
    """The finite decimal exactly equal to ``value``, built digit by digit (no context, never
    rounded), else ``None`` when no finite decimal equals it; ``number_out_of_range`` when the
    value or its decimal lies outside the codec bound (module docstring)."""
    fraction = value if type(value) is Fraction else exact_value(value, "number", minimum=None)
    if abs(fraction.numerator) >= _FRACTION_BOUND or fraction.denominator >= _FRACTION_BOUND:
        raise EconomicsRefusal("invalid", "number_out_of_range")
    rest = fraction.denominator
    twos = (rest & -rest).bit_length() - 1
    rest >>= twos
    fives = 0
    while rest % 5 == 0:
        rest //= 5
        fives += 1
    if rest != 1:
        return None
    places = max(twos, fives)
    if places > _PLACES:
        raise EconomicsRefusal("invalid", "number_out_of_range")
    scaled = fraction.numerator * 10**places // fraction.denominator
    if not -_INT_BOUND < scaled < _INT_BOUND:
        raise EconomicsRefusal("invalid", "number_out_of_range")
    digits = tuple(int(c) for c in str(abs(scaled)))
    found = Decimal((1 if scaled < 0 else 0, digits, -places))
    if not in_bounds(found):
        raise EconomicsRefusal("invalid", "number_out_of_range")
    return found


def decimal_of(value: Fraction) -> Decimal:
    """``exact_decimal`` of a sum or product of finite decimals, which always terminates."""
    found = exact_decimal(value)
    if found is None:
        raise EconomicsRefusal("invalid", "non_terminating_decimal")
    return found


def require_ref(value: Any, what: str) -> dict[str, str]:
    """A full E201 ``Ref`` (``VersionedRef`` or ``UnversionedRef``) as a plain copy, else
    ``{what}_ref_invalid``: an empty or partial mapping is never a reference (ADR-251 §5). Only
    its shape is checked: it is decoded, never resolved, and may name nothing (ADR-252 §3)."""
    try:
        return _R.ref(value, "")
    except EconomicsRefusal:
        raise EconomicsRefusal("invalid", f"{what}_ref_invalid") from None


def exact_number(value: Any) -> Number | None:
    """The exact value of a JSON number (``int``, codec ``JsonNumber``, ``Decimal`` or binary
    float, never through ``repr``), else ``None``. ``bool`` is not a number."""
    if type(value) is int:
        return value
    try:
        if type(value) is JsonNumber:
            number = value.as_decimal()
        elif type(value) is Decimal:
            number = value
        elif type(value) is float:
            number = Decimal(value)
        else:
            return None
    except CodecError:
        return None
    if not number.is_finite():
        return None
    return number


def stated_decimals(document: Any) -> Any:
    """A readout answer with each JSON float of its members, lines and subtotals read as the
    decimal its shortest form states (``0.1`` is one tenth). That is what the job owner's
    ``cost_readouts`` writes: it emits a float only when its shortest form is the exact
    minor-unit amount. Other values, and anything that is not such a document, are unchanged for
    the decoder to judge; the document is not modified."""

    def read(value: Any) -> Any:
        return Decimal(repr(value)) if type(value) is float and math.isfinite(value) else value

    if type(document) is not dict:
        return document
    found = {name: read(value) for name, value in document.items()}
    for name in ("lines", "known_subtotals"):
        if type(found.get(name)) is list:
            found[name] = [
                {k: read(v) for k, v in item.items()} if type(item) is dict else item
                for item in found[name]
            ]
    return found


def parse_instant(text: str) -> datetime:
    """An RFC 3339 instant with an offset as an aware ``datetime`` (``ValueError`` otherwise)."""
    if not _DATE_TIME.fullmatch(text):
        raise ValueError("not an RFC 3339 instant")
    moment = datetime.fromisoformat(text.upper().replace("Z", "+00:00"))
    if moment.utcoffset() is None:
        raise ValueError("no offset")
    return moment


class _Reader:
    """The first refusal of a closed decode (``invalid`` at its pointer)."""

    @staticmethod
    def fail(pointer: str, code: str) -> EconomicsRefusal:
        return EconomicsRefusal("invalid", code, pointer or "/")

    def obj(self, value: Any, pointer: str, members: tuple[str, ...]) -> dict[str, Any]:
        if type(value) is not dict:
            raise self.fail(pointer, "type")
        for name in value:
            if type(name) is not str or name not in members:
                raise self.fail(f"{pointer}/{name}", "additional_property")
        for name in members:
            if name not in value:
                raise self.fail(f"{pointer}/{name}", "required")
        return value

    def text(self, value: Any, pointer: str, maximum: int = SHORT) -> str:
        if type(value) is not str:
            raise self.fail(pointer, "type")
        if not value or len(value) > maximum:
            raise self.fail(pointer, "length")
        if "\x00" in value:
            raise self.fail(pointer, "nul_character")
        if any("\ud800" <= c <= "\udfff" for c in value):
            raise self.fail(pointer, "lone_surrogate")
        return value

    def maybe_text(self, value: Any, pointer: str) -> str | None:
        return None if value is None else self.text(value, pointer)

    def enum(self, value: Any, pointer: str, allowed: tuple[str, ...]) -> str:
        if type(value) is not str or value not in allowed:
            raise self.fail(pointer, "enum")
        return value

    def boolean(self, value: Any, pointer: str) -> bool:
        if type(value) is not bool:
            raise self.fail(pointer, "type")
        return value

    def number(self, value: Any, pointer: str, minimum: int | None = None) -> Number:
        number = exact_number(value)
        if number is None:
            raise self.fail(pointer, "type")
        if not in_bounds(number):
            raise self.fail(pointer, "number_out_of_range")
        if minimum is not None and number < minimum:
            raise self.fail(pointer, "minimum")
        return number

    def maybe_number(self, value: Any, pointer: str, minimum: int | None = None) -> Number | None:
        return None if value is None else self.number(value, pointer, minimum)

    def integer(self, value: Any, pointer: str, minimum: int, maximum: int | None = None) -> int:
        """A JSON Schema ``integer`` (a number whose exact value is integral), as the ``int``."""
        number = exact_number(value)
        if number is not None and not in_bounds(number):
            raise self.fail(pointer, "number_out_of_range")
        if isinstance(number, Decimal):
            if number != number.to_integral_value() or number.adjusted() >= _INTEGER_DIGITS:
                raise self.fail(pointer, "type")
            number = int(number)
        if number is None:
            raise self.fail(pointer, "type")
        if number < minimum:
            raise self.fail(pointer, "minimum")
        if maximum is not None and number > maximum:
            raise self.fail(pointer, "maximum")
        return number

    def maybe_integer(self, value: Any, pointer: str, minimum: int) -> int | None:
        return None if value is None else self.integer(value, pointer, minimum)

    def instant(self, value: Any, pointer: str) -> str:
        if type(value) is not str or len(value) > 64:
            raise self.fail(pointer, "format")
        try:
            parse_instant(value)
        except ValueError:
            raise self.fail(pointer, "format") from None
        return value

    def maybe_instant(self, value: Any, pointer: str) -> str | None:
        return None if value is None else self.instant(value, pointer)

    def array(self, value: Any, pointer: str, item: Callable[[Any, str], Any]) -> list[Any]:
        if type(value) is not list:
            raise self.fail(pointer, "type")
        if len(value) > LIST_MAX:
            raise self.fail(pointer, "max_items")
        return [item(member, f"{pointer}/{index}") for index, member in enumerate(value)]

    def ref(self, value: Any, pointer: str) -> dict[str, str]:
        """An E201 ``Ref``: exactly one of ``VersionedRef`` and ``UnversionedRef``."""
        if type(value) is not dict:
            raise self.fail(pointer, "type")
        members = _VERSIONED if "version" in value or "digest" in value else _UNVERSIONED
        got = self.obj(value, pointer, members)
        out = {name: self.text(got[name], f"{pointer}/{name}") for name in members}
        if "digest" in out and not _DIGEST.fullmatch(out["digest"]):
            raise self.fail(f"{pointer}/digest", "pattern")
        return out

    def maybe_ref(self, value: Any, pointer: str) -> dict[str, str] | None:
        return None if value is None else self.ref(value, pointer)


_R: Final = _Reader()

_SCENARIO: Final = (
    "name", "version", "workload_ref", "basis", "period_days", "volumes", "rates",
    "retry_multiplier", "incident_hours", "founder_value_per_hour", "founder_value_currency",
    "expected_previous",
)  # fmt: skip
_VOLUME: Final = ("dimension", "amount", "unit", "assumption_basis")
_RATE: Final = (
    "stage", "denominator_dimension", "cash_per_unit", "currency", "human_seconds_per_unit",
    "price_observed_at", "basis",
)  # fmt: skip
_READOUT: Final = (
    "basis", "period_start", "period_end", "root_refs", "lines", "known_subtotals",
    "unpriced_categories", "whole_cost_known", "correct_useful_count", "cost_per_correct_useful",
    "allocation_policy_ref",
)  # fmt: skip
_LINE: Final = (
    "line_id", "effect_key", "attempt_id", "scenario_ref", "stage", "cash", "currency",
    "active_seconds", "wait_seconds", "basis", "receipt_ref",
)  # fmt: skip


def _volume(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _VOLUME)
    return {
        "dimension": _R.text(got["dimension"], f"{pointer}/dimension"),
        "amount": _R.maybe_number(got["amount"], f"{pointer}/amount", 0),
        "unit": _R.text(got["unit"], f"{pointer}/unit"),
        "assumption_basis": _R.text(got["assumption_basis"], f"{pointer}/assumption_basis", LONG),
    }


def _rate(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _RATE)
    return {
        "stage": _R.enum(got["stage"], f"{pointer}/stage", STAGES),
        "denominator_dimension": _R.text(
            got["denominator_dimension"], f"{pointer}/denominator_dimension"
        ),
        "cash_per_unit": _R.maybe_number(got["cash_per_unit"], f"{pointer}/cash_per_unit", 0),
        "currency": _R.maybe_text(got["currency"], f"{pointer}/currency"),
        "human_seconds_per_unit": _R.maybe_number(
            got["human_seconds_per_unit"], f"{pointer}/human_seconds_per_unit", 0
        ),
        "price_observed_at": _R.maybe_instant(
            got["price_observed_at"], f"{pointer}/price_observed_at"
        ),
        "basis": _R.enum(got["basis"], f"{pointer}/basis", RATE_BASES),
    }


def decode_economic_scenario(value: Any, pointer: str = "") -> dict[str, Any]:
    """The closed E201 ``EconomicScenario`` (module docstring), then ``scenario_problems``."""
    got = _R.obj(value, pointer, _SCENARIO)
    if got["basis"] != SCENARIO_BASIS:
        raise _R.fail(f"{pointer}/basis", "const")
    body = {
        "name": _R.text(got["name"], f"{pointer}/name"),
        "version": _R.text(got["version"], f"{pointer}/version"),
        "workload_ref": _R.ref(got["workload_ref"], f"{pointer}/workload_ref"),
        "basis": SCENARIO_BASIS,
        "period_days": _R.integer(got["period_days"], f"{pointer}/period_days", 1, 366),
        "volumes": _R.array(got["volumes"], f"{pointer}/volumes", _volume),
        "rates": _R.array(got["rates"], f"{pointer}/rates", _rate),
        "retry_multiplier": _R.number(got["retry_multiplier"], f"{pointer}/retry_multiplier", 1),
        "incident_hours": _R.maybe_number(got["incident_hours"], f"{pointer}/incident_hours", 0),
        "founder_value_per_hour": _R.maybe_number(
            got["founder_value_per_hour"], f"{pointer}/founder_value_per_hour", 0
        ),
        "founder_value_currency": _R.maybe_text(
            got["founder_value_currency"], f"{pointer}/founder_value_currency"
        ),
        "expected_previous": _R.maybe_ref(got["expected_previous"], f"{pointer}/expected_previous"),
    }
    scenario_problems(body, pointer)
    return body


def counts_every_attempt(volume: Mapping[str, Any]) -> bool:
    """Whether a volume bears one of the packet's two names for the all-attempt volume (F201
    ``scenario_unit_mapping``), so it already holds every retry. Any other volume is what the
    caller declares it to be: this does not detect an all-attempt volume under another name."""
    return volume["dimension"] in ALL_ATTEMPT_DIMENSIONS


def _price_basis(volume: Mapping[str, Any]) -> tuple[str, str]:
    """What a stage may be priced on only once: the attempt (a named all-attempt volume, or any
    volume in the mapping's unit ``attempt``), else the volume's own dimension. Disjoint charges
    on other volumes (noncached, cached and output tokens; raw, index and backup storage; label
    and rights hours) are separate prices, not alternatives (§19.1)."""
    if counts_every_attempt(volume) or volume["unit"] == ATTEMPT_UNIT:
        return ("unit", ATTEMPT_UNIT)
    return ("dimension", volume["dimension"])


def line_ids(body: Mapping[str, Any]) -> list[str]:
    """The scenario readout's line ids: ``name:stage``, with ``:dimension`` for a stage priced
    on more than one volume."""
    stages = [rate["stage"] for rate in body["rates"]]
    return [
        f"{body['name']}:{rate['stage']}"
        if stages.count(rate["stage"]) == 1
        else f"{body['name']}:{rate['stage']}:{rate['denominator_dimension']}"
        for rate in body["rates"]
    ]


def scenario_problems(body: Mapping[str, Any], pointer: str = "") -> None:
    """The owner rules of a decoded scenario (module docstring); raises at the first."""
    dimensions: dict[str, int] = {}
    for index, volume in enumerate(body["volumes"]):
        if volume["dimension"] in dimensions:
            raise _R.fail(f"{pointer}/volumes/{index}/dimension", "volume_dimension_repeated")
        dimensions[volume["dimension"]] = index
    joined: set[tuple[str, tuple[str, str]]] = set()
    semantic: list[bool] = []  # whether each semantic rate is on the packet's all-attempt volume
    for index, rate in enumerate(body["rates"]):
        at = f"{pointer}/rates/{index}"
        if rate["denominator_dimension"] not in dimensions:
            raise _R.fail(f"{at}/denominator_dimension", "rate_volume_unmatched")
        volume = body["volumes"][dimensions[rate["denominator_dimension"]]]
        key = (rate["stage"], _price_basis(volume))
        if key in joined:
            # Alternative prices are separate scenario versions, never rows of one (F201-R3).
            raise _R.fail(at, "alternative_rates_in_one_scenario")
        joined.add(key)
        if rate["stage"] == SEMANTIC_STAGE:
            semantic.append(counts_every_attempt(volume))
            if len(semantic) > 1 and any(semantic):
                # "One matching volume joins exactly one semantic rate per scenario" (F201
                # ``scenario_unit_mapping``), whatever the other rate is counted on (ADR-253 §1).
                raise _R.fail(at, "alternative_rates_in_one_scenario")
        if rate["cash_per_unit"] is not None and rate["currency"] is None:
            raise _R.fail(f"{at}/currency", "currency_required")
        if rate["basis"] == "unknown" and (
            rate["cash_per_unit"] is not None or rate["human_seconds_per_unit"] is not None
        ):
            raise _R.fail(f"{at}/basis", "unknown_rate_valued")
        if rate["basis"] in ("quoted", "observed") and rate["price_observed_at"] is None:
            raise _R.fail(f"{at}/price_observed_at", "price_observation_required")
        if rate["basis"] == "assumed" and rate["price_observed_at"] is not None:
            raise _R.fail(f"{at}/price_observed_at", "assumed_price_observed")
    if (body["founder_value_per_hour"] is None) != (body["founder_value_currency"] is None):
        raise _R.fail(f"{pointer}/founder_value_currency", "founder_value_currency")
    if body["retry_multiplier"] != 1 and any(map(counts_every_attempt, body["volumes"])):
        # An all-attempt volume already counts every retry (F201 retry convention).
        raise _R.fail(f"{pointer}/retry_multiplier", "retries_counted_twice")
    if any(len(line_id) > SHORT for line_id in line_ids(body)):
        # The served readout's ``line_id`` (``name:stage[:dimension]``) is an E201 short text.
        raise _R.fail(f"{pointer}/name", "line_id_too_long")


def _line(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, _LINE)
    return {
        "line_id": _R.text(got["line_id"], f"{pointer}/line_id"),
        "effect_key": _R.maybe_text(got["effect_key"], f"{pointer}/effect_key"),
        "attempt_id": _R.maybe_text(got["attempt_id"], f"{pointer}/attempt_id"),
        "scenario_ref": _R.maybe_ref(got["scenario_ref"], f"{pointer}/scenario_ref"),
        "stage": _R.text(got["stage"], f"{pointer}/stage"),
        "cash": _R.maybe_number(got["cash"], f"{pointer}/cash"),
        "currency": _R.maybe_text(got["currency"], f"{pointer}/currency"),
        "active_seconds": _R.maybe_number(got["active_seconds"], f"{pointer}/active_seconds", 0),
        "wait_seconds": _R.maybe_number(got["wait_seconds"], f"{pointer}/wait_seconds", 0),
        "basis": _R.enum(got["basis"], f"{pointer}/basis", LINE_BASES),
        "receipt_ref": _R.maybe_ref(got["receipt_ref"], f"{pointer}/receipt_ref"),
    }


def _subtotal(value: Any, pointer: str) -> dict[str, Any]:
    got = _R.obj(value, pointer, ("currency", "amount"))
    return {
        "currency": _R.text(got["currency"], f"{pointer}/currency"),
        "amount": _R.number(got["amount"], f"{pointer}/amount"),
    }


def decode_cost_readout(value: Any, pointer: str = "") -> dict[str, Any]:
    """The closed E201 ``CostReadout`` (module docstring), then ``readout_problems``."""
    got = _R.obj(value, pointer, _READOUT)
    body = {
        "basis": _R.enum(got["basis"], f"{pointer}/basis", READOUT_BASES),
        "period_start": _R.instant(got["period_start"], f"{pointer}/period_start"),
        "period_end": _R.instant(got["period_end"], f"{pointer}/period_end"),
        "root_refs": _R.array(got["root_refs"], f"{pointer}/root_refs", _R.ref),
        "lines": _R.array(got["lines"], f"{pointer}/lines", _line),
        "known_subtotals": _R.array(
            got["known_subtotals"], f"{pointer}/known_subtotals", _subtotal
        ),
        "unpriced_categories": _R.array(
            got["unpriced_categories"], f"{pointer}/unpriced_categories", _R.text
        ),
        "whole_cost_known": _R.boolean(got["whole_cost_known"], f"{pointer}/whole_cost_known"),
        "correct_useful_count": _R.maybe_integer(
            got["correct_useful_count"], f"{pointer}/correct_useful_count", 0
        ),
        "cost_per_correct_useful": _R.maybe_number(
            got["cost_per_correct_useful"], f"{pointer}/cost_per_correct_useful", 0
        ),
        "allocation_policy_ref": _R.ref(
            got["allocation_policy_ref"], f"{pointer}/allocation_policy_ref"
        ),
    }
    readout_problems(body, pointer)
    return body


def receipt_identity(ref: Mapping[str, Any]) -> tuple[str, str, str]:
    """One receipt is its schema, kind and id: a versioned and an unversioned reference to it, or
    two versions of it, are the same receipt (ADR-252 §4)."""
    return (str(ref["schema_uri"]), str(ref["kind"]), str(ref["id"]))


def charges_of(body: Mapping[str, Any]) -> frozenset[tuple[str, ...]]:
    """The charges a decoded readout's lines state: each line's receipt, attempt and effect. Two
    readouts that hold one of them count the same cost, whatever their own IDs (ADR-261 §2)."""
    found: set[tuple[str, ...]] = set()
    for line in body["lines"]:
        if line["receipt_ref"] is not None:
            found.add(("receipt", *receipt_identity(line["receipt_ref"])))
        found |= {(name, str(line[name])) for name in ("attempt_id", "effect_key")
                  if line[name] is not None}  # fmt: skip
    return frozenset(found)


def readout_problems(body: Mapping[str, Any], pointer: str = "") -> None:
    """The owner rules of a decoded readout (module docstring); raises at the first. Every sum
    and ratio is exact (``Fraction``)."""
    if parse_instant(body["period_end"]) < parse_instant(body["period_start"]):
        raise _R.fail(f"{pointer}/period_end", "period_reversed")
    seen: set[str] = set()
    attempts: set[str] = set()
    receipts: set[tuple[str, str, str]] = set()
    branches: set[tuple[str, ...]] = set()
    sums: dict[str, Fraction] = {}
    unknown_cash = unreceipted = False
    unlisted: str | None = None
    for index, line in enumerate(body["lines"]):
        at = f"{pointer}/lines/{index}"
        if line["line_id"] in seen:
            raise _R.fail(f"{at}/line_id", "line_repeated")
        seen.add(line["line_id"])
        # One attempt is one line and one receipt is one line: a second line of either would
        # count the same cost twice (F201 ``attempts``/``cash``, ADR-251 §2).
        if line["attempt_id"] is not None:
            if line["attempt_id"] in attempts:
                raise _R.fail(f"{at}/attempt_id", "attempt_repeated")
            attempts.add(line["attempt_id"])
        if line["receipt_ref"] is not None:
            receipt = receipt_identity(line["receipt_ref"])
            if receipt in receipts:
                raise _R.fail(f"{at}/receipt_ref", "receipt_repeated")
            receipts.add(receipt)
        scenario = line["scenario_ref"]
        if body["basis"] == "actual" and (line["basis"] == "scenario" or scenario is not None):
            raise _R.fail(at, "scenario_line_in_actual_readout")
        if body["basis"] == "scenario" and (line["basis"] == "actual" or scenario is None):
            raise _R.fail(at, "actual_line_in_scenario_readout")
        if line["basis"] == "scenario" and scenario is None:
            raise _R.fail(f"{at}/scenario_ref", "scenario_ref_required")
        if line["receipt_ref"] is not None and (
            line["basis"] == "scenario" or (line["basis"] == "unknown" and scenario is not None)
        ):
            # A receipt is only ever an actual one, never a scenario number (F201 E201 binding).
            # A finished act of unknown cost has its receipt and stays unknown (ADR-252 §4).
            raise _R.fail(f"{at}/receipt_ref", "receipt_not_actual")
        if line["basis"] == "unknown" and line["cash"] is not None:
            # An unknown line is never a known amount (ADR-251 §5).
            raise _R.fail(f"{at}/cash", "unknown_line_valued")
        if line["basis"] != "actual" or line["receipt_ref"] is None:
            unreceipted = True
        if scenario is not None:
            branches.add(tuple(scenario[name] for name in sorted(scenario)))
        if len(branches) > 1:
            raise _R.fail(f"{at}/scenario_ref", "alternatives_not_additive")
        if line["cash"] is not None and line["currency"] is None:
            raise _R.fail(f"{at}/currency", "currency_required")
        if line["cash"] is None or (line["basis"] == "actual" and line["receipt_ref"] is None):
            # Not a known cost: an unknown one, or an actual amount nothing evidences. It is
            # outside the subtotals, so its stage must be disclosed (§19.1, ADR-253 §3).
            unknown_cash = unknown_cash or line["cash"] is None
            if unlisted is None and line["stage"] not in body["unpriced_categories"]:
                unlisted = f"{at}/stage"
        else:
            currency = line["currency"]
            sums[currency] = sums.get(currency, Fraction(0)) + Fraction(line["cash"])
    if body["whole_cost_known"] and not body["lines"]:
        # No line states any cost, so there is no whole to know (§19.1, ADR-252 §1).
        raise _R.fail(f"{pointer}/whole_cost_known", "whole_cost_unlined")
    unpriced = bool(body["unpriced_categories"]) or unknown_cash
    if body["whole_cost_known"] and unpriced:
        raise _R.fail(f"{pointer}/whole_cost_known", "whole_cost_unknown")
    if body["whole_cost_known"] and unreceipted:
        # Every line of a known whole is an actual one citing its receipt (ADR-251 §5). The
        # citation is not resolved and the lines are not compared with ``C_all``, so passing
        # this is still the producer's own claim; the owner withholds it (ADR-252 §1).
        raise _R.fail(f"{pointer}/whole_cost_known", "whole_cost_unreceipted")
    if unlisted is not None:
        raise _R.fail(unlisted, "unpriced_category_unlisted")
    stated: dict[str, Fraction] = {}
    for index, subtotal in enumerate(body["known_subtotals"]):
        if subtotal["currency"] in stated:
            raise _R.fail(f"{pointer}/known_subtotals/{index}", "subtotal_currency_repeated")
        stated[subtotal["currency"]] = Fraction(subtotal["amount"])
    if stated != sums:
        raise _R.fail(f"{pointer}/known_subtotals", "subtotal_disagrees")
    per_useful = body["cost_per_correct_useful"]
    if per_useful is not None:
        count = body["correct_useful_count"]
        if not body["whole_cost_known"] or not count or len(sums) != 1:
            raise _R.fail(f"{pointer}/cost_per_correct_useful", "cost_per_useful_undefined")
        (total,) = sums.values()
        if total != Fraction(per_useful) * count:
            raise _R.fail(f"{pointer}/cost_per_correct_useful", "cost_per_useful_disagrees")


@dataclass(frozen=True, slots=True)
class Branch:
    """One scenario branch's exact identity (its ``scenario_ref``)."""

    ref: Mapping[str, str]

    def key(self) -> tuple[str, ...]:
        return tuple(self.ref[name] for name in sorted(self.ref))


def same_ref(left: Mapping[str, Any] | None, right: Mapping[str, Any] | None) -> bool:
    """Two E201 refs name the same exact identity (every member equal, the same members)."""
    return left is not None and right is not None and dict(left) == dict(right)


def ref(kind: str, identifier: str, version: str, digest: str) -> dict[str, str]:
    """The E201 ``VersionedRef`` of a recorded version."""
    return {"schema_uri": E201, "kind": kind, "id": identifier, "version": version,
            "digest": digest}  # fmt: skip


def texts(values: Sequence[str]) -> list[str]:
    return list(values)
