"""The semantic bodies of one selection, by exact identity.

``JourneyBodies`` holds every readable owned artifact body and every imported body under its
complete typed identity (kind, ID, version, schema version and digest): a reference that differs
in any member finds nothing, and nothing is looked up by a newer version, a name or a position.
Rows it cannot read are left out here and reported by the inventory check.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from engine.codec import escape
from engine.semantic_programs import exact_key, is_artifact_ref

Body = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class HeldBody:
    """One body, the identity it states and where it stands in the journey."""

    pointer: str
    ref: Mapping[str, Any]
    body: Body

    @property
    def kind(self) -> str:
        return str(self.ref["kind"])

    @property
    def id(self) -> str:
        return str(self.ref["id"])


@dataclass(frozen=True, slots=True)
class JourneyBodies:
    """The owned bodies in journey order, the imported ones in import order (module docstring).
    ``other_activations`` are the activations of the journey the imports come from: no body here
    may take one's effect for its own."""

    owned: tuple[HeldBody, ...]
    imported: tuple[HeldBody, ...]
    other_activations: tuple[Body, ...] = field(repr=False)
    _exact: Mapping[tuple[str, ...], HeldBody] = field(init=False, repr=False)
    _named: Mapping[tuple[str, str], HeldBody] = field(init=False, repr=False)
    _kinds: Mapping[str, tuple[HeldBody, ...]] = field(init=False, repr=False)

    @classmethod
    def of(
        cls,
        owned: Sequence[HeldBody],
        imported: Sequence[HeldBody],
        other_activations: Sequence[Body] = (),
    ) -> JourneyBodies:
        return cls(tuple(owned), tuple(imported), tuple(other_activations))

    def __post_init__(self) -> None:
        exact: dict[tuple[str, ...], HeldBody] = {}
        named: dict[tuple[str, str], HeldBody] = {}
        kinds: dict[str, list[HeldBody]] = {}
        for held in self:
            exact.setdefault(exact_key(held.ref), held)
            named.setdefault((held.kind, held.id), held)
        for held in self.owned:
            kinds.setdefault(held.kind, []).append(held)
        object.__setattr__(self, "_exact", exact)
        object.__setattr__(self, "_named", named)
        object.__setattr__(self, "_kinds", {kind: tuple(found) for kind, found in kinds.items()})

    def __iter__(self) -> Iterator[HeldBody]:
        yield from self.owned
        yield from self.imported

    def find(self, ref: Any) -> HeldBody | None:
        """The body ``ref`` (a C202 ``ArtifactRef``) names exactly, else ``None``."""
        return self._exact.get(exact_key(ref)) if is_artifact_ref(ref) else None

    def cited(self, ref: Any) -> HeldBody:
        """``find``, for a check that needs the body (``KeyError``: unevaluable, never skipped)."""
        found = self.find(ref)
        if found is None:
            raise KeyError(f"no body for {ref!r}")
        return found

    def named(self, kind: str, identifier: str) -> HeldBody | None:
        """The first body of ``kind`` called ``identifier``: what an owner's registry finds by ID,
        before the owner itself compares the whole reference."""
        return self._named.get((kind, identifier))

    def of_kind(self, kind: str) -> tuple[HeldBody, ...]:
        """The owned bodies of ``kind``, in journey order."""
        return self._kinds.get(kind, ())

    def only(self, kind: str) -> HeldBody:
        """The one owned body of ``kind`` (``KeyError`` when there is none or another)."""
        found = self.of_kind(kind)
        if len(found) != 1:
            raise KeyError(f"{len(found)} {kind} bodies, not one")
        return found[0]


def held_rows(rows: Any, pointer: str, member: str) -> list[HeldBody]:
    """The readable bodies of the rows at ``pointer``, each at its ``member``."""
    found = []
    for index, row in enumerate(rows if isinstance(rows, list) else ()):
        body = row.get(member) if isinstance(row, dict) else None
        ref = body.get("artifact") if isinstance(body, dict) else None
        if isinstance(body, dict) and isinstance(ref, dict) and is_artifact_ref(ref):
            found.append(HeldBody(f"{pointer}/{index}/{member}", ref, body))
    return found


def is_native_ref(value: Any) -> bool:
    """A C201 ``Ref``: kind, ID, version and a structured digest."""
    return (
        isinstance(value, Mapping)
        and set(value) == {"kind", "id", "version", "digest"}
        and isinstance(value["digest"], Mapping)
    )


def is_batch_ref(value: Any) -> bool:
    """A C201 owner reference: an ID under its contract owner's evidence locator."""
    return isinstance(value, Mapping) and set(value) == {"contract_owner", "id", "evidence_locator"}


def references(body: Body, pointer: str) -> list[tuple[str, Mapping[str, Any]]]:
    """``(pointer, reference)`` of everything ``body`` cites by identity, its own ``artifact``
    excluded: C202 ``ArtifactRef``, C201 ``Ref`` and C201 owner references, in member order."""
    found: list[tuple[str, Mapping[str, Any]]] = []
    top = [(k, v) for k, v in body.items() if k != "artifact"]
    stack: list[tuple[Any, str]] = [(v, f"{pointer}/{escape(str(k))}") for k, v in reversed(top)]
    while stack:
        value, at = stack.pop()
        if is_artifact_ref(value) or is_native_ref(value) or is_batch_ref(value):
            found.append((at, value))
        elif isinstance(value, Mapping):
            children = [(v, f"{at}/{escape(str(k))}") for k, v in value.items()]
            stack.extend(reversed(children))
        elif isinstance(value, list | tuple):
            stack.extend(reversed([(v, f"{at}/{i}") for i, v in enumerate(value)]))
    return found
