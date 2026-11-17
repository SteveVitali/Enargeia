"""The approved A3 fixed binding over E201 record 150 (``arch_c04_4`` only).

The binding consumes exactly four fields of the generation body — nothing else:

* ``/body/generation_id``
* ``/body/release_candidate``
* ``/body/knowledge_vector``
* ``/body/component_receipts``

``/body/scope_vector`` is preserved historical fixture-scope documentary material: it
stays on the record verbatim but is *excluded* from the positive A3 execution-reference
closure (the historical ``fixture-content/1`` it names is unavailable and no current AB
substitute exists). ``state_before``/``state_after_validate``/``publish_after``/
``production``/``required_components_complete`` are metadata: recorded, never consulted
— metadata is never proof.

Before mapping, ``a3_binding`` verifies the complete immutable wrapper (record kind,
``whole_body`` digest rule, recomputed canonical body digest equals the declared
``body_sha256``) — a stale or repointed wrapper refuses. Every current reference inside
the four consumed fields must resolve through the corpus resolver by complete identity.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from .factory import FixtureCorpus, FixtureRecord
from .problems import Problem
from .resolver import FixtureResolver

A3_OPERATION: Final = "arch_c04_4"

# The four consumed fields, as RFC 6901 pointers under the record wrapper.
A3_FIELDS: Final = (
    "/body/generation_id",
    "/body/release_candidate",
    "/body/knowledge_vector",
    "/body/component_receipts",
)

# Historical fixture-scope material: present verbatim, excluded from the A3 closure.
A3_EXCLUDED: Final = ("/body/scope_vector",)

# Documentary metadata on the generation body: never authoritative, never consulted.
A3_METADATA: Final = (
    "state_before",
    "state_after_validate",
    "publish_after",
    "production",
    "required_components_complete",
)

_FIELD_NAMES: Final = tuple(p.rsplit("/", 1)[-1] for p in A3_FIELDS)


@dataclass(frozen=True, slots=True)
class A3Binding:
    """The mapped execution reference: exactly the four consumed fields, deep copies."""

    record: FixtureRecord
    problems: tuple[Problem, ...]
    _generation_id: str = field(repr=False)
    _release_candidate: Any = field(repr=False)
    _knowledge_vector: Any = field(repr=False)
    _component_receipts: Any = field(repr=False)

    @property
    def passed(self) -> bool:
        return not self.problems

    @property
    def generation_id(self) -> str:
        return self._generation_id

    def release_candidate(self) -> Any:
        return copy.deepcopy(self._release_candidate)

    def knowledge_vector(self) -> Any:
        return copy.deepcopy(self._knowledge_vector)

    def component_receipts(self) -> Any:
        return copy.deepcopy(self._component_receipts)

    def consumed(self) -> Mapping[str, Any]:
        """The positive closure: exactly the four consumed fields, nothing more."""
        return {
            "generation_id": copy.deepcopy(self._generation_id),
            "release_candidate": copy.deepcopy(self._release_candidate),
            "knowledge_vector": copy.deepcopy(self._knowledge_vector),
            "component_receipts": copy.deepcopy(self._component_receipts),
        }


def a3_binding(corpus: FixtureCorpus, resolver: FixtureResolver) -> A3Binding:
    """Verify the record-150 wrapper, then map exactly the four consumed fields.

    ``resolver`` is mandatory: missing/conflicting current bodies fail preparation,
    so the consumed-field closure is always checked — it is never optional.
    """
    problems: list[Problem] = []
    record = corpus.generation()
    entry = record.entry()
    if record.kind != "record":
        problems.append(Problem("a3-wrapper", "generation selection is not a record wrapper"))
    if entry.get("digest_rule") != "whole_body":
        problems.append(
            Problem("a3-wrapper", f"digest_rule {entry.get('digest_rule')!r} != 'whole_body'")
        )
    if record.schema is not None:
        problems.append(Problem("a3-wrapper", "generation body must stay unbound"))
    if record.computed_body_digest != record.body_digest:
        problems.append(
            Problem(
                "a3-digest",
                f"whole-body digest {record.computed_body_digest} != {record.body_digest}",
            )
        )
    if record.problems:
        problems.extend(record.problems)

    body = record.body()
    values: dict[str, Any] = {}
    for name in _FIELD_NAMES:
        if name not in body:
            problems.append(Problem("a3-field", f"/body/{name} is absent"))
        else:
            values[name] = body[name]

    for value in values.values():
        report = resolver.check(value)
        problems.extend(report.problems)

    return A3Binding(
        record=record,
        problems=tuple(problems),
        _generation_id=values.get("generation_id", ""),
        _release_candidate=values.get("release_candidate"),
        _knowledge_vector=values.get("knowledge_vector"),
        _component_receipts=values.get("component_receipts"),
    )
