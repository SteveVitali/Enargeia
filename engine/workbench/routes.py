"""Static HTML form/GET bindings are distinct from the additive JSON wire operations."""

from dataclasses import dataclass

from engine.security import RequestClass, Route, RouteTable, is_path_segment

MODULES = {
    "catalog": "Catalog & acquisition",
    "meaning": "Meaning & models",
    "knowledge": "Knowledge explorer & resolution",
    "evaluation": "Evaluation & autonomy",
    "operations": "Operations & recovery",
    "access": "Access & obligations",
}
ACCOUNT = {
    "/signup": ("requestSignup",),
    "/verify": ("verifyMailbox",),
    "/signin": ("createSession",),
    "/recover": ("requestRecovery", "completeRecovery"),
    "/workbench/reauth": ("reauthenticate",),
    "/workbench/logout": ("endSession",),
}


# The command protocol's routes: (route pattern, method, E201 operation).
COMMAND_ROUTES = (
    ("/v1/engine/command-preconditions", "POST", "e201_precondition_read"),
    ("/v1/engine/operations/lookup", "POST", "e201_ops_2"),
    ("/v1/engine/operations/{id}", "GET", "e201_ops_1"),
    ("/v1/engine/authoring-artifacts", "POST", "e201_authoring_create"),
    ("/v1/engine/authoring-artifacts/{id}", "GET", "e201_authoring_read"),
)


# The ARCH-C15 recovery and ARCH-C16 barrier routes: (route pattern, method, E201 operation).
OPERATION_ROUTES = (
    ("/v1/engine/recovery", "GET", "arch_c15_1"),
    # Before ``{id}``: a literal segment is matched first.
    ("/v1/engine/recovery/rehearsals", "POST", "arch_c15_6"),
    ("/v1/engine/recovery/{id}", "GET", "arch_c15_2"),
    ("/v1/engine/recovery/{id}/history", "GET", "arch_c15_3"),
    ("/v1/engine/recovery/{id}/validate", "POST", "arch_c15_4"),
    ("/v1/engine/recovery/{id}/cutover", "POST", "arch_c15_5"),
    ("/v1/engine/barriers", "GET", "arch_c16_1"),
    ("/v1/engine/barriers/{id}", "GET", "arch_c16_2"),
    ("/v1/engine/barriers/{id}/history", "GET", "arch_c16_3"),
    ("/v1/engine/barriers/{id}/impact", "POST", "arch_c16_4"),
    ("/v1/engine/barrier-actions", "POST", "arch_c16_5"),
)


# The job, original-root budget, capacity and work routes (ARCH-C11, ARCH-C12, C201-UI10,
# C201-UI16): (route pattern, method, E201 operation). Every one is mounted. An operation whose
# producer is not connected (rate state, rate policies, decision evidence, reconcilers) answers a
# typed 503 or an unknown frame from its owner or the shared protocol; pause, resume and circuit
# actions are refused (no transition is declared), and work assignment is the owner's (ADR-125).
JOB_ROUTES = (
    ("/v1/engine/jobs", "GET", "arch_c11_1"),
    ("/v1/engine/jobs/{id}", "GET", "arch_c11_2"),
    ("/v1/engine/jobs/{id}/history", "GET", "arch_c11_3"),
    ("/v1/engine/jobs/{id}/pause", "POST", "arch_c11_4"),
    ("/v1/engine/jobs/{id}/resume", "POST", "arch_c11_5"),
    ("/v1/engine/jobs/{id}/cancel", "POST", "arch_c11_6"),
    ("/v1/engine/jobs/{id}/retry", "POST", "arch_c11_7"),
    ("/v1/engine/jobs/{id}/reconcile", "POST", "arch_c11_8"),
    ("/v1/engine/jobs/{id}/attempts", "GET", "arch_c11_9"),
    ("/v1/engine/jobs/{id}/effects", "GET", "arch_c11_10"),
    ("/v1/engine/budgets", "GET", "arch_c12_1"),
    ("/v1/engine/budgets/{id}", "GET", "arch_c12_2"),
    ("/v1/engine/budgets/{id}/history", "GET", "arch_c12_3"),
    ("/v1/engine/budgets/{id}/ledger", "GET", "arch_c12_4"),
    ("/v1/engine/budget-decisions", "POST", "arch_c12_5"),
    ("/v1/engine/origins/{id}/rate-state", "GET", "c201_ui10_1"),
    ("/v1/engine/stage-capacity", "GET", "c201_ui10_2"),
    ("/v1/engine/rate-policy-proposals", "POST", "c201_ui10_3"),
    ("/v1/engine/circuit-actions", "POST", "c201_ui10_4"),
    ("/v1/engine/budget-roots", "GET", "c201_ui16_1"),
    ("/v1/engine/budget-roots/{id}", "GET", "c201_ui16_2"),
    ("/v1/engine/budget-roots/{id}/history", "GET", "c201_ui16_3"),
    ("/v1/engine/cost-readouts", "GET", "c201_ui16_4"),
    ("/v1/engine/work-items", "GET", "c201_ui16_5"),
    ("/v1/engine/budget-revisions", "POST", "c201_ui16_6"),
    ("/v1/engine/work-assignments", "POST", "c201_ui16_7"),
)


# The ONT-REG module registry routes: (route pattern, method, E201 operation).
ONTOLOGY_ROUTES = (
    ("/v1/engine/ontology/modules", "GET", "ont_reg_1"),
    ("/v1/engine/ontology/modules", "POST", "ont_reg_4"),
    ("/v1/engine/ontology/modules/{id}", "GET", "ont_reg_2"),
    ("/v1/engine/ontology/modules/{id}/history", "GET", "ont_reg_3"),
    ("/v1/engine/ontology/modules/{id}/revisions", "POST", "ont_reg_5"),
    ("/v1/engine/ontology/modules/{id}/review", "POST", "ont_reg_6"),
    ("/v1/engine/ontology/modules/{id}/activate", "POST", "ont_reg_7"),
    ("/v1/engine/ontology/modules/{id}/suspend", "POST", "ont_reg_8"),
    ("/v1/engine/ontology/modules/{id}/retire", "POST", "ont_reg_9"),
)

# The C201-UI17 suppression and recovery routes over the F6 authority: (route pattern, method,
# E201 operation). Three collection commands and the recovery-runs read (ADR-130).
CONTAINMENT_ROUTES = (
    ("/v1/engine/lineage-impact", "POST", "c201_ui17_1"),
    ("/v1/engine/recovery-runs", "GET", "c201_ui17_2"),
    ("/v1/engine/containment-commands", "POST", "c201_ui17_3"),
    ("/v1/engine/recovery-plans", "POST", "c201_ui17_4"),
)

# The C201-UI01 catalog inventory and C201-UI04 source group routes: (route pattern, method,
# E201 operation). Six reads and seven commands over one source catalog (ADR-137).
SOURCE_CATALOG_ROUTES = (
    ("/v1/engine/catalog/objects", "GET", "c201_ui01_1"),
    ("/v1/engine/catalog/objects", "POST", "c201_ui01_4"),
    ("/v1/engine/catalog/objects/{id}", "GET", "c201_ui01_2"),
    ("/v1/engine/catalog/objects/{id}/history", "GET", "c201_ui01_3"),
    ("/v1/engine/catalog/objects/{id}/revisions", "POST", "c201_ui01_5"),
    ("/v1/engine/catalog/objects/{id}/retire", "POST", "c201_ui01_6"),
    ("/v1/engine/source-groups", "GET", "c201_ui04_1"),
    ("/v1/engine/source-groups", "POST", "c201_ui04_4"),
    ("/v1/engine/source-groups/{id}", "GET", "c201_ui04_2"),
    ("/v1/engine/source-groups/{id}/history", "GET", "c201_ui04_3"),
    ("/v1/engine/source-groups/{id}/revisions", "POST", "c201_ui04_5"),
    ("/v1/engine/source-groups/{id}/retire", "POST", "c201_ui04_6"),
    ("/v1/engine/source-groups/{id}/resolve-members", "POST", "c201_ui04_7"),
)

# The C201-UI06 candidate triage and exact per-use admission routes: (route pattern, method, E201
# operation). Three reads and four commands over one admission desk (ADR-140).
ADMISSION_ROUTES = (
    ("/v1/engine/candidates", "GET", "c201_ui06_1"),
    ("/v1/engine/candidates/{id}", "GET", "c201_ui06_2"),
    ("/v1/engine/candidates/{id}/history", "GET", "c201_ui06_3"),
    ("/v1/engine/candidates/{id}/triage", "POST", "c201_ui06_4"),
    ("/v1/engine/use-evaluations", "POST", "c201_ui06_5"),
    ("/v1/engine/admission-proposals", "POST", "c201_ui06_6"),
    ("/v1/engine/activation-commands", "POST", "c201_ui06_7"),
)

# The C201-UI05 discovery campaign and C201-UI07 metadata freshness routes: (route pattern,
# method, E201 operation). Five reads and eight commands over one campaign registry (ADR-142).
DISCOVERY_ROUTES = (
    ("/v1/engine/discovery-campaigns", "GET", "c201_ui05_1"),
    ("/v1/engine/discovery-campaigns", "POST", "c201_ui05_4"),
    ("/v1/engine/discovery-campaigns/{id}", "GET", "c201_ui05_2"),
    ("/v1/engine/discovery-campaigns/{id}/history", "GET", "c201_ui05_3"),
    ("/v1/engine/discovery-campaigns/{id}/revisions", "POST", "c201_ui05_5"),
    ("/v1/engine/discovery-campaigns/{id}/iterations", "POST", "c201_ui05_6"),
    ("/v1/engine/discovery-campaigns/{id}/pause", "POST", "c201_ui05_7"),
    ("/v1/engine/discovery-campaigns/{id}/resume", "POST", "c201_ui05_8"),
    ("/v1/engine/discovery-campaigns/{id}/cancel", "POST", "c201_ui05_9"),
    ("/v1/engine/discovery-campaigns/{id}/frontier", "GET", "c201_ui05_10"),
    ("/v1/engine/seeds", "POST", "c201_ui05_11"),
    ("/v1/engine/catalog/objects/{id}/freshness", "GET", "c201_ui07_1"),
    ("/v1/engine/metadata-checks", "POST", "c201_ui07_2"),
)

# The C201-UI03 native schema, stream contract, connector profile and capability probe routes:
# (route pattern, method, E201 operation). Nine reads and eight commands over one native-contract
# registry (ADR-150).
NATIVE_CONTRACT_ROUTES = (
    ("/v1/engine/stream-contracts", "GET", "c201_ui03_1"),
    ("/v1/engine/stream-contracts", "POST", "c201_ui03_4"),
    ("/v1/engine/stream-contracts/{id}", "GET", "c201_ui03_2"),
    ("/v1/engine/stream-contracts/{id}/history", "GET", "c201_ui03_3"),
    ("/v1/engine/stream-contracts/{id}/revisions", "POST", "c201_ui03_5"),
    ("/v1/engine/stream-contracts/{id}/retire", "POST", "c201_ui03_6"),
    ("/v1/engine/native-schemas", "GET", "c201_ui03_7"),
    ("/v1/engine/native-schemas", "POST", "c201_ui03_10"),
    ("/v1/engine/native-schemas/{id}", "GET", "c201_ui03_8"),
    ("/v1/engine/native-schemas/{id}/history", "GET", "c201_ui03_9"),
    ("/v1/engine/native-schemas/{id}/revisions", "POST", "c201_ui03_11"),
    ("/v1/engine/connector-profiles", "GET", "c201_ui03_12"),
    ("/v1/engine/connector-profiles", "POST", "c201_ui03_15"),
    ("/v1/engine/connector-profiles/{id}", "GET", "c201_ui03_13"),
    ("/v1/engine/connector-profiles/{id}/history", "GET", "c201_ui03_14"),
    ("/v1/engine/connector-profiles/{id}/revisions", "POST", "c201_ui03_16"),
    ("/v1/engine/capability-probes", "POST", "c201_ui03_17"),
)

# The ARCH-C03 commit group reads and the canonical commit command (ADR-163).
COMMIT_ROUTES = (
    ("/v1/engine/commits", "GET", "arch_c03_1"),
    ("/v1/engine/commits", "POST", "e201_canonical_commit"),
    ("/v1/engine/commits/{id}", "GET", "arch_c03_2"),
    ("/v1/engine/commits/{id}/history", "GET", "arch_c03_3"),
    ("/v1/engine/commits/{id}/dependencies", "GET", "arch_c03_4"),
)

# The ARCH-C09 native handle read (ADR-167).
NATIVE_HANDLE_ROUTES = (("/v1/engine/source-records/{id}", "GET", "e201_native_handle_read"),)

# The C201-UI08 refresh schedule, C201-UI09 run and C201-UI11 evidence routes (ADR-152).
ACQUISITION_ROUTES = (
    ("/v1/engine/refresh-schedules", "GET", "c201_ui08_1"),
    ("/v1/engine/refresh-schedules", "POST", "c201_ui08_4"),
    ("/v1/engine/refresh-schedules/{id}", "GET", "c201_ui08_2"),
    ("/v1/engine/refresh-schedules/{id}/history", "GET", "c201_ui08_3"),
    ("/v1/engine/refresh-schedules/{id}/revisions", "POST", "c201_ui08_5"),
    ("/v1/engine/refresh-schedules/{id}/pause", "POST", "c201_ui08_6"),
    ("/v1/engine/refresh-schedules/{id}/resume", "POST", "c201_ui08_7"),
    ("/v1/engine/refresh-schedules/{id}/run-now", "POST", "c201_ui08_8"),
    ("/v1/engine/runs", "GET", "c201_ui09_1"),
    ("/v1/engine/runs/{id}", "GET", "c201_ui09_2"),
    ("/v1/engine/runs/{id}/history", "GET", "c201_ui09_3"),
    ("/v1/engine/runs/{id}/plan", "GET", "c201_ui09_4"),
    ("/v1/engine/runs/{id}/partitions", "GET", "c201_ui09_5"),
    ("/v1/engine/runs/{id}/attempts", "GET", "c201_ui09_6"),
    ("/v1/engine/runs/{id}/checkpoints", "GET", "c201_ui09_7"),
    ("/v1/engine/runs/{id}/cancel", "POST", "c201_ui09_8"),
    ("/v1/engine/runs/{id}/resume", "POST", "c201_ui09_9"),
    ("/v1/engine/runs/{id}/retry", "POST", "c201_ui09_10"),
    ("/v1/engine/evidence", "GET", "c201_ui11_1"),
    ("/v1/engine/evidence/{id}", "GET", "c201_ui11_2"),
    ("/v1/engine/evidence/{id}/history", "GET", "c201_ui11_3"),
    ("/v1/engine/evidence/{id}/availability", "GET", "c201_ui11_4"),
    ("/v1/engine/replay-plans", "POST", "c201_ui11_5"),
    ("/v1/engine/retention-actions", "POST", "c201_ui11_6"),
)

# The C201-UI12 document, page, segment, extraction and locator routes (ADR-158).
EXTRACTION_ROUTES = (
    ("/v1/engine/documents/{id}", "GET", "c201_ui12_1"),
    ("/v1/engine/documents/{id}/pages", "GET", "c201_ui12_2"),
    ("/v1/engine/documents/{id}/segments", "GET", "c201_ui12_3"),
    ("/v1/engine/documents/{id}/extractions", "GET", "c201_ui12_4"),
    ("/v1/engine/extraction-plans", "POST", "c201_ui12_5"),
    ("/v1/engine/extraction-reviews", "POST", "c201_ui12_6"),
    ("/v1/engine/locators/{id}/resolve", "GET", "c201_ui12_7"),
)

# The C201-UI13 coverage, acceptance-decision, proposal and rebaseline routes and the native
# batch inspection (ADR-170).
NATIVE_ACCEPTANCE_ROUTES = (
    ("/v1/engine/coverage", "GET", "c201_ui13_1"),
    ("/v1/engine/coverage/{id}", "GET", "c201_ui13_2"),
    ("/v1/engine/coverage/{id}/history", "GET", "c201_ui13_3"),
    ("/v1/engine/acceptance-decisions", "GET", "c201_ui13_4"),
    ("/v1/engine/acceptance-decisions/{id}", "GET", "c201_ui13_5"),
    ("/v1/engine/acceptance-decisions/{id}/history", "GET", "c201_ui13_6"),
    ("/v1/engine/acceptance-proposals", "POST", "c201_ui13_7"),
    ("/v1/engine/rebaseline-plans", "POST", "c201_ui13_8"),
    ("/v1/engine/native-batches/{id}", "GET", "e201_native_intake_inspect"),
)

# The C201-UI14 semantic input and SEM-C01 evidence-view routes (ADR-175). Literal segments
# (``assemble``) are matched before ``{id}``.
SEMANTIC_INTAKE_ROUTES = (
    ("/v1/engine/semantic-inputs", "GET", "c201_ui14_1"),
    ("/v1/engine/semantic-inputs/{id}", "GET", "c201_ui14_2"),
    ("/v1/engine/semantic-inputs/{id}/history", "GET", "c201_ui14_3"),
    ("/v1/engine/semantic-inputs/{id}/receipts", "GET", "c201_ui14_4"),
    ("/v1/engine/semantic-inputs/{id}/redeliver", "POST", "c201_ui14_5"),
    ("/v1/engine/semantic/evidence-packets", "GET", "sem_c01_1"),
    ("/v1/engine/semantic/evidence-packets/assemble", "POST", "sem_c01_5"),
    ("/v1/engine/semantic/evidence-packets/{id}", "GET", "sem_c01_2"),
    ("/v1/engine/semantic/evidence-packets/{id}/history", "GET", "sem_c01_3"),
    ("/v1/engine/semantic/evidence-packets/{id}/validate", "POST", "sem_c01_6"),
)

# The SEM-C02 source profile and SEM-C03 knowledge package routes (ADR-178).
SEMANTIC_KNOWLEDGE_ROUTES = (
    ("/v1/engine/semantic/source-profiles", "GET", "sem_c02_1"),
    ("/v1/engine/semantic/source-profiles", "POST", "sem_c02_4"),
    ("/v1/engine/semantic/source-profiles/{id}", "GET", "sem_c02_2"),
    ("/v1/engine/semantic/source-profiles/{id}/history", "GET", "sem_c02_3"),
    ("/v1/engine/semantic/source-profiles/{id}/revisions", "POST", "sem_c02_5"),
    ("/v1/engine/semantic/source-profiles/{id}/revise", "POST", "sem_c02_6"),
    ("/v1/engine/semantic/packages", "GET", "sem_c03_1"),
    ("/v1/engine/semantic/packages", "POST", "sem_c03_4"),
    ("/v1/engine/semantic/packages/{id}", "GET", "sem_c03_2"),
    ("/v1/engine/semantic/packages/{id}/history", "GET", "sem_c03_3"),
    ("/v1/engine/semantic/packages/{id}/revisions", "POST", "sem_c03_5"),
    ("/v1/engine/semantic/packages/{id}/revise", "POST", "sem_c03_6"),
    ("/v1/engine/semantic/packages/{id}/retire", "POST", "sem_c03_7"),
    ("/v1/engine/semantic/packages/{id}/retrieve", "POST", "sem_c03_8"),
)

# The SEM-C04 mapping, joinability and SEM-C12 ontology-extension routes (ADR-188).
SEMANTIC_PROPOSALS_ROUTES = (
    ("/v1/engine/semantic/proposals", "GET", "sem_c04_1"),
    ("/v1/engine/semantic/proposals", "POST", "sem_c04_4"),
    ("/v1/engine/semantic/proposals/{id}", "GET", "sem_c04_2"),
    ("/v1/engine/semantic/proposals/{id}/history", "GET", "sem_c04_3"),
    ("/v1/engine/semantic/proposals/{id}/revisions", "POST", "sem_c04_5"),
    ("/v1/engine/semantic/proposals/{id}/revise", "POST", "sem_c04_6"),
    ("/v1/engine/semantic/proposals/{id}/join-diagnostics", "POST", "sem_c04_7"),
    ("/v1/engine/semantic/join-proposals", "POST", "e201_semantic_join_proposals_post"),
    ("/v1/engine/semantic/join-proposals/{id}", "GET", "e201_semantic_join_proposals_get"),
    ("/v1/engine/semantic/joins/{id}", "GET", "e201_semantic_joins_get"),
    ("/v1/engine/semantic/ontology-extension-proposals", "GET", "sem_c12_1"),
    ("/v1/engine/semantic/ontology-extension-proposals", "POST", "sem_c12_4"),
    ("/v1/engine/semantic/ontology-extension-proposals/{id}", "GET", "sem_c12_2"),
    ("/v1/engine/semantic/ontology-extension-proposals/{id}/history", "GET", "sem_c12_3"),
    ("/v1/engine/semantic/ontology-extension-proposals/{id}/revisions", "POST", "sem_c12_5"),
    ("/v1/engine/semantic/ontology-extension-proposals/{id}/decide", "POST", "sem_c12_6"),
)

# The SEM-C05 compiled-program routes: list, item, immutable history and compile (ADR-203).
SEMANTIC_PROGRAMS_ROUTES = (
    ("/v1/engine/semantic/programs", "GET", "sem_c05_1"),
    ("/v1/engine/semantic/programs/{id}", "GET", "sem_c05_2"),
    ("/v1/engine/semantic/programs/{id}/history", "GET", "sem_c05_3"),
    ("/v1/engine/semantic/proposals/{id}/compile", "POST", "sem_c05_6"),
)

# The SEM-C06 task policy, model program, prompt and model routes (ADR-182).
TASK_CONFIGURATION_ROUTES = (
    ("/v1/engine/semantic/task-policies", "GET", "sem_c06_7"),
    ("/v1/engine/semantic/task-policies", "POST", "sem_c06_10"),
    ("/v1/engine/semantic/task-policies/{id}", "GET", "sem_c06_8"),
    ("/v1/engine/semantic/task-policies/{id}/history", "GET", "sem_c06_9"),
    ("/v1/engine/semantic/task-policies/{id}/revisions", "POST", "sem_c06_11"),
    ("/v1/engine/semantic/model-programs", "GET", "sem_c06_12"),
    ("/v1/engine/semantic/model-programs", "POST", "sem_c06_15"),
    ("/v1/engine/semantic/model-programs/{id}", "GET", "sem_c06_13"),
    ("/v1/engine/semantic/model-programs/{id}/history", "GET", "sem_c06_14"),
    ("/v1/engine/semantic/model-programs/{id}/revisions", "POST", "sem_c06_16"),
    ("/v1/engine/semantic/prompts", "GET", "sem_c06_17"),
    ("/v1/engine/semantic/prompts", "POST", "sem_c06_20"),
    ("/v1/engine/semantic/prompts/{id}", "GET", "sem_c06_18"),
    ("/v1/engine/semantic/prompts/{id}/history", "GET", "sem_c06_19"),
    ("/v1/engine/semantic/prompts/{id}/revisions", "POST", "sem_c06_21"),
    ("/v1/engine/semantic/models", "GET", "sem_c06_22"),
    ("/v1/engine/semantic/models/{id}", "GET", "sem_c06_23"),
    ("/v1/engine/semantic/models/{id}/history", "GET", "sem_c06_24"),
)
# The SEM-C06/SEM-C13 task execution owner (SEM03B, ADR-242): invoke, cancel, retry and reads.
SEMANTIC_TASKS_ROUTES = (
    ("/v1/engine/semantic/tasks", "GET", "sem_c06_1"),
    ("/v1/engine/semantic/tasks", "POST", "sem_c06_4"),
    ("/v1/engine/semantic/tasks/{id}", "GET", "sem_c06_2"),
    ("/v1/engine/semantic/tasks/{id}/history", "GET", "sem_c06_3"),
    ("/v1/engine/semantic/tasks/{id}/cancel", "POST", "sem_c06_6"),
    ("/v1/engine/semantic/operations", "GET", "sem_c13_1"),
    ("/v1/engine/semantic/operations/{id}", "GET", "sem_c13_2"),
    ("/v1/engine/semantic/operations/{id}/history", "GET", "sem_c13_3"),
    ("/v1/engine/semantic/operations/{id}/retry", "POST", "sem_c13_5"),
    ("/v1/engine/semantic/operations/{id}/attempts", "GET", "sem_c13_6"),
    ("/v1/engine/semantic/operations/{id}/trace", "GET", "sem_c13_7"),
)

# The E201 economic scenario and cost readout owner (EVAL03, ADR-250).
ECONOMICS_ROUTES = (
    ("/v1/engine/cost-scenarios", "POST", "e201_economicscenario_propose"),
    ("/v1/engine/cost-scenarios/{id}", "GET", "e201_economicscenario_inspect"),
    ("/v1/engine/cost-readouts/{id}", "GET", "e201_cost_inspect"),
)

# The SEM-C07 charter and run owner, its E201-EVAL readouts and the C201-UI18 plan surface
# (EVAL02A, ADR-246); lock and invalidate are EVAL02C's.
EVALUATION_RUNS_ROUTES = (
    ("/v1/engine/semantic/evaluations", "GET", "sem_c07_1"),
    ("/v1/engine/semantic/evaluations", "POST", "sem_c07_4"),
    ("/v1/engine/semantic/evaluations/{id}", "GET", "sem_c07_2"),
    ("/v1/engine/semantic/evaluations/{id}/history", "GET", "sem_c07_3"),
    ("/v1/engine/semantic/evaluations/{id}/lock-readout", "POST", "sem_c07_6"),
    ("/v1/engine/semantic/evaluations/{id}/invalidate", "POST", "sem_c07_7"),
    ("/v1/engine/semantic/evaluation-charters", "GET", "sem_c07_8"),
    ("/v1/engine/semantic/evaluation-charters", "POST", "sem_c07_11"),
    ("/v1/engine/semantic/evaluation-charters/{id}", "GET", "sem_c07_9"),
    ("/v1/engine/semantic/evaluation-charters/{id}/history", "GET", "sem_c07_10"),
    ("/v1/engine/semantic/evaluation-charters/{id}/revisions", "POST", "sem_c07_12"),
    ("/v1/engine/evaluation-readouts", "GET", "e201_eval_4"),
    ("/v1/engine/evaluation-readouts/{id}", "GET", "e201_eval_5"),
    ("/v1/engine/evaluation-readouts/{id}/history", "GET", "e201_eval_6"),
    ("/v1/engine/acquisition-evaluations", "GET", "c201_ui18_1"),
    ("/v1/engine/evaluation-plans", "POST", "c201_ui18_3"),
)

# The baseline comparison reads and promotion proposals (EVAL02B, ADR-260).
METHOD_COMPARISON_ROUTES = (
    ("/v1/engine/baseline-comparisons", "GET", "c201_ui18_2"),
    ("/v1/engine/baseline-comparisons/{id}", "GET", "e201_comparison_inspect"),
    ("/v1/engine/promotion-proposals", "POST", "c201_ui18_4"),
)

# The RES-C01 normalization reads and preview, and SEM-C05's semantic execution (ADR-280).
NORMALIZATION_ROUTES = (
    ("/v1/engine/normalizations", "GET", "res_c01_1"),
    # before ``{id}``: the URL table mounts the first matching pattern
    ("/v1/engine/normalizations/preview", "POST", "res_c01_5"),
    ("/v1/engine/normalizations/{id}", "GET", "res_c01_2"),
    ("/v1/engine/normalizations/{id}/history", "GET", "res_c01_3"),
    ("/v1/engine/semantic/executions", "POST", "e201_semantic_execute"),
)

# The RES-C08 assertion reconciliation reads (ADR-290).
RECONCILIATION_ROUTES = (
    ("/v1/engine/assertion-reconciliations", "GET", "res_c08_1"),
    ("/v1/engine/assertion-reconciliations/{id}", "GET", "res_c08_2"),
    ("/v1/engine/assertion-reconciliations/{id}/history", "GET", "res_c08_3"),
    ("/v1/engine/assertions/{id}/reconciliation", "GET", "res_c08_4"),
)

# The RES-C10 artifact lineage reads and questions (ADR-296).
CAUSAL_LINEAGE_ROUTES = (
    ("/v1/engine/artifacts", "GET", "res_c10_1"),
    ("/v1/engine/artifacts/{id}", "GET", "res_c10_2"),
    ("/v1/engine/artifacts/{id}/history", "GET", "res_c10_3"),
    ("/v1/engine/artifacts/{id}/impact", "POST", "res_c10_4"),
    ("/v1/engine/artifacts/{id}/lineage", "POST", "res_c10_5"),
)

# The ARCH-C10 index reads and commands and a generation's components (ADR-320).
INDEX_ROUTES = (
    ("/v1/engine/indexes", "GET", "arch_c10_1"),
    ("/v1/engine/indexes/{id}", "GET", "arch_c10_2"),
    ("/v1/engine/indexes/{id}/history", "GET", "arch_c10_3"),
    ("/v1/engine/indexes/{id}/rebuild", "POST", "arch_c10_4"),
    ("/v1/engine/indexes/{id}/validate", "POST", "arch_c10_5"),
    ("/v1/engine/generations/{id}/components", "GET", "arch_c04_7"),
)

# The ARCH-C04 generations and ARCH-C05 releases and serving heads (ADR-328).
GENERATION_RELEASE_ROUTES = (
    ("/v1/engine/generations", "GET", "arch_c04_1"),
    ("/v1/engine/generations", "POST", "arch_c04_6"),
    ("/v1/engine/generations/{id}", "GET", "arch_c04_2"),
    ("/v1/engine/generations/{id}/history", "GET", "arch_c04_3"),
    ("/v1/engine/generations/{id}/validate", "POST", "arch_c04_4"),
    ("/v1/engine/generations/{id}/publish", "POST", "arch_c04_5"),
    ("/v1/engine/releases", "GET", "arch_c05_1"),
    ("/v1/engine/releases/compare", "POST", "arch_c05_4"),
    ("/v1/engine/releases/{id}", "GET", "arch_c05_2"),
    ("/v1/engine/releases/{id}/history", "GET", "arch_c05_3"),
    ("/v1/engine/serving-heads", "GET", "arch_c05_5"),
)

# The RES-C02 candidate run reads and command (ADR-348).
RESOLUTION_CANDIDATE_ROUTES = (
    ("/v1/engine/resolution-candidates", "GET", "res_c02_1"),
    ("/v1/engine/resolution-candidates/runs", "POST", "res_c02_5"),
    ("/v1/engine/resolution-candidates/{id}", "GET", "res_c02_2"),
    ("/v1/engine/resolution-candidates/{id}/history", "GET", "res_c02_3"),
)

# The RES-C09 repair runs and the RES-C14 repair obligations (ADR-355).
REPAIR_ROUTES = (
    ("/v1/engine/repair-runs", "GET", "res_c09_1"),
    ("/v1/engine/repair-runs", "POST", "res_c09_4"),
    ("/v1/engine/repair-runs/{id}", "GET", "res_c09_2"),
    ("/v1/engine/repair-runs/{id}/history", "GET", "res_c09_3"),
    ("/v1/engine/repair-runs/{id}/pause", "POST", "res_c09_5"),
    ("/v1/engine/repair-runs/{id}/resume", "POST", "res_c09_6"),
    ("/v1/engine/repair-runs/{id}/cancel", "POST", "res_c09_7"),
    ("/v1/engine/repair-runs/{id}/replan", "POST", "res_c09_8"),
    ("/v1/engine/repair-runs/{id}/obligations", "GET", "res_c14_4"),
    ("/v1/engine/repair-obligations", "GET", "res_c14_1"),
    ("/v1/engine/repair-obligations/{id}", "GET", "res_c14_2"),
    ("/v1/engine/repair-obligations/{id}/history", "GET", "res_c14_3"),
    ("/v1/engine/repair-obligations/{id}/disposition", "POST", "res_c14_5"),
)

# The RES-C07 relation plan reads and commands (ADR-313).
RELATION_PLANNING_ROUTES = (
    ("/v1/engine/relation-plans", "GET", "res_c07_1"),
    ("/v1/engine/relation-plans", "POST", "res_c07_4"),
    ("/v1/engine/relation-plans/{id}", "GET", "res_c07_2"),
    ("/v1/engine/relation-plans/{id}/history", "GET", "res_c07_3"),
    ("/v1/engine/relation-plans/{id}/apply", "POST", "res_c07_5"),
)

# The stored content reads of ARCH-C03 and RES-C09 (ADR-309).
CONTENT_ROUTES = (
    ("/v1/engine/artifacts/{id}/content-pages", "GET", "e201_artifact_content"),
    ("/v1/engine/commits/{id}/content", "GET", "e201_commit_content"),
    ("/v1/engine/content-partitions/{id}", "GET", "e201_content_partition"),
)

# The E201-EVAL frame, label, metric-policy, split-policy and rubric routes (ADR-225).
EVALUATION_DESIGN_ROUTES = (
    ("/v1/engine/workloads", "GET", "e201_eval_1"),
    ("/v1/engine/workloads/{id}", "GET", "e201_eval_2"),
    ("/v1/engine/workloads/{id}/history", "GET", "e201_eval_3"),
    ("/v1/engine/evaluation/frames", "POST", "e201_evaluation_frames_create"),
    ("/v1/engine/evaluation/frames/{id}", "GET", "e201_evaluation_frames_read"),
    ("/v1/engine/evaluation/frames/{id}/freeze", "POST", "e201_evaluation_frames_decide"),
    ("/v1/engine/evaluation/labels", "POST", "e201_evaluation_labels_create"),
    ("/v1/engine/evaluation/labels/{id}", "GET", "e201_evaluation_labels_read"),
    ("/v1/engine/evaluation/labels/{id}/adjudicate", "POST", "e201_evaluation_labels_decide"),
    ("/v1/engine/evaluation/metric-policies", "POST", "e201_evaluation_metric_policies_post"),
    ("/v1/engine/evaluation/metric-policies/{id}", "GET", "e201_evaluation_metric_policies_get"),
    ("/v1/engine/evaluation/split-policies", "POST", "e201_evaluation_split_policies_post"),
    ("/v1/engine/evaluation/split-policies/{id}", "GET", "e201_evaluation_split_policies_get"),
    ("/v1/engine/evaluation/rubrics", "POST", "e201_evaluationrubric_propose"),
    ("/v1/engine/evaluation/rubrics/{id}", "GET", "e201_evaluationrubric_inspect"),
)

# The SEM-C05 typed rule, transform and operator-registry routes (ADR-185).
SEMANTIC_RULES_ROUTES = (
    ("/v1/engine/semantic/operator-registries", "POST", "e201_semantic_operator_registries_post"),
    (
        "/v1/engine/semantic/operator-registries/{id}",
        "GET",
        "e201_semantic_operator_registries_get",
    ),
    ("/v1/engine/semantic/rules", "POST", "e201_semantic_rules_post"),
    ("/v1/engine/semantic/rules/{id}", "GET", "e201_semantic_rules_get"),
    ("/v1/engine/semantic/transforms", "POST", "e201_semantic_transforms_post"),
    ("/v1/engine/semantic/transforms/{id}", "GET", "e201_semantic_transforms_get"),
)

# The one shared semantic review-decision command (ADR-138).
REVIEW_DECISION_ROUTES = (
    ("/v1/engine/semantic/review-decisions", "POST", "sem_review_decisions_create"),
)

# The E201-BULK routes (ADR-212): (route pattern, method, E201 operation).
BULK_ROUTES = (
    ("/v1/engine/bulk-plans", "POST", "e201_bulk_1"),
    ("/v1/engine/bulk-plans/{id}", "GET", "e201_bulk_3"),
    ("/v1/engine/bulk-plans/{id}/execute", "POST", "e201_bulk_2"),
)

# The E201-ACCESS routes (ADR-212): (route pattern, method, E201 operation).
ACCESS_ROUTES = (
    ("/v1/engine/authority-grants", "GET", "e201_access_1"),
    ("/v1/engine/authority-grants", "POST", "e201_access_4"),
    ("/v1/engine/authority-grants/{id}", "GET", "e201_access_2"),
    ("/v1/engine/authority-grants/{id}/history", "GET", "e201_access_3"),
    ("/v1/engine/authority-grants/{id}/revoke", "POST", "e201_access_5"),
    ("/v1/engine/inherited-duties", "GET", "e201_access_6"),
)

# The saved-filter routes (ADR-212): (route pattern, method, E201 operation).
FILTER_ROUTES = (
    ("/v1/engine/filters", "POST", "e201_filters_create"),
    ("/v1/engine/filters/{id}", "GET", "e201_filters_read"),
)

# The ARCH-C17 compatibility and ARCH-C18 metrics, costs, audit and diagnostic-bundle routes
# (ADR-221): (route pattern, method, E201 operation).
QUALIFICATION_ROUTES = (
    ("/v1/engine/compatibility", "GET", "arch_c17_1"),
    # before ``{id}``: the URL table mounts the first matching pattern
    ("/v1/engine/compatibility/evaluations", "POST", "arch_c17_4"),
    ("/v1/engine/compatibility/{id}", "GET", "arch_c17_2"),
    ("/v1/engine/compatibility/{id}/history", "GET", "arch_c17_3"),
    ("/v1/engine/metrics", "GET", "arch_c18_1"),
    ("/v1/engine/metrics/{id}", "GET", "arch_c18_2"),
    ("/v1/engine/metrics/{id}/history", "GET", "arch_c18_3"),
    ("/v1/engine/costs", "GET", "arch_c18_4"),
    ("/v1/engine/audit", "GET", "arch_c18_5"),
    ("/v1/engine/diagnostic-bundles", "POST", "arch_c18_6"),
)

# The ARCH-C01 inventory routes (reads only): (route pattern, method, E201 operation).
INVENTORY_ROUTES = (
    ("/v1/engine/capabilities", "GET", "arch_c01_4"),
    ("/v1/engine/components", "GET", "arch_c01_1"),
    ("/v1/engine/components/{id}", "GET", "arch_c01_2"),
    ("/v1/engine/components/{id}/history", "GET", "arch_c01_3"),
    ("/v1/engine/components/{id}/health", "GET", "arch_c01_5"),
)


@dataclass(frozen=True, slots=True)
class Binding:
    route: Route
    operations: tuple[str, ...] = ()


def _bindings() -> dict[tuple[str, str], Binding]:
    result = {}

    def add(
        path: str,
        method: str,
        kind: RequestClass,
        operations: tuple[str, ...] = (),
        preauth: bool = False,
    ) -> None:
        result[path, method] = Binding(
            Route(path, method, kind, preauthentication=preauth), operations
        )

    for path, operations in ACCOUNT.items():
        public = not path.startswith("/workbench/")
        add(path, "GET", RequestClass.HTML_GET, preauth=public)
        add(path, "POST", RequestClass.FORM_POST, operations, public)
    for path in (
        "/workbench",
        *(f"/workbench/{key}" for key in MODULES),
        "/workbench/assets/account.js",
        "/workbench/assets/workbench.js",
        "/workbench/assets/workbench.js.LEGAL.txt",  # the licences of what is built into it
        "/workbench/assets/record-panel.js",  # loaded when a record view is open
        "/workbench/assets/record-views.js",  # and with it
        "/workbench/assets/workbench.css",
    ):
        add(path, "GET", RequestClass.HTML_GET)
    # The designed-capability bootstrap of the shell; the operational capability read is
    # ``GET /v1/engine/capabilities`` (``INVENTORY_ROUTES``).
    add("/workbench/registration", "GET", RequestClass.SAFE_JSON, ("arch_c01_4",))
    # The shared command protocol (E201 §3): its two read-only POSTs, the receipt read and the
    # closed authoring convention. Each is the same handler for the browser and API clients.
    for path, method, operation in (
        *COMMAND_ROUTES,
        *OPERATION_ROUTES,
        *JOB_ROUTES,
        *ONTOLOGY_ROUTES,
        *INVENTORY_ROUTES,
        *CONTAINMENT_ROUTES,
        *SOURCE_CATALOG_ROUTES,
        *REVIEW_DECISION_ROUTES,
        *ADMISSION_ROUTES,
        *DISCOVERY_ROUTES,
        *NATIVE_CONTRACT_ROUTES,
        *ACQUISITION_ROUTES,
        *EXTRACTION_ROUTES,
        *COMMIT_ROUTES,
        *NATIVE_HANDLE_ROUTES,
        *NATIVE_ACCEPTANCE_ROUTES,
        *SEMANTIC_INTAKE_ROUTES,
        *SEMANTIC_KNOWLEDGE_ROUTES,
        *TASK_CONFIGURATION_ROUTES,
        *SEMANTIC_TASKS_ROUTES,
        *EVALUATION_RUNS_ROUTES,
        *METHOD_COMPARISON_ROUTES,
        *NORMALIZATION_ROUTES,
        *RECONCILIATION_ROUTES,
        *CAUSAL_LINEAGE_ROUTES,
        *RELATION_PLANNING_ROUTES,
        *INDEX_ROUTES,
        *GENERATION_RELEASE_ROUTES,
        *RESOLUTION_CANDIDATE_ROUTES,
        *REPAIR_ROUTES,
        *CONTENT_ROUTES,
        *ECONOMICS_ROUTES,
        *EVALUATION_DESIGN_ROUTES,
        *SEMANTIC_RULES_ROUTES,
        *SEMANTIC_PROPOSALS_ROUTES,
        *SEMANTIC_PROGRAMS_ROUTES,
        *BULK_ROUTES,
        *ACCESS_ROUTES,
        *FILTER_ROUTES,
        *QUALIFICATION_ROUTES,
    ):
        kind = RequestClass.UNSAFE_JSON if method == "POST" else RequestClass.SAFE_JSON
        add(path, method, kind, (operation,))
    return result


BINDINGS = _bindings()
TABLE = RouteTable(b.route for b in BINDINGS.values())


def addressable(pattern: str, identifier: str) -> bool:
    """Whether ``identifier`` at ``{id}`` of ``pattern`` is served by that route: the route table
    can carry it, and no fixed route has its path."""
    path = pattern.replace("{id}", identifier)
    return is_path_segment(identifier) and all(route != path for route, _ in BINDINGS)
