"""Review targets: each reviewable artifact kind's owner, registered once, and what it answers.

A domain that owns a reviewable kind (a semantic profile, a join proposal, ...) registers one
``ReviewTarget`` for that exact kind; ``ReviewTargets`` is the immutable registry
(``with_target`` returns a new one and refuses a second owner for a kind). A kind with no
registered target is unavailable: the shared handler refuses a decision on it before it reads
any of its references, and registering a target grants nothing (the reviewer still needs the
operation's permission and the kind's own ``permission`` in their current grant).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final, Literal, Protocol

EvidenceRole = Literal["rubric", "readout", "impact"]
# The roles a cited item plays in an E201 ``ReviewInput`` (``rubric_ref``, ``readout_refs``,
# ``impact_ref``): a target answers for an item only in the role it was cited in (ADR-139 §6).
EVIDENCE_ROLES: Final[tuple[EvidenceRole, ...]] = ("rubric", "readout", "impact")


@dataclass(frozen=True, slots=True)
class Locator:
    """An E201 ``Ref`` as the reviewer cited it: exact when ``version`` and ``digest`` are set."""

    schema_uri: str
    kind: str
    id: str
    version: str | None = None
    digest: str | None = None

    @property
    def exact(self) -> bool:
        return self.version is not None and self.digest is not None


@dataclass(frozen=True, slots=True)
class ReviewSubject:
    """A target kind's answer for the cited candidate: its current exact version.

    ``current`` is that version's transport locator, ``artifact`` its C202 ``ArtifactRef``
    document (``id``, ``version``, ``kind``, ``schema_version``, ``digest``), ``author_ids`` the
    principals who authored it, ``rubric`` the exact published rubric a review of it must cite,
    and ``independent`` whether its author is barred from reviewing it."""

    current: Locator
    artifact: Mapping[str, str]
    author_ids: frozenset[str]
    rubric: Locator
    independent: bool = True


class ReviewTarget(Protocol):
    """A reviewable kind's owner. Every answer is about the caller's realm and tenant now. A
    target may also declare ``single_decision = True``: each exact version then takes one
    decision, refused under the book's lock (``candidate_already_decided``; ADR-179 §6)."""

    @property
    def permission(self) -> str:
        """The kind's own permission a reviewer's current grant must also hold."""
        ...

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        """The current exact version of the artifact ``cited`` names (``None``: absent here)."""
        ...

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        """The C202 ``ArtifactRef`` of the exact item ``cited`` in ``role`` (the rubric, a
        readout or the impact) of this review (``None``: not available in that role). It must
        name exactly the cited kind, id, version and digest."""
        ...

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        """The kind's own validation of this decision (refusal codes; empty: none)."""
        ...


class ReviewTargets:
    """The immutable registry of review target owners, one per exact kind."""

    __slots__ = ("_targets",)

    def __init__(self, targets: Mapping[str, ReviewTarget] | None = None) -> None:
        self._targets: Mapping[str, ReviewTarget] = MappingProxyType(dict(targets or {}))

    def with_target(self, kind: str, target: ReviewTarget) -> ReviewTargets:
        """This registry plus ``kind``'s owner (``ValueError`` for an empty or owned kind)."""
        if type(kind) is not str or not kind:
            raise ValueError("a review target kind is a non-empty string")
        if kind in self._targets:
            raise ValueError(f"review target kind {kind!r} already has an owner")
        return ReviewTargets({**self._targets, kind: target})

    def target(self, kind: str) -> ReviewTarget | None:
        return self._targets.get(kind)

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(self._targets)
