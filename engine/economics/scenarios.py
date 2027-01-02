"""Scenario arithmetic and the one in-process scenario book.

``scenario_readout`` is the F201 ``scenario_formula``: for each rate, its one joined volume times
its cash and human time per unit (times the scenario's retry multiplier for work a retry repeats,
never for ``storage``); an unknown volume or price keeps that line's cash unknown and its stage
unpriced. Currencies are never added: one subtotal per currency. Founder valuation is never cash
(``ScenarioFigures.founder_value``). The readout lists the categories no ``EconomicScenario`` can
price (``SCENARIO_UNPRICED``), so ``whole_cost_known`` is always false, and its correct-useful
count and cost per result are null: a scenario has no measured outcome. Every line names the one
branch it prices (``scenario_ref``) and no line carries a receipt.

Alternatives are never added. ``branch_table`` sets branch readouts side by side, one row per exact
branch, and has no total; ``scoped_table_view`` adds a separately named assumed fixed component to
one branch's semantic subtotal as a labelled view (the F201 table's 158/230/950), never into a
stage line, and keeps the whole-program total null.

``ScenarioBook`` records versions per realm and tenant (D-EVAL03-1: in process). A new scenario
names no previous version; a revision names the exact current head (``expected_previous``, 412
``stale`` otherwise, 409 ``conflict`` for a repeated version or a renamed branch). Each branch is
separately named: a second scenario with an existing name is 409 ``scenario_name_taken``. A
revision never rewrites an earlier version or its readout. Identities are opaque (derived from the
command, never from the name) and each version's digest is ``logical-artifact/1`` over its exact
body. Scenario computation authorizes no spending: no budget, limit or reservation is read or
written here. See ADR-250.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from threading import Lock
from typing import Any, cast

from engine.codec import JsonValue, encode, owner_digest

from .documents import (
    EconomicsRefusal,
    Number,
    decimal_of,
    decode_economic_scenario,
    exact_decimal,
    exact_value,
    line_ids,
    readout_problems,
    ref,
)
from .vocabulary import (
    ALL_OTHER_STAGES,
    E201,
    NOT_RETRIED_STAGES,
    READOUT_KIND,
    SCENARIO_KIND,
    SCENARIO_UNPRICED,
    STAGES,
)


def wire_time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class ScenarioFigures:
    """What a scenario implies besides its readout: per-currency semantic subtotals, assumed human
    seconds (``None``: unknown), the stipulated incident hours and the separate founder valuation.
    A null founder value always names its reason (``founder_value_reason``):
    ``founder_value_unstated`` (no value per hour), ``human_seconds_unknown`` or
    ``non_terminating_decimal`` (the exact value, such as 1000 s at 50 per hour, has no finite
    decimal; ADR-251 §1)."""

    subtotals: Mapping[str, Decimal]
    human_seconds: Decimal | None
    incident_hours: Number | None
    founder_value: Decimal | None
    founder_value_currency: str | None
    founder_value_reason: str | None = None


def _unpriced(body: Mapping[str, Any], unknown_stages: list[str]) -> list[str]:
    priced = {rate["stage"] for rate in body["rates"]} - set(unknown_stages)
    kept = [
        category
        for category in SCENARIO_UNPRICED
        if category not in priced and not (category == ALL_OTHER_STAGES and priced >= set(STAGES))
    ]
    return kept + [stage for stage in unknown_stages if stage not in kept]


def scenario_readout(
    body: Mapping[str, Any],
    scenario_ref: Mapping[str, str],
    *,
    period_start: datetime,
    allocation_policy_ref: Mapping[str, str],
) -> tuple[dict[str, Any], ScenarioFigures]:
    """The scenario ``CostReadout`` of one decoded branch and its other figures (module
    docstring). ``body`` must be a decoded ``EconomicScenario``."""
    volumes = {volume["dimension"]: volume["amount"] for volume in body["volumes"]}
    multiplier = Fraction(body["retry_multiplier"])
    lines: list[dict[str, Any]] = []
    sums: dict[str, Fraction] = {}
    unknown_stages: list[str] = []
    human: Fraction | None = Fraction(0)
    for line_id, rate in zip(line_ids(body), body["rates"], strict=True):
        amount = volumes[rate["denominator_dimension"]]
        factor = Fraction(1) if rate["stage"] in NOT_RETRIED_STAGES else multiplier
        cash = seconds = None
        if amount is not None and rate["cash_per_unit"] is not None:
            cash = Fraction(amount) * Fraction(rate["cash_per_unit"]) * factor
        if amount is not None and rate["human_seconds_per_unit"] is not None:
            seconds = Fraction(amount) * Fraction(rate["human_seconds_per_unit"]) * factor
        if seconds is None:
            human = None
        elif human is not None:
            human += seconds
        if cash is None:
            unknown_stages.append(rate["stage"])
        else:
            sums[rate["currency"]] = sums.get(rate["currency"], Fraction(0)) + cash
        lines.append(
            {
                "line_id": line_id,
                "effect_key": None,
                "attempt_id": None,
                "scenario_ref": dict(scenario_ref),
                "stage": rate["stage"],
                "cash": None if cash is None else decimal_of(cash),
                "currency": rate["currency"],
                "active_seconds": None if seconds is None else decimal_of(seconds),
                "wait_seconds": None,
                "basis": "unknown" if cash is None else "scenario",
                "receipt_ref": None,
            }
        )
    document = {
        "basis": "scenario",
        "period_start": wire_time(period_start),
        "period_end": wire_time(period_start + timedelta(days=body["period_days"])),
        "root_refs": [dict(scenario_ref)],
        "lines": lines,
        "known_subtotals": [{"currency": c, "amount": decimal_of(sums[c])} for c in sorted(sums)],
        "unpriced_categories": _unpriced(body, unknown_stages),
        "whole_cost_known": False,
        "correct_useful_count": None,
        "cost_per_correct_useful": None,
        "allocation_policy_ref": dict(allocation_policy_ref),
    }
    readout_problems(document)
    value = body["founder_value_per_hour"]
    founder, reason = None, None
    if value is None:
        reason = "founder_value_unstated"
    elif human is None:
        reason = "human_seconds_unknown"
    else:
        founder = exact_decimal(human / 3600 * Fraction(value))
        reason = "non_terminating_decimal" if founder is None else None
    figures = ScenarioFigures(
        {c: decimal_of(sums[c]) for c in sorted(sums)},
        None if human is None else decimal_of(human),
        body["incident_hours"],
        founder,
        body["founder_value_currency"],
        reason,
    )
    return document, figures


@dataclass(frozen=True, slots=True)
class BranchRow:
    """One branch of a side-by-side table: its exact identity and its own subtotals."""

    scenario_ref: Mapping[str, str]
    subtotals: Mapping[str, Number]
    whole_cost_known: bool


def branch_table(readouts: Sequence[Mapping[str, Any]]) -> tuple[BranchRow, ...]:
    """Alternative branches side by side, one row each, never a total (module docstring).

    Each readout must price exactly one branch; a repeated branch is refused
    (``branch_repeated``), as is a readout of none (``branch_unnamed``)."""
    rows, seen = [], []
    for index, readout in enumerate(readouts):
        refs = {
            tuple((name, line["scenario_ref"][name]) for name in sorted(line["scenario_ref"]))
            for line in readout["lines"]
            if line["scenario_ref"] is not None
        }
        if len(refs) != 1:
            raise EconomicsRefusal("invalid", "branch_unnamed", f"/{index}")
        (key,) = refs
        if key in seen:
            raise EconomicsRefusal("invalid", "branch_repeated", f"/{index}")
        seen.append(key)
        subtotals = {s["currency"]: s["amount"] for s in readout["known_subtotals"]}
        rows.append(BranchRow(dict(key), subtotals, readout["whole_cost_known"]))
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class ScopedTableView:
    """One branch's semantic subtotal plus a separately named assumed fixed component: a labelled
    view, never a stage line. The whole-program total stays unknown (``None``)."""

    scenario_ref: Mapping[str, str]
    currency: str
    semantic_subtotal: Decimal
    fixed_component_name: str
    fixed_component: Decimal
    scoped_subtotal: Decimal
    whole_program_cash: None = None


def scoped_table_view(
    readout: Mapping[str, Any], *, fixed_name: str, fixed_amount: Number, currency: str
) -> ScopedTableView:
    """The labelled scoped subtotal of one branch readout (module docstring). The fixed amount
    is the caller's assumed figure, recorded under its own name; nothing defaults it."""
    (row,) = branch_table([readout])
    if currency not in row.subtotals:
        raise EconomicsRefusal("invalid", "currency_not_in_branch")
    semantic = exact_value(row.subtotals[currency], "subtotal")
    fixed = exact_value(fixed_amount, "fixed_component")
    return ScopedTableView(
        row.scenario_ref, currency, decimal_of(semantic), fixed_name, decimal_of(fixed),
        decimal_of(semantic + fixed),
    )  # fmt: skip


def scenario_digest(identifier: str, version: str, body: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of one recorded scenario version."""
    record = {
        "artifact": {"kind": SCENARIO_KIND, "id": identifier, "version": version},
        "schema_uri": E201,
        "document": cast(JsonValue, dict(body)),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def _opaque(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256(encode(cast(JsonValue, ["economics", prefix, *parts]))).hexdigest()
    return f"{prefix}-{digest[:24]}"


@dataclass(frozen=True, slots=True)
class ScenarioVersion:
    """One recorded scenario version, its readout and who recorded it when."""

    ref: Mapping[str, str]
    body: Mapping[str, Any]
    readout_ref: Mapping[str, str]
    readout: Mapping[str, Any]
    figures: ScenarioFigures
    actor: str
    command_id: str
    recorded_at: datetime


@dataclass(slots=True)
class ScenarioState:
    """A scenario's versions in recording order; the last is its head."""

    scenario_id: str
    versions: list[ScenarioVersion] = field(default_factory=list)

    @property
    def head(self) -> ScenarioVersion:
        return self.versions[-1]

    def version(self, version: str) -> ScenarioVersion | None:
        return next((v for v in self.versions if v.ref["version"] == version), None)


class ScenarioBook:
    """The one in-process scenario book (module docstring)."""

    def __init__(self, allocation_policy_ref: Mapping[str, str]) -> None:
        # The exact allocation policy every scenario readout names (the mount's; nothing
        # defaults one, D-OPS02-13).
        self.allocation_policy_ref = dict(allocation_policy_ref)
        self._lock = Lock()
        self._scenarios: dict[tuple[str, str], dict[str, ScenarioState]] = {}
        self._readouts: dict[tuple[str, str], dict[str, ScenarioVersion]] = {}
        self._commands: dict[tuple[str, str, str], ScenarioVersion] = {}

    def propose(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        admit: Callable[[Mapping[str, Any]], None] | None = None,
    ) -> ScenarioVersion:
        """Record one complete ``EconomicScenario`` version (module docstring). ``admit`` (the
        mount's) sees the computed readout before anything is stored and may refuse it, so a
        readout that could never be served is never recorded (ADR-251 §1)."""
        if now.utcoffset() is None:
            raise EconomicsRefusal("invalid", "instant_naive")
        body = decode_economic_scenario(raw, "")
        key = (realm, tenant_id)
        with self._lock:
            if (realm, tenant_id, command_id) in self._commands:
                raise EconomicsRefusal("conflict", "command_reused")
            scenarios = self._scenarios.setdefault(key, {})
            previous = body["expected_previous"]
            if previous is None:
                if any(s.head.body["name"] == body["name"] for s in scenarios.values()):
                    raise EconomicsRefusal("conflict", "scenario_name_taken", "/name")
                state = ScenarioState(_opaque("scenario", realm, tenant_id, command_id))
            else:
                found = scenarios.get(previous.get("id", ""))
                if found is None:
                    raise EconomicsRefusal("absent", "scenario_absent", "/expected_previous")
                if dict(found.head.ref) != previous:
                    raise EconomicsRefusal("stale", "stale_version", "/expected_previous")
                if found.version(body["version"]) is not None:
                    raise EconomicsRefusal("conflict", "version_repeated", "/version")
                if body["name"] != found.head.body["name"]:
                    raise EconomicsRefusal("conflict", "scenario_renamed", "/name")
                state = found
            identifier = state.scenario_id
            digest = scenario_digest(identifier, body["version"], body)
            scenario_ref = ref(SCENARIO_KIND, identifier, body["version"], digest)
            document, figures = scenario_readout(
                body,
                scenario_ref,
                period_start=now,
                allocation_policy_ref=self.allocation_policy_ref,
            )
            if admit is not None:
                admit(document)
            readout_id = _opaque("cost-readout", identifier, body["version"], digest)
            readout_ref = {"schema_uri": E201, "kind": READOUT_KIND, "id": readout_id}
            version = ScenarioVersion(
                scenario_ref, body, readout_ref, document, figures, actor, command_id, now
            )
            state.versions.append(version)
            scenarios[identifier] = state
            self._readouts.setdefault(key, {})[readout_id] = version
            self._commands[realm, tenant_id, command_id] = version
            return copy.deepcopy(version)

    def scenario(self, realm: str, scenario_id: str, *, tenant_id: str) -> ScenarioState | None:
        with self._lock:
            found = self._scenarios.get((realm, tenant_id), {}).get(scenario_id)
            return None if found is None else copy.deepcopy(found)

    def scenarios(self, realm: str, *, tenant_id: str) -> tuple[ScenarioState, ...]:
        with self._lock:
            return tuple(copy.deepcopy(list(self._scenarios.get((realm, tenant_id), {}).values())))

    def readout(self, realm: str, readout_id: str, *, tenant_id: str) -> ScenarioVersion | None:
        with self._lock:
            return copy.deepcopy(self._readouts.get((realm, tenant_id), {}).get(readout_id))
