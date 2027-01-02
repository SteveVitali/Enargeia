"""The registry rows one accepted assertion is checked against, on a scripted connection that keeps
what is inserted. It shows what the writer asks and writes, not that PostgreSQL takes it."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from typing import Any

from .accepted_group import Answer

Row = dict[str, Any]
TYPE = ("Permit", "1")
RECORDS = {"source-record-licence-L001": ("License", "1")}  # any other record is of ``TYPE``


class ScriptedRegistry:
    """Change any answer before writing. ``endpoints``: the registered types of a predicate's
    domain and range."""

    def __init__(self) -> None:
        self.predicates: dict[str, tuple[Any, ...]] = {
            f"predicate.{kind}": (kind, "none", None, "source_effective")
            for kind in ("text", "decimal", "boolean", "concept", "temporal", "identifier",
                         "geometry", "native", "object", "source_link")
        }  # fmt: skip
        self.predicates["predicate.area"] = ("decimal", "explicit_unit", "area", "x")
        self.predicates["predicate.price"] = ("decimal", "explicit_currency", None, "x")
        self.entities: dict[str, tuple[str, str, str]] = {"e": (*TYPE, "s")}
        self.units, self.concepts = {"m2": "area", "kg": "mass"}, {("active", "1")}
        ends = {TYPE, *RECORDS.values()}
        self.endpoints = {"predicate_domain": set(ends), "predicate_range": set(ends)}
        self.records: dict[str, tuple[str, str] | None] = dict(RECORDS)
        self.held: set[str] = set()
        self.inserted: dict[str, Row] = {}
        self.erased: list[str] = []

    def transaction(self) -> AbstractContextManager[None]:
        """A savepoint, which nothing here rolls back."""
        return nullcontext()

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Answer:
        text = query.decode()
        if text.startswith("INSERT INTO engine_p2."):
            table, _, rest = text.removeprefix("INSERT INTO engine_p2.").partition(" (")
            names = rest.partition(")")[0].split(", ")
            row = dict(zip(names, params, strict=True))
            if str(row.get("extent_id")).startswith("temporal-value:"):
                table = "temporal_value"  # beside the assertion's own valid extent
            self.inserted[table] = row
            return Answer()
        if text.startswith("DELETE FROM engine_p2."):
            self.erased.append(text.split()[2].removeprefix("engine_p2."))
            return Answer()
        found: Any = self.answer(text, params)
        return Answer([] if found is None else [found])

    def answer(self, text: str, params: Sequence[Any]) -> tuple[Any, ...] | None:
        first = params[0]
        if "engine_p2.predicate_revision" in text:
            return self.predicates.get(first)
        if "engine_p2.source_subject" in text:
            return self.records.get(first, TYPE)
        if "engine_p2.entity_anchor" in text:
            return self.entities.get(first)
        if "engine_p2.concept_revision" in text:
            return (1,) if tuple(params) in self.concepts else None
        if "engine_p2.unit_definition" in text:
            return (self.units[first],) if first in self.units else None
        if "engine_p2.assertion_version" in text:
            return (1,) if first in self.held else None
        for table, types in self.endpoints.items():
            if f"engine_p2.{table}" in text:
                return (1,) if tuple(params[2:]) in types else None
        raise AssertionError(text)


__all__ = ["RECORDS", "TYPE", "ScriptedRegistry"]
