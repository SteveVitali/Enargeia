"""Date and time parsing under declared Gregorian formats (C202 ``Parameter_DateParameters``).

Every format is fixed width: ``YYYY``, ``MM``, ``DD``, ``HH``, ``mm`` and ``ss`` are ASCII decimal
fields of exactly that width, ``SSS`` is exactly three fractional digits and ``Z`` accepts an
uppercase ``Z`` or an explicit ``±HH:MM`` offset: no month names, no two-digit years, no locale.
A literal must have exactly one interpretation among the declared formats (``03/04/2026`` under
both ``DD/MM/YYYY`` and ``MM/DD/YYYY`` abstains; ``13/04/2026`` has one). The date must exist in
the Gregorian calendar.

Precision is kept: a year, month or day stays a date of that precision (never an invented UTC
midnight), and a grammar that declares a year, month or day precision emits a date of exactly that
precision from the written calendar fields even when its format is finer (the declared precision
and the value agree); a wall time without an offset stays local and, without a documented zone,
carries no zone and is incomparable to an instant. An instant needs an explicit offset or a
documented zone resolved through the pinned rules of its exact tz database version. Under a
documented zone a folded wall time (a DST repeat) abstains at every time precision, local included,
unless the literal states its offset (so no ambiguous local value is ever produced, and none is
compared), and a wall time in a gap does not exist (invalid). A value whose UTC instant falls
outside the Gregorian years 1-9999 is invalid (``date_out_of_range``), never an interpreter error.
A documented zone whose rules are not pinned cannot be bound (``unavailable``).
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

from .records import PinnedInputs, RuntimeRefusal, ZoneRules
from .values import frozen

_FIELD: Final = {
    "YYYY": r"(?P<year>[0-9]{4})",
    "MM": r"(?P<month>[0-9]{2})",
    "DD": r"(?P<day>[0-9]{2})",
    "HH": r"(?P<hour>[0-9]{2})",
    "mm": r"(?P<minute>[0-9]{2})",
    "ss": r"(?P<second>[0-9]{2})",
    "SSS": r"(?P<millis>[0-9]{3})",
    "Z": r"(?P<offset>Z|[+-][0-9]{2}:[0-9]{2})",
}
_TOKEN: Final = re.compile(r"YYYY|MM|DD|HH|mm|ss|SSS|Z")
_FORMAT_PRECISION: Final = {
    "YYYY": "year",
    "YYYY-MM": "month",
}


def _pattern(form: str) -> re.Pattern[str]:
    parts: list[str] = []
    position = 0
    for token in _TOKEN.finditer(form):
        parts.append(re.escape(form[position : token.start()]))
        parts.append(_FIELD[token.group()])
        position = token.end()
    parts.append(re.escape(form[position:]))
    return re.compile("".join(parts), re.ASCII)


@dataclass(frozen=True, slots=True)
class Reading:
    """One interpretation of a literal: its fields (absent ones ``None``), its offset in minutes
    (``None``: no offset stated) and the finest precision its format states."""

    year: int
    month: int | None
    day: int | None
    hour: int | None
    minute: int | None
    second: int | None
    millis: int | None
    offset: int | None
    precision: str


def _precision(form: str) -> str:
    if "Z" in form:
        return "instant"
    if "HH" in form:
        return "local_datetime"
    return _FORMAT_PRECISION.get(form, "day")


def _reading(form: str, literal: str) -> Reading | None:
    match = _pattern(form).fullmatch(literal)
    if match is None:
        return None
    found = {k: v for k, v in match.groupdict().items() if v is not None}
    numbers = {k: int(v) for k, v in found.items() if k != "offset"}
    offset: int | None = None
    if "offset" in found:
        text = found["offset"]
        if text != "Z":
            hours, minutes = int(text[1:3]), int(text[4:6])
            if hours > 23 or minutes > 59:
                return None
            offset = (hours * 60 + minutes) * (-1 if text[0] == "-" else 1)
        else:
            offset = 0
    year = numbers["year"]
    month, day = numbers.get("month"), numbers.get("day")
    hour, minute, second = numbers.get("hour"), numbers.get("minute"), numbers.get("second")
    if year < 1 or (month is not None and not 1 <= month <= 12):
        return None
    if day is not None and (month is None or not 1 <= day <= calendar.monthrange(year, month)[1]):
        return None
    if hour is not None and (hour > 23 or (minute or 0) > 59 or (second or 0) > 59):
        return None
    millis = numbers.get("millis")
    return Reading(year, month, day, hour, minute, second, millis, offset, _precision(form))


@dataclass(frozen=True, slots=True)
class DateOutcome:
    """A parse outcome: a D201 temporal extent (a known point), or the failure state and reason."""

    extent: Mapping[str, Any] | None
    state: str | None = None
    reason: str | None = None


def bind_zone(
    parameters: Mapping[str, Any], pinned: PinnedInputs, pointer: str
) -> ZoneRules | None:
    """The pinned rules a grammar's documented zone names (``None`` for any other basis), else a
    bind refusal: a documented basis without its zone and tz database version, or whose exact
    rules are not pinned, cannot run (never the host zone, never a newer database)."""
    zone, version = parameters["timezone_id"], parameters["tzdb_version"]
    if parameters["timezone_basis"] != "documented":
        if zone is not None or version is not None:
            raise RuntimeRefusal("invalid", "timezone_without_documented_basis", pointer)
        return None
    if zone is None or version is None:
        raise RuntimeRefusal("invalid", "timezone_basis_incomplete", pointer)
    rules = pinned.zones.get((version, zone))
    if rules is None or rules.zone_id != zone or rules.tzdb_version != version:
        raise RuntimeRefusal("unavailable", "timezone_unavailable", pointer)
    return rules


def _point(domain: str, literal: str, precision: str, basis: str | None) -> Mapping[str, Any]:
    point = {"domain": domain, "literal": literal, "precision": precision, "timezone_basis": basis}
    return frozen(
        {
            "shape": "point",
            "lower": point,
            "upper": point,
            "lower_state": "known",
            "upper_state": "known",
            "bounds": "closed_point",
            "uncertainty_reason": None,
        }
    )


def _wall(reading: Reading) -> datetime:
    return datetime(
        reading.year,
        reading.month or 1,
        reading.day or 1,
        reading.hour or 0,
        reading.minute or 0,
        reading.second or 0,
        (reading.millis or 0) * 1000,
    )


def _clock_text(moment: datetime, millis: int | None) -> tuple[str, str]:
    # formatted field by field: the platform ``strftime`` does not pad years below 1000 everywhere
    text = (
        f"{moment.year:04d}-{moment.month:02d}-{moment.day:02d}"
        f"T{moment.hour:02d}:{moment.minute:02d}:{moment.second:02d}"
    )
    if millis is None:
        return text, "second"
    return f"{text}.{moment.microsecond // 1000:03d}", "fractional_second"


def _offset_label(minutes: int) -> str:
    if minutes == 0:
        return "UTC"
    sign = "+" if minutes > 0 else "-"
    return f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


def _date_text(reading: Reading, precision: str) -> str:
    text = f"{reading.year:04d}"
    if precision != "year" and reading.month is not None:
        text += f"-{reading.month:02d}"
    if precision == "day" and reading.day is not None:
        text += f"-{reading.day:02d}"
    return text


def parse_date(literal: str, parameters: Mapping[str, Any], zone: ZoneRules | None) -> DateOutcome:
    """``literal`` parsed under ``parameters`` with the bound zone rules (module docstring)."""
    readings = {r for f in parameters["formats"] if (r := _reading(f, literal)) is not None}
    if not readings:
        return DateOutcome(None, "invalid", "date_grammar_mismatch")
    if len(readings) > 1:
        return DateOutcome(None, "abstained", "ambiguous_date_format")
    (reading,) = readings
    declared = parameters["precision"]
    if reading.precision in ("year", "month", "day"):
        precision = declared if declared in ("year", "month") else reading.precision
        return DateOutcome(_point("date", _date_text(reading, precision), precision, None))
    wall = _wall(reading)
    try:
        offsets = () if zone is None else zone.offsets(wall)
    except OverflowError:
        return DateOutcome(None, "invalid", "date_out_of_range")
    basis = None if zone is None else zone.zone_id
    if zone is not None and not offsets:
        return DateOutcome(None, "invalid", "nonexistent_local_time")
    if (
        reading.offset is not None
        and zone is not None
        and (timedelta(minutes=reading.offset) not in offsets)
    ):
        return DateOutcome(None, "invalid", "offset_not_in_zone")
    if declared in ("year", "month", "day"):
        # the declared precision is a date: the written calendar date, at exactly that precision
        return DateOutcome(_point("date", _date_text(reading, declared), declared, None))
    if reading.offset is not None:
        try:
            text, precision = _clock_text(wall - timedelta(minutes=reading.offset), reading.millis)
        except OverflowError:
            return DateOutcome(None, "invalid", "date_out_of_range")
        return DateOutcome(
            _point("instant", text + "Z", precision, basis or _offset_label(reading.offset))
        )
    if len(offsets) > 1:  # a fold: which of its offsets the source meant is not stated
        return DateOutcome(None, "abstained", "dst_fold_requires_offset")
    if declared != "instant":
        text, precision = _clock_text(wall, reading.millis)
        return DateOutcome(_point("local", text, precision, basis))
    if zone is None:
        return DateOutcome(None, "abstained", "instant_requires_offset_or_zone")
    try:
        text, precision = _clock_text(wall - offsets[0], reading.millis)
    except OverflowError:
        return DateOutcome(None, "invalid", "date_out_of_range")
    return DateOutcome(_point("instant", text + "Z", precision, basis))
