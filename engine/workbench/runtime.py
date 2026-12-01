"""Process-local isolated authorities. The default runtime has no engine grant or witness."""

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock

from django.conf import settings

from engine.security import Delivery, DigestKey, IdentityAuthority

from .capability_catalog import catalog
from .commands import CommandProvider, CommandRegistry, CommandService, CommandState
from .operations import OperationsOwner
from .registration import DiscoveryProvider
from .terms import FIXTURE_TERMS


@dataclass
class Runtime:
    identity: IdentityAuthority
    terms: tuple[str, str, str, str] | None = None
    deliveries: deque[Delivery] = field(default_factory=lambda: deque(maxlen=256), repr=False)
    provider: DiscoveryProvider | None = None
    realm: str = "synthetic-fixture"
    # No command provider until the current-control, budget-root and job/effect owners connect.
    command_provider: CommandProvider | None = None
    command_registry: CommandRegistry | None = None
    # No recovery/barrier owner until a current-control controller is connected (ADR-112).
    operations: OperationsOwner | None = None
    command_state: CommandState = field(
        default_factory=lambda: CommandState.started(DigestKey.generate(), datetime.now(UTC)),
        repr=False,
    )

    def now(self) -> datetime:
        return datetime.now(UTC)

    def commands(self) -> CommandService:
        """The shared command handlers over this runtime (the registry is built on first use)."""
        if self.command_registry is None:
            self.command_registry = CommandRegistry(catalog())
        return CommandService(
            self.identity,
            self.command_provider,
            self.command_registry,
            self.command_state,
            self.now,
        )


_lock = Lock()
_runtime: Runtime | None = None


def runtime() -> Runtime:
    global _runtime
    with _lock:
        if _runtime is None:
            _runtime = Runtime(
                IdentityAuthority(DigestKey.generate(), origin=settings.ENARGEIA_TRUSTED_ORIGIN),
                terms=FIXTURE_TERMS,
            )
        return _runtime
