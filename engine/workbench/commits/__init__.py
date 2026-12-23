"""The ARCH-C03 canonical commit owner over ``engine.canonical_commits``.

* ``store``: ``CommitStore``, one fresh connection per read or act (the act is the kernel's
  serializable ``commit_change``);
* ``owner``: ``CommitsOwner`` (the ``e201_canonical_commit`` handler, installed only with a
  subtype validator, and the four reads) and ``read_commits``, the shared read path of the browser
  and API clients.

Django-free: the view adapter is ``engine.workbench.views.commits``. The shipped runtime connects
no owner, so every ARCH-C03 route refuses with a typed 503 (ADR-163).
"""

from .owner import COMMAND, COMMITS_PURPOSE, READS, CommitsOwner, read_commits, refusal
from .store import CommitStore

__all__ = [
    "COMMAND",
    "COMMITS_PURPOSE",
    "READS",
    "CommitStore",
    "CommitsOwner",
    "read_commits",
    "refusal",
]
