"""The E201 shapes of one candidate run and of its history (ADR-348, ADR-350).

The document is the exact D202 ``CandidateRun``. What a reader needs to read it rightly stands
beside it in the state's omissions: how many entities and pairs there were to search, and what was
not searched: a side that has nobody, each pass that cannot be run with its reason, keys that were
left, entities that no pass has a key of, partitions that are left and what can be done about them.
``ALWAYS`` is said of every run whatever it holds, so that saying it tells nothing of a record that
is withheld.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef
from engine.resolution_candidates import NO_KEY, SAME_TARGET, Frame, Run, Statement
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
    "records_that_may_not_be_used_are_in_no_count_and_may_hold_a_key",
)
# Nobody of that kind is registered, or nothing about them may be used: it is not said which.
NOBODY: Final = {
    "population": "no_eligible_entity_is_in_the_population",
    "left side": "no_eligible_entity_is_on_the_left_side",
    "right side": "no_eligible_entity_is_on_the_right_side",
}
LEFT: Final = "partitions_are_left_and_the_same_task_may_continue_them"
WAITING: Final = "partitions_are_not_searched_yet"
BLOCKED: Final = "partitions_are_left_that_this_run_may_not_search"
KEYS_LEFT: Final = "keys_were_left_out_whole_for_a_limit_of_the_policy_or_of_the_task"
SPENT: Final = "a_limit_of_the_task_is_used_up_and_a_new_task_with_a_larger_one_may_find_more"
KEYLESS: Final = "entities_without_a_key_in_any_pass_were_not_compared"
NO_OUTCOME: Final = "the_run_ended_without_an_outcome_and_the_same_task_may_be_asked_again"
# One word for a value that the index does not hold, one that the source does not give, and one that
# lacks a qualifier of its pass.
UNSEEN: Final = "values_that_the_index_lacks_or_that_lack_a_part_of_the_key_were_not_compared"


def run_ref(run: Run) -> Ref:
    """The run as it was recorded. One that has not ended has no version yet."""
    if run.outcome_ref is None:
        return Ref(D202.uri, "CandidateRun", run.run_id)
    return exact(run.outcome_ref)


def exact(ref: VersionRef, uri: str = D202.uri) -> Ref:
    return Ref(uri, ref.kind, ref.id, ref.version, ref.digest)


def omissions(run: Run, frame: Frame, told: Statement) -> list[str]:
    """What there was to search and what of it the account says was not searched, in words. In a run
    that ended, a partition is only ``partial`` without a continuation when it met a value that
    makes no key, or an entity without any key that makes no pair. How many entities have no key in
    a pass is in its row ``no-key``."""
    there, rows = frame.eligible, told.document["passes"]
    entities = str(there.left)
    if there.right is not None:
        entities = f"{there.left} on the left and {there.right} on the right"
    said = [f"eligible entities: {entities}, eligible pairs: {there.pairs}"]
    said += [NOBODY[side] for side in there.lacking]
    for one in frame.policy.passes:
        if one.unavailable is not None:
            said.append(f"pass {one.pass_id} is unavailable: {one.unavailable}")
        if one.family == SAME_TARGET:
            said.append(f"pass {one.pass_id} finds only entities that link to one same record")
    left = [row for row in rows if row["status"] == "partial" and row["continuation_ref"] is None]
    over = [row["partition_id"] for row in rows if row["status"] == "overflow"]
    nothing_to_pair = any(row["unsearched_pair_count"] == 0 for row in left)
    unknown = any(row["unsearched_pair_count"] is None for row in left)
    told_when: dict[str, bool] = {
        LEFT: run.outcome is not None and any(row["continuation_ref"] for row in rows),
        NO_OUTCOME: run.outcome is None and not run.open,
        WAITING: run.open and unknown,
        UNSEEN: told.unseen,
        BLOCKED: not there.lacking and any(row["status"] == "blocked" for row in rows),
        KEYS_LEFT: any(partition != NO_KEY for partition in over),
        SPENT: told.spent,
        KEYLESS: NO_KEY in over or nothing_to_pair,
    }
    return said + [word for word, holds in told_when.items() if holds]


def state(
    run: Run, frame: Frame, told: Statement, grant: GrantScope, now: datetime, catalog: Catalog
) -> dict[str, Any]:
    """The E201 ``ResourceState``. A continuation is the collection's one command."""
    document, said = told.document, omissions(run, frame, told)
    lifecycle = run.job_state if run.outcome is None else str(document["outcome"])
    return {
        "ref": run_ref(run).wire(),
        "etag": f'"{digest_of([run_ref(run).wire(), document, said])}"',
        "lifecycle": lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [*said, *ALWAYS],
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
