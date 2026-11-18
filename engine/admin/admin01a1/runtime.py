"""Process-local isolated authorities. The default runtime has no engine grant or witness."""

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock

from django.conf import settings

from engine.foundation.fund03.identity import Delivery, IdentityAuthority
from engine.foundation.fund03.opaque import DigestKey

from .reader import DiscoveryProvider
from .terms import FIXTURE_TERMS


@dataclass
class Runtime:
    identity: IdentityAuthority
    terms: tuple[str, str, str, str] | None = None
    deliveries: deque[Delivery] = field(default_factory=lambda: deque(maxlen=256), repr=False)
    provider: DiscoveryProvider | None = None
    realm: str = "synthetic-fixture"

    def now(self) -> datetime:
        return datetime.now(UTC)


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
