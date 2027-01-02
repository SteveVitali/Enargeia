"""The E201 state and history of generations and releases (ADR-328 §§5-6). Their document is the
D201 ``EngineReleaseManifest`` itself.

No answer says by itself that something was withheld. Two together can, and so can a manifest or a
revision that counts a release which is not told (the list of them: ADR-330 §6). What every answer
says whatever it holds is ``ALWAYS``, and a failure that depends on the accepted assertions, on a
repair, on a decision or on a head that may not be told has one general code (``told``): the exact
one is in the result of the job's attempt (``arch_c11_2``).
An operation's plan and outcome are named without their digests.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.canonical_projections import Generation
from engine.codec import VersionRef
from engine.generation_releases import Operation, Release, Validation
from engine.schemas import D201
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, digest_of, wire_time

GENERATIONS: Final = "arch_c04_1"
GENERATION: Final = "arch_c04_2"
GENERATION_HISTORY: Final = "arch_c04_3"
VALIDATE: Final = "arch_c04_4"
PUBLISH: Final = "arch_c04_5"
CREATE: Final = "arch_c04_6"
COMPONENTS: Final = "arch_c04_7"
RELEASES: Final = "arch_c05_1"
RELEASE: Final = "arch_c05_2"
RELEASE_HISTORY: Final = "arch_c05_3"
COMPARE: Final = "arch_c05_4"
HEADS: Final = "arch_c05_5"
OWNER_ROLE: Final = "the release publisher"
WORKER: Final = "the release operation worker"
ALWAYS: Final = (
    "a_published_release_was_delivered_to_nobody",
    "what_may_not_be_told_now_is_not_named",
)
# A generation has no manifest before it is validated, so there is nothing of it to list.
CANDIDATES: Final = "only_generations_with_a_candidate_are_listed"
# Index rows are in place; whoever answers from them compares them first (ADR-323 §3).
ROWS: Final = "whether_the_rows_still_hold_is_not_compared_here"
UNSEEN: Final = "no_later_transaction_was_recorded_to_see_it"
# Failures that say nothing of what was accepted, decided or held.
OPEN_CODES: Final = frozenset({
    "budget_root_differs", "build_epoch_unstated", "candidate_superseded", "compiler_differs",
    "compiler_unstated", "components_differ", "effect_conflict", "generation_changed",
    "generation_not_live", "generation_not_validated", "group_membership_undefined",
    "policy_epoch_changed",
    "projection_version_changed", "scope_views_unstated", "serve_use_unstated",
})  # fmt: skip
OF_THE_HEAD: Final = frozenset({"generation_superseded", "stale_head"})
REFUSED: Final = "refused"
_VERBS: Final = {"validate": VALIDATE, "publish": PUBLISH}
Doc = Mapping[str, Any]


def told(code: str | None, head_told: bool) -> str | None:
    """What a reader is told of a failure. ``head_told``: they may be told of the serving head."""
    if code is None or code in OPEN_CODES or (head_told and code in OF_THE_HEAD):
        return code
    return REFUSED


def exact(ref: VersionRef) -> Ref:
    return Ref(D201.uri, ref.kind, ref.id, ref.version, ref.digest)


def named(ref: VersionRef) -> Ref:
    """A record whose digest would confirm what is withheld of it, by its name alone."""
    return Ref(D201.uri, ref.kind, ref.id)


def etag(held: Generation, last: Validation | None, operations: Sequence[Operation]) -> str:
    """What a command on the generation acts on: its state, its candidate and its last operation."""
    newest = operations[0] if operations else None
    said = [held.ref.to_json(), held.state, None if last is None else last.ref.to_json(),
            None if newest is None else [newest.operation_id, newest.state]]  # fmt: skip
    return f'"{digest_of(said)}"'


def _shown(
    ref: Ref, tag: str, lifecycle: str, omissions: Sequence[str], actions: list[Any],
    links: list[tuple[str, str, str]], grant: GrantScope, now: datetime,
) -> dict[str, Any]:  # fmt: skip
    return {
        "ref": ref.wire(), "etag": tag, "lifecycle": lifecycle, "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch, "availability": "available",
        "omissions": [*omissions, *ALWAYS], "actions": actions,
        "links": [{"rel": r, "operation_id": o, "resource_id": i} for r, o, i in links],
    }  # fmt: skip


def generation_state(
    held: Generation, last: Validation, operations: Sequence[Operation], published: bool,
    busy: bool, superseded: bool, head_told: bool, grant: GrantScope, now: datetime,
    catalog: Catalog,
) -> dict[str, Any]:  # fmt: skip
    """The generation by its last candidate. ``busy``: an operation of the tenant is open.
    ``superseded``: it is behind a head that may be told. A validation that failed since leaves the
    candidate, for a release may rest on it, but nobody is offered to publish it."""
    blocked = "release_operation_open" if busy else None
    behind = "generation_superseded" if superseded else None
    newest = next((one for one in operations if one.action == "validate"), None)
    failed = newest is not None and newest.state == "failed"
    lifecycle = "published" if published else "validated"
    if newest is not None and failed:
        lifecycle += f", and its last validation failed: {told(newest.failure, head_told)}"
    links = [("history", GENERATION_HISTORY, held.generation_id),
             ("components", COMPONENTS, held.generation_id)]  # fmt: skip
    if published:
        links.append(("release", RELEASE, str(last.candidate["release_id"])))
    return _shown(
        exact(held.ref), etag(held, last, operations), lifecycle, [CANDIDATES],
        [action(catalog, grant, VALIDATE, blocked or behind, OWNER_ROLE),
         action(catalog, grant, PUBLISH,
                blocked or ("release_published" if published else behind)
                or ("last_validation_failed" if failed else None), OWNER_ROLE)],
        links, grant, now,
    )  # fmt: skip


def release_state(
    release: Release, grant: GrantScope, now: datetime, catalog: Catalog
) -> dict[str, Any]:
    """A head says its revision, which ``arch_c04_6`` asks a caller for."""
    ref = exact(release.ref)
    serving = None if release.revision is None else f"serving, head revision {release.revision}"
    return _shown(
        ref, f'"{digest_of([ref.wire(), release.revision])}"', serving or "superseded",
        [ROWS, *([UNSEEN] if release.observed_at is None else [])],
        [action(catalog, grant, COMPARE, None, OWNER_ROLE)],
        [("history", RELEASE_HISTORY, release.release_id),
         ("generation", GENERATION, str(release.manifest["generation_id"]))],
        grant, now,
    )  # fmt: skip


def _entry(
    at: datetime, actor: str, said: str, before: Ref | None, after: Ref | None, operation_id: str,
    evidence: Sequence[Mapping[str, Any]], owed: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:  # fmt: skip
    return {
        "sequence": 0, "at": wire_time(at), "actor_display": actor, "action": said,
        "before_ref": None if before is None else before.wire(),
        "after_ref": None if after is None else after.wire(), "operation_id": operation_id,
        "evidence_refs": [dict(ref) for ref in evidence],
        "outstanding_obligation_refs": [dict(ref) for ref in owed],
    }  # fmt: skip


def operation_entries(
    one: Operation, subject: Ref, release: Callable[[str], Ref | None], head_told: bool,
    grant: GrantScope, key: DigestKey,
) -> list[tuple[datetime, dict[str, Any]]]:  # fmt: skip
    """What was asked and what became of it, also of one whose job ended and recorded nothing.
    ``release``: the reference of a release that may be told now. A review is shown by what it names
    and owes, as it was sent."""
    verb, review = one.action, one.plan["review"]
    evidence = [named(one.plan_ref).wire()]
    owed: list[Any] = []
    if review is not None:
        evidence += [review["rubric_ref"], *review["readout_refs"], review["impact_ref"]]
        owed = review["remaining_obligation_refs"]
    actor = actor_display(one.plan["actor_ref"], grant, key)
    asked = _entry(one.recorded_at, actor, f"{verb} asked", subject, subject, _VERBS[verb],
                   evidence, owed)  # fmt: skip
    found = [(one.recorded_at, asked)]
    if one.ended_at is None:
        return found
    if one.outcome is None or one.outcome_ref is None:
        said = f"{verb} ended without an outcome: job_{one.job_state}"
        ended = _entry(one.ended_at, WORKER, said, subject, subject, _VERBS[verb],
                       [named(one.plan_ref).wire()])  # fmt: skip
        return [*found, (one.ended_at, ended)]
    failure, name = told(one.failure, head_told), one.release_id
    after = subject if name is None else release(name)
    said = f"{verb} {one.state}" + (f": {failure}" if failure else "")
    if one.outcome["replayed"]:
        said += ": it was published before"
    refs = [named(one.plan_ref).wire(), named(one.outcome_ref).wire()]
    return [*found, (one.ended_at, _entry(one.ended_at, WORKER, said, subject, after,
                                          _VERBS[verb], refs))]  # fmt: skip


def seen_entry(release: Release) -> list[tuple[datetime, dict[str, Any]]]:
    if release.observed_at is None:
        return []
    ref, at = exact(release.ref), release.observed_at
    return [(at, _entry(at, WORKER, "a later transaction saw the release", ref, ref, PUBLISH, []))]


def comparison_entry(
    name: str, body: Doc, at: datetime, grant: GrantScope, key: DigestKey
) -> dict[str, Any]:
    """The comparison with its first differences; the record has the others."""
    total, rows = body["total"], body["rows"]
    said = f"compared: {total} pinned members differ"
    for row in rows:
        longer = f"{said}{': ' if row is rows[0] else ', '}{row['path']}"
        if len(longer) > 250:
            said += ", …"
            break
        said = longer
    before, after = (VersionRef.from_json(body[m]) for m in ("before_ref", "after_ref"))
    evidence = Ref(D201.uri, "ReleaseComparison", name).wire()
    return _entry(at, actor_display(body["actor_ref"], grant, key), said, exact(before),
                  exact(after), COMPARE, [evidence])  # fmt: skip


def in_order(entries: Sequence[tuple[datetime, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Numbered from one, the oldest first."""
    found = sorted(entries, key=lambda entry: entry[0])
    return [entry | {"sequence": place} for place, (_, entry) in enumerate(found, 1)]


__all__ = [
    "ALWAYS",
    "CANDIDATES",
    "COMPARE",
    "CREATE",
    "GENERATION",
    "GENERATIONS",
    "GENERATION_HISTORY",
    "HEADS",
    "PUBLISH",
    "RELEASE",
    "RELEASES",
    "RELEASE_HISTORY",
    "ROWS",
    "VALIDATE",
    "comparison_entry",
    "etag",
    "exact",
    "generation_state",
    "in_order",
    "named",
    "operation_entries",
    "release_state",
    "seen_entry",
    "told",
]
