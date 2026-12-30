"""The cost evidence cited beside an arm's quality: checked references, never a computed cost.

``engine.economics`` stays the one arithmetic owner: each document the ``ArmCosts`` owner answers
must be an actual ``CostReadout`` that passes every accounting rule there, match its exact ref and
rest on the charter's one budget root. As that owner's own reads do (D-EVAL03-2), a claimed complete
whole or correct-useful count is withheld (503): nothing verifies either yet. No owner is a named
absence (``cost_unavailable``), an owner that fails or answers outside its contract is 503. A
readout two arms both cite is not either arm's own cost and is named so.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.economics import EconomicsRefusal, decode_cost_readout, stated_decimals
from engine.evaluation_design import digest_of
from engine.evaluation_runs import RunRefusal, RunState, answered, ref_key

from .records import ArmCosts
from .vocabulary import COST_KIND, E201

_UNKNOWN: Final = "arm_cost_authority_unknown"
_INCONSISTENT: Final = "cost_readout_inconsistent"
_REF_MEMBERS: Final = frozenset({"schema_uri", "kind", "id", "version", "digest"})


@dataclass(frozen=True, slots=True)
class ArmCost:
    """One arm's cited cost readouts and what they leave unknown (``known``: at least one actual
    readout of this arm alone)."""

    refs: tuple[Mapping[str, Any], ...]
    omissions: tuple[str, ...]
    known: bool


def arm_costs(
    owner: ArmCosts | None, realm: str, run: RunState, root_id: str
) -> tuple[ArmCost, ...]:
    """The cost evidence of every arm of ``run``, in arm order (module docstring)."""
    arms = [outcome.arm_ref for outcome in run.outcomes]
    if owner is None:
        return tuple(ArmCost((), (f"cost_unavailable:{arm['id']}",), False) for arm in arms)
    source = owner
    answers: list[list[tuple[Mapping[str, Any], Mapping[str, Any]]]] = []
    for arm in arms:
        found = answered(
            lambda arm=arm: source.readouts(realm, run.tenant_id, run.request.ref, arm),  # type: ignore[misc]
            _UNKNOWN,
        )
        answers.append([_checked(pair, root_id) for pair in _pairs(found)])
    cited = Counter(ref_key(ref) for pairs in answers for ref, _ in pairs)
    out = []
    for arm, pairs in zip(arms, answers, strict=True):
        named = []
        if not pairs:
            named.append(f"cost_unavailable:{arm['id']}")
        shared = any(cited[ref_key(ref)] > 1 for ref, _ in pairs)
        if shared:
            named.append(f"cost_not_separate:{arm['id']}")
        if any(not document["whole_cost_known"] for _, document in pairs):
            named.append(f"whole_cost_unknown:{arm['id']}")
        refs = tuple(ref for ref, _ in pairs)
        out.append(ArmCost(refs, tuple(named), bool(pairs) and not shared))
    return tuple(out)


def _pairs(found: object) -> Sequence[Any]:
    if found is None or not isinstance(found, list | tuple):
        raise RunRefusal("unavailable", _UNKNOWN)
    return found


def _checked(pair: Any, root_id: str) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """One answered pair, or 503: withheld, never repaired."""
    if not isinstance(pair, tuple) or len(pair) != 2:
        raise RunRefusal("unavailable", _INCONSISTENT)
    ref, raw = pair
    if not isinstance(ref, dict) or ref.keys() != _REF_MEMBERS:
        raise RunRefusal("unavailable", _INCONSISTENT)
    try:
        document = decode_cost_readout(stated_decimals(raw))
        digest = digest_of(COST_KIND, str(ref["id"]), str(ref["version"]), document)
    except (EconomicsRefusal, ValueError, TypeError):
        raise RunRefusal("unavailable", _INCONSISTENT) from None
    exact = (ref["schema_uri"], ref["kind"], ref["digest"]) == (E201, COST_KIND, digest)
    if not exact or document["basis"] != "actual":
        raise RunRefusal("unavailable", _INCONSISTENT)
    if not document["root_refs"] or any(r["id"] != root_id for r in document["root_refs"]):
        raise RunRefusal("unavailable", "cost_readout_of_another_root")
    if document["whole_cost_known"]:
        raise RunRefusal("unavailable", "whole_cost_unverified")
    if document["correct_useful_count"] is not None:
        raise RunRefusal("unavailable", "denominator_unverified")
    return dict(ref), document
