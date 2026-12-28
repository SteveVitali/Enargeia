"""Fixtures of the bulk, access and saved-filter route tests (ADR-212).

``SurfaceProvider`` is the injected ``CommandProvider``: the catalog provider's root, control
generation and epoch, with every operation of the three owners and of the fixture member kind
granted under each owner's purpose. When a grant book is connected, a principal other than the
tenant's owner holds exactly the operations its current grant for the purpose names (with the
protocol's own precondition and lookup operations), and only their permissions; none without
one. So issuing and revoking a grant changes what that principal can do, and a grant of one
operation never opens another of the same permission (ADR-216 §R3).

``FixtureMembers`` stands in for a member operation's one owner (``arch_c11_6`` cancel and
``arch_c11_7`` retry of a job, ``c201_ui08_6`` pause of a schedule): exact heads per target,
handlers that record each effect once per command identity and can be scripted to refuse, fail,
lose their answer or run a hook (for a revocation between two members). ``calls`` records every
dispatch that reached the effect, never deduplicated, so a repeated dispatch is visible
(ADR-216 §R1); a ``steady`` target's effect leaves its head where it was.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from engine.security import AuthorityGrants, SecurityContext
from engine.workbench.access import ACCESS_PURPOSE
from engine.workbench.access import COMMANDS as ACCESS_COMMANDS
from engine.workbench.access import READS as ACCESS_READS
from engine.workbench.bulk import BULK_PURPOSE, membership_digest, selection_ref
from engine.workbench.bulk import COMMANDS as BULK_COMMANDS
from engine.workbench.bulk import READS as BULK_READS
from engine.workbench.bulk.owner import Member
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    CommandRefusal,
    CommandRegistry,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from engine.workbench.filters import COMMANDS as FILTERS_COMMANDS
from engine.workbench.filters import FILTERS_PURPOSE
from engine.workbench.filters import READS as FILTERS_READS
from engine.workbench.registration import GrantScope
from engine.workbench.resources import E201

from .jobs import JobsProvider
from .source_catalog import PROTOCOL_OPERATIONS, CatalogProvider, grant

MEMBER_PURPOSE = "fixture member control"
MEMBER_OPERATIONS = ("arch_c11_6", "arch_c11_7", "c201_ui08_6")
MEMBER_KIND = "Job"
PURPOSE_OPERATIONS = {
    BULK_PURPOSE: frozenset((*BULK_READS, *BULK_COMMANDS)),
    ACCESS_PURPOSE: frozenset((*ACCESS_READS, *ACCESS_COMMANDS)),
    FILTERS_PURPOSE: frozenset((*FILTERS_READS, *FILTERS_COMMANDS)),
    MEMBER_PURPOSE: frozenset(MEMBER_OPERATIONS),
}
ALL_OPERATIONS = frozenset().union(*PURPOSE_OPERATIONS.values())
PERMISSIONS = frozenset(
    catalog().operation(op).permission for op in ALL_OPERATIONS | PROTOCOL_OPERATIONS
)
# What a grant may name: every operation of the three owners and of the member kind, each
# with its one permission and the one purpose its owner runs it under.
PERMISSION_OF = {op: catalog().operation(op).permission for op in ALL_OPERATIONS}
PURPOSE_OF = {op: purpose for purpose, ops in PURPOSE_OPERATIONS.items() for op in ops}


@dataclass
class SurfaceProvider(CatalogProvider):
    """The command provider of the operator-surface route tests (module docstring)."""

    heads: list[Any] = field(default_factory=list)  # owners answering ``target_head``
    grant_book: AuthorityGrants | None = None
    owners: frozenset[str] = frozenset()  # principals with the full fixture grant

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        operations = PROTOCOL_OPERATIONS | PURPOSE_OPERATIONS.get(purpose, frozenset())
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch, operations=operations, permissions=PERMISSIONS,
        )  # fmt: skip
        book = self.grant_book
        if book is not None and context.principal_id not in self.owners:
            held = book.active_for(realm, context.tenant_id, context.principal_id, purpose, now)
            opened = PROTOCOL_OPERATIONS | (
                frozenset() if held is None else frozenset(o for o in operations if held.opens(o))
            )
            permissions = frozenset(catalog().operation(op).permission for op in opened)
            scope = replace(
                scope,
                operations=opened,
                permissions=frozenset() if held is None else permissions,
            )
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        for owner in self.heads:
            head: TargetHead | None = owner.target_head(operation_id, path_parameters, scope)
            if head is not None:
                return head
        return None


@dataclass
class FixtureMembers:
    """A member operation's one fixture owner (module docstring)."""

    revisions: dict[str, int] = field(default_factory=dict)
    effects: list[tuple[str, str, str]] = field(default_factory=list)  # (op, target, command)
    refuse: dict[str, CommandRefusal] = field(default_factory=dict)
    fail: set[str] = field(default_factory=set)
    lose: set[str] = field(default_factory=set)
    accept: set[str] = field(default_factory=set)  # answered ``running`` (effect in progress)
    hooks: dict[str, Callable[[], None]] = field(default_factory=dict)
    calls: list[tuple[str, str, str]] = field(default_factory=list)  # every effect, per call
    steady: set[str] = field(default_factory=set)  # targets whose effect never moves the head
    answers: dict[str, str] = field(default_factory=dict)  # target -> scripted producer state
    securities: list[object] = field(default_factory=list)  # each call's ``Invocation.security``

    def add(self, target_id: str) -> None:
        self.revisions[target_id] = 1

    def ref(self, target_id: str) -> Ref:
        revision = self.revisions[target_id]
        return Ref(E201, MEMBER_KIND, target_id, str(revision), f"{revision:064x}")

    def etag(self, target_id: str) -> str:
        return f'"{target_id}-{self.revisions[target_id]}"'

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if operation_id not in MEMBER_OPERATIONS:
            return None
        target = {p.name: p.value for p in path_parameters}.get("id", "")
        if target not in self.revisions:
            return None
        return TargetHead(self.etag(target), (self.ref(target),))

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id in MEMBER_OPERATIONS:
            registry = registry.with_handler(operation_id, self.handle, purpose=MEMBER_PURPOSE)
        return registry

    def handle(self, invocation: Invocation) -> OwnerResult:
        target = next(p.value for p in invocation.path_parameters if p.name == "id")
        self.securities.append(invocation.security)
        hook = self.hooks.pop(target, None)
        if hook is not None:
            hook()
        if target in self.refuse:
            raise self.refuse[target]
        ref = self.ref(target)
        if target in self.fail:  # the owner ran and reports that the effect did not happen
            return OwnerResult(
                target_ref=ref, job_id=None, producer_state="dead_letter",
                progress=Progress(0, 1, "member effect", None), result_refs=(ref,),
                audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
            )  # fmt: skip
        effect = (invocation.operation_id, target, invocation.command_id)
        self.calls.append(effect)
        if effect not in self.effects:
            self.effects.append(effect)
            if target not in self.steady:
                self.revisions[target] += 1
        if target in self.lose:
            raise ConnectionResetError("the member's answer was lost after its effect")
        ref = self.ref(target)
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state=self.answers.get(
                target, "running" if target in self.accept else "succeeded"
            ),
            progress=Progress(1, 1, "member effect", None),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )


def member_input(target: Ref) -> dict[str, Any]:
    return {"target_ref": target.wire(), "checkpoint_ref": None, "basis_refs": []}


def plan_body(
    members: FixtureMembers,
    targets: list[tuple[str, str]],
    *,
    maximum_new_work: int = 100,
    budget_root_id: str,
    **changes: Any,
) -> dict[str, Any]:
    """A ``BulkPlan`` of ``(operation, target)`` members at their current heads, with the
    membership digest and explicit selection reference the server recomputes."""
    frozen = tuple(
        Member(op, members.ref(t), members.etag(t), member_input(members.ref(t)))
        for op, t in targets
    )
    digest = membership_digest(frozen)
    body = {
        "items": [
            {
                "operation_id": m.operation_id,
                "target_ref": m.target_ref.wire(),
                "expected_etag": m.expected_etag,
                "input": dict(m.input),
            }
            for m in frozen
        ],
        "budget_root_id": budget_root_id,
        "maximum_new_work": maximum_new_work,
        "selection_manifest_ref": selection_ref(digest).wire(),
        "membership_digest": digest,
    }
    return body | changes


class RealOwnersProvider(JobsProvider):
    """The provider of the real-owner tests (``test_operator_surfaces_pg.py``): the job owner's
    grant, heads and budget roots (``JobsProvider``) plus, for the same principal, a grant of
    every bulk and access operation under its own owner's purpose. ``heads`` answer first."""

    def __init__(self, grant: GrantScope, owner: Any, heads: list[Any]) -> None:
        super().__init__(grant, owner)
        self.heads = heads
        self.removed: frozenset[str] = frozenset()

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if context.principal_id != self.grant.principal_id:
            return None
        if purpose == self.grant.purpose:
            scope = self.grant
        elif purpose in (BULK_PURPOSE, ACCESS_PURPOSE):
            operations = PROTOCOL_OPERATIONS | PURPOSE_OPERATIONS[purpose]
            permissions = frozenset(catalog().operation(op).permission for op in operations)
            scope = replace(self.grant, purpose=purpose, operations=operations,
                            permissions=permissions)  # fmt: skip
        else:
            return None
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        for owner in self.heads:
            head: TargetHead | None = owner.target_head(operation_id, path_parameters, scope)
            if head is not None:
                return head
        return super().target_head(operation_id, path_parameters, scope)
