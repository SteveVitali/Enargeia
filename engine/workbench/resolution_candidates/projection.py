"""The E201 shapes of one candidate run and of its history (ADR-348).

The document is the exact D202 ``CandidateRun``. What a reader needs to read it rightly stands
beside it in the state's omissions, first of all what was not searched: each pass that cannot be
run with its reason, keys that were too common, partitions that are left. ``ALWAYS`` is said of
every run whatever it holds, so that saying it tells nothing of a record that is withheld.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef
from engine.resolution_candidates import Frame, Run
from engine.schemas import D201, D202
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, digest_of, wire_time

LIST: Final = "res_c02_1"
INSPECT: Final = "res_c02_2"
HISTORY: Final = "res_c02_3"
RUN: Final = "res_c02_5"
JOB: Final = "arch_c11_2"
OWNER_ROLE: Final = "the resolution candidates"
WORKER: Final = "the candidate run worker"
ALWAYS: Final = (
    "a_candidate_is_no_match",
    "a_pair_that_is_not_here_may_still_be_one_entity",
    "records_that_may_not_be_used_are_in_no_count",
)
NO_POPULATION: Final = "no_registered_entity_is_in_the_population"
LEFT: Final = "partitions_are_left_and_the_same_task_continues_them"
WAITING: Final = "partitions_are_not_searched_yet"
BLOCKED: Final = "partitions_are_left_that_this_run_may_not_search"
TOO_COMMON: Final = "keys_were_left_out_as_too_common_or_too_many"
UNSEEN: Final = "values_that_the_index_does_not_hold_were_not_searched"


def run_ref(run: Run) -> Ref:
    """The run as it was recorded. One that has not ended has no version yet."""
    if run.outcome_ref is None:
        return Ref(D202.uri, "CandidateRun", run.run_id)
    return exact(run.outcome_ref)


def exact(ref: VersionRef, uri: str = D202.uri) -> Ref:
    return Ref(uri, ref.kind, ref.id, ref.version, ref.digest)


def omissions(document: Mapping[str, Any], frame: Frame, *, ended: bool) -> list[str]:
    """What the account says was not searched, in words. In a run that ended, a partition is only
    ``partial`` without a continuation when it met a value that the index does not hold."""
    rows, said = document["passes"], []
    if all(row["eligible_records"] == 0 for row in rows) and not document["algorithm_complete"]:
        said.append(NO_POPULATION)
    for one in frame.policy.passes:
        if one.unavailable is not None:
            said.append(f"pass {one.pass_id} is unavailable: {one.unavailable}")
    left = [row for row in rows if row["status"] == "partial"]
    said += [LEFT] if any(row["continuation_ref"] is not None for row in left) else []
    if any(row["continuation_ref"] is None for row in left):
        said.append(UNSEEN if ended else WAITING)
    said += [BLOCKED] if any(row["status"] == "blocked" and row["eligible_records"]
                             for row in rows) else []  # fmt: skip
    said += [TOO_COMMON] if any(row["status"] == "overflow" for row in rows) else []
    return said


def state(
    run: Run, frame: Frame, document: Mapping[str, Any], grant: GrantScope, now: datetime,
    catalog: Catalog,
) -> dict[str, Any]:  # fmt: skip
    """The E201 ``ResourceState``. A continuation is the collection's one command."""
    lifecycle = run.job_state if run.outcome is None else str(document["outcome"])
    return {
        "ref": run_ref(run).wire(),
        "etag": f'"{digest_of([run_ref(run).wire(), dict(document)])}"',
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [*omissions(document, frame, ended=run.outcome is not None), *ALWAYS],
        "actions": [action(catalog, grant, RUN, None, OWNER_ROLE)],
        "links": [
            {"rel": "history", "operation_id": HISTORY, "resource_id": run.run_id},
            {"rel": "job", "operation_id": JOB, "resource_id": run.run_id},
        ],
    }


def history(run: Run, frame: Frame, grant: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """What was asked and what it came to, the oldest first."""
    fixed = [exact(run.plan_ref), exact(frame.task_ref), exact(frame.ref),
             exact(frame.population.ref), exact(frame.policy.ref),
             exact(frame.generation, D201.uri)]  # fmt: skip
    said = "a search was asked for"
    if run.position > 1:
        said = f"the search was continued: run {run.position} of its task"
    actor = actor_display(run.plan["actor_ref"], grant, key)
    entries = [_entry(1, run.recorded_at, actor, said, None, None, fixed)]
    if run.outcome is not None and run.ended_at is not None:
        entries.append(_entry(
            2, run.ended_at, WORKER, f"the run ended: {run.outcome['run']['outcome']}", None,
            run_ref(run).wire(), [exact(run.plan_ref)],
        ))  # fmt: skip
    return entries


def _entry(
    sequence: int, at: datetime, actor: str, said: str, before: Any, after: Any, evidence: list[Ref]
) -> dict[str, Any]:
    return {
        "sequence": sequence, "at": wire_time(at), "actor_display": actor, "action": said,
        "before_ref": before, "after_ref": after, "operation_id": RUN,
        "evidence_refs": [ref.wire() for ref in evidence], "outstanding_obligation_refs": [],
    }  # fmt: skip


__all__ = [
    "ALWAYS",
    "HISTORY",
    "INSPECT",
    "LIST",
    "RUN",
    "exact",
    "history",
    "omissions",
    "run_ref",
    "state",
]
