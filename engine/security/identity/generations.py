"""Generation advance: resolve every affected row first, then apply under the same lock.

An advancing account effect strictly increments the principal's security generation and the
auth generation of every tenant the principal ever belonged to (former memberships included),
and re-binds each surviving active credential of that principal or those tenants to its own
post-transition generations. Every reference and value is resolved and checked before the first
shared write, so a refused preparation changes nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from .store import IdentityStore, _Credential, _Principal, _refuse, _Tenant


@dataclass(frozen=True, slots=True)
class _GenerationAdvance:
    principal: _Principal
    principal_generation: int
    tenants: tuple[tuple[_Tenant, int], ...]
    credentials: tuple[tuple[_Credential, int, int], ...]

    def apply(self) -> None:
        """Caller still holds the lock. All references and values were resolved before effects."""
        self.principal.security_generation = self.principal_generation
        for tenant, generation in self.tenants:
            tenant.auth_generation = generation
        for credential, principal_generation, tenant_generation in self.credentials:
            if credential.state == "active":
                credential.principal_generation = principal_generation
                credential.tenant_generation = tenant_generation


class GenerationFlows(IdentityStore):
    """Preparation and application of a principal/tenant generation advance."""

    def _generation_tenant(self, tenant_id: str) -> _Tenant:
        tenant = self._tenants.get(tenant_id)
        if (
            tenant is None
            or tenant.tenant_id != tenant_id
            or type(tenant.auth_generation) is not int
            or tenant.auth_generation < 0
        ):
            raise _refuse("proof_required", 403)
        return tenant

    def _generation_principal(self, principal_id: str) -> _Principal:
        principal = self._principals.get(principal_id)
        if (
            principal is None
            or principal.principal_id != principal_id
            or type(principal.security_generation) is not int
            or principal.security_generation < 0
        ):
            raise _refuse("proof_required", 403)
        return principal

    def _prepare_advance(self, principal: _Principal, tenant: _Tenant | None) -> _GenerationAdvance:
        """Resolve every affected row under the caller's lock, including former memberships."""
        tenant_ids = {
            m.tenant_id
            for m in self._memberships.values()
            if m.principal_id == principal.principal_id
        }
        if tenant is not None:
            tenant_ids.add(tenant.tenant_id)
        if self._generation_principal(principal.principal_id) is not principal:
            raise _refuse("proof_required", 403)
        next_generation = principal.security_generation + 1
        increments = []
        for tenant_id in tenant_ids:
            target = self._generation_tenant(tenant_id)
            increments.append((target, target.auth_generation + 1))
        bindings = []
        for cred in self._credentials.values():
            if cred.state != "active":
                continue
            own = cred.principal_id == principal.principal_id
            affected_tenant = cred.tenant_id in tenant_ids
            if own or affected_tenant:
                owner_generation = self._generation_principal(cred.principal_id).security_generation
                tenant_generation = self._generation_tenant(cred.tenant_id).auth_generation
                if (
                    type(cred.principal_generation) is not int
                    or cred.principal_generation != owner_generation
                    or type(cred.tenant_generation) is not int
                    or cred.tenant_generation != tenant_generation
                ):
                    raise _refuse("proof_required", 403)
                bindings.append(
                    (
                        cred,
                        next_generation if own else owner_generation,
                        tenant_generation + int(affected_tenant),
                    )
                )
        return _GenerationAdvance(principal, next_generation, tuple(increments), tuple(bindings))

    @contextmanager
    def _advance(self, principal: _Principal, tenant: _Tenant | None) -> Iterator[None]:
        """Resolve generations first, then bind only credentials surviving the locked mutation."""
        advance = self._prepare_advance(principal, tenant)
        yield
        advance.apply()


__all__ = ["GenerationFlows"]
