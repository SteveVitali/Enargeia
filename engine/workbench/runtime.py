"""Process-local isolated authorities. The default runtime has no engine grant or witness."""

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from types import MappingProxyType
from typing import Final

from django.conf import settings

from engine.security import Delivery, DigestKey, IdentityAuthority

from .access import ACCESS_PURPOSE, AccessOwner
from .access import COMMANDS as ACCESS_COMMANDS
from .access import READS as ACCESS_READS
from .acquisition import ACQUISITION_PURPOSE, AcquisitionOwner
from .acquisition import COMMANDS as ACQUISITION_COMMANDS
from .acquisition import READS as ACQUISITION_READS
from .admission import ADMISSION_PURPOSE, CandidateAdmissionOwner
from .admission import COMMANDS as ADMISSION_COMMANDS
from .admission import READS as ADMISSION_READS
from .bulk import BULK_PURPOSE, BulkOwner
from .bulk import COMMANDS as BULK_COMMANDS
from .bulk import READS as BULK_READS
from .capability_catalog import catalog
from .causal_lineage import COMMANDS as LINEAGE_COMMANDS
from .causal_lineage import LINEAGE_PURPOSE, LineageOwner
from .causal_lineage import READS as LINEAGE_READS
from .commands import (
    CommandProvider,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    CommandState,
)
from .commits import COMMAND as COMMIT_COMMAND
from .commits import COMMITS_PURPOSE, CommitsOwner
from .commits import READS as COMMIT_READS
from .containment import COMMANDS as CONTAINMENT_COMMANDS
from .containment import CONTAINMENT_PURPOSE, ContainmentOwner
from .containment import READS as CONTAINMENT_READS
from .content_inspection import READS as CONTENT_READS
from .content_inspection import ContentInspectionOwner
from .discovery import COMMANDS as DISCOVERY_COMMANDS
from .discovery import DISCOVERY_PURPOSE, DiscoveryOwner
from .discovery import READS as DISCOVERY_READS
from .economics import COMMANDS as ECONOMICS_COMMANDS
from .economics import ECONOMICS_PURPOSE, EconomicsOwner
from .economics import READS as ECONOMICS_READS
from .evaluation_design import COMMANDS as EVALUATION_DESIGN_COMMANDS
from .evaluation_design import EVALUATION_DESIGN_PURPOSE, EvaluationDesignOwner
from .evaluation_design import READS as EVALUATION_DESIGN_READS
from .evaluation_runs import COMMANDS as EVALUATION_RUNS_COMMANDS
from .evaluation_runs import EVALUATION_RUNS_PURPOSE, EvaluationRunsOwner
from .evaluation_runs import READS as EVALUATION_RUNS_READS
from .extraction import COMMANDS as EXTRACTION_COMMANDS
from .extraction import EXTRACTION_PURPOSE, ExtractionOwner
from .extraction import READS as EXTRACTION_READS
from .filters import COMMANDS as FILTERS_COMMANDS
from .filters import FILTERS_PURPOSE, FiltersOwner
from .filters import READS as FILTERS_READS
from .generation_releases import COMMANDS as RELEASE_COMMANDS
from .generation_releases import READS as RELEASE_READS
from .generation_releases import RELEASES_PURPOSE, ReleasesOwner
from .indexes import COMMANDS as INDEX_COMMANDS
from .indexes import INDEXES_PURPOSE, IndexesOwner
from .indexes import READS as INDEX_READS
from .inventory import INVENTORY_PURPOSE, CapabilityInventory, ComponentSource
from .inventory import READS as INVENTORY_READS
from .jobs import JOBS_PURPOSE, JobsOwner
from .jobs import OWNED as JOBS_OWNED
from .jobs import READS as JOBS_READS
from .method_comparison import COMMANDS as METHOD_COMPARISON_COMMANDS
from .method_comparison import METHOD_COMPARISON_PURPOSE, MethodComparisonOwner
from .method_comparison import READS as METHOD_COMPARISON_READS
from .native_acceptance import COMMANDS as NATIVE_ACCEPTANCE_COMMANDS
from .native_acceptance import NATIVE_ACCEPTANCE_PURPOSE, NativeAcceptanceOwner
from .native_acceptance import READS as NATIVE_ACCEPTANCE_READS
from .native_contracts import COMMANDS as NATIVE_CONTRACT_COMMANDS
from .native_contracts import NATIVE_CONTRACTS_PURPOSE, NativeContractsOwner
from .native_contracts import READS as NATIVE_CONTRACT_READS
from .native_handles import NATIVE_HANDLES_PURPOSE, NativeHandlesOwner
from .native_handles import READS as NATIVE_HANDLE_READS
from .normalization import COMMANDS as NORMALIZATION_COMMANDS
from .normalization import NORMALIZATION_PURPOSE, NormalizationOwner
from .normalization import READS as NORMALIZATION_READS
from .ontology_registry import COMMANDS as ONTOLOGY_COMMANDS
from .ontology_registry import MEANING_PURPOSE, OntologyRegistryOwner
from .ontology_registry import READS as ONTOLOGY_READS
from .operations import COMMANDS as OPERATIONS_COMMANDS
from .operations import OPERATIONS_PURPOSE, OperationsOwner
from .operations import READS as OPERATIONS_READS
from .qualification import COMMANDS as QUALIFICATION_COMMANDS
from .qualification import QUALIFICATION_PURPOSE, QualificationOwner
from .qualification import READS as QUALIFICATION_READS
from .reconciliation import READS as RECONCILIATION_READS
from .reconciliation import RECONCILIATION_PURPOSE, ReconciliationOwner
from .registration import DiscoveryProvider
from .relation_planning import COMMANDS as RELATION_PLANNING_COMMANDS
from .relation_planning import READS as RELATION_PLANNING_READS
from .relation_planning import RELATION_PLANNING_PURPOSE, RelationPlansOwner
from .repairs import COMMANDS as REPAIR_COMMANDS
from .repairs import READS as REPAIR_READS
from .repairs import REPAIRS_PURPOSE, RepairsOwner
from .resolution_candidates import COMMANDS as CANDIDATE_COMMANDS
from .resolution_candidates import READS as CANDIDATE_READS
from .resolution_candidates import RESOLUTION_CANDIDATES_PURPOSE, ResolutionCandidatesOwner
from .review_decisions import COMMAND as REVIEW_COMMAND
from .review_decisions import REVIEW_PURPOSE, ReviewDecisionsOwner
from .semantic_intake import COMMANDS as SEMANTIC_INTAKE_COMMANDS
from .semantic_intake import READS as SEMANTIC_INTAKE_READS
from .semantic_intake import SEMANTIC_INTAKE_PURPOSE, SemanticIntakeOwner
from .semantic_knowledge import COMMANDS as SEMANTIC_KNOWLEDGE_COMMANDS
from .semantic_knowledge import READS as SEMANTIC_KNOWLEDGE_READS
from .semantic_knowledge import SEMANTIC_KNOWLEDGE_PURPOSE, SemanticKnowledgeOwner
from .semantic_programs import COMMANDS as SEMANTIC_PROGRAMS_COMMANDS
from .semantic_programs import READS as SEMANTIC_PROGRAMS_READS
from .semantic_programs import SEMANTIC_PROGRAMS_PURPOSE, SemanticProgramsOwner
from .semantic_proposals import COMMANDS as SEMANTIC_PROPOSALS_COMMANDS
from .semantic_proposals import READS as SEMANTIC_PROPOSALS_READS
from .semantic_proposals import SEMANTIC_PROPOSALS_PURPOSE, SemanticProposalsOwner
from .semantic_rules import COMMANDS as SEMANTIC_RULES_COMMANDS
from .semantic_rules import READS as SEMANTIC_RULES_READS
from .semantic_rules import SEMANTIC_RULES_PURPOSE, SemanticRulesOwner
from .semantic_tasks import COMMANDS as SEMANTIC_TASKS_COMMANDS
from .semantic_tasks import READS as SEMANTIC_TASKS_READS
from .semantic_tasks import SEMANTIC_TASKS_PURPOSE, SemanticTasksOwner
from .source_catalog import CATALOG_PURPOSE, SourceCatalogOwner
from .source_catalog import COMMANDS as CATALOG_COMMANDS
from .source_catalog import READS as CATALOG_READS
from .task_configuration import COMMANDS as TASK_CONFIGURATION_COMMANDS
from .task_configuration import READS as TASK_CONFIGURATION_READS
from .task_configuration import TASK_CONFIGURATION_PURPOSE, TaskConfigurationOwner
from .terms import FIXTURE_TERMS

# The one purpose each workbench owner runs its operations under (ADR-123 §2, ADR-124 §3).
OWNED_PURPOSES: Final = MappingProxyType(
    {
        **dict.fromkeys((*ONTOLOGY_READS, *ONTOLOGY_COMMANDS), MEANING_PURPOSE),
        **dict.fromkeys((*OPERATIONS_READS, *OPERATIONS_COMMANDS), OPERATIONS_PURPOSE),
        **dict.fromkeys(INVENTORY_READS, INVENTORY_PURPOSE),
        **dict.fromkeys(JOBS_OWNED, JOBS_PURPOSE),
        **dict.fromkeys((*CONTAINMENT_READS, *CONTAINMENT_COMMANDS), CONTAINMENT_PURPOSE),
        **dict.fromkeys((*CATALOG_READS, *CATALOG_COMMANDS), CATALOG_PURPOSE),
        REVIEW_COMMAND: REVIEW_PURPOSE,
        **dict.fromkeys((*ADMISSION_READS, *ADMISSION_COMMANDS), ADMISSION_PURPOSE),
        **dict.fromkeys((*DISCOVERY_READS, *DISCOVERY_COMMANDS), DISCOVERY_PURPOSE),
        **dict.fromkeys(
            (*NATIVE_CONTRACT_READS, *NATIVE_CONTRACT_COMMANDS), NATIVE_CONTRACTS_PURPOSE
        ),
        **dict.fromkeys((*ACQUISITION_READS, *ACQUISITION_COMMANDS), ACQUISITION_PURPOSE),
        **dict.fromkeys((*EXTRACTION_READS, *EXTRACTION_COMMANDS), EXTRACTION_PURPOSE),
        **dict.fromkeys((*COMMIT_READS, COMMIT_COMMAND), COMMITS_PURPOSE),
        **dict.fromkeys(NATIVE_HANDLE_READS, NATIVE_HANDLES_PURPOSE),
        **dict.fromkeys(
            (*NATIVE_ACCEPTANCE_READS, *NATIVE_ACCEPTANCE_COMMANDS), NATIVE_ACCEPTANCE_PURPOSE
        ),
        **dict.fromkeys(
            (*SEMANTIC_INTAKE_READS, *SEMANTIC_INTAKE_COMMANDS), SEMANTIC_INTAKE_PURPOSE
        ),
        **dict.fromkeys(
            (*SEMANTIC_KNOWLEDGE_READS, *SEMANTIC_KNOWLEDGE_COMMANDS), SEMANTIC_KNOWLEDGE_PURPOSE
        ),
        **dict.fromkeys(
            (*TASK_CONFIGURATION_READS, *TASK_CONFIGURATION_COMMANDS), TASK_CONFIGURATION_PURPOSE
        ),
        **dict.fromkeys((*SEMANTIC_TASKS_READS, *SEMANTIC_TASKS_COMMANDS), SEMANTIC_TASKS_PURPOSE),
        **dict.fromkeys(
            (*EVALUATION_RUNS_READS, *EVALUATION_RUNS_COMMANDS), EVALUATION_RUNS_PURPOSE
        ),
        **dict.fromkeys(
            (*METHOD_COMPARISON_READS, *METHOD_COMPARISON_COMMANDS), METHOD_COMPARISON_PURPOSE
        ),
        **dict.fromkeys((*NORMALIZATION_READS, *NORMALIZATION_COMMANDS), NORMALIZATION_PURPOSE),
        **dict.fromkeys(RECONCILIATION_READS, RECONCILIATION_PURPOSE),
        **dict.fromkeys((*LINEAGE_READS, *LINEAGE_COMMANDS), LINEAGE_PURPOSE),
        **dict.fromkeys(
            (*RELATION_PLANNING_READS, *RELATION_PLANNING_COMMANDS), RELATION_PLANNING_PURPOSE
        ),
        **dict.fromkeys((*INDEX_READS, *INDEX_COMMANDS), INDEXES_PURPOSE),
        **dict.fromkeys((*RELEASE_READS, *RELEASE_COMMANDS), RELEASES_PURPOSE),
        **dict.fromkeys((*CANDIDATE_READS, *CANDIDATE_COMMANDS), RESOLUTION_CANDIDATES_PURPOSE),
        **dict.fromkeys((*REPAIR_READS, *REPAIR_COMMANDS), REPAIRS_PURPOSE),
        **dict.fromkeys(
            (*EVALUATION_DESIGN_READS, *EVALUATION_DESIGN_COMMANDS), EVALUATION_DESIGN_PURPOSE
        ),
        **dict.fromkeys((*ECONOMICS_READS, *ECONOMICS_COMMANDS), ECONOMICS_PURPOSE),
        **dict.fromkeys((*SEMANTIC_RULES_READS, *SEMANTIC_RULES_COMMANDS), SEMANTIC_RULES_PURPOSE),
        **dict.fromkeys(
            (*SEMANTIC_PROPOSALS_READS, *SEMANTIC_PROPOSALS_COMMANDS), SEMANTIC_PROPOSALS_PURPOSE
        ),
        **dict.fromkeys(
            (*SEMANTIC_PROGRAMS_READS, *SEMANTIC_PROGRAMS_COMMANDS), SEMANTIC_PROGRAMS_PURPOSE
        ),
        **dict.fromkeys((*BULK_READS, *BULK_COMMANDS), BULK_PURPOSE),
        **dict.fromkeys((*ACCESS_READS, *ACCESS_COMMANDS), ACCESS_PURPOSE),
        **dict.fromkeys((*FILTERS_READS, *FILTERS_COMMANDS), FILTERS_PURPOSE),
        **dict.fromkeys((*QUALIFICATION_READS, *QUALIFICATION_COMMANDS), QUALIFICATION_PURPOSE),
    }
)


@dataclass
class Runtime:
    identity: IdentityAuthority
    terms: tuple[str, str, str, str] | None = None
    deliveries: deque[Delivery] = field(default_factory=lambda: deque(maxlen=256), repr=False)
    provider: DiscoveryProvider | None = None
    realm: str = "synthetic-fixture"
    # No command provider until the current-control, budget-root and job/effect owners connect.
    command_provider: CommandProvider | None = None
    command_registry: CommandRegistry | None = None
    # No recovery/barrier owner until a current-control controller is connected (ADR-112).
    operations: OperationsOwner | None = None
    # No job, budget, capacity or work owner until the execution kernel is connected to a
    # database, a current-control witness and a command provider (ADR-125).
    jobs: JobsOwner | None = None
    # No ontology registry owner and no component source until their owners connect (ADR-123).
    ontology: OntologyRegistryOwner | None = None
    components: ComponentSource | None = None
    # No suppression and recovery owner until the F6 authority is connected to a current-control
    # witness, a policy source and its layer consumers (ADR-130).
    containment: ContainmentOwner | None = None
    # No source catalog owner and no review-decision owner until their stores and current
    # control are connected (ADR-137, ADR-138).
    source_catalog: SourceCatalogOwner | None = None
    review_decisions: ReviewDecisionsOwner | None = None
    # No candidate admission owner until its desk, the policy registry and current control are
    # connected (ADR-140).
    admission: CandidateAdmissionOwner | None = None
    # No discovery campaign and metadata freshness owner until its registry, the admission desk,
    # the kernel bridge and current control are connected (ADR-142).
    discovery: DiscoveryOwner | None = None
    # No native schema and stream contract owner until its registry, the admission desk, the
    # capability observation owner and current control are connected (ADR-150).
    native_contracts: NativeContractsOwner | None = None
    # No refresh schedule, acquisition run and evidence owner until its registries, the native
    # contracts, the collector's egress seams, the kernel bridge and current control are
    # connected (ADR-152).
    acquisition: AcquisitionOwner | None = None
    # No document, extraction and locator owner until its registry, the acquisition evidence
    # owner, the admission desk and current control are connected (ADR-158).
    extraction: ExtractionOwner | None = None
    # No canonical commit owner until its store, current control, a current-use gate and the
    # subtype validators are connected (ADR-163).
    commits: CommitsOwner | None = None
    # No native handle read owner until its store and current control are connected (ADR-167).
    native_handles: NativeHandlesOwner | None = None
    # No coverage and native acceptance owner until its intake registry, the acquisition runs,
    # the native batch store, the kernel bridge and current control are connected (ADR-170).
    native_acceptance: NativeAcceptanceOwner | None = None
    # The C201-UI14 and SEM-C01 owner (ADR-175): ``None`` in the shipped runtime (typed 503).
    semantic_intake: SemanticIntakeOwner | None = None
    # The SEM-C02 and SEM-C03 owner (ADR-178): ``None`` in the shipped runtime (typed 503).
    semantic_knowledge: SemanticKnowledgeOwner | None = None
    # The SEM-C06 configuration owner (ADR-182): ``None`` in the shipped runtime (typed 503).
    task_configuration: TaskConfigurationOwner | None = None
    # The SEM-C06/SEM-C13 task execution owner (ADR-242): ``None`` in the shipped runtime (typed
    # 503); its model gateway, procedures, tools and kernel bridge are fixtures only.
    semantic_tasks: SemanticTasksOwner | None = None
    evaluation_runs: EvaluationRunsOwner | None = None
    # The baseline comparison and promotion proposal owner (ADR-260): ``None`` in the shipped
    # runtime (typed 503); its arm-method and arm-cost seams are fixtures only.
    method_comparison: MethodComparisonOwner | None = None
    # The normalization read, preview and execution owner (ADR-280): ``None`` in the shipped
    # runtime (typed 503); its activation chain, facts and run records are fixtures only.
    normalization: NormalizationOwner | None = None
    # The assertion reconciliation reads (ADR-290): ``None`` in the shipped runtime (typed 503).
    # Nobody is connected there who states a dependence or a scoped authority either.
    reconciliation: ReconciliationOwner | None = None
    # The artifact lineage reads and questions (ADR-296): ``None`` in the shipped runtime (typed
    # 503). No consumer domain and no index generation is connected there either.
    causal_lineage: LineageOwner | None = None
    # The relation plan reads and commands (ADR-313): ``None`` in the shipped runtime (typed 503).
    # Nobody is connected there who has the observed records or stages a change either.
    relation_planning: RelationPlansOwner | None = None
    # The index reads and commands and a generation's components (ADR-320): ``None`` in the
    # shipped runtime (typed 503). No worker runs an index operation there either.
    indexes: IndexesOwner | None = None
    # The release owner (ADR-328): ``None`` in the shipped runtime, so every route is a typed 503.
    generation_releases: ReleasesOwner | None = None
    # The candidate run reads and command (ADR-348): ``None`` in the shipped runtime (typed 503).
    # Nobody says there that a resolution policy is activated, and no worker runs a search.
    resolution_candidates: ResolutionCandidatesOwner | None = None
    # The repair run and obligation owner (ADR-355): ``None`` in the shipped runtime (typed 503).
    # Nobody is connected there who plans a repair or says that a layer's work is done either.
    repairs: RepairsOwner | None = None
    # The stored content reads (ADR-309): ``None`` in the shipped runtime (typed 503). Nobody is
    # connected there who says which records an open repair holds.
    content_inspection: ContentInspectionOwner | None = None
    economics: EconomicsOwner | None = None
    # The E201-EVAL frame, label and policy owner (ADR-225): ``None`` in the shipped runtime
    # (typed 503); its reviewer-appointment and evidence-access seams are fixtures only.
    evaluation_design: EvaluationDesignOwner | None = None
    # The SEM-C05 typed rule and operator-registry owner (ADR-185): ``None`` in the shipped
    # runtime (typed 503).
    semantic_rules: SemanticRulesOwner | None = None
    semantic_proposals: SemanticProposalsOwner | None = None
    # The SEM-C05 compiled-program owner (ADR-203): ``None`` in the shipped runtime (typed 503).
    semantic_programs: SemanticProgramsOwner | None = None
    # The E201-BULK, E201-ACCESS and saved-filter owners (ADR-212): ``None`` in the shipped
    # runtime (typed 503).
    bulk: BulkOwner | None = None
    access: AccessOwner | None = None
    filters: FiltersOwner | None = None
    # The ARCH-C17/C18 owner (ADR-221): ``None`` in the shipped runtime (typed 503).
    qualification: QualificationOwner | None = None
    command_state: CommandState = field(
        default_factory=lambda: CommandState.started(DigestKey.generate(), datetime.now(UTC)),
        repr=False,
    )
    # The process-local key of the inventory history's pseudonyms (ADR-124 §6).
    pseudonyms: DigestKey = field(default_factory=DigestKey.generate, repr=False)

    def now(self) -> datetime:
        return datetime.now(UTC)

    def commands(self) -> CommandService:
        """The shared command handlers over this runtime (the registry is built on first use)."""
        if self.command_registry is None:
            self.command_registry = CommandRegistry(catalog())
        return CommandService(
            self.identity,
            self.command_provider,
            self.command_registry,
            self.command_state,
            self.now,
        )

    def inventory(self) -> CapabilityInventory:
        """The ARCH-C01 reads over this runtime's catalog, installed owners and components."""
        return CapabilityInventory(
            catalog(), self.installed, self.components, self.purpose_of, self.pseudonyms
        )

    def purpose_of(self, operation_id: str) -> str | None:
        """The one purpose ``operation_id`` runs under: its installed handler's declared purpose,
        else its workbench owner's (``None``: no owner declares one)."""
        registry = self.command_registry
        declared = None if registry is None else registry.declared_purpose(operation_id)
        return declared or OWNED_PURPOSES.get(operation_id)

    def installed(self, operation_id: str) -> bool:
        """Whether ``operation_id``'s owner is installed in this runtime now: a mutation's
        handler (or, for authoring, any kind owner) on the command registry, a read's owner, the
        command protocol's own reads once a provider is connected, the capability read itself."""
        registry = self.command_registry or CommandRegistry(catalog())
        if operation_id in ("e201_authoring_create", "e201_authoring_read"):
            return any(self._kind_installed(registry, kind) for kind in registry.kinds)
        if operation_id in ONTOLOGY_COMMANDS and self.ontology is None:
            return False
        if operation_id in CONTAINMENT_COMMANDS and self.containment is None:
            return False
        if operation_id in CATALOG_COMMANDS and self.source_catalog is None:
            return False
        if operation_id == REVIEW_COMMAND and self.review_decisions is None:
            return False
        if operation_id in ADMISSION_COMMANDS and self.admission is None:
            return False
        if operation_id in DISCOVERY_COMMANDS and self.discovery is None:
            return False
        if operation_id in NATIVE_CONTRACT_COMMANDS and self.native_contracts is None:
            return False
        if operation_id in ACQUISITION_COMMANDS and self.acquisition is None:
            return False
        if operation_id in EXTRACTION_COMMANDS and self.extraction is None:
            return False
        if operation_id in NATIVE_ACCEPTANCE_COMMANDS and self.native_acceptance is None:
            return False
        if operation_id in SEMANTIC_INTAKE_COMMANDS and self.semantic_intake is None:
            return False
        if operation_id in SEMANTIC_KNOWLEDGE_COMMANDS and self.semantic_knowledge is None:
            return False
        if operation_id in TASK_CONFIGURATION_COMMANDS and self.task_configuration is None:
            return False
        if operation_id in SEMANTIC_TASKS_COMMANDS and self.semantic_tasks is None:
            return False
        if operation_id in EVALUATION_RUNS_COMMANDS and self.evaluation_runs is None:
            return False
        if operation_id in METHOD_COMPARISON_COMMANDS and self.method_comparison is None:
            return False
        if operation_id in NORMALIZATION_COMMANDS and self.normalization is None:
            return False
        if operation_id in LINEAGE_COMMANDS and self.causal_lineage is None:
            return False
        if operation_id in RELATION_PLANNING_COMMANDS and self.relation_planning is None:
            return False
        if operation_id in INDEX_COMMANDS and self.indexes is None:
            return False
        if operation_id in RELEASE_COMMANDS and self.generation_releases is None:
            return False
        if operation_id in CANDIDATE_COMMANDS and self.resolution_candidates is None:
            return False
        if operation_id in REPAIR_COMMANDS and self.repairs is None:
            return False
        if operation_id in ECONOMICS_COMMANDS and self.economics is None:
            return False
        if operation_id in EVALUATION_DESIGN_COMMANDS and self.evaluation_design is None:
            return False
        if operation_id in SEMANTIC_RULES_COMMANDS and self.semantic_rules is None:
            return False
        if operation_id in SEMANTIC_PROPOSALS_COMMANDS and self.semantic_proposals is None:
            return False
        if operation_id in SEMANTIC_PROGRAMS_COMMANDS and self.semantic_programs is None:
            return False
        if operation_id in BULK_COMMANDS and self.bulk is None:
            return False
        if operation_id in ACCESS_COMMANDS and self.access is None:
            return False
        if operation_id in FILTERS_COMMANDS and self.filters is None:
            return False
        if operation_id in QUALIFICATION_COMMANDS and self.qualification is None:
            return False
        if operation_id == COMMIT_COMMAND and (
            self.commits is None or not self.commits.provides(operation_id)
        ):
            return False  # the commit action is usable only with an installed subtype
        if operation_id in JOBS_OWNED and (
            self.jobs is None or not self.jobs.provides(operation_id)
        ):
            return False  # a handler without its owner or producer serves nothing coherent
        if operation_id in registry.mutations:
            try:
                registry.handler(operation_id)
            except CommandRefusal:
                return False
            return True
        connected = {
            "e201_precondition_read": self.command_provider is not None,
            "e201_ops_1": self.command_provider is not None,
            "e201_ops_2": self.command_provider is not None,
        }
        connected |= dict.fromkeys(OPERATIONS_READS, self.operations is not None)
        connected |= dict.fromkeys(ONTOLOGY_READS, self.ontology is not None)
        connected |= dict.fromkeys(CONTAINMENT_READS, self.containment is not None)
        connected |= dict.fromkeys(CATALOG_READS, self.source_catalog is not None)
        connected |= dict.fromkeys(ADMISSION_READS, self.admission is not None)
        connected |= dict.fromkeys(DISCOVERY_READS, self.discovery is not None)
        connected |= dict.fromkeys(NATIVE_CONTRACT_READS, self.native_contracts is not None)
        connected |= dict.fromkeys(ACQUISITION_READS, self.acquisition is not None)
        connected |= dict.fromkeys(EXTRACTION_READS, self.extraction is not None)
        connected |= dict.fromkeys(COMMIT_READS, self.commits is not None)
        connected |= dict.fromkeys(NATIVE_HANDLE_READS, self.native_handles is not None)
        connected |= dict.fromkeys(NATIVE_ACCEPTANCE_READS, self.native_acceptance is not None)
        connected |= dict.fromkeys(SEMANTIC_INTAKE_READS, self.semantic_intake is not None)
        connected |= dict.fromkeys(SEMANTIC_KNOWLEDGE_READS, self.semantic_knowledge is not None)
        connected |= dict.fromkeys(TASK_CONFIGURATION_READS, self.task_configuration is not None)
        connected |= dict.fromkeys(SEMANTIC_TASKS_READS, self.semantic_tasks is not None)
        connected |= dict.fromkeys(EVALUATION_RUNS_READS, self.evaluation_runs is not None)
        connected |= dict.fromkeys(METHOD_COMPARISON_READS, self.method_comparison is not None)
        connected |= dict.fromkeys(NORMALIZATION_READS, self.normalization is not None)
        connected |= dict.fromkeys(RECONCILIATION_READS, self.reconciliation is not None)
        connected |= dict.fromkeys(LINEAGE_READS, self.causal_lineage is not None)
        connected |= dict.fromkeys(RELATION_PLANNING_READS, self.relation_planning is not None)
        connected |= dict.fromkeys(INDEX_READS, self.indexes is not None)
        connected |= dict.fromkeys(RELEASE_READS, self.generation_releases is not None)
        connected |= dict.fromkeys(CANDIDATE_READS, self.resolution_candidates is not None)
        connected |= dict.fromkeys(REPAIR_READS, self.repairs is not None)
        connected |= dict.fromkeys(CONTENT_READS, self.content_inspection is not None)
        connected |= dict.fromkeys(ECONOMICS_READS, self.economics is not None)
        connected |= dict.fromkeys(EVALUATION_DESIGN_READS, self.evaluation_design is not None)
        connected |= dict.fromkeys(SEMANTIC_RULES_READS, self.semantic_rules is not None)
        connected |= dict.fromkeys(SEMANTIC_PROPOSALS_READS, self.semantic_proposals is not None)
        connected |= dict.fromkeys(SEMANTIC_PROGRAMS_READS, self.semantic_programs is not None)
        connected |= dict.fromkeys(BULK_READS, self.bulk is not None)
        connected |= dict.fromkeys(ACCESS_READS, self.access is not None)
        connected |= dict.fromkeys(FILTERS_READS, self.filters is not None)
        connected |= dict.fromkeys(QUALIFICATION_READS, self.qualification is not None)
        connected |= dict.fromkeys(JOBS_READS, True)  # the owner provides it (above)
        connected |= dict.fromkeys(INVENTORY_READS, self.components is not None)
        connected["arch_c01_4"] = True  # this read itself
        return connected.get(operation_id, False)

    @staticmethod
    def _kind_installed(registry: CommandRegistry, kind: str) -> bool:
        try:
            registry.kind_owner(kind)
        except CommandRefusal:
            return False
        return True


_lock = Lock()
_runtime: Runtime | None = None


def runtime() -> Runtime:
    global _runtime
    with _lock:
        if _runtime is None:
            _runtime = Runtime(
                IdentityAuthority(DigestKey.generate(), origin=settings.ENARGEIA_TRUSTED_ORIGIN),
                terms=FIXTURE_TERMS,
            )
        return _runtime
