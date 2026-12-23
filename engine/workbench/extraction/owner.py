"""The C201-UI12 document, page, segment, extraction and locator owner on the shared protocol.

``ExtractionOwner`` installs the handlers of ``c201_ui12_5`` (plan an extraction of an exact
document version) and ``c201_ui12_6`` (record an independent review of an exact extraction
version) on the shared command registry (``with_handler`` only), each under the ``document
extraction`` purpose, so both run after the shared protocol's admission, idempotency, scope,
policy-epoch, control-generation and budget-root checks and the browser and API clients reach the
same handler. ``read_extraction`` serves the five reads (``c201_ui12_1``-``4``, ``7``) after the
same current-scope check.

Each handler decodes its closed E201 input (malformed, a region that is not a closed C201
``Selector`` or any stored text holding a NUL: 400 with every field pointer) and hands it,
with the caller's realm and server-derived principal and tenant, to ``engine.extraction``, whose
refusal comes before any change: absent 404 (another tenant's record is absent), forbidden 403,
stale head or changed artifact 409, invalid meaning 422, unknown current authority 503. A plan's
processor admission is the one F1 ``UseEvaluation`` the guard's ``authority_refs`` cites, as the
unversioned reference an F1 evaluation is (the use review of the ``extract`` act, judged again by
the one evaluator); its budget root is the guard's. Segment and page reads serve extracted text
(segment literals, page labels) only while ``DocumentExtractions.text_access`` permits: evidence
no longer retained, altered or withheld under F6 makes it ``unavailable`` (``text_unavailable``),
restricted access or an admission that no longer permits ``policy_omitted``
(``text_withheld``), each a partial page whose withheld documents carry a projection digest
(ADR-159 §1). Nothing is connected in the shipped runtime (``Runtime.extraction`` is ``None``):
every UI12 route refuses with a typed 503 (ADR-158).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.admission import EVALUATION_KIND, EVALUATION_SCHEMA
from engine.codec import escape
from engine.extraction import (
    DOCUMENT_KIND,
    RUN_KIND,
    SCHEMA_OF,
    DocumentExtractions,
    ExtractionRefusal,
    PlanInput,
    selector_problems,
)
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from ..registration import GrantScope
from ..resources import E201, page, query_parameters
from . import projection

EXTRACTION_PURPOSE: Final = "document extraction"
READS: Final = ("c201_ui12_1", "c201_ui12_2", "c201_ui12_3", "c201_ui12_4", "c201_ui12_7")
COMMANDS: Final = ("c201_ui12_5", "c201_ui12_6")
PLAN_MEMBERS: Final = (
    "document_ref",
    "page_indices",
    "region_selectors",
    "extractor_ref",
    "output_schema_ref",
    "method",
    "expected_representation_digest",
    "max_pages",
)
REVIEW_MEMBERS: Final = (
    "candidate_ref",
    "decision",
    "rubric_ref",
    "readout_refs",
    "impact_ref",
    "remaining_obligation_refs",
)
PLAN_METHODS: Final = ("native_text", "table_parse", "ocr", "manual_review")
REVIEW_DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_HEX: Final = frozenset("0123456789abcdef")


def _refused(refusal: ExtractionRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _exact(value: Ref, kind: str, code: str) -> tuple[str, str, str]:
    if (
        value.version is None
        or value.digest is None
        or value.kind != kind
        or value.schema_uri != SCHEMA_OF[kind]
    ):
        raise CommandRefusal("invalid_semantics", 422, f"{code}_not_exact")
    return (value.id, value.version, value.digest)


def _nul_pointers(value: object, pointer: str) -> list[str]:
    """Every pointer of ``value`` at which a string or member name holds a NUL (the stored text
    of every owner never does: ADR-151)."""
    if type(value) is str:
        return [pointer] if "\x00" in value else []
    found: list[str] = []
    if type(value) is dict:
        for name, item in value.items():
            if type(name) is str and "\x00" in name:
                found.append(pointer)
            found += _nul_pointers(item, f"{pointer}/{escape(str(name))}")
    elif type(value) is list:
        for index, item in enumerate(value):
            found += _nul_pointers(item, f"{pointer}/{index}")
    return found


def decode_plan(plain: object) -> tuple[PlanInput, Ref]:
    """A closed E201 ``ExtractionPlanRequest`` at ``/input`` (400 with every field error, a
    region selector that is not a closed C201 ``Selector`` and a NUL in any text included); the
    document reference must be an exact C201 ``DocumentObservation`` version (422)."""
    reader = FieldReader()
    for at in _nul_pointers(plain, "/input"):
        reader.fail(at, "nul_character")
    got = reader.members(plain, "/input", PLAN_MEMBERS)
    document = reader.ref(got.get("document_ref"), "/input/document_ref")
    extractor = reader.ref(got.get("extractor_ref"), "/input/extractor_ref")
    schema = reader.ref(got.get("output_schema_ref"), "/input/output_schema_ref")
    pages = reader.items(got.get("page_indices"), "/input/page_indices", 1000)
    if "page_indices" in got and not pages:
        reader.fail("/input/page_indices", "min_items")
    for index, value in enumerate(pages):
        if type(value) is not int or value < 0:
            reader.fail(f"/input/page_indices/{index}", "minimum")
    regions = reader.items(got.get("region_selectors"), "/input/region_selectors")
    for index, value in enumerate(regions):
        if type(value) is not dict:
            reader.fail(f"/input/region_selectors/{index}", "type")
        elif selector_problems(value):
            reader.fail(f"/input/region_selectors/{index}", "selector")
    method = got.get("method")
    if "method" in got and method not in PLAN_METHODS:
        reader.fail("/input/method", "enum")
    digest = got.get("expected_representation_digest")
    if "expected_representation_digest" in got and not (
        type(digest) is str and len(digest) == 64 and set(digest) <= _HEX
    ):
        reader.fail("/input/expected_representation_digest", "pattern")
    bound = got.get("max_pages")
    if "max_pages" in got and (type(bound) is not int or not 1 <= bound <= 1000):
        reader.fail("/input/max_pages", "range")
    reader.done("extraction_plan_shape")
    exact = _exact(document, DOCUMENT_KIND, "document_ref")
    for name, ref in (("extractor_ref", extractor), ("output_schema_ref", schema)):
        if ref.version is None or ref.digest is None:
            raise CommandRefusal("invalid_semantics", 422, f"{name}_not_exact")
    given = PlanInput(
        exact,
        tuple(int(i) for i in pages),
        tuple(dict(r) for r in regions),
        extractor.wire(),
        schema.wire(),
        str(method),
        str(digest),
        bound if type(bound) is int else 0,
    )
    return given, document


def decode_review(plain: object) -> dict[str, Any]:
    """A closed E201 ``ReviewInput`` at ``/input`` (400 with every field error); its candidate
    must be an exact C201 ``ExtractionRun`` version (422)."""
    reader = FieldReader()
    for at in _nul_pointers(plain, "/input"):
        reader.fail(at, "nul_character")
    got = reader.members(plain, "/input", REVIEW_MEMBERS)
    candidate = reader.ref(got.get("candidate_ref"), "/input/candidate_ref")
    rubric = reader.ref(got.get("rubric_ref"), "/input/rubric_ref")
    impact = reader.ref(got.get("impact_ref"), "/input/impact_ref")
    readouts = reader.refs(got.get("readout_refs"), "/input/readout_refs")
    obligations = reader.refs(
        got.get("remaining_obligation_refs"), "/input/remaining_obligation_refs"
    )
    decision = got.get("decision")
    if "decision" in got and decision not in REVIEW_DECISIONS:
        reader.fail("/input/decision", "enum")
    reader.done("review_input_shape")
    return {
        "candidate": _exact(candidate, RUN_KIND, "candidate_ref"),
        "decision": str(decision),
        "rubric": rubric.wire(),
        "impact": impact.wire(),
        "readouts": [r.wire() for r in readouts],
        "obligations": [o.wire() for o in obligations],
    }


def processor_admission(invocation: Invocation) -> str:
    """The one F1 ``UseEvaluation`` the guard's ``authority_refs`` cites (422 otherwise), cited
    exactly as it is: an F1 evaluation is unversioned, so a citation with a version or digest
    names no recorded evaluation (422 ``processor_admission_not_exact``; ADR-159 §7)."""
    cited = [
        r
        for r in invocation.context.guard.authority_refs
        if r.kind == EVALUATION_KIND and r.schema_uri == EVALUATION_SCHEMA
    ]
    if len(cited) != 1:
        raise CommandRefusal("invalid_semantics", 422, "processor_admission_missing")
    if cited[0].version is not None or cited[0].digest is not None:
        raise CommandRefusal("invalid_semantics", 422, "processor_admission_not_exact")
    return cited[0].id


class ExtractionOwner:
    """The owner of the C201-UI12 handlers and reads (module docstring)."""

    def __init__(self, extractions: DocumentExtractions, operations: Catalog) -> None:
        self.extractions = extractions
        self.operations = operations

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's two handlers, each under the extraction purpose."""
        handlers: dict[str, CommandHandler] = {
            "c201_ui12_5": self.plan,
            "c201_ui12_6": self.review,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=EXTRACTION_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """Both commands are collection commands (collection admission): no item head."""
        return None

    def plan(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui12_5``: a planned extraction run of an exact document version."""
        tenant = _tenant(invocation)
        given, _ = decode_plan(invocation.input)
        admission = processor_admission(invocation)
        try:
            run = self.extractions.plan(
                invocation.realm,
                given,
                tenant_id=tenant,
                admission_id=admission,
                budget_root_id=invocation.context.guard.budget_root_id,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except ExtractionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.run_ref(run)
        return OwnerResult(
            target_ref=result,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "planned extraction run", None),
            result_refs=(result,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def review(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui12_6``: an independent decision on the exact current extraction version."""
        tenant = _tenant(invocation)
        given = decode_review(invocation.input)
        try:
            recorded = self.extractions.review(
                invocation.realm,
                given["candidate"],
                given["decision"],
                tenant_id=tenant,
                rubric=given["rubric"],
                readouts=given["readouts"],
                impact=given["impact"],
                obligations=given["obligations"],
                reviewer=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except ExtractionRefusal as refusal:
            raise _refused(refusal) from None
        run = self.extractions.run(invocation.realm, recorded.run_id, tenant_id=tenant)
        if run is None:  # the review was just recorded on it; never reached
            raise CommandRefusal("dependency_unavailable", 503, "extraction_absent")
        result = projection.review_ref(recorded)
        return OwnerResult(
            target_ref=projection.run_ref(run),
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "review", None),
            result_refs=(result,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        """One of the five reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if operation_id == "c201_ui12_7":
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            return self._locator(realm, tenant, identifier, grant, now)
        document = self.extractions.document(realm, identifier, tenant_id=tenant)
        if document is None:
            raise CommandRefusal("absent", 404, "document_absent")
        runs = self.extractions.runs_of(realm, identifier, tenant_id=tenant)
        if operation_id == "c201_ui12_1":
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            retained, readable = self.extractions.evidence_state(realm, identifier,
                                                                 tenant_id=tenant)  # fmt: skip
            return {
                "state": projection.document_state(
                    document, retained, readable, runs, grant, self.operations, now
                ),
                "document": dict(document.document),
            }
        cursor, limit, only = query_parameters(query)
        omissions: list[str] = []
        items: list[tuple[str, dict[str, Any]]] = []
        for run in runs:
            if operation_id == "c201_ui12_2":
                items += self._pages(realm, tenant, run, now, omissions)
            elif operation_id == "c201_ui12_3":
                items += self._segments(realm, tenant, run, now, omissions)
            else:
                items += [(f"{run.run_id}@{v['ref']['version']}", dict(v)) for v in run.versions]
        kind = {"c201_ui12_2": "PagePage", "c201_ui12_3": "SegmentPage"}.get(
            operation_id, "ExtractionPage"
        )
        return _list(items, cursor, limit, only, grant, kind, omissions)

    def _access(self, realm: str, tenant: str, run: Any, now: datetime) -> str:
        try:
            return self.extractions.text_access(realm, run.run_id, tenant_id=tenant, now=now)
        except ExtractionRefusal as refusal:
            raise _refused(refusal) from None

    def _pages(
        self, realm: str, tenant: str, run: Any, now: datetime, omissions: list[str]
    ) -> list[tuple[str, dict[str, Any]]]:
        """The run's pages; a printed label is extracted text, withheld like a literal."""
        if not run.pages:
            return []
        access = self._access(realm, tenant, run, now)
        shown: list[tuple[str, dict[str, Any]]] = []
        for page_document in run.pages:
            document = dict(page_document)
            if access != "permitted" and document["publisher_page_label"] is not None:
                document["publisher_page_label"] = None
                _omit(omissions, access)
            shown.append((document["envelope"]["id"], document))
        return shown

    def _segments(
        self, realm: str, tenant: str, run: Any, now: datetime, omissions: list[str]
    ) -> list[tuple[str, dict[str, Any]]]:
        if not run.segments:
            return []
        access = self._access(realm, tenant, run, now)
        shown: list[tuple[str, dict[str, Any]]] = []
        for segment in run.segments:
            document = dict(segment)
            if access != "permitted" and document["text"] is not None:
                state = "unavailable" if access == "unavailable" else "policy_omitted"
                document["text"], document["text_state"] = None, state
                document["ref"] = projection.withheld_ref(document)
                _omit(omissions, access)
            shown.append((document["envelope"]["id"], document))
        return shown

    def _locator(
        self, realm: str, tenant: str, identifier: str, grant: GrantScope, now: datetime
    ) -> dict[str, Any]:
        found = self.extractions.locator(realm, identifier, tenant_id=tenant)
        if found is None:
            raise CommandRefusal("absent", 404, "locator_absent")
        try:
            resolution = self.extractions.resolve(realm, identifier, tenant_id=tenant)
        except ExtractionRefusal as refusal:
            raise _refused(refusal) from None
        document = dict(found.locator) | {"resolution": resolution.status}
        return {
            "state": projection.locator_state(found, resolution, grant, now),
            "document": document,
        }


def _omit(omissions: list[str], access: str) -> None:
    name = "text_unavailable" if access == "unavailable" else "text_withheld"
    if name not in omissions:
        omissions.append(name)


def _list(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: list[str],
) -> dict[str, Any]:
    kept = [(k, d) for k, d in items if only is None or k == only or k.startswith(f"{only}@")]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if shown and start + limit < len(kept) else None
    return page([d for _, d in shown], more, omissions, grant, kind)


def read_extraction(
    service: CommandService,
    owner: ExtractionOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI12 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, EXTRACTION_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "document_extraction_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
