"""Source catalog test support: C201 document builders, the catalog/review provider and fakes.

``catalog_object`` and ``source_group`` build exact C201 ``CatalogObject`` and ``SourceGroup``
documents (plain JSON) as a client submits them: the server-owned members carry placeholders the
catalog replaces. ``CatalogProvider`` is the injected ``CommandProvider``: per purpose, a grant of
that purpose's own operations only (the catalog purpose the C201-UI01/UI04 operations, the review
purpose the review-decision command; the protocol's own reads under both) with exactly their
catalog permissions, the owners' own target heads and an admitted fixture budget root.
``FixtureReviewTarget`` is a reviewable synthetic kind (``FixtureProfile``) with its authors, its
rubric and the evidence a review may cite. ``LosingCatalog`` applies its next effect and then loses
the answer. Fixture providers are engineered stand-ins, never current-control evidence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.review_decisions import EvidenceRole, Locator, ReviewSubject
from engine.security import SecurityContext
from engine.source_catalog import SourceCatalog
from engine.workbench.admission import ADMISSION_PURPOSE
from engine.workbench.admission import COMMANDS as ADMISSION_COMMANDS
from engine.workbench.admission import READS as ADMISSION_READS
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    Absence,
    BudgetRootState,
    Namespace,
    PathParameter,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.discovery import COMMANDS as DISCOVERY_COMMANDS
from engine.workbench.discovery import DISCOVERY_PURPOSE
from engine.workbench.discovery import READS as DISCOVERY_READS
from engine.workbench.registration import GrantScope
from engine.workbench.review_decisions import COMMAND as REVIEW_COMMAND
from engine.workbench.review_decisions import REVIEW_PURPOSE
from engine.workbench.source_catalog import (
    CATALOG_PURPOSE,
    COMMANDS,
    READS,
    SourceCatalogOwner,
)

Doc = dict[str, Any]
E201 = "urn:enargeia:phase2:E201:contracts:1"
REALM = "synthetic"
BUDGET_ROOT = "catalog-root"
ZERO = "0" * 64
PROTOCOL_OPERATIONS = frozenset({"e201_precondition_read", "e201_ops_1", "e201_ops_2"})
CATALOG_OPERATIONS = PROTOCOL_OPERATIONS | frozenset(READS) | frozenset(COMMANDS)
REVIEW_OPERATIONS = PROTOCOL_OPERATIONS | {REVIEW_COMMAND}
ADMISSION_OPERATIONS = (
    PROTOCOL_OPERATIONS | frozenset(ADMISSION_READS) | frozenset(ADMISSION_COMMANDS)
    | {"e201_authoring_read"}
)  # fmt: skip
DISCOVERY_OPERATIONS = (
    PROTOCOL_OPERATIONS | frozenset(DISCOVERY_READS) | frozenset(DISCOVERY_COMMANDS)
    | {"e201_authoring_read"}
)  # fmt: skip
FIXTURE_KIND = "FixtureProfile"
FIXTURE_SCHEMA = "urn:enargeia:test:fixture-profile:1"
FIXTURE_KIND_PERMISSION = "engine.meaning.read"


def _permissions(operations: frozenset[str]) -> frozenset[str]:
    return frozenset(catalog().operation(op).permission for op in operations)


PERMISSIONS = (
    _permissions(CATALOG_OPERATIONS)
    | _permissions(REVIEW_OPERATIONS)
    | _permissions(ADMISSION_OPERATIONS)
    | _permissions(DISCOVERY_OPERATIONS)
    | {FIXTURE_KIND_PERMISSION, "engine.catalog.read"}
)


def digest(hex_value: str = ZERO, subject: str = "selected_projection") -> Doc:
    return {"algorithm": "sha256", "hex": hex_value, "subject": subject}


def c201_ref(kind: str, identifier: str, version: str = "0", **digest_fields: str) -> Doc:
    return {"kind": kind, "id": identifier, "version": version, "digest": digest(**digest_fields)}


def evidence(kind: str, identifier: str, locator: str | None = None) -> Doc:
    return {"kind": kind, "id": identifier, "locator_id": locator}


def envelope() -> Doc:
    return {
        "id": "client-envelope",
        "schema_version": "client",
        "recorded_at": "2000-01-01T00:00:00Z",
        "producer_id": "client-producer",
        "retention_ref": c201_ref("RetentionClass", "metadata-retention", "1", subject="contract"),
        "input_refs": [evidence("metadata_observation", "seed-observation")],
    }


def native(namespace: str, literal: str, epoch: str = "e1") -> Doc:
    return {"namespace": namespace, "epoch": epoch, "literal": literal, "evidence_refs": []}


def catalog_object(
    kind: str = "dataset",
    names: Sequence[str] = ("Building permits",),
    *,
    identities: Sequence[Doc] = (),
    parents: Sequence[Doc] = (),
    prior: Doc | None = None,
    readiness: str = "discovered",
    health: str = "unknown",
) -> Doc:
    return {
        "envelope": envelope(),
        "ref": c201_ref(kind, "client-proposed"),
        "kind": kind,
        "names": list(names),
        "native_identities": list(identities),
        "parent_refs": list(parents),
        "authority_scope_claims": [],
        "metadata_observation_refs": [evidence("metadata_observation", "catalog-card")],
        "readiness": readiness,
        "health": health,
        "expected_prior_ref": prior,
    }


def revision(head: Mapping[str, Any], **changes: Any) -> Doc:
    """A revision of the recorded ``head`` document naming it as the expected prior."""
    body = {k: v for k, v in head.items()}
    body = {**body, "expected_prior_ref": head["ref"], **changes}
    return body


def source_group(
    members: Sequence[Doc], purpose: str = "permit refresh", *, ref: Doc | None = None
) -> Doc:
    return {
        "envelope": envelope(),
        "ref": ref or c201_ref("source_group", "client-proposed", subject="manifest"),
        "purpose": purpose,
        "selection_expression_ref": None,
        "members": list(members),
        "resolved_at": "2000-01-01T00:00:00Z",
        "membership_digest": digest(subject="manifest"),
        "authority_union": False,
    }


def grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> GrantScope:
    operations = {
        CATALOG_PURPOSE: CATALOG_OPERATIONS,
        REVIEW_PURPOSE: REVIEW_OPERATIONS,
        ADMISSION_PURPOSE: ADMISSION_OPERATIONS,
        DISCOVERY_PURPOSE: DISCOVERY_OPERATIONS,
    }.get(purpose, frozenset())
    scope = GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=purpose,
        operations=operations,
        permissions=PERMISSIONS,
        policy_epoch="5",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


@dataclass
class CatalogProvider:
    """The injected ``CommandProvider`` of the source catalog and review-decision tests."""

    owner: SourceCatalogOwner | None
    realm: str = REALM
    generation: int = 2
    root: BudgetRootState = "admitted"
    epoch: str = "5"
    removed: frozenset[str] = frozenset()  # permissions removed from every principal
    unknown: bool = False  # the current grant cannot be read (503)

    @property
    def complete_readiness(self) -> object | None:
        return None

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        if self.unknown:
            return None
        scope = grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def control_generation(self, tenant_id: str, now: datetime) -> int:
        return self.generation

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if self.owner is None:
            return None
        return self.owner.target_head(operation_id, path_parameters, scope)

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.root if budget_root_id == BUDGET_ROOT else "absent"

    def reconcile_absence(
        self, namespace: Namespace, fingerprint: str, now: datetime
    ) -> Absence | None:
        return None

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        return "available"

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        return None


def fixture_locator(identifier: str, version: str, hex_value: str, kind: str = FIXTURE_KIND) -> Doc:
    return {
        "schema_uri": FIXTURE_SCHEMA,
        "kind": kind,
        "id": identifier,
        "version": version,
        "digest": hex_value,
    }


@dataclass
class FixtureReviewTarget:
    """A reviewable synthetic kind: artifacts with their authors, one rubric, citable evidence."""

    permission: str = FIXTURE_KIND_PERMISSION
    artifacts: dict[str, tuple[str, str, frozenset[str]]] = field(default_factory=dict)
    evidence_ids: set[str] = field(default_factory=lambda: {"rubric", "impact", "readout"})
    refusals: list[str] = field(default_factory=list)  # the kind validator's codes
    independent: bool = True
    role_bound: bool = True  # an item answers only in the role it is (``rubric``, ...)
    roles: list[tuple[str, str]] = field(default_factory=list)  # (item id, role) as asked

    rubric = Locator(FIXTURE_SCHEMA, "ReviewRubric", "rubric", "1", "a" * 64)

    def add(self, identifier: str, version: str, hex_value: str, *authors: str) -> Doc:
        self.artifacts[identifier] = (version, hex_value, frozenset(authors))
        return fixture_locator(identifier, version, hex_value)

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        found = self.artifacts.get(cited.id)
        if found is None:
            return None
        version, hex_value, authors = found
        artifact = {
            "id": cited.id,
            "version": version,
            "kind": FIXTURE_KIND,
            "schema_version": "1",
            "digest": hex_value,
        }
        current = Locator(FIXTURE_SCHEMA, FIXTURE_KIND, cited.id, version, hex_value)
        return ReviewSubject(current, artifact, authors, self.rubric, self.independent)

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        self.roles.append((cited.id, role))
        if cited.id not in self.evidence_ids or cited.version is None or cited.digest is None:
            return None
        if self.role_bound and cited.id != role:
            return None  # the fixture's items are each citable only in their own role
        return {
            "id": cited.id,
            "version": cited.version,
            "kind": cited.kind,
            "schema_version": "1",
            "digest": cited.digest,
        }

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        return list(self.refusals)


def rubric_ref() -> Doc:
    r = FixtureReviewTarget.rubric
    return {
        "schema_uri": r.schema_uri,
        "kind": r.kind,
        "id": r.id,
        "version": r.version,
        "digest": r.digest,
    }


def review_input(candidate: Doc, decision: str = "approve", **changes: Any) -> Doc:
    """A ``ReviewInput`` over ``candidate`` citing the fixture rubric, impact and readout."""
    body = {
        "candidate_ref": candidate,
        "decision": decision,
        "rubric_ref": rubric_ref(),
        "readout_refs": [fixture_locator("readout", "1", "b" * 64, "Readout")],
        "impact_ref": fixture_locator("impact", "1", "c" * 64, "ImpactReport"),
        "remaining_obligation_refs": [],
    }
    return {**body, **changes}


class LosingCatalog(SourceCatalog):
    """A ``SourceCatalog`` whose next change, once armed, applies its effect and then loses the
    answer (a connection reset): the shared protocol must report the outcome unknown."""

    def __init__(self) -> None:
        super().__init__()
        self.armed = False

    def lose_next(self) -> None:
        self.armed = True

    def _answer(self, result: Any) -> Any:
        if self.armed:
            self.armed = False
            raise ConnectionResetError("the catalog's answer was lost after its effect")
        return result

    def create_object(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().create_object(*args, **kwargs))

    def create_group(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().create_group(*args, **kwargs))

    def resolve_group(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().resolve_group(*args, **kwargs))
