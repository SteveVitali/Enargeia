"""The E201 shapes of kept normalization runs: a run's reference, state and history.

The document is always the kernel's own D202 ``NormalizeResult``, exactly as it was recorded. What
is said about it beside it (receipt, lifecycle, omissions, history) repeats only what that result
says to the same reader. A read names which kinds of limitation it has, never how many or of which
record.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.normalization import KeptRun
from engine.schemas import C202, D202
from engine.security import DigestKey

from ..commands import Progress, Ref
from ..registration import GrantScope
from ..resources import actor_display, wire_time

LIST: Final = "res_c01_1"
INSPECT: Final = "res_c01_2"
HISTORY: Final = "res_c01_3"
PREVIEW: Final = "res_c01_5"
EXECUTE: Final = "e201_semantic_execute"
RESULT_KIND: Final = "NormalizeResult"
# C202's four batch states, as the producer state of a receipt
_PRODUCER: Final = {
    "success": "succeeded",
    "partial": "partial",
    "quarantined": "quarantined",  # shown as ``blocked``
    "blocked": "blocked",
}
_COMMAND: Final = {"preview": PREVIEW, "execution": EXECUTE}
_LIFECYCLE: Final = {"preview": "previewed", "execution": "executed"}


def result_ref(run_id: str, mode: str, digest: str) -> Ref:
    """The run's result as one of its two records: D202 gives a result no version, so the version
    names the record (``preview`` or ``execution``) and the digest its exact content."""
    return Ref(D202.uri, RESULT_KIND, run_id, mode, digest)


def producer_state(result: Mapping[str, Any]) -> str:
    """What the batch says of itself, not that the command ended."""
    return _PRODUCER[result["emission_batch"]["status"]]


def progress(result: Mapping[str, Any]) -> Progress:
    """The batch's own count of the observations it processed, of those the request named."""
    done = result["emission_batch"]["processed_observations"]
    return Progress(done, result["input_count"], "native observation", None)


def limitations(result: Mapping[str, Any]) -> list[str]:
    """The kinds of limitation the result itself states."""
    batch = result["emission_batch"]
    stated = {
        "unmapped_selectors": bool(batch["unmapped_selectors"]),
        "abstentions": bool(batch["abstentions"]),
        "observations_withheld": batch["withheld_observations"] > 0,
        "frame_incomplete": batch["complete_in_declared_frame"] is not True,
    }
    return [name for name, holds in stated.items() if holds]


def state(run: KeptRun, grant: GrantScope, now: datetime) -> dict[str, Any]:
    run_id = str(run.request["run_id"])
    omissions = limitations(run.run.result)
    return {
        "ref": result_ref(run_id, run.mode, run.run.result_digest).wire(),
        "etag": f'"{run.run.result_digest}-{run.mode}"',
        "lifecycle": _LIFECYCLE[run.mode],
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": omissions,
        "actions": [],  # a kept run is never changed; both commands act on the collection
        "links": [{"rel": "history", "operation_id": HISTORY, "resource_id": run_id}],
    }


def history(kept: Sequence[KeptRun], grant: GrantScope, key: DigestKey) -> list[dict[str, Any]]:
    """One E201 ``HistoryEntry`` per record, in the order they were kept."""
    entries = []
    for sequence, run in enumerate(kept):
        execution = run.request["execution_request"]
        entries.append(
            {
                "sequence": sequence,
                "at": wire_time(run.recorded_at),
                "actor_display": actor_display(run.actor_id, grant, key),
                "action": f"normalization {_LIFECYCLE[run.mode]}",
                "before_ref": None,
                "after_ref": result_ref(
                    str(run.request["run_id"]), run.mode, run.run.result_digest
                ).wire(),
                "operation_id": _COMMAND[run.mode],
                "evidence_refs": [
                    _artifact(execution["program_ref"]),
                    _artifact(execution["activation_ref"]),
                ],
                "outstanding_obligation_refs": [],
            }
        )
    return entries


def _artifact(ref: Mapping[str, Any]) -> dict[str, str]:
    return Ref(C202.uri, ref["kind"], ref["id"], ref["version"], ref["digest"]).wire()
