"""The account of a search: what every partition of every pass did, and the D202 ``CandidateRun``
that is made of it (ADR-345, ADR-346, ADR-350).

Each pass and partition of the frame has one row, searched or not. ``eligible_records`` are the
entities the partition had to look at, ``missing_feature_records`` those of them without a key,
``generated_pairs`` every pair that a key gave and ``duplicate_pairs`` how many of those the
partition had already. ``unsearched_pair_count`` is the exact number of pairs of the keys that were
left, each counted once for its key whether or not another key gave it, or of the entities that no
pass has a key of, and ``None`` where nobody can count them. Zero says that nothing was left.

``run_problems`` is the required semantic check of D202 (``x_required_semantic_checks/3``) and what
else a document can show of a false account. What only its frame can show is
``runs.frame_problems``. The writer and every reader ask both. ``outcome_of`` is the one place where
the words of an outcome are chosen.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.execution import scoped_ref
from engine.semantic_acceptance import ASSERTION

from .declared import Named, named_json

Status = Literal["complete", "partial", "overflow", "blocked", "unavailable"]
CANDIDATES: Final = "candidates"
NONE_FOUND: Final = "no_candidates_in_searched_frame"
INCOMPLETE: Final = "incomplete_search"
DEFERRED: Final = "deferred_budget"
Pair = tuple[str, str]  # left and right; the lower ID first where the relation has no direction
Input = tuple[str, str, str]  # an accepted assertion: its ID, version and semantic digest


@dataclass(frozen=True, slots=True)
class Account:
    """One row. ``resumes``: the search stopped before it, and the same task continues there.
    ``spent``: pairs were left because a limit of the task itself was used up."""

    pass_id: str
    partition_id: str
    eligible: int
    generated: int
    duplicates: int
    missing: int
    unsearched: int | None
    status: Status
    resumes: bool = False
    spent: bool = False

    def body(self) -> dict[str, Any]:
        return {
            "pass_id": self.pass_id, "partition_id": self.partition_id,
            "eligible_records": self.eligible, "generated_pairs": self.generated,
            "duplicate_pairs": self.duplicates, "missing_feature_records": self.missing,
            "unsearched_pair_count": self.unsearched, "status": self.status,
        }  # fmt: skip

    @classmethod
    def read(cls, body: Mapping[str, Any], *, spent: bool) -> Account:
        return cls(
            body["pass_id"], body["partition_id"], body["eligible_records"],
            body["generated_pairs"], body["duplicate_pairs"], body["missing_feature_records"],
            body["unsearched_pair_count"], body["status"], spent=spent,
        )  # fmt: skip


@dataclass(frozen=True, slots=True)
class Block:
    """What one partition found: its account, and each pair once with the inputs that gave it."""

    account: Account
    pairs: Mapping[Pair, tuple[Input, ...]]


def pair_id(relation: Named, pair: Pair) -> str:
    """Of the relation and its two ends alone: two runs that find a pair name it alike."""
    return scoped_ref("candidate-pair", *relation, *pair)


def outcome_of(pairs: int, accounts: Sequence[Account]) -> tuple[bool, str]:
    """Whether the declared algorithm is complete, and the word for what it came to. Only a complete
    search says ``candidates`` or that there are none. An incomplete one that found nothing is
    always ``incomplete_search`` (check 3), also when its budget ended. One that found something and
    was stopped by its budget is ``deferred_budget``: the same task goes on where its time ended,
    and a new one with a larger limit where the limit was used up."""
    complete = all(a.status == "complete" and a.unsearched == 0 for a in accounts)
    if complete:
        return True, CANDIDATES if pairs else NONE_FOUND
    stopped = any(a.resumes or a.spent for a in accounts)
    return False, DEFERRED if pairs and stopped else INCOMPLETE


def joined(blocks: Iterable[Block]) -> dict[Pair, tuple[list[str], set[Input]]]:
    """Every pair once, with all the passes and inputs that gave it."""
    found: dict[Pair, tuple[list[str], set[Input]]] = {}
    for block in blocks:
        for pair, inputs in block.pairs.items():
            passes, named = found.setdefault(pair, ([], set()))
            if block.account.pass_id not in passes:
                passes.append(block.account.pass_id)
            named.update(inputs)
    return found


def candidate(
    relation: Named, pair: Pair, ends: Mapping[str, Mapping[str, Any]], passes: Iterable[str],
    inputs: Iterable[Input],
) -> dict[str, Any]:  # fmt: skip
    """The D202 ``Candidate``. No container of it stands anywhere else."""

    def end(name: str) -> dict[str, Any]:
        side = ends[name]
        return {"kind": "entity", "id": name, "type": dict(side["type"]),
                "identity_scope": side["identity_scope"]}  # fmt: skip

    return {
        "id": pair_id(relation, pair), "left": end(pair[0]), "right": end(pair[1]),
        "relation": named_json(relation), "generating_pass_ids": list(passes),
        "feature_input_refs": [
            VersionRef(ASSERTION, *one).to_json() for one in sorted(inputs)
        ],
    }  # fmt: skip


def candidate_run(
    run_id: str, task_ref: VersionRef, frame_ref: VersionRef, relation: Named,
    ends: Mapping[str, Mapping[str, Any]], blocks: Sequence[Block], generation: VersionRef, *,
    recorded: bool = True,
) -> dict[str, Any]:  # fmt: skip
    """The ``CandidateRun`` of all ``blocks``, one for every partition of the frame, its pairs in
    the order of their IDs. One that is not ``recorded`` has come to nothing yet, or never will."""
    found, accounts = joined(blocks), [b.account for b in blocks]
    complete, outcome = outcome_of(len(found), accounts) if recorded else (False, INCOMPLETE)
    run = {
        "contract_type": "CandidateRun", "run_id": run_id, "task_ref": task_ref.to_json(),
        "frame_ref": frame_ref.to_json(),
        "pairs": [candidate(relation, pair, ends, *found[pair]) for pair in sorted(found)],
        "candidate_count": len(found),
        "passes": [
            a.body() | {"index_generation_ref": generation.to_json(),
                        "continuation_ref": task_ref.to_json() if a.resumes else None}
            for a in accounts
        ],
        "algorithm_complete": complete, "true_link_recall_claim": None, "outcome": outcome,
        "recall_audit_ref": None,
    }  # fmt: skip
    require_run(run)
    return run


def run_problems(run: Mapping[str, Any]) -> tuple[str, ...]:
    """What of D202's required check does not hold of a shape-valid ``CandidateRun``, and what of
    its account cannot be true whatever was searched."""
    pairs, passes = run["pairs"], run["passes"]
    ends = {(p["left"]["id"], p["right"]["id"]) for p in pairs}
    declared = {p["pass_id"] for p in passes}
    whole = all(p["status"] == "complete" and p["unsearched_pair_count"] == 0 for p in passes)
    complete, outcome = run["algorithm_complete"], run["outcome"]
    resumed = [p for p in passes if p["continuation_ref"] is not None]
    wanted = {
        "candidate_count_is_not_the_number_of_unique_pairs":
            run["candidate_count"] == len(pairs) == len(ends) == len({p["id"] for p in pairs}),
        "a_pair_joins_a_record_with_itself":
            all(left != right for left, right in ends),
        "a_pair_names_a_pass_that_is_not_in_the_account":
            all(set(p["generating_pass_ids"]) <= declared for p in pairs),
        "a_partition_is_in_the_account_twice":
            len({(p["pass_id"], p["partition_id"]) for p in passes}) == len(passes),
        "complete_with_a_partition_that_is_not": not complete or whole,
        "open_though_every_partition_is_complete": complete or not whole,
        "an_empty_incomplete_frame_is_no_incomplete_search":
            complete or bool(pairs) or outcome == INCOMPLETE,
        "the_outcome_is_not_what_the_account_says":
            outcome in ((CANDIDATES if pairs else NONE_FOUND,) if complete
                        else (INCOMPLETE, DEFERRED)),
        "deferred_and_nowhere_to_go_on":
            outcome != DEFERRED or bool(resumed) or any(p["status"] == "overflow" for p in passes),
        "a_continuation_of_what_is_not_left":
            all(p["status"] == "partial" and p["continuation_ref"] == run["task_ref"]
                for p in resumed),
        "a_row_contradicts_itself": all(map(_coherent, passes)),
        "the_pairs_of_a_pass_are_not_those_of_its_account":
            all(_gives(name, pairs, passes) for name in declared),
        "recall_is_claimed":
            run["true_link_recall_claim"] is None,
    }  # fmt: skip
    return tuple(name for name, holds in wanted.items() if not holds)


def _coherent(row: Mapping[str, Any]) -> bool:
    """Whether the numbers of a row can be true together, and with its status."""
    left, made, again = (row["unsearched_pair_count"], row["generated_pairs"],
                         row["duplicate_pairs"])  # fmt: skip
    return (
        (left == 0 if row["status"] == "complete" else True)
        and not (left == 0 and row["status"] in ("overflow", "blocked", "unavailable"))
        and (again < made or again == made == 0)  # the first of them is no duplicate
        and row["missing_feature_records"] <= row["eligible_records"]
    )


def _gives(
    name: str, pairs: Sequence[Mapping[str, Any]], passes: Sequence[Mapping[str, Any]]
) -> bool:
    """Whether as many pairs name the pass as its rows can have given: each partition has its own
    only once, and two of them may have the same."""
    named = sum(name in pair["generating_pass_ids"] for pair in pairs)
    own = [p["generated_pairs"] - p["duplicate_pairs"] for p in passes if p["pass_id"] == name]
    return bool(max(own) <= named <= sum(own))


def require_run(run: Mapping[str, Any]) -> None:
    problems = run_problems(run)
    if problems:
        raise CommitRefusal("candidate_run_inconsistent", "unavailable", ", ".join(problems))


__all__ = [
    "CANDIDATES",
    "DEFERRED",
    "INCOMPLETE",
    "NONE_FOUND",
    "Account",
    "Block",
    "Input",
    "Pair",
    "candidate",
    "candidate_run",
    "joined",
    "outcome_of",
    "pair_id",
    "require_run",
    "run_problems",
]
