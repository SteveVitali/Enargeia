"""The E201 saved-filter owner: closed ``FilterDraft`` records and their exact reads (ADR-212 §6).

``FiltersOwner`` installs the handler of ``e201_filters_create`` on the shared command registry
(``with_handler`` only) under the ``catalog filters`` purpose; ``read_filter`` serves
``e201_filters_read``. A filter is a closed E201 ``FilterDraft``: a resource kind, at most 20
clauses over the closed field and operator vocabularies (at most 50 values each) and one of the
closed sorts. The server assigns the identity: the operator's optional ``id`` member is not part
of the closed draft, so the first filter is ``first-filter`` and each later one a fresh opaque
identifier; a draft is immutable once recorded (a new draft is a new filter). Each filter
belongs to the creating tenant and realm only; another tenant's filter is absent.

The draft is a stored selection, not an evaluated one: no selection is resolved here and nothing
grants access. A selection that would expand to source-group members or a bulk manifest is the
owners' work behind their own seams (D-DISC01A-6, D-ADMIN02-4). In process (D-ADMIN02-3);
Django-free. ``Runtime.filters`` is ``None`` in the shipped runtime: every route is a typed 503.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.security import SecurityContext, new_identifier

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
from ..resources import E201, digest_of

FILTERS_PURPOSE: Final = "catalog filters"
READS: Final = ("e201_filters_read",)
COMMANDS: Final = ("e201_filters_create",)
FILTER_KIND: Final = "FilterDraft"
FIRST_FILTER: Final = "first-filter"
FIELDS: Final = frozenset(
    {"kind", "family", "jurisdiction", "publisher", "health", "readiness", "state", "owner",
     "ontology_module", "source_group", "due_before", "created_after"}
)  # fmt: skip
OPERATORS: Final = frozenset({"eq", "in", "before", "after"})
SORTS: Final = frozenset({"updated_desc_id", "created_desc_id", "name_asc_id", "due_asc_id"})
CLAUSES_MAX: Final = 20
VALUES_MAX: Final = 50
FILTERS_PER_TENANT: Final = 1000
_ID_MAX: Final = 256


@dataclass(frozen=True, slots=True)
class SavedFilter:
    filter_id: str
    tenant_id: str
    realm: str
    author_id: str
    draft: Mapping[str, Any]
    recorded_at: datetime
    command_id: str

    @property
    def digest(self) -> str:
        return digest_of(dict(self.draft))

    def ref(self) -> Ref:
        return Ref(E201, FILTER_KIND, self.filter_id, "1", self.digest)

    def document(self) -> dict[str, Any]:
        draft = self.draft
        return {
            "resource_kind": draft["resource_kind"],
            "clauses": [
                {"field": c["field"], "operator": c["operator"], "values": list(c["values"])}
                for c in draft["clauses"]
            ],
            "sort": draft["sort"],
        }


def decode_filter(plain: object, pointer: str = "/input") -> dict[str, Any]:
    """The closed E201 ``FilterDraft`` at ``pointer``, as a fresh plain copy (400 otherwise)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, ("resource_kind", "clauses", "sort"))
    kind = reader.text(got.get("resource_kind"), f"{pointer}/resource_kind")
    clauses: list[dict[str, Any]] = []
    texts = [kind]
    listed = reader.items(got.get("clauses", []), f"{pointer}/clauses", CLAUSES_MAX)
    for index, item in enumerate(listed):
        here = f"{pointer}/clauses/{index}"
        fields = reader.members(item, here, ("field", "operator", "values"))
        name, operator = fields.get("field"), fields.get("operator")
        if "field" in fields and (type(name) is not str or name not in FIELDS):
            reader.fail(f"{here}/field", "enum")
        if "operator" in fields and (type(operator) is not str or operator not in OPERATORS):
            reader.fail(f"{here}/operator", "enum")
        raw = reader.items(fields.get("values", []), f"{here}/values", VALUES_MAX)
        if "values" in fields and type(fields["values"]) is list and not raw:
            reader.fail(f"{here}/values", "min_items")
        values = [reader.text(v, f"{here}/values/{i}") for i, v in enumerate(raw)]
        texts.extend(values)
        clauses.append({"field": name, "operator": operator, "values": values})
    sort = got.get("sort")
    if "sort" in got and (type(sort) is not str or sort not in SORTS):
        reader.fail(f"{pointer}/sort", "enum")
    for value in texts:
        if "\x00" in value:
            reader.fail(pointer, "nul_character")
            break
    reader.done("filter_draft_shape")
    return {"resource_kind": kind, "clauses": clauses, "sort": sort}


class FiltersOwner:
    """The owner of the saved-filter handler and read (module docstring)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._filters: dict[tuple[str, str, str], SavedFilter] = {}

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        handler: CommandHandler = self.create
        return registry.with_handler("e201_filters_create", handler, purpose=FILTERS_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return None  # a collection command: its admission has no resource head

    def filters(self, realm: str, tenant_id: str) -> tuple[SavedFilter, ...]:
        with self._lock:
            return tuple(
                f for (r, t, _), f in self._filters.items() if (r, t) == (realm, tenant_id)
            )

    def create(self, invocation: Invocation) -> OwnerResult:
        """``e201_filters_create``: record one closed draft under a server-assigned identity."""
        tenant = invocation.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        draft = decode_filter(invocation.input)
        with self._lock:
            mine = [k for k in self._filters if k[:2] == (invocation.realm, tenant)]
            if len(mine) >= FILTERS_PER_TENANT:
                raise CommandRefusal("capacity", 429, "filters_full")
            identifier = FIRST_FILTER if not mine else new_identifier("filter")
            saved = SavedFilter(
                identifier,
                tenant,
                invocation.realm,
                invocation.principal_id,
                draft,
                invocation.now,
                invocation.command_id,
            )
            self._filters[invocation.realm, tenant, identifier] = saved
        ref = saved.ref()
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "saved filter", None),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def read(self, grant: GrantScope, identifier: str, query: Mapping[str, str]) -> dict[str, Any]:
        tenant = grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        with self._lock:
            saved = self._filters.get((grant.realm, tenant, identifier))
        if saved is None:
            raise CommandRefusal("absent", 404, "filter_absent")
        return saved.document()


def read_filter(
    service: CommandService,
    owner: FiltersOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve ``e201_filters_read`` for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, FILTERS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "filters_unavailable")
    return owner.read(grant, identifier, query)
