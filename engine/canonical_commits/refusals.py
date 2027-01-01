"""The one error of the canonical transaction kernel."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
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

    ``effect_absent`` is true only when the kernel, holding the locks of the change's scopes, had
    looked the effect up and found that it was never accepted (``finding_no_effect``). An earlier
    sending of the same effect is then settled: it accepted nothing and no longer can, since it
    would hold those locks. Any other refusal says nothing of an earlier sending (ADR-314 §1).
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
        self.effect_absent = False


@contextmanager
def finding_no_effect() -> Iterator[None]:
    """What the kernel does once it found, under its locks, that the effect was not accepted."""
    try:
        yield
    except CommitRefusal as refusal:
        refusal.effect_absent = True
        raise
