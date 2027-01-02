"""The owners the check asks, as ports. Each answer is about one realm and tenant now.

``ChainOwners`` are landed (``owners.LandedOwners`` composes them). ``ActivationStores``,
``Standing``, ``ControlGenerations`` and the assertion ports have no landed owner: nothing is
connected in the shipped runtime, so ``UNCONNECTED`` answers "unknown" to everything and every
act is refused ``unavailable``. An owner answers ``None`` for "unknown" where a method says so,
and never a default.

**What a port that takes ``conn`` locks** (ADR-268 §4). It reads on ``conn``, in the caller's
transaction, and holds what it read against change until that transaction ends: ``FOR SHARE`` on
each row it read, or ``FOR UPDATE`` on a row the caller is about to write, which is the slot row
``ActivationStores.active`` reads when ``activating`` (a shared lock there would leave two
activators each waiting for the other's upgrade). A SERIALIZABLE transaction needs no row lock. It
lets a serialization failure or a deadlock through as itself (``records.answered``).

**What no port may do.** Every port is asked while the caller holds its control scope rows. A port
that waited for such a row on another connection, or for an in-process lock whose holder waits for
one, would wait for its own caller, and PostgreSQL cannot see that circle (ADR-268 §1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final, Protocol

import psycopg

from .records import (
    ActiveHead,
    CompiledHeld,
    DecidedSubject,
    EvaluationHeld,
    Held,
    JoinHeld,
    PolicyHeld,
    Ref,
)

Connection = psycopg.Connection[Any]


class ChainOwners(Protocol):
    """The records an activation pins; ``None``: the tenant has no such exact record."""

    def compiled(self, realm: str, tenant_id: str, program_ref: Ref) -> CompiledHeld | None: ...

    def require_program_current(
        self, realm: str, tenant_id: str, program_ref: Ref, now: datetime
    ) -> None:
        """Judge the whole compiled closure again now (rules, joins, models, operators, schemas,
        ontology, leaves); raise ``EligibilityRefusal`` when it no longer holds."""
        ...

    def profile_review(
        self, realm: str, tenant_id: str, profile_ref: Ref
    ) -> DecidedSubject | None: ...

    def join(self, realm: str, tenant_id: str, contract_ref: Ref, now: datetime) -> JoinHeld | None:
        """The exact contract, after its owner judged it current now (it raises otherwise)."""
        ...

    def emission_rule(self, realm: str, tenant_id: str, ref: Ref) -> Held | None: ...

    def policy(self, realm: str, tenant_id: str, ref: Ref, now: datetime) -> PolicyHeld | None: ...

    def evaluation(
        self, realm: str, tenant_id: str, ref: Ref, now: datetime
    ) -> EvaluationHeld | None: ...


class ActivationStores(Protocol):
    """The promotion, replay and activation records (SEM04A, D-SEM04E-1). ``None``: absent. A
    promotion's ``Held.author_ids`` are the principals who recorded the decision."""

    def sealed_digest(self, binding: Mapping[str, Any]) -> str | None:
        """The digest this store's identity profile gives exactly this activation body: a
        candidate's own claim is never taken (``None``: unknown)."""
        ...

    def binding(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> Held | None: ...

    def promotion(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> Held | None: ...

    def replay(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> Held | None: ...

    def active(
        self, conn: Connection, realm: str, tenant_id: str, binding: Mapping[str, Any],
        *, activating: bool,
    ) -> ActiveHead | None:  # fmt: skip
        """The current activation of ``binding``'s slot (``None``: unknown). ``activating``: the
        caller will write the slot, so its row is locked ``FOR UPDATE`` (module docstring)."""
        ...

    def heads_current(
        self, conn: Connection, realm: str, tenant_id: str, refs: Sequence[Ref]
    ) -> bool | None:
        """Whether every canonical head a replay expected is still current."""
        ...

    def plan(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> bool | None:
        """Whether ``ref`` names an admissible rollback or repair plan now."""
        ...


class Standing(Protocol):
    """Who may decide, from the authority owner. ``True`` only; ``None``: unknown."""

    def may_promote(
        self, realm: str, tenant_id: str, promoter_id: str, authority_ref: Ref,
        scope: Mapping[str, Any], effect: str, now: datetime,
    ) -> bool | None:  # fmt: skip
        """Whether ``promoter_id`` holds the release role of this tenant under ``authority_ref``
        now and that authority permits ``effect`` in ``scope``. An authority that is valid but
        somebody else's is ``False``."""
        ...

    def may_review(
        self, realm: str, tenant_id: str, reviewer_id: str, authority_ref: Ref, role: str,
        now: datetime,
    ) -> bool | None:  # fmt: skip
        """Whether ``reviewer_id`` holds ``role`` under ``authority_ref`` now."""
        ...


class ControlGenerations(Protocol):
    def generation(self, conn: Connection, scope_id: str) -> int | None:
        """The current control generation of ``scope_id`` (``None``: unknown)."""
        ...


class _Unconnected:
    """No owner: every question is unknown."""

    def binding(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> Held | None:
        raise ConnectionError("no activation owner is connected")

    promotion = replay = binding

    def sealed_digest(self, binding: Mapping[str, Any]) -> str | None:
        return None

    def active(
        self, conn: Connection, realm: str, tenant_id: str, binding: Mapping[str, Any],
        *, activating: bool,
    ) -> ActiveHead | None:  # fmt: skip
        return None

    def heads_current(
        self, conn: Connection, realm: str, tenant_id: str, refs: Sequence[Ref]
    ) -> bool | None:
        return None

    def plan(self, conn: Connection, realm: str, tenant_id: str, ref: Ref) -> bool | None:
        return None

    def may_promote(
        self, realm: str, tenant_id: str, promoter_id: str, authority_ref: Ref,
        scope: Mapping[str, Any], effect: str, now: datetime,
    ) -> bool | None:  # fmt: skip
        return None

    def may_review(
        self, realm: str, tenant_id: str, reviewer_id: str, authority_ref: Ref, role: str,
        now: datetime,
    ) -> bool | None:  # fmt: skip
        return None

    def generation(self, conn: Connection, scope_id: str) -> int | None:
        return None


UNCONNECTED: Final = _Unconnected()
