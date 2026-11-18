"""The composed registry: DATA00J0's 114 entries plus DATA00F0's 66, one immutable registry.

``f0_registry()`` is ``j0_registry().extend("DATA00F0", ...)`` over the 66 own selections: one
all-or-nothing call on DATA00J0's single in-process registry (ADR-017/018), never a second
registry. The extension refuses changed bytes, a re-registered (shared) selection, a document
identity that differs from J0's, a shape failure and an open ``$ref`` closure over the union of
180 entries, so no partial registration can exist under an original URI. It is built exactly
once, also on concurrent first access (the build runs under a lock, as ``j0_registry()``'s
does; ADR-026).

``inventory_problems`` is the complete ordered oracle over the companion's 176 selections across
both registrars (ADR-018 §6 leaves it to DATA00F0). ``composition_problems`` restates the
union's invariants for consumers that receive a registry from elsewhere.

Static schema conformance only: no runtime eligibility, source truth or current authorization.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from typing import Final

from engine.data.data00j0 import REGISTRAR as J0_REGISTRAR
from engine.data.data00j0 import (
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistry,
    Selection,
    j0_registry,
)

from .selections import F0, F0_INVENTORY, F0_SELECTIONS, KEY_ORDER_RELAXED, Registrar
from .sources import F0_DOCUMENTS

REGISTRAR: Final = F0
QUALIFICATION: Final = (
    "static schema conformance only: exact original bodies, identities, $ref closure and "
    "structural instance validation; no runtime eligibility, source truth, human truth or "
    "current authorization"
)


_F0_LOCK: Final = threading.Lock()
_f0: SchemaRegistry | None = None


def f0_registry() -> SchemaRegistry:
    """The composed registry: J0's 114 entries (unchanged objects) then DATA00F0's 66, built
    exactly once (also on concurrent first access: the build runs under a lock)."""
    global _f0
    registry = _f0
    if registry is None:
        with _F0_LOCK:
            registry = _f0
            if registry is None:
                registry = j0_registry().extend(
                    REGISTRAR, [Selection(d, s) for d, s in F0_SELECTIONS]
                )
                _f0 = registry
    return registry


def _reset_for_tests() -> None:
    """Forget the built composed registry so a test can observe a first build (tests only)."""
    global _f0
    with _F0_LOCK:
        _f0 = None


def inventory_problems(
    registry: SchemaRegistry,
    expected: Sequence[Mapping[str, object]],
    *,
    inventory: Sequence[tuple[SchemaDocument, str, Registrar]] = F0_INVENTORY,
) -> list[str]:
    """The complete ordered oracle over the companion selections (``{"path", "selector",
    "body"}`` items, plain ``json`` values) across both registrars.

    * ``expected`` must be exactly ``inventory`` in order (no missing, extra, repeated or
      reordered selection);
    * each selection is registered, by exactly the registrar the inventory names;
    * DATA00F0's entries are exactly its own selections, in order (nothing more);
    * every body is typed-equal to the expected one: strictly (value, type, key order, array
      order, null), except the ``KEY_ORDER_RELAXED`` bodies, compared by JSON object equality.
    """
    problems: list[str] = []
    want = [(str(x["path"]), str(x["selector"])) for x in expected]
    pinned = [(d.path, s) for d, s, _ in inventory]
    if len(set(want)) != len(want):
        problems.append("expected inventory repeats a selection")
    have_set, want_set = set(pinned), set(want)
    problems += [f"missing {p}{s}" for p, s in pinned if (p, s) not in want_set]
    problems += [f"unexpected {p}{s}" for p, s in want if (p, s) not in have_set]
    if not problems and pinned != want:
        first = next(i for i, (a, b) in enumerate(zip(pinned, want, strict=True)) if a != b)
        problems.append(f"order differs at {first}: pinned {pinned[first]} expected {want[first]}")

    own = [(p, s) for (p, s), (_, _, r) in zip(pinned, inventory, strict=True) if r == F0]
    registered_own = [(e.path, e.selector) for e in registry.entries(REGISTRAR)]
    if registered_own != own:
        problems.append(f"{REGISTRAR} entries are not exactly its {len(own)} own selections")

    registrar_of = {(p, s): r for (p, s), (_, _, r) in zip(pinned, inventory, strict=True)}
    for item, key in zip(expected, want, strict=True):
        try:
            entry = registry.lookup_file(*key)
        except SchemaLookupError:
            problems.append(f"not registered {key[0]}{key[1]}")
            continue
        registrar = registrar_of.get(key)
        if registrar is not None and entry.registrar != registrar:
            problems.append(f"{entry.uri}: registered by {entry.registrar}, not {registrar}")
        relaxed = key in KEY_ORDER_RELAXED
        problems.extend(
            f"{entry.uri}: {p}" for p in entry.problems_against(item["body"], key_order=not relaxed)
        )
    return problems


def composition_problems(registry: SchemaRegistry) -> list[str]:
    """Invariants of a composed registry: the J0 entries first and unchanged, then exactly
    DATA00F0's own selections, the five pinned documents and a closed ``$ref`` union. (A
    whole-document URI cannot be registered at all: ``extend`` refuses the schema root.)"""
    problems: list[str] = []
    j0 = j0_registry()
    entries = registry.entries()
    if registry.registrars != (J0_REGISTRAR, REGISTRAR):
        problems.append(f"registrars {registry.registrars} are not ({J0_REGISTRAR}, {REGISTRAR})")
    if len(entries) < len(j0) or any(
        a is not b for a, b in zip(entries[: len(j0)], j0.entries(), strict=True)
    ):
        problems.append("the DATA00J0 entries are not the unchanged J0 registry entries")
    own = [(e.document, e.selector) for e in registry.entries(REGISTRAR)]
    if own != list(F0_SELECTIONS):
        problems.append(f"{REGISTRAR} entries are not exactly its pinned selections")
    if len(registry.documents) != len(F0_DOCUMENTS) or set(registry.documents) != set(F0_DOCUMENTS):
        problems.append("registered documents are not exactly the five pinned documents")
    problems.extend(registry.closure_problems())
    return problems
