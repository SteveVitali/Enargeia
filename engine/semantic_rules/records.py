"""The refusal, the citation and the one seam of typed rules, transforms and operator registries.

``RuleRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench owner).
``PinnedArtifacts`` is what this owner reads but never owns: whether an artifact cited by exact
identity (an operator's reviewed contract and implementation, its input and output schemas, a
geometry pipeline, a key namespace or epoch, a conversion's evidence, a model program) is pinned
for the tenant now, and whether it was reviewed. None is connected in production (D-SEM02A-2);
the cited body is never read or executed here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]
Standing = Literal["reviewed", "recorded", "absent"]


class RuleRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class Citation:
    """One exact reference a record makes: where (``pointer``), what (``ref``), the slot's typed
    expectation (``slot``) and, inside an expression, the node that holds it (``node``).

    Slots: ``transform:<op>`` (a recorded TransformRule of that operator), ``condition_rule``
    (a recorded condition SemanticRule), ``bound:<op>`` (a recorded TransformRule of that
    operator, else a pinned artifact), ``reviewed`` (a reviewed pinned artifact, never a record
    of this owner) and ``pinned`` (a pinned artifact, never a record of this owner: so are a
    multiplicity rule's measure rule and a geometry transform's uncertainty rule, ADR-186 §4)."""

    pointer: str
    ref: Mapping[str, Any] = field(repr=False)
    slot: str
    node: Mapping[str, Any] | None = field(default=None, repr=False)


class PinnedArtifacts(Protocol):
    def standing(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> Standing:
        """``reviewed`` or ``recorded`` when ``ref`` (a C202 ``ArtifactRef`` or a D202
        ``VersionRef``, cited at ``member``) names exactly one pinned artifact (kind, ID, version,
        digest and, when carried, schema version) the tenant may cite now, ``reviewed`` only
        when it was independently reviewed; ``absent`` otherwise. Never a newer or other version
        of the same ID. Unknown authority raises ``RuleRefusal("unavailable", ...)``."""
        ...
