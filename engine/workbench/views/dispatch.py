"""The fixed callable of each workbench route and the transport checks every request passes.

``route_view(route)`` returns the one view the URL table mounts at ``route``. It refuses a request
whose resolved route, method or security route-table binding is not its own (405) and a
multi-process server (503), then hands the request to the shared command protocol, or (refusing
an engine-key header on a browser route) to the account page, the bundle file or the shell.
"""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import resolve

from ..routes import ACCOUNT, BINDINGS
from ..runtime import runtime
from . import (
    access,
    accounts,
    acquisition,
    admission,
    assets,
    bulk,
    causal_lineage,
    commands,
    commits,
    containment,
    content_inspection,
    discovery,
    economics,
    evaluation_design,
    evaluation_runs,
    extraction,
    filters,
    generation_releases,
    indexes,
    inventory,
    jobs,
    method_comparison,
    native_acceptance,
    native_contracts,
    native_handles,
    normalization,
    ontology_registry,
    operations,
    qualification,
    reconciliation,
    relation_planning,
    repairs,
    resolution_candidates,
    review_decisions,
    semantic_intake,
    semantic_knowledge,
    semantic_programs,
    semantic_proposals,
    semantic_rules,
    semantic_tasks,
    shell,
    source_catalog,
    task_configuration,
)
from .problems import problem

View = Callable[[HttpRequest], HttpResponse]


def route_view(route: str) -> View:
    """The view mounted at ``route``; it serves that route only."""

    def bound(request: HttpRequest, **_bound: str) -> HttpResponse:
        # A parameterised route's binding is read from ``resolve`` by its own view.
        actual = BINDINGS.get((route, request.method))
        if (
            ("{" not in route and request.path_info != route)
            or actual is None
            or getattr(request, "enargeia_route", None) is not actual.route
            or resolve(request.path_info).func is not bound
        ):
            return problem("method_not_allowed", 405)
        request.get_host()  # Django's configured host allowlist applies even to direct navigation.
        if request.META.get("wsgi.multiprocess", False):
            return problem("dependency_unavailable", 503)
        if route in operations.ROUTES:
            return operations.serve(request, runtime(), route)
        if route in jobs.ROUTES:
            return jobs.serve(request, runtime(), route)
        if route in ontology_registry.ROUTES:
            return ontology_registry.serve(request, runtime(), route)
        if route in inventory.ROUTES:
            return inventory.serve(request, runtime(), route)
        if route in containment.ROUTES:
            return containment.serve(request, runtime(), route)
        if route in source_catalog.ROUTES:
            return source_catalog.serve(request, runtime(), route)
        if route in review_decisions.ROUTES:
            return review_decisions.serve(request, runtime(), route)
        if route in admission.ROUTES:
            return admission.serve(request, runtime(), route)
        if route in discovery.ROUTES:
            return discovery.serve(request, runtime(), route)
        if route in native_contracts.ROUTES:
            return native_contracts.serve(request, runtime(), route)
        if route in acquisition.ROUTES:
            return acquisition.serve(request, runtime(), route)
        if route in extraction.ROUTES:
            return extraction.serve(request, runtime(), route)
        if route in commits.ROUTES:
            return commits.serve(request, runtime(), route)
        if route in native_handles.ROUTES:
            return native_handles.serve(request, runtime(), route)
        if route in native_acceptance.ROUTES:
            return native_acceptance.serve(request, runtime(), route)
        if route in semantic_intake.ROUTES:
            return semantic_intake.serve(request, runtime(), route)
        if route in semantic_knowledge.ROUTES:
            return semantic_knowledge.serve(request, runtime(), route)
        if route in task_configuration.ROUTES:
            return task_configuration.serve(request, runtime(), route)
        if route in semantic_tasks.ROUTES:
            return semantic_tasks.serve(request, runtime(), route)
        if route in economics.ROUTES:
            return economics.serve(request, runtime(), route)
        if route in evaluation_runs.ROUTES:
            return evaluation_runs.serve(request, runtime(), route)
        if route in method_comparison.ROUTES:
            return method_comparison.serve(request, runtime(), route)
        if route in normalization.ROUTES:
            return normalization.serve(request, runtime(), route)
        if route in reconciliation.ROUTES:
            return reconciliation.serve(request, runtime(), route)
        if route in causal_lineage.ROUTES:
            return causal_lineage.serve(request, runtime(), route)
        if route in relation_planning.ROUTES:
            return relation_planning.serve(request, runtime(), route)
        if route in indexes.ROUTES:
            return indexes.serve(request, runtime(), route)
        if route in generation_releases.ROUTES:
            return generation_releases.serve(request, runtime(), route)
        if route in resolution_candidates.ROUTES:
            return resolution_candidates.serve(request, runtime(), route)
        if route in repairs.ROUTES:
            return repairs.serve(request, runtime(), route)
        if route in content_inspection.ROUTES:
            return content_inspection.serve(request, runtime(), route)
        if route in evaluation_design.ROUTES:
            return evaluation_design.serve(request, runtime(), route)
        if route in semantic_rules.ROUTES:
            return semantic_rules.serve(request, runtime(), route)
        if route in semantic_proposals.ROUTES:
            return semantic_proposals.serve(request, runtime(), route)
        if route in semantic_programs.ROUTES:
            return semantic_programs.serve(request, runtime(), route)
        if route in bulk.ROUTES:
            return bulk.serve(request, runtime(), route)
        if route in access.ROUTES:
            return access.serve(request, runtime(), route)
        if route in filters.ROUTES:
            return filters.serve(request, runtime(), route)
        if route in qualification.ROUTES:
            return qualification.serve(request, runtime(), route)
        if route.startswith(commands.PREFIX):
            return commands.command(request, runtime(), route)
        if "HTTP_X_ENARGEIA_ENGINE_KEY" in request.META:
            if route == shell.REGISTRATION:
                return problem("forbidden", 403)
            return JsonResponse({"code": "ambiguous_authentication"}, status=400)
        if route in ACCOUNT:
            return accounts.page(request, runtime())
        if route.startswith("/workbench/assets/"):
            return assets.asset(route)
        return shell.page(request, runtime(), route)

    return bound
