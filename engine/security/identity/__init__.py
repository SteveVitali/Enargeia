"""Identity: principals, memberships, credentials and challenges, by account flow.

``IdentityAuthority`` (``authority``) is the sole principal/membership/credential/challenge
authority. It composes one module per account flow over one store:

* ``store``: the store interface and its in-process implementation (rows, indexes, the lock,
  rate windows, record readers, the ``snapshot`` inspection seam) and the durable records seam
  (``IdentityRecords``, ``IdentityChange``, ``RecordChange``, ``StoredIdentity``,
  ``IdentityRecordsUnavailable``, ``IN_PROCESS_RECORDS``; ADR-215); Django-free;
* ``challenges``: mailbox challenge issue, redemption and consumption, mailbox proof and owner
  eligibility;
* ``generations``: principal/tenant generation advance;
* ``sessions``: login, step-up, authentication, logout, revocation and current authority;
* ``signup``: signup and mailbox verification, with the public account-form adapters;
* ``api_keys``, ``account_actions`` (including suspension), ``recovery`` (password reset and
  compromise recovery) and ``email_change``.

The public names resolve on first use (PEP 562 ``__getattr__``): importing this package imports
no flow module, so it never imports ``engine.security.passwords`` and never loads Django, and
neither does ``engine.security.identity.store``. Import the names from ``engine.security``.
See ADR-008, ADR-071 §4 and ADR-085.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the type checker sees the real names; at run time they load lazily
    from .account_actions import ADVANCING, UNSUPPORTED_ACTIONS
    from .authority import IdentityAuthority
    from .challenges import Delivery
    from .recovery import ProofVerifier
    from .sessions import Grant
    from .store import (
        IN_PROCESS_RECORDS,
        IdentityChange,
        IdentityRecords,
        IdentityRecordsUnavailable,
        RateWindow,
        RecordChange,
        SafeFailure,
        StoredIdentity,
    )


# The store interface (``store``): the durable records seam a backend implements (ADR-215).
_STORE_NAMES = (
    "IN_PROCESS_RECORDS",
    "IdentityChange",
    "IdentityRecords",
    "IdentityRecordsUnavailable",
    "RateWindow",
    "RecordChange",
    "SafeFailure",
    "StoredIdentity",
)


def __getattr__(name: str) -> object:
    """Resolve a public name from its flow module on first use; every other name fails."""
    value: object
    if name in ("ADVANCING", "UNSUPPORTED_ACTIONS"):
        from . import account_actions

        value = getattr(account_actions, name)
    elif name == "Delivery":
        from . import challenges

        value = challenges.Delivery
    elif name == "Grant":
        from . import sessions

        value = sessions.Grant
    elif name == "IdentityAuthority":
        from . import authority

        value = authority.IdentityAuthority
    elif name == "ProofVerifier":
        from . import recovery

        value = recovery.ProofVerifier
    elif name in _STORE_NAMES:
        from . import store

        value = getattr(store, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(__all__)


__all__ = [
    "ADVANCING",
    "IN_PROCESS_RECORDS",
    "UNSUPPORTED_ACTIONS",
    "Delivery",
    "Grant",
    "IdentityAuthority",
    "IdentityChange",
    "IdentityRecords",
    "IdentityRecordsUnavailable",
    "ProofVerifier",
    "RateWindow",
    "RecordChange",
    "SafeFailure",
    "StoredIdentity",
]
