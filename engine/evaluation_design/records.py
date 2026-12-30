"""The refusal, recorded versions, history and seams of the evaluation design.

``DesignRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench
owner). Every record is a sequence of immutable versions with an append-only history; nothing
recorded is ever changed or removed. The seams are what this package reads but never owns:

* ``ReviewerAuthorities``: whether a principal holds a current appointment for the role it acts
  in (a labeler under the authority its label cites; an adjudicator; a frame's freezer). The
  appointments are human decisions (H103): none is connected in production and none is ever
  inferred from a role label, a model or an earlier appointment (D-EVAL01A-2);
* ``EvidenceAccess``: whether a principal may read one cited evidence item now (the evidence
  owner's current-use decision; none is connected in production, D-EVAL01A-2);
* ``CitedReferences``: whether a reference a milestone protocol cites to a record owned outside
  this package (a source, population manifest, task or budget policy, exposure manifest, oracle,
  obligation, dependency or profile) names that owner's exact current version for the tenant
  (PROOF03A, ADR-238). None is connected in production: while it is absent every such reference
  is a named pending check and the protocol stays a draft (D-PROOF03A-3).

An unknown answer from either seam refuses the act (``unavailable``): it never defaults to
permitted.

Each seam is asked under the registry's lock or by a caller that holds control scope rows, so it
answers without waiting for such a row, or for any lock whose holder may wait for one (ADR-268 §1).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal, Protocol


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]
Standing = Literal["appointed", "not_appointed"]
STANDINGS: Final[tuple[Standing, ...]] = ("appointed", "not_appointed")
Access = Literal["accessible", "inaccessible"]


class DesignRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry (``before``/``after``/``evidence``: E201 refs)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    operation_id: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())


@dataclass(frozen=True, slots=True)
class Version:
    """One immutable recorded version: its E201 ref, author, command and body."""

    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    recorded_at: datetime
    previous: Mapping[str, Any] | None = field(repr=False)
    _body: Mapping[str, Any] = field(repr=False)

    @property
    def version(self) -> str:
        return str(self.ref["version"])

    def body(self) -> dict[str, Any]:
        copy: dict[str, Any] = _plain(self._body)
        return copy


class ReviewerAuthorities(Protocol):
    def judge(
        self,
        realm: str,
        tenant_id: str,
        principal_id: str,
        role: str,
        authority_ref: Mapping[str, Any] | None,
        rubric_ref: Mapping[str, Any],
        now: datetime,
    ) -> Standing | None:
        """Whether ``principal_id`` holds a current appointment for ``role`` (``labeler``,
        ``adjudicator`` or ``freezer``) under ``authority_ref`` for the rubric now; ``None`` when
        it cannot be judged (no appointment owner, unknown control)."""
        ...


class EvidenceAccess(Protocol):
    def access(
        self, realm: str, tenant_id: str, principal_id: str, ref: Mapping[str, Any], now: datetime
    ) -> Access | None:
        """Whether ``principal_id`` may read the cited evidence item now; ``None`` when it
        cannot be judged."""
        ...


class CitedReferences(Protocol):
    def resolves(
        self, realm: str, tenant_id: str, pointer: str, ref: Mapping[str, Any]
    ) -> bool | None:
        """Whether ``ref`` (cited at ``pointer`` of a milestone protocol) names its owner's exact
        recorded version for the tenant; ``None`` when it cannot be judged."""
        ...
