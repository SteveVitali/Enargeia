"""The one arithmetic owner of all-in accounting, scenario branches and lifecycle/reuse decisions.

Layer ``economics -> codec`` (in process, D-EVAL03-1). Modules:

* ``documents``: the closed E201 ``EconomicScenario`` and ``CostReadout`` decoders and their owner
  rules (one rate per stage and volume, never two branches in one readout, no receipt on a
  scenario line, subtotals per currency, null whole cost and per-useful cost when unknown);
* ``scenarios``: scenario arithmetic (``scenario_readout``), side-by-side branches that never add
  (``branch_table``), the labelled fixed-overhead view (``scoped_table_view``) and the one
  ``ScenarioBook`` (versions under ``expected_previous``, opaque identities);
* ``accounting``: actual all-in arithmetic: attempts and effects kept apart, model cost at
  effective-dated prices with disjoint cached input, payments once with allocation views that
  never add, paid-month cash, explicit dated conversions, physical-person hours counted once,
  separate noncash valuation, whole cost and cost per independently verified useful result;
* ``growth``: wrong-assertion sensitivities, expected propagation exposure, measured harm, the
  illustrative peak week (never a p95) and the adopted-cap growth gate;
* ``lifecycle``: shared-versus-specialized method decisions, first/second/third reuse orders by
  platform family and by domain, reuse claims and deltas, expansion increments.

The engine's actual spend record stays ``engine.execution`` (``RootLedger``, ``Usage``): this
package reads figures, never reserves, charges or authorizes spending. Nothing defaults a price,
rate, conversion, cost, hour, valuation, budget, growth rate, scenario value or cap; an unknown is
never zero; and no arithmetic rounds (``Fraction`` throughout, ADR-251). See ADR-250, ADR-251.
"""

from .accounting import (
    AttemptCost,
    AttemptTotals,
    CashEntry,
    CashReport,
    ConversionPolicy,
    Converted,
    ModelCost,
    ModelPrice,
    ModelUsage,
    Money,
    PerUseful,
    UsefulDenominator,
    Valuation,
    WholeCost,
    WorkHours,
    WorkInterval,
    attempt_totals,
    cash_report,
    convert_subtotals,
    cost_per_correct_useful,
    model_cost,
    noncash_valuation,
    whole_cost,
    work_hours,
)
from .documents import (
    EconomicsRefusal,
    decode_cost_readout,
    decode_economic_scenario,
    exact_decimal,
    exact_number,
    exact_value,
    readout_problems,
    require_ref,
    scenario_problems,
)
from .growth import (
    BURDENS,
    SENSITIVITY,
    BurdenFigure,
    GrowthCaps,
    PeakWeek,
    Readiness,
    Sensitivity,
    expected_dependency_exposure,
    growth_readiness,
    illustrative_peak_week,
    measured_harm,
    sensitivities,
    wrong_assertion_sensitivity,
)
from .lifecycle import (
    EXPANSION_DECISIONS,
    EXPANSION_FIELDS,
    Alternative,
    ExpansionIncrement,
    Figure,
    MethodDecision,
    ReuseClaim,
    ReuseOrder,
    ReuseStep,
    expansion_increment,
    method_decision,
    reuse_claim,
    reuse_delta,
    reuse_orders,
)
from .scenarios import (
    BranchRow,
    ScenarioBook,
    ScenarioFigures,
    ScenarioState,
    ScenarioVersion,
    ScopedTableView,
    branch_table,
    scenario_digest,
    scenario_readout,
    scoped_table_view,
)
from .vocabulary import (
    LIFECYCLE_DIMENSIONS,
    READOUT_KIND,
    RUNTIME_DIMENSIONS,
    SCENARIO_KIND,
    SCENARIO_UNPRICED,
    STAGES,
)

__all__ = [
    "BURDENS",
    "EXPANSION_DECISIONS",
    "EXPANSION_FIELDS",
    "LIFECYCLE_DIMENSIONS",
    "READOUT_KIND",
    "RUNTIME_DIMENSIONS",
    "SCENARIO_KIND",
    "SCENARIO_UNPRICED",
    "SENSITIVITY",
    "STAGES",
    "Alternative",
    "AttemptCost",
    "AttemptTotals",
    "BranchRow",
    "BurdenFigure",
    "CashEntry",
    "CashReport",
    "ConversionPolicy",
    "Converted",
    "EconomicsRefusal",
    "ExpansionIncrement",
    "Figure",
    "GrowthCaps",
    "MethodDecision",
    "ModelCost",
    "ModelPrice",
    "ModelUsage",
    "Money",
    "PeakWeek",
    "PerUseful",
    "Readiness",
    "ReuseClaim",
    "ReuseOrder",
    "ReuseStep",
    "ScenarioBook",
    "ScenarioFigures",
    "ScenarioState",
    "ScenarioVersion",
    "ScopedTableView",
    "Sensitivity",
    "UsefulDenominator",
    "Valuation",
    "WholeCost",
    "WorkHours",
    "WorkInterval",
    "attempt_totals",
    "branch_table",
    "cash_report",
    "convert_subtotals",
    "cost_per_correct_useful",
    "decode_cost_readout",
    "decode_economic_scenario",
    "exact_decimal",
    "exact_number",
    "exact_value",
    "expansion_increment",
    "expected_dependency_exposure",
    "growth_readiness",
    "illustrative_peak_week",
    "measured_harm",
    "method_decision",
    "model_cost",
    "noncash_valuation",
    "readout_problems",
    "require_ref",
    "reuse_claim",
    "reuse_delta",
    "reuse_orders",
    "scenario_digest",
    "scenario_problems",
    "scenario_readout",
    "scoped_table_view",
    "sensitivities",
    "whole_cost",
    "work_hours",
    "wrong_assertion_sensitivity",
]
