"""Exact page geometry: C201 ``Geometry`` values, their affine transform back to the original page,
transform chains and the honesty rules of ``GeometryObservation`` (C201 §8; R3).

A transform is the six numbers ``[a, b, c, d, e, f]`` of the PDF/SVG matrix convention: a point
``(x, y)`` maps to ``(a·x + c·y + e, b·x + d·y + f)``. Every computation is exact
(``fractions.Fraction`` of the decimal each number is written as); a binary float is read as the
decimal its ``repr`` shows, never rounded further. A chain of preprocessing steps (crop, deskew,
rotation, resolution) records each step's original-to-processed transform; a region's
``transform_to_original`` must equal the page's own transform after the inverse of that chain,
exactly. Nothing here invents geometry: unknown or unobserved geometry stays ``null`` with its
reason, and a region needs actual known geometry.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any, Final

from .vocabulary import COORDINATE_UNITS, GEOMETRY_STATES, ORIGINS

GEOMETRY_MEMBERS: Final = (
    "coordinate_unit",
    "origin",
    "axis_order",
    "bbox",
    "original_width",
    "original_height",
    "transform_to_original",
)
OBSERVATION_MEMBERS: Final = ("state", "value", "reason", "evidence_refs")


class GeometryError(ValueError):
    """A value that is not an exact geometry number or transform."""


def number(value: object) -> Fraction:
    """The exact rational a JSON number is written as (``GeometryError`` for anything else, a
    ``bool`` included)."""
    if type(value) is int:
        return Fraction(value)
    if type(value) is float:
        if value != value or value in (float("inf"), float("-inf")):
            raise GeometryError("a geometry number is finite")
        return Fraction(Decimal(repr(value)))
    if type(value) is Decimal:
        if not value.is_finite():
            raise GeometryError("a geometry number is finite")
        return Fraction(value)
    raise GeometryError("a geometry number is a JSON number")


@dataclass(frozen=True, slots=True)
class Affine:
    """An exact 2-D affine transform ``[a, b, c, d, e, f]`` (module docstring)."""

    a: Fraction
    b: Fraction
    c: Fraction
    d: Fraction
    e: Fraction
    f: Fraction

    @classmethod
    def of(cls, values: Sequence[object]) -> Affine:
        if not isinstance(values, list | tuple) or len(values) != 6:
            raise GeometryError("a transform has six numbers")
        return cls(*(number(v) for v in values))

    def apply(self, x: Fraction, y: Fraction) -> tuple[Fraction, Fraction]:
        return (self.a * x + self.c * y + self.e, self.b * x + self.d * y + self.f)

    def then(self, after: Affine) -> Affine:
        """This transform followed by ``after``."""
        return Affine(
            after.a * self.a + after.c * self.b,
            after.b * self.a + after.d * self.b,
            after.a * self.c + after.c * self.d,
            after.b * self.c + after.d * self.d,
            after.a * self.e + after.c * self.f + after.e,
            after.b * self.e + after.d * self.f + after.f,
        )

    def inverse(self) -> Affine | None:
        """The exact inverse, or ``None`` for a singular transform (no point maps back)."""
        det = self.a * self.d - self.b * self.c
        if det == 0:
            return None
        a, b, c, d = self.d / det, -self.b / det, -self.c / det, self.a / det
        return Affine(a, b, c, d, -(a * self.e + c * self.f), -(b * self.e + d * self.f))


IDENTITY: Final = Affine(*(Fraction(v) for v in (1, 0, 0, 1, 0, 0)))


def chain_to_original(page_transform: Affine, steps: Sequence[Affine]) -> Affine | None:
    """The transform from the last processed space back to the original page: the inverse of
    every original-to-processed step, last step first, then the page's own transform. ``None``
    when a step is singular."""
    total = IDENTITY
    for step in reversed(steps):
        inverse = step.inverse()
        if inverse is None:
            return None
        total = total.then(inverse)
    return total.then(page_transform)


def geometry_problems(value: object) -> list[str]:
    """The closed-shape problems of a C201 ``Geometry`` (empty: it is one)."""
    if type(value) is not dict:
        return ["geometry_not_object"]
    problems: list[str] = []
    if set(value) != set(GEOMETRY_MEMBERS):
        problems.append("geometry_members")
    if value.get("coordinate_unit") not in COORDINATE_UNITS:
        problems.append("coordinate_unit")
    if value.get("origin") not in ORIGINS:
        problems.append("origin")
    if value.get("axis_order") != "x_y":
        problems.append("axis_order")
    for name, count in (("bbox", 4), ("transform_to_original", 6)):
        items = value.get(name)
        if not isinstance(items, list) or len(items) != count:
            problems.append(name)
            continue
        try:
            [number(item) for item in items]
        except GeometryError:
            problems.append(name)
    for name in ("original_width", "original_height"):
        try:
            if number(value.get(name)) <= 0:
                problems.append(name)
        except GeometryError:
            problems.append(name)
    return problems


def region_problems(region: Mapping[str, Any], page: Mapping[str, Any]) -> list[str]:
    """Why a region's geometry is not exactly placed on the page whose known geometry is
    ``page`` (both C201 ``Geometry``): the frame (unit, origin, original size) must agree, the
    box must be ordered, its transform invertible, and its corners must map inside the
    original page."""
    problems: list[str] = []
    for name in ("coordinate_unit", "origin"):
        if region[name] != page[name]:
            problems.append(f"{name}_differs")
    width, height = number(page["original_width"]), number(page["original_height"])
    if (number(region["original_width"]), number(region["original_height"])) != (width, height):
        problems.append("original_size_differs")
    x0, y0, x1, y1 = (number(v) for v in region["bbox"])
    if x0 > x1 or y0 > y1:
        problems.append("bbox_unordered")
    transform = Affine.of(region["transform_to_original"])
    if transform.inverse() is None:
        problems.append("transform_singular")
    limit_x, limit_y = (
        (Fraction(1), Fraction(1))
        if page["coordinate_unit"] == "normalized"
        else (
            width,
            height,
        )
    )
    for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
        mx, my = transform.apply(x, y)
        if not (0 <= mx <= limit_x and 0 <= my <= limit_y):
            problems.append("bbox_outside_page")
            break
    return problems


def observation_problems(observation: object, page_state: str | None = None) -> list[str]:
    """The R3 honesty problems of a C201 ``GeometryObservation`` (empty: honest): ``known``
    carries a full geometry, no reason and at least one evidence reference; ``unknown`` and
    ``not_observed`` carry ``null`` and a reason; a ``missing`` page is ``not_observed``."""
    if type(observation) is not dict or set(observation) != set(OBSERVATION_MEMBERS):
        return ["geometry_observation_shape"]
    state, value = observation["state"], observation["value"]
    reason, evidence = observation["reason"], observation["evidence_refs"]
    if state not in GEOMETRY_STATES or not isinstance(evidence, list):
        return ["geometry_observation_shape"]
    problems: list[str] = []
    if state == "known":
        problems += geometry_problems(value)
        if reason is not None:
            problems.append("known_geometry_with_reason")
        if not evidence:
            problems.append("known_geometry_without_evidence")
    else:
        if value is not None:
            problems.append("geometry_invented")
        if type(reason) is not str or not reason:
            problems.append("geometry_reason_missing")
    if page_state == "missing" and state != "not_observed":
        problems.append("missing_page_geometry_observed")
    return problems


def original_box(geometry: Mapping[str, Any]) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """The smallest axis-aligned box on the original page holding a ``Geometry``'s bbox corners
    mapped by its ``transform_to_original`` (``GeometryError`` for an unreadable value)."""
    x0, y0, x1, y1 = (number(v) for v in geometry["bbox"])
    transform = Affine.of(geometry["transform_to_original"])
    points = [transform.apply(x, y) for x, y in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def region_within(inner: Mapping[str, Any], outer: Mapping[str, Any]) -> bool:
    """Whether region ``inner`` lies inside region ``outer`` on the same original page: the same
    unit, origin and original size, and ``inner``'s original box inside ``outer``'s (ADR-159
    §4: a field takes segments only from its planned region)."""
    try:
        same = all(inner[n] == outer[n] for n in ("coordinate_unit", "origin")) and (
            number(inner["original_width"]),
            number(inner["original_height"]),
        ) == (number(outer["original_width"]), number(outer["original_height"]))
        if not same:
            return False
        a, b = original_box(inner), original_box(outer)
    except (GeometryError, KeyError, TypeError):
        return False
    return b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3]
