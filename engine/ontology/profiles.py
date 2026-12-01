"""Source-profile bindings: a source field's codebook meaning bound to a registered predicate for
an applicability interval (charter §3.1, §4.1 "source code meaning changes under same label").

A binding names an exact source profile (produced by its semantic owner; the registry never
produces one), a resource, its epoch and field, the exact codebook version and, for each code, its
mapping relation (``exact|broader|narrower|related|unmapped``) to a concept, bound to a predicate of
an active module version whose literal type is ``concept``. Its interval starts at ``valid_from``
and lasts until the next binding of the same resource, epoch and field starts.

Intervals only move forward: every binding starts no earlier than the moment it is recorded and
after every earlier binding's start for that resource, epoch and field, so a codebook change can
never remap (or first assign) the meaning of an observation already interpreted. A historical
reading is a correction, owned by its correction owner, not an interval change. ``interpret``
answers a code at an observation time from the interval in force then, with the binding that gave
the answer; a code missing from that codebook is unmapped, never forced to an equivalent.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from types import MappingProxyType
from typing import Final

from .signatures import ContractRef, OntologyError, PredicateSignature
from .vocabulary import MAPPING_RELATIONS

UNMAPPED: Final = "unmapped"


class ProfileRefusal(OntologyError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class CodeMeaning:
    """One code's mapping: a relation and, unless unmapped, the exact concept (id, version)."""

    relation: str
    concept: tuple[str, str] | None


@dataclass(frozen=True, slots=True)
class ProfileBinding:
    profile_ref: ContractRef
    resource_id: str
    epoch: str
    field_name: str
    module_ref: ContractRef
    predicate_id: str
    codebook_ref: ContractRef
    meanings: Mapping[str, CodeMeaning]
    valid_from: datetime


@dataclass(frozen=True, slots=True)
class Interpretation:
    """A code's meaning at an observation time, and the binding interval that answered."""

    meaning: CodeMeaning
    binding: ProfileBinding


@dataclass(frozen=True, slots=True)
class _Recorded:
    binding: ProfileBinding
    recorded_at: datetime


# Answers the active predicate a binding names: (registered and active, its signature).
PredicateLookup = Callable[[ContractRef, str], tuple[bool, PredicateSignature | None]]


@dataclass
class ProfileBindings:
    """The append-only binding intervals of one realm (module docstring)."""

    predicates: PredicateLookup
    _lock: Lock = field(default_factory=Lock, repr=False)
    _fields: dict[tuple[str, str, str], list[_Recorded]] = field(default_factory=dict, repr=False)

    def bind(self, binding: ProfileBinding, now: datetime) -> ProfileBinding:
        """Record ``binding``'s interval (``ProfileRefusal`` before any change otherwise)."""
        for ref, code in (
            (binding.profile_ref, "profile_not_exact"),
            (binding.codebook_ref, "codebook_not_exact"),
            (binding.module_ref, "module_not_exact"),
        ):
            if not ref.versioned:
                raise ProfileRefusal(code)
        active, predicate = self.predicates(binding.module_ref, binding.predicate_id)
        if predicate is None:
            raise ProfileRefusal("predicate_unregistered")
        if not active:
            raise ProfileRefusal("module_not_active")
        if predicate.literal_type != "concept":
            raise ProfileRefusal("predicate_not_coded")
        for meaning in binding.meanings.values():
            if meaning.relation not in MAPPING_RELATIONS:
                raise ProfileRefusal("mapping_relation")
            if (meaning.relation == UNMAPPED) != (meaning.concept is None):
                raise ProfileRefusal("mapping_concept")
        key = (binding.resource_id, binding.epoch, binding.field_name)
        frozen = ProfileBinding(
            binding.profile_ref, binding.resource_id, binding.epoch, binding.field_name,
            binding.module_ref, binding.predicate_id, binding.codebook_ref,
            MappingProxyType(dict(binding.meanings)), binding.valid_from,
        )  # fmt: skip
        with self._lock:
            earlier = self._fields.get(key, [])
            if binding.valid_from < now or (
                earlier and binding.valid_from <= max(r.binding.valid_from for r in earlier)
            ):
                raise ProfileRefusal("retroactive_remap")
            self._fields.setdefault(key, []).append(_Recorded(frozen, now))
        return frozen

    def intervals(
        self, resource_id: str, epoch: str, field_name: str
    ) -> tuple[ProfileBinding, ...]:
        with self._lock:
            found = self._fields.get((resource_id, epoch, field_name), [])
            return tuple(r.binding for r in found)

    def interpret(
        self, resource_id: str, epoch: str, field_name: str, code: str, observed_at: datetime
    ) -> Interpretation | None:
        """The meaning of ``code`` observed at ``observed_at`` (``None``: no interval was in
        force then)."""
        in_force = None
        for binding in self.intervals(resource_id, epoch, field_name):
            if binding.valid_from <= observed_at:
                in_force = binding
        if in_force is None:
            return None
        meaning = in_force.meanings.get(code, CodeMeaning(UNMAPPED, None))
        return Interpretation(meaning, in_force)
