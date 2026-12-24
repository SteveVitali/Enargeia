"""The one error of the canonical transaction kernel."""

from __future__ import annotations

from typing import Final, Literal

# How the caller can resolve a refusal: fix the request (``invalid``), resolve a state conflict
# (``conflict``), reconcile against changed current state (``stale``), wait for an owner or for
# current authority (``unavailable``), or nothing it may see exists (``absent``).
Disposition = Literal["invalid", "conflict", "stale", "unavailable", "absent", "forbidden"]

DISPOSITIONS: Final = ("invalid", "conflict", "stale", "unavailable", "absent", "forbidden")


class CommitRefusal(Exception):
    """A refused canonical change: whatever ``accept_change`` did is rolled back to its savepoint,
    so the caller's transaction is as it was before the call (nothing was accepted, no head
    moved, no outbox owed), whether the refusal came before or after the first write.

    ``code`` is a stable machine reason (``participant_set``, ``stale_head``,
    ``inconsistent_knowledge_vector`` ...), ``disposition`` the class of resolution it needs and
    ``detail`` is for people. ``cuts`` lists the missing or future requirements of a rejected
    knowledge vector, only in the change's own owning and read scopes (the permitted
    diagnostics); ``pointers`` the JSON pointers (into the proposal) of its failing members.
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
