"""Geometry normalization under pinned coordinate reference systems and pipelines (C202
``TransformRule`` geometry configuration over a D201 ``Geometry``).

The input must state a known CRS: an absent CRS abstains ``unknown_crs`` and is never read as
WGS84; another CRS than the transform's source abstains. The coordinates must nest exactly as
their type requires (a point is one position; a line string at least two; a polygon rings of at
least four positions that close; a multipolygon at least one polygon), every position two finite
exact numbers within the CRS bounds. Invalid topology is returned invalid, never repaired. An axis
swap is explicit (the transform's declared input axis order), the pipeline is the exact pinned one
(an identity pipeline still validates its CRS) and the output states longitude/latitude order for
a geographic target. The source CRS's own stated axis order is consulted: a transform whose
declared input order differs from it is reported (``axis_order_not_crs_order``, a warning), never
silently reconciled. Every coordinate, input and output, has at most ``MAX_NUMBER_DIGITS`` plain
digits, counted from its coefficient and exponent before anything is expanded (a longer one is
invalid ``coordinate_not_representable``). The role, precision basis, accuracy and uncertainty are
kept as they were: digits never prove accuracy, and nothing here infers a site, parcel or rooftop.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import Any, Final

from engine.codec import CodecError, parse
from engine.semantic_rules import MAX_NUMBER_DIGITS, exact_number, freeze, number_digits, plain

from .decimals import exact_context, plain_decimal
from .records import CrsDefinition, PinnedInputs, Pipeline, RuntimeRefusal

_TYPES: Final = ("Point", "LineString", "Polygon", "MultiPolygon")
# The precision a pinned pipeline computes under: twice the number bound and four more, as
# ``parse_decimal`` forms its operands, so a sum of two bounded coordinates is exact and a result
# past the bound is seen past it, never rounded back within it.
PIPELINE_PRECISION: Final = 2 * MAX_NUMBER_DIGITS + 4


@dataclass(frozen=True, slots=True)
class BoundGeometry:
    """A geometry transform bound to its pinned CRSs and pipeline."""

    config: Mapping[str, Any]
    source: CrsDefinition
    target: CrsDefinition
    pipeline: Pipeline


@dataclass(frozen=True, slots=True)
class GeometryOutcome:
    geometry: Mapping[str, Any] | None
    state: str | None = None
    reason: str | None = None
    swapped: bool = False
    crs_order_differs: bool = False


def _ref_key(ref: Mapping[str, Any]) -> tuple[str, str, str, str]:
    return (str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"]))


def bind_geometry(config: Mapping[str, Any], pinned: PinnedInputs, pointer: str) -> BoundGeometry:
    """The pinned CRSs and pipeline a geometry transform names, else a bind refusal."""
    source, target = pinned.crs.get(config["source_crs"]), pinned.crs.get(config["target_crs"])
    if source is None or target is None:
        raise RuntimeRefusal("unavailable", "crs_unavailable", pointer)
    pipeline = pinned.pipelines.get(_ref_key(config["pipeline_ref"]))
    if pipeline is None:
        raise RuntimeRefusal("unavailable", "pipeline_unavailable", f"{pointer}/pipeline_ref")
    if (pipeline.source_crs, pipeline.target_crs) != (source.crs_id, target.crs_id):
        raise RuntimeRefusal("invalid", "pipeline_crs_mismatch", f"{pointer}/pipeline_ref")
    if pipeline.transform is None and source.crs_id != target.crs_id:
        raise RuntimeRefusal("invalid", "identity_pipeline_changes_crs", f"{pointer}/pipeline_ref")
    return BoundGeometry(config, source, target, pipeline)


def _number(value: Any) -> Decimal | None:
    if type(value) is int:
        return Decimal(value)
    return exact_number(value) if type(value) is not bool else None


def _position(value: Any) -> tuple[Decimal, Decimal] | None:
    if not isinstance(value, Sequence) or isinstance(value, str) or len(value) != 2:
        return None
    x, y = _number(value[0]), _number(value[1])
    return None if x is None or y is None else (x, y)


def _ring(value: Any, minimum: int, closed: bool) -> list[tuple[Decimal, Decimal]] | None:
    if not isinstance(value, Sequence) or isinstance(value, str) or len(value) < minimum:
        return None
    positions = [_position(p) for p in value]
    if any(p is None for p in positions):
        return None
    found = [p for p in positions if p is not None]
    if closed and found[0] != found[-1]:
        return None
    return found


def _positions(kind: str, coordinates: Any) -> list[list[list[tuple[Decimal, Decimal]]]] | None:
    """Every position grouped as polygons of rings (a point is one ring of one position), or
    ``None`` when the nesting does not match the type."""
    if kind == "Point":
        point = _position(coordinates)
        return None if point is None else [[[point]]]
    if kind == "LineString":
        line = _ring(coordinates, 2, False)
        return None if line is None else [[line]]
    polygons = [coordinates] if kind == "Polygon" else coordinates
    if not isinstance(polygons, Sequence) or isinstance(polygons, str) or not polygons:
        return None
    grouped: list[list[list[tuple[Decimal, Decimal]]]] = []
    for polygon in polygons:
        if not isinstance(polygon, Sequence) or isinstance(polygon, str) or not polygon:
            return None
        rings = [_ring(r, 4, True) for r in polygon]
        if any(r is None for r in rings):
            return None
        grouped.append([r for r in rings if r is not None])
    return grouped


def _within(crs: CrsDefinition, x: Decimal, y: Decimal) -> bool:
    (x_low, x_high), (y_low, y_high) = crs.bounds
    return x_low <= x <= x_high and y_low <= y <= y_high


def _rebuild(kind: str, grouped: list[list[list[tuple[Decimal, Decimal]]]]) -> Any:
    shaped = [[[[_json(c) for c in p] for p in ring] for ring in polygon] for polygon in grouped]
    if kind == "Point":
        return shaped[0][0][0]
    if kind == "LineString":
        return shaped[0][0]
    return shaped[0] if kind == "Polygon" else shaped


def _json(value: Decimal) -> Any:
    """The exact JSON number of ``value`` (an ``int`` or a codec ``JsonNumber``)."""
    return parse(plain_decimal(value).encode("ascii"))


def native_geometry(text: str, role: str) -> tuple[Mapping[str, Any] | None, str | None]:
    """A native GeoJSON geometry object (RFC 7946 ``type`` and ``coordinates``, exact numbers
    through the codec) as a D201 ``Geometry`` of ``role``, with the CRS only as the source states
    it (a named-CRS ``crs`` member; absent or null is ``None``, never WGS84), its precision basis
    the source coordinates and no accuracy claimed; else the reason it is not one."""
    try:
        document = parse(text.encode("utf-8"))
    except (CodecError, UnicodeEncodeError):
        return None, "geometry_not_geojson"
    if type(document) is not dict or not {"type", "coordinates"} <= set(document):
        return None, "geometry_not_geojson"
    if set(document) - {"type", "coordinates", "crs"} or document["type"] not in _TYPES:
        return None, "geometry_not_geojson"
    stated = document.get("crs")
    crs: str | None = None
    if stated is not None:
        properties = stated.get("properties") if type(stated) is dict else None
        name = properties.get("name") if type(properties) is dict else None
        if type(stated) is not dict or stated.get("type") != "name" or type(name) is not str:
            return None, "geometry_crs_malformed"
        crs = name
    geometry = {
        "encoding": "geojson",
        "crs": crs,
        "geometry_type": document["type"],
        "coordinates": document["coordinates"],
        "role": role,
        "precision_basis": "source_coordinates",
        "accuracy_m": None,
        "uncertainty_reason": "accuracy_not_stated",
    }
    return freeze(geometry), None


def normalize_geometry(geometry: Mapping[str, Any], bound: BoundGeometry) -> GeometryOutcome:
    """``geometry`` validated and transformed (module docstring)."""
    config = bound.config
    if geometry.get("crs") is None:
        return GeometryOutcome(None, "abstained", "unknown_crs")
    if geometry["crs"] != bound.source.crs_id:
        return GeometryOutcome(None, "abstained", "crs_mismatch")
    if geometry.get("role") != config["geometry_role"]:
        return GeometryOutcome(None, "abstained", "geometry_role_mismatch")
    kind = geometry.get("geometry_type")
    grouped = _positions(str(kind), geometry.get("coordinates")) if kind in _TYPES else None
    if geometry.get("encoding") != "geojson" or grouped is None:
        return GeometryOutcome(None, "invalid", "invalid_topology")
    out: list[list[list[tuple[Decimal, Decimal]]]] = []
    for polygon in grouped:
        rings: list[list[tuple[Decimal, Decimal]]] = []
        for ring in polygon:
            positions: list[tuple[Decimal, Decimal]] = []
            for first, second in ring:
                if not _representable(first, second):
                    return GeometryOutcome(None, "invalid", "coordinate_not_representable")
                x, y = (second, first) if config["axis_order"] == "yx" else (first, second)
                if not _within(bound.source, x, y):
                    return GeometryOutcome(None, "invalid", "coordinate_out_of_bounds")
                if bound.pipeline.transform is not None:
                    # an explicit local context: the host's ambient precision, rounding or traps
                    # never change a coordinate (re-review round 2 NIT-4, ADR-202 §4)
                    with localcontext(exact_context(PIPELINE_PRECISION)):
                        x, y = bound.pipeline.transform((x, y))
                    if not _representable(x, y):
                        return GeometryOutcome(None, "invalid", "coordinate_not_representable")
                if not _within(bound.target, x, y):
                    return GeometryOutcome(None, "invalid", "coordinate_out_of_bounds")
                positions.append((x, y))
            rings.append(positions)
        out.append(rings)
    original = plain(geometry)
    if bound.pipeline.transform is None and config["axis_order"] == "xy":
        coordinates = original["coordinates"]  # the exact original numbers, untouched
    else:
        coordinates = _rebuild(str(kind), out)
    result = original | {"crs": bound.target.crs_id, "coordinates": coordinates}
    return GeometryOutcome(
        freeze(result),
        swapped=config["axis_order"] == "yx",
        crs_order_differs=config["axis_order"] != bound.source.axis_order,
    )


def _representable(x: Decimal, y: Decimal) -> bool:
    return all(c.is_finite() and number_digits(c) <= MAX_NUMBER_DIGITS for c in (x, y))
