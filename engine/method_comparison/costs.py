"""The cost evidence cited beside an arm's quality: checked references, never a computed cost.

``engine.economics`` stays the one arithmetic owner: each document the ``ArmCosts`` owner answers
must be an actual ``CostReadout`` that passes every accounting rule there, match its exact ref and
rest on the charter's one budget root. As that owner's own reads do (D-EVAL03-2), a claimed complete
whole or correct-useful count is withheld (503): nothing verifies either yet. No owner is a named
absence (``cost_unavailable``), an owner that fails or answers outside its contract is 503.

A cost is known by its known subtotals, economics' own sums: a readout with no line, or with
unknown amounts only, is an unknown cost (``cost_amount_unknown``). One charge (its receipt,
attempt or effect, ``charges_of``) is one cost whatever readout names it: cited by two arms it is
neither arm's own (``cost_not_separate``), as no owner says whose it is, and cited by two readouts
of one arm it is named (``cost_repeated``), never added.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.economics import (
    EconomicsRefusal,
    charges_of,
    decode_cost_readout,
    require_ref,
    stated_decimals,
)
from engine.evaluation_design import digest_of
from engine.evaluation_runs import RunRefusal, RunState, answered, ref_key

from .records import ArmCosts
from .vocabulary import COST_KIND, E201

_UNKNOWN: Final = "arm_cost_authority_unknown"
_INCONSISTENT: Final = "cost_readout_inconsistent"
_REF_MEMBERS: Final = frozenset({"schema_uri", "kind", "id", "version", "digest"})


@dataclass(frozen=True, slots=True)
class ArmCost:
    """One arm's cited cost readouts and what they leave unknown. ``known``: at least one known
    amount, and every charge this arm's alone. ``whole``: known, and every readout a complete
    whole, which nothing verifies yet, so it is never true here (D-EVAL03-2)."""

    refs: tuple[Mapping[str, Any], ...]
    omissions: tuple[str, ...]
    known: bool
    whole: bool = False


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
    charged = [[_charges(ref, document) for ref, document in pairs] for pairs in answers]
    out = []
    for index, (arm, pairs) in enumerate(zip(arms, answers, strict=True)):
        named = []
        own = charged[index]
        others = frozenset[tuple[str, ...]]().union(
            *(c for n, held in enumerate(charged) if n != index for c in held)
        )
        amounts = any(document["known_subtotals"] for _, document in pairs)
        shared = any(charges & others for charges in own)
        whole = bool(pairs) and all(document["whole_cost_known"] for _, document in pairs)
        if not pairs:
            named.append(f"cost_unavailable:{arm['id']}")
        elif not amounts:
            named.append(f"cost_amount_unknown:{arm['id']}")
        if shared:
            named.append(f"cost_not_separate:{arm['id']}")
        # Several attempts of one effect are several costs; a receipt or attempt is one.
        counted = [c for charges in own for c in charges if c[0] != "effect_key"]
        if len(set(counted)) < len(counted):
            named.append(f"cost_repeated:{arm['id']}")
        if pairs and not whole:
            named.append(f"whole_cost_unknown:{arm['id']}")
        known = amounts and not shared
        refs = tuple(ref for ref, _ in pairs)
        out.append(ArmCost(refs, tuple(named), known, known and whole))
    return tuple(out)


def _charges(ref: Mapping[str, Any], document: Mapping[str, Any]) -> frozenset[tuple[str, ...]]:
    """What a readout charges, itself included: the same readout cited twice is one cost."""
    return charges_of(document) | {("readout", *ref_key(ref))}


def _pairs(found: object) -> Sequence[Any]:
    if found is None or not isinstance(found, list | tuple):
        raise RunRefusal("unavailable", _UNKNOWN)
    return found


def _checked(pair: Any, root_id: str) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """One answered pair, or 503: withheld, never repaired."""
    if not isinstance(pair, tuple) or len(pair) != 2:
        raise RunRefusal("unavailable", _INCONSISTENT)
    ref, raw = pair
    try:
        ref = require_ref(ref, "cost")
        if ref.keys() != _REF_MEMBERS:
            raise RunRefusal("unavailable", _INCONSISTENT)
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
