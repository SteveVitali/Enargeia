"""The one error of the canonical transaction kernel."""

from __future__ import annotations

from typing import Final, Literal

# How the caller can resolve a refusal: fix the request (``invalid``), resolve a state conflict
# (``conflict``), reconcile against changed current state (``stale``), wait for an owner or for
# current authority (``unavailable``), or nothing it may see exists (``absent``).
Disposition = Literal["invalid", "conflict", "stale", "unavailable", "absent", "forbidden"]

DISPOSITIONS: Final = ("invalid", "conflict", "stale", "unavailable", "absent", "forbidden")


class CommitRefusal(Exception):
    """A canonical change refused before any write: the caller's transaction is rolled back to
    before the change (nothing was accepted, no head moved, no outbox owed).

    ``code`` is a stable machine reason (``participant_set``, ``stale_head``,
    ``inconsistent_knowledge_vector`` ...), ``disposition`` the class of resolution it needs and
    ``detail`` is for people. ``cuts`` lists the missing or future requirements of a rejected
    knowledge vector; ``pointers`` the JSON pointers of a refused proposal's failing members.
    """

    def __init__(
        self,
        code: str,
        disposition: Disposition,
        detail: str = "",
        *,
        cuts: tuple[tuple[str, int], ...] = (),
        pointers: tuple[str, ...] = (),
    ) -> None:
        if disposition not in DISPOSITIONS:
            raise ValueError(f"unknown disposition {disposition!r}")
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.disposition = disposition
        self.detail = detail
        self.cuts = cuts
        self.pointers = pointers
