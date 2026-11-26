"""The ``IdentityAuthority`` façade: the sole principal/membership/credential/challenge authority.

It composes the account flows (``signup``, ``sessions``, ``api_keys``, ``account_actions``,
``recovery``, ``email_change``, with ``challenges`` and ``generations`` beneath them) over one
in-process store (``store.IdentityStore``) and its one lock (G3 sections 4-5, REQ-SEC-0001).
Secrets are returned once to the caller and never stored: the store keeps keyed digests only.

The workbench mounts selected account forms on this in-process authority with a fixture
Delivery sink. Restarting the process discards the fixture identities and sessions; the durable
J1 identity and evidence store is still owed (DEFERRALS D-FUND03-2).
"""

from __future__ import annotations

from engine.control import CONTROL_UNAVAILABLE, CurrentControl

from ..tokens import DigestKey
from .account_actions import AccountActionFlows
from .api_keys import ApiKeyFlows
from .email_change import EmailChangeFlows
from .recovery import ProofVerifier, RecoveryFlows


class IdentityAuthority(RecoveryFlows, ApiKeyFlows, AccountActionFlows, EmailChangeFlows):
    """Sole current principal/membership/credential/challenge authority (in-process store).

    ``origin`` is the configured canonical HTTPS origin for neutral links (never a caller Host).
    ``control`` is the current-control witness; the default ``CONTROL_UNAVAILABLE`` denies.
    ``proof_verifier`` checks enrolled recovery codes/second factors/reviewed prior evidence;
    no mechanism is selected yet (G5), so the default accepts nothing.
    """

    def __init__(
        self,
        digest_key: DigestKey,
        *,
        origin: str,
        control: CurrentControl = CONTROL_UNAVAILABLE,
        proof_verifier: ProofVerifier | None = None,
    ) -> None:
        from ..browser import parse_origin

        if parse_origin(origin, allow_local_http=True) is None:
            raise ValueError("origin must be the configured canonical HTTPS origin")
        self._key = digest_key
        self._origin = origin.rstrip("/")
        self.control = control
        self._proof_verifier = proof_verifier
        super().__init__()


__all__ = ["IdentityAuthority"]
