"""The E201-ACCESS operations: scoped authority grants and the inherited duty register.

* ``duties``: the 28 inherited H5 manual duties (M01-M28), pinned to the H5 and E201 bytes;
* ``owner``: ``AccessOwner`` (the issue and revoke handlers on the shared command registry, the
  four reads) and ``read_access``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.access``. The grants themselves are
the root security owner's (``engine.security.AuthorityGrants``). The shipped runtime connects no
owner, so every E201-ACCESS route refuses with a typed 503 (ADR-212).
"""

from .duties import DUTIES, DUTY_IDS, Duty
from .owner import (
    ACCESS_PURPOSE,
    COMMANDS,
    GRANT_KIND,
    PROOF_KIND,
    READS,
    AccessOwner,
    Approvals,
    DutyWork,
    decode_grant_request,
    read_access,
)

__all__ = [
    "ACCESS_PURPOSE",
    "COMMANDS",
    "DUTIES",
    "DUTY_IDS",
    "GRANT_KIND",
    "PROOF_KIND",
    "READS",
    "AccessOwner",
    "Approvals",
    "Duty",
    "DutyWork",
    "decode_grant_request",
    "read_access",
]
