"""The pinned D203 first-workload contract: its exact bytes and the members this owner reads.

``D203-contracts.json`` is read from the checkout (``engine.checkout.repository_root()``) by the
sole codec's pinned loader (SHA-256 checked before parsing, the codec's strict parse, then the
plain view), and each owned member is selected by the codec's RFC 6901 pointer:

* ``/x_profiles/0`` … ``/x_profiles/4``: the NOW and BIS permit, OTI footprint, PLUTO context
  and PLUTO correction profile plans (the DCWP and Overture plans, ``/x_profiles/5`` and ``/6``,
  belong to the business extension and are not read);
* ``/x_types`` and ``/x_predicates``: the type and predicate registry rows;
* ``/x_module_templates/1`` and ``/2``: the ``nyc-first-h2`` and ``nyc-first-h3`` type-module
  templates;
* ``/x_land_use``: the PLUTO LandUse candidate codebook and its lookup template.

The selected members hold no JSON number (refused if they ever did), so the plain view is the
exact value. Every call returns fresh copies; nothing here is cached state a caller can change.
The file is checkout-only: an installed wheel outside a checkout raises the checkout error.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from pathlib import Path
from threading import Lock
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import PointerError, load_pinned_views, resolve_pointer

D203_CONTRACTS_PATH: Final = "docs/design/engine-phase2/D203-contracts.json"
D203_CONTRACTS_SHA256: Final = "88039bdd302c1756e2c254c2220cc83b49e0a5162f31eeb6c9c550c6fe3879ea"
PROFILE_SELECTORS: Final = tuple(f"/x_profiles/{i}" for i in range(5))
TYPES_SELECTOR: Final = "/x_types"
PREDICATES_SELECTOR: Final = "/x_predicates"
MODULE_SELECTORS: Final = ("/x_module_templates/1", "/x_module_templates/2")
LAND_USE_SELECTOR: Final = "/x_land_use"
SELECTORS: Final = (
    *PROFILE_SELECTORS,
    TYPES_SELECTOR,
    PREDICATES_SELECTOR,
    *MODULE_SELECTORS,
    LAND_USE_SELECTOR,
)


class WorkloadSourceError(ValueError):
    """The pinned contract cannot be read as this owner's members."""


class _NumberFound(Exception):
    pass


def _no_numbers(value: object) -> None:
    if type(value) is bool or value is None or type(value) is str:
        return
    if type(value) is dict:
        for member in value.values():
            _no_numbers(member)
        return
    if type(value) is list:
        for member in value:
            _no_numbers(member)
        return
    raise _NumberFound


_LOCK: Final = Lock()
_HELD: dict[str, Mapping[str, Any]] = {}


def read_members(data: bytes) -> Mapping[str, Any]:
    """The owned members of exactly the pinned bytes ``data`` (``WorkloadSourceError`` or the
    codec's ``PinnedSourceError`` otherwise)."""
    views = load_pinned_views(data, D203_CONTRACTS_SHA256, D203_CONTRACTS_PATH)
    out: dict[str, Any] = {}
    for selector in SELECTORS:
        try:
            value = resolve_pointer(views.plain, selector)
            _no_numbers(value)
        except PointerError as exc:
            raise WorkloadSourceError(f"{selector}: {exc}") from exc
        except _NumberFound:
            raise WorkloadSourceError(f"{selector} holds a JSON number") from None
        out[selector] = value
    return MappingProxyType(out)


def workload_members(root: Path | None = None) -> dict[str, Any]:
    """Fresh copies of the owned members, read once per process from the checkout (``root``: a
    test reads another checkout's bytes, never cached)."""
    if root is not None:
        return copy.deepcopy(dict(read_members((root / D203_CONTRACTS_PATH).read_bytes())))
    with _LOCK:
        if "members" not in _HELD:
            data = (repository_root() / D203_CONTRACTS_PATH).read_bytes()
            _HELD["members"] = read_members(data)
        return copy.deepcopy(dict(_HELD["members"]))
