"""Builders of pinned runtime inputs from exact bytes and exact tables.

``zone_rules`` reads the rules of one zone from the exact TZif bytes the caller pinned for an exact
tz database version (``zoneinfo.ZoneInfo.from_file`` over those bytes only: never the host's zone
database or ``TZ``). ``interpreter_unicode_tables`` names the Unicode tables compiled into this
interpreter (``unicodedata``) by their exact version, so a transform pinned to another version is
refused rather than run under different tables. Nothing here reads a file, a clock or the locale.
"""

from __future__ import annotations

import io
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from .records import UnicodeTables
from .vocabulary import WHITE_SPACE


@dataclass(frozen=True, slots=True)
class TzifZoneRules:
    """One zone's rules read from pinned TZif bytes."""

    zone_id: str
    tzdb_version: str
    _zone: ZoneInfo = field(repr=False)

    def offsets(self, local: datetime) -> tuple[timedelta, ...]:
        """Every offset the naive wall time has. When both fold readings agree the wall time is
        neither in a gap nor in a fold: that one offset, read on the wall clock alone (so a
        representable local time at year 1 or 9999 has its offset in any zone, ADR-198). When
        they differ, those that round-trip to the same wall time (none in a gap, two in a fold);
        a transition at the very edge of the calendar raises ``OverflowError`` (the caller's
        typed ``date_out_of_range``)."""
        readings = {local.replace(tzinfo=self._zone, fold=f).utcoffset() for f in (0, 1)}
        if len(readings) == 1:
            (only,) = readings
            return () if only is None else (only,)
        found: set[timedelta] = set()
        for fold in (0, 1):
            offset = local.replace(tzinfo=self._zone, fold=fold).utcoffset()
            if offset is None:
                continue
            back = (local - offset).replace(tzinfo=UTC).astimezone(self._zone)
            if back.replace(tzinfo=None) == local:
                found.add(offset)
        return tuple(sorted(found))


def zone_rules(zone_id: str, tzdb_version: str, tzif: bytes) -> TzifZoneRules:
    """The rules of ``zone_id`` in tz database ``tzdb_version`` from its exact TZif bytes."""
    if type(tzif) is not bytes:
        raise TypeError("pinned TZif data must be exact bytes")
    return TzifZoneRules(zone_id, tzdb_version, ZoneInfo.from_file(io.BytesIO(tzif), key=zone_id))


def _normalize(form: str, text: str) -> str:
    if form not in ("NFC", "NFD", "NFKC", "NFKD"):
        raise ValueError(form)
    return unicodedata.normalize(form, text)  # type: ignore[arg-type]


def _casefold(text: str) -> str:
    return text.casefold()


def interpreter_unicode_tables() -> UnicodeTables:
    """The interpreter's own Unicode tables under their exact version."""
    return UnicodeTables(unicodedata.unidata_version, _normalize, _casefold, WHITE_SPACE)
