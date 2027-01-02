"""The signed-in workbench: the module pages of the shell and its registration read."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse, StreamingHttpResponse
from django.shortcuts import redirect, render

from engine.ontology import APPLICATIONS, HELD_HORIZONS, HORIZONS
from engine.security import SafeFailure, SecurityContext

from .. import account_forms
from ..acquisition import ACQUISITION_PURPOSE
from ..admission import ADMISSION_PURPOSE
from ..capability_catalog import catalog
from ..causal_lineage import LINEAGE_PURPOSE
from ..commits import COMMITS_PURPOSE
from ..containment import CONTAINMENT_PURPOSE
from ..content_inspection import CONTENT_PURPOSE
from ..discovery import DISCOVERY_PURPOSE
from ..extraction import EXTRACTION_PURPOSE
from ..generation_releases import RELEASES_PURPOSE
from ..indexes import INDEXES_PURPOSE
from ..jobs import JOBS_PURPOSE
from ..native_acceptance import NATIVE_ACCEPTANCE_PURPOSE
from ..native_contracts import NATIVE_CONTRACTS_PURPOSE
from ..native_handles import NATIVE_HANDLES_PURPOSE
from ..normalization import NORMALIZATION_PURPOSE
from ..ontology_registry import MEANING_PURPOSE
from ..operations import OPERATIONS_PURPOSE
from ..reconciliation import RECONCILIATION_PURPOSE
from ..registration import ReadFailure, read_registration
from ..relation_planning import RELATION_PLANNING_PURPOSE
from ..repairs import REPAIRS_PURPOSE
from ..resolution_candidates import RESOLUTION_CANDIDATES_PURPOSE
from ..review_decisions import REVIEW_PURPOSE
from ..routes import MODULES
from ..runtime import Runtime
from ..semantic_intake import SEMANTIC_INTAKE_PURPOSE
from ..source_catalog import CATALOG_PURPOSE
from .problems import problem

REGISTRATION = "/workbench/registration"
# Served as the JSON element ``#workbench-ontology-families``: the client declares no copy.
ONTOLOGY_FAMILIES = {
    "horizons": [[key, label, key in HELD_HORIZONS] for key, label in HORIZONS.items()],
    "applications": [
        [a.id, a.title, list(a.horizons), a.cross_domain_service] for a in APPLICATIONS.values()
    ],
}


def page(request: HttpRequest, rt: Runtime, route: str) -> HttpResponse:
    """The shell page or registration read of ``route`` for the signed-in owner; without a valid
    owner session the read is a 401 problem and a page redirects to sign-in."""
    try:
        context = account_forms.owner(request, rt)
    except SafeFailure:
        if route == REGISTRATION:
            return problem("unauthenticated", 401)
        response: HttpResponse = redirect("/signin?next=" + route)
        return response
    if route == REGISTRATION:
        return _registration(rt, context)
    return _module_page(request, rt, context, route)


def _registration(rt: Runtime, context: SecurityContext) -> HttpResponse:
    """The current registration body: buffered when it fits one release chunk, else streamed;
    each release point rechecks current authority (``RegistrationRead.release``)."""
    try:
        released = read_registration(
            rt.identity,
            context,
            rt.realm,
            rt.provider,
            rt.now,
            lambda: (rt.identity, rt.realm, rt.provider),
        ).release()
    except ReadFailure as error:
        return problem(error.code, error.status)
    if isinstance(released, bytes):
        return HttpResponse(released, content_type="application/json")
    return StreamingHttpResponse(released, content_type="application/json")


def _module_page(
    request: HttpRequest, rt: Runtime, context: SecurityContext, route: str
) -> HttpResponse:
    registration = catalog()
    module = route.rsplit("/", 1)[-1]
    response: HttpResponse = render(
        request,
        "workbench.html",
        {
            "title": MODULES.get(module, "Engineering workbench"),
            "modules": MODULES,
            # The one module list: the client reads it from this JSON element (no copy of its own).
            "module_list": list(MODULES.items()),
            "module": module,
            "realm": rt.realm,
            "scope": context.principal_scope_ref,
            "catalog_stage": registration.stage,
            "catalog_version": registration.version,
            "control_missing": rt.provider is None,
            # The signed-in owner's own tenant and the connected command realm (empty while no
            # command provider is connected): the command panels build their targets from these.
            "tenant": context.tenant_id,
            "command_realm": rt.command_provider.realm if rt.command_provider else "",
            # The fixed purpose of the recovery and barrier reads (empty while no owner is
            # connected).
            "operations_purpose": OPERATIONS_PURPOSE if rt.operations else "",
            # The fixed purpose of the job and budget reads and commands (empty while no job
            # owner is connected).
            "jobs_purpose": JOBS_PURPOSE if rt.jobs else "",
            # The fixed purpose of the suppression and recovery operations (empty while no
            # containment owner is connected).
            "containment_purpose": CONTAINMENT_PURPOSE if rt.containment else "",
            # The source catalog's purpose and the review-decision purpose (each empty while its
            # owner is not connected).
            "catalog_purpose": CATALOG_PURPOSE if rt.source_catalog else "",
            "review_purpose": REVIEW_PURPOSE if rt.review_decisions else "",
            # The candidate admission purpose (empty while no admission owner is connected).
            "admission_purpose": ADMISSION_PURPOSE if rt.admission else "",
            # The discovery campaign and metadata freshness purpose (empty while no discovery
            # owner is connected).
            "discovery_purpose": DISCOVERY_PURPOSE if rt.discovery else "",
            # The native schema and stream contract purpose (empty while no native-contract
            # owner is connected).
            "native_contracts_purpose": NATIVE_CONTRACTS_PURPOSE if rt.native_contracts else "",
            # The refresh schedule, run and evidence purpose (empty while no acquisition owner is
            # connected).
            "acquisition_purpose": ACQUISITION_PURPOSE if rt.acquisition else "",
            # The document extraction purpose (empty while no extraction owner is connected).
            "extraction_purpose": EXTRACTION_PURPOSE if rt.extraction else "",
            # The canonical commit purpose (empty while no commit owner is connected).
            "commits_purpose": COMMITS_PURPOSE if rt.commits else "",
            # The native handle read purpose (empty while no native handle owner is connected).
            "native_handles_purpose": NATIVE_HANDLES_PURPOSE if rt.native_handles else "",
            # The native acceptance purpose (empty while no native acceptance owner is connected).
            "native_acceptance_purpose": (
                NATIVE_ACCEPTANCE_PURPOSE if rt.native_acceptance else ""
            ),
            # The normalization purpose (empty while no normalization owner is connected).
            "normalization_purpose": NORMALIZATION_PURPOSE if rt.normalization else "",
            # The reconciliation purpose (empty while no reconciliation owner is connected).
            "reconciliation_purpose": RECONCILIATION_PURPOSE if rt.reconciliation else "",
            # The artifact lineage purpose (empty while no lineage owner is connected).
            "lineage_purpose": LINEAGE_PURPOSE if rt.causal_lineage else "",
            # The relation plan purpose (empty while no relation planner is connected).
            "relation_planning_purpose": RELATION_PLANNING_PURPOSE if rt.relation_planning else "",
            # The index purpose (empty while no index owner is connected).
            "indexes_purpose": INDEXES_PURPOSE if rt.indexes else "",
            # The release purpose (empty while no release owner is connected).
            "releases_purpose": RELEASES_PURPOSE if rt.generation_releases else "",
            # The candidate run purpose (empty while no candidate owner is connected).
            "candidates_purpose": RESOLUTION_CANDIDATES_PURPOSE if rt.resolution_candidates else "",
            # The repair purpose (empty while no repair owner is connected).
            "repairs_purpose": REPAIRS_PURPOSE if rt.repairs else "",
            # The stored content purpose (empty while no content owner is connected).
            "content_purpose": CONTENT_PURPOSE if rt.content_inspection else "",
            # The semantic intake purpose (empty while no semantic intake owner is connected).
            "semantic_intake_purpose": SEMANTIC_INTAKE_PURPOSE if rt.semantic_intake else "",
            # The ontology registry's purpose (empty while no registry owner is connected) and its
            # one family table: the eight horizons and the separate application map.
            "meaning_purpose": MEANING_PURPOSE if rt.ontology else "",
            "ontology_families": ONTOLOGY_FAMILIES,
        },
    )
    return response
