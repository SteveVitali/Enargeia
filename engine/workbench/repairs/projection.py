"""The E201 shapes of repairs and of what they still owe (ADR-355).

Every document is the exact D202 record as it is stored. What a reader needs beside it stands in
the state: which obligation has which identifier (D202's has none), what may be done now and why
something may not, and in words what no member says. A step that the installed contracts have no
transition for is shown as blocked, never as available."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef, encode
from engine.execution import TERMINAL_STATES, scoped_ref
from engine.repair_runs import (
    INTERRUPTED,
    TERMINAL,
    Action,
    RunDetail,
    RunView,
)
from engine.schemas import D202

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..jobs import ENVELOPE_BYTES, RESPONSE_BYTES
from ..path_names import ID_MAX, named_by, path_name
from ..registration import GrantScope
from ..resources import action as availability
from ..resources import digest_of, wire_time
from ..routes import JOB_ROUTES, REPAIR_ROUTES, addressable

RUNS: Final = "res_c09_1"
RUN: Final = "res_c09_2"
TRANSITIONS: Final = "res_c09_3"
REQUEST: Final = "res_c09_4"
PAUSE: Final = "res_c09_5"
RESUME: Final = "res_c09_6"
CANCEL: Final = "res_c09_7"
REPLAN: Final = "res_c09_8"
OBLIGATIONS: Final = "res_c14_1"
OBLIGATION: Final = "res_c14_2"
OBLIGATION_HISTORY: Final = "res_c14_3"
OWED_BY_RUN: Final = "res_c14_4"
DISPOSE: Final = "res_c14_5"
JOB: Final = "arch_c11_2"

_PATHS: Final = {op: path for path, _, op in (*REPAIR_ROUTES, *JOB_ROUTES)}

OWNER_ROLE: Final = "the repair runs"
NO_PAUSE: Final = "g4_transition_unapproved"
OPENED_FROM_RUN: Final = "an_obligation_is_opened_from_the_links_of_its_run"
RUN_UNREAD: Final = "a_run_whose_records_disagree_is_left_out"
OBLIGATION_UNREAD: Final = "an_obligation_whose_record_contradicts_itself_is_left_out"
CUT: Final = "only_the_first_10000_are_listed"
PRESENT_ONLY: Final = "only_the_present_state_of_an_obligation_is_kept"
YOURS: Final = "its_owner_is_you"
ROOT_OVER: Final = "its_budget_root_is_over_so_only_a_repair_of_another_root_can_take_over"
STILL_WITHHELD: Final = "what_it_holds_stays_withheld_until_it_is_completed_or_handed_over"
HAND_OVER: Final = "to_cancel_it_name_the_repair_that_takes_over_what_it_owes"
NAMES_ONLY: Final = "the_names_of_records_are_told_and_nothing_of_what_they_say"


def person(tenant_id: str, principal_id: str) -> str:
    """How a repair's records name a person. They are sealed and told whole, so they do not hold
    the principal's own ID; whoever has that ID can tell that it is meant."""
    return scoped_ref("principal", tenant_id, principal_id)


def exact(ref: VersionRef | Mapping[str, Any]) -> Ref:
    """A D202 or D201 reference of a repair. It does not say in which schema its kind is, so the
    record that it stands in names it."""
    got = ref.to_json() if isinstance(ref, VersionRef) else ref
    return Ref(D202.uri, got["kind"], got["id"], got.get("version"), got.get("digest"))


def run_ref(run: RunView) -> Ref:
    """The run at its present revision."""
    return Ref(D202.uri, "RepairRun", run.run_id, str(run.revision), digest_of(run.body))


# --- the identifier of an obligation --------------------------------------------------------------


def obligation_id(name: Action) -> str | None:
    """The path identifier of a declared action: its run, its layer and a digest of its own ID,
    which may be as long as a path can be. ``None``: no path can carry it. It says nothing that the
    caller may rely on: whose the run is decides who may ask."""
    run_id, layer, action_id = name
    try:
        return path_name((run_id, layer, _told_apart(layer, action_id)))
    except CommandRefusal:
        return None


def _told_apart(layer: str, action_id: str) -> str:
    return hashlib.sha256(encode([layer, action_id])).hexdigest()


def obligation_of(identifier: str, named: Mapping[tuple[str, str], Any]) -> tuple[str, str] | None:
    """Which of the actions of its run ``identifier`` names."""
    node = named_by(identifier)
    if node is None:
        return None
    return next((k for k in named if k[0] == node[1] and _told_apart(*k) == node[2]), None)


def run_of(identifier: str) -> str | None:
    """The run that an obligation's identifier names, whoever's it is."""
    node = named_by(identifier)
    return None if node is None else node[0]


def obligation_ref(identifier: str, run: RunView, action: Mapping[str, Any]) -> Ref:
    """An obligation has no version of its own: it is said at the revision of its run, and its
    digest tells two states of it at one revision apart."""
    return Ref(D202.uri, "RepairObligation", identifier, str(run.revision), digest_of(action))


# --- what may be done -----------------------------------------------------------------------------


def _blocks(run: RunView, root_over: bool, planner: bool) -> dict[str, str | None]:
    """Why each command on a run is not open now. ``None``: it is."""
    over = run.state in TERMINAL
    waits = run.state == "requested" or run.state in INTERRUPTED
    resume = None
    if run.state == "stale":
        resume = "a_stale_repair_needs_a_new_plan"
    elif not waits:
        resume = "the_repair_is_not_interrupted"
    decided = "a_decided_repair_goes_on" if run.decided is not None else None
    replan = decided or (None if planner else "repair_planner_unavailable")
    found = {PAUSE: NO_PAUSE, RESUME: resume, CANCEL: decided, REPLAN: replan}
    if root_over:  # a run of another root may still take this one over
        found |= {RESUME: "its_budget_root_is_over", REPLAN: "its_budget_root_is_over"}
    return dict.fromkeys(found, "the_repair_is_over") if over else found


def root_is_over(job_state: str) -> bool:
    return job_state in TERMINAL_STATES


def inspection(detail: RunDetail, job_state: str) -> dict[str, Any]:
    """The E201 ``RepairInspection``. The phase of the repair and the state of the job that owns
    its budget root stand side by side: neither says the other."""
    return {
        "run": detail.run.body, "job_state": job_state,
        "current_transition": detail.run.last.body, "plan": detail.plan.body,
        "obligations": [detail.actions[key] for key in sorted(detail.actions)],
    }  # fmt: skip


def run_state(
    detail: RunDetail, job_state: str, grant: GrantScope, now: datetime, catalog: Catalog, *,
    planner: bool,
) -> dict[str, Any]:  # fmt: skip
    """``planner``: whether anything that makes repair plans is connected."""
    run = detail.run
    shown = inspection(detail, job_state)
    blocks = _blocks(run, root_is_over(job_state), planner)
    said = [f"still owed: {len(detail.owed)} of {len(detail.actions)}", NAMES_ONLY]
    if run.state not in TERMINAL:
        said += [ROOT_OVER] if root_is_over(job_state) else []
        said += [STILL_WITHHELD] if detail.plan.held.effective else []
        said += [HAND_OVER] if detail.owed and run.decided is None else []
    links = [
        {"rel": "history", "operation_id": TRANSITIONS, "resource_id": run.run_id},
        {"rel": "obligations", "operation_id": OWED_BY_RUN, "resource_id": run.run_id},
        {"rel": "budget root job", "operation_id": JOB, "resource_id": run.body["root_job_id"]},
        {"rel": "latest job", "operation_id": JOB, "resource_id": run.job_id},
    ]
    for layer, action_id in sorted(detail.actions):
        identifier = obligation_id((run.run_id, layer, action_id))
        rel = f"obligation {layer}: {action_id}"
        if identifier is not None:
            links.append({"rel": rel[:ID_MAX], "operation_id": OBLIGATION,
                          "resource_id": identifier})  # fmt: skip
    links = [one for one in links if addressable(_PATHS[one["operation_id"]], one["resource_id"])]
    return {
        "ref": run_ref(run).wire(), "etag": run_etag(shown), "lifecycle": run.state,
        "observed_at": wire_time(now), "policy_epoch": grant.policy_epoch,
        "availability": "available", "omissions": said,
        "actions": [availability(catalog, grant, op, why, OWNER_ROLE)
                    for op, why in blocks.items()],
        "links": links,
    }  # fmt: skip


def run_etag(shown: Mapping[str, Any]) -> str:
    return f'"{digest_of(shown)}"'


def obligation_etag(ref: Ref, run: RunView) -> str:
    return f'"{digest_of([ref.wire(), run.state])}"'


def obligation_state(
    detail: RunDetail, key: tuple[str, str], identifier: str, grant: GrantScope, now: datetime,
    catalog: Catalog,
) -> dict[str, Any]:  # fmt: skip
    run, action = detail.run, detail.actions[key]
    ref = obligation_ref(identifier, run, action)
    mine = grant.tenant_id is not None and action["owner"] == person(
        grant.tenant_id, grant.principal_id
    )
    why = "the_repair_is_over" if run.state in TERMINAL else None
    return {
        "ref": ref.wire(), "etag": obligation_etag(ref, run), "lifecycle": action["state"],
        "observed_at": wire_time(now), "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [f"the repair is {run.state}", NAMES_ONLY, *([YOURS] if mine else ())],
        "actions": [availability(catalog, grant, DISPOSE, why, OWNER_ROLE)],
        "links": [
            {"rel": "repair run", "operation_id": RUN, "resource_id": run.run_id},
            {"rel": "history", "operation_id": OBLIGATION_HISTORY, "resource_id": identifier},
        ],
    }  # fmt: skip


def obligation_history(
    detail: RunDetail, key: tuple[str, str], identifier: str
) -> list[dict[str, Any]]:
    """The one moment that the record itself states: when it was completed. Nothing is made up for
    the states before it, which are not kept."""
    run, action = detail.run, detail.actions[key]
    if action["completed_at"] is None:
        return []
    return [{
        "sequence": 0, "at": action["completed_at"], "actor_display": "the repair runs",
        "action": "the obligation was completed", "before_ref": None,
        "after_ref": obligation_ref(identifier, run, action).wire(), "operation_id": DISPOSE,
        "evidence_refs": [exact(one).wire() for one in action["evidence_refs"]],
        "outstanding_obligation_refs": [],
    }]  # fmt: skip


def require_fits(body: Any) -> None:
    """An answer is written in ASCII, one byte a character. One that no response can hold is
    refused whole: its transitions and obligations are read in pages."""
    if len(json.dumps(body)) > RESPONSE_BYTES - ENVELOPE_BYTES:
        raise CommandRefusal("dependency_unavailable", 503, "repair_exceeds_response_bound",
                             next_operation_ids=(TRANSITIONS, OWED_BY_RUN))  # fmt: skip


__all__ = [
    "CANCEL",
    "CUT",
    "DISPOSE",
    "NO_PAUSE",
    "OBLIGATION",
    "OBLIGATIONS",
    "OBLIGATION_HISTORY",
    "OBLIGATION_UNREAD",
    "OPENED_FROM_RUN",
    "OWED_BY_RUN",
    "PAUSE",
    "PRESENT_ONLY",
    "REPLAN",
    "REQUEST",
    "RESUME",
    "RUN",
    "RUNS",
    "RUN_UNREAD",
    "TRANSITIONS",
    "exact",
    "inspection",
    "obligation_etag",
    "obligation_history",
    "obligation_id",
    "obligation_of",
    "obligation_ref",
    "obligation_state",
    "person",
    "require_fits",
    "run_etag",
    "run_of",
    "run_ref",
    "run_state",
]
