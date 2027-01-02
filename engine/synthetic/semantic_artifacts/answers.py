"""What the existing owners are told when they judge the journey's semantic bodies.

Each owner's static rules read other records through its own registries and seams. The classes
here answer those questions from the journey's bodies alone, by exact identity: nothing is
recorded in a store, no clock, network or database is asked, and a body the selection does not
hold is answered as absent. What an owner takes only as a statement is answered from the body
that states it:

* a grain, from the ``grain`` and ``namespace`` claims of the profile it is attributed to;
* the endpoint types of a relation, from the relation descriptor's own purpose;
* a workload binding, when it is the one binding the evidence views state (its files are hashed
  by ``workload_file_problems``).

A key authority (which issuer controls a key namespace) is stated by no body: only the exact
pinned ones are let through, and each stays a finding (``UNRESOLVED_IN_SOURCE``), never a
verified statement. An answer here is never current authority, use permission or review.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, cast

from engine.codec import C202ArtifactRef, verify_fixture_identity
from engine.semantic_knowledge import ProfileState, ProfileVersion, SourceProfiles
from engine.semantic_programs import is_artifact_ref
from engine.semantic_proposals import (
    JoinabilityProposals,
    ProposalRefusal,
    RecordState,
    Resolver,
    Version,
)
from engine.semantic_rules import Recorded, SemanticRules, Standing, freeze, plain
from engine.synthetic.execution_journey import utc_instant
from engine.task_configuration import ConfigurationRefusal, TaskConfigurations, decode_budget

from .bodies import HeldBody, JourneyBodies
from .other_producers import SOURCE_DOCUMENT
from .source import RELATIONS

# The one tenant the bodies are answered for, and who is said to have recorded them.
TENANT: Final = "synthetic-journey-tenant"
AUTHOR: Final = "synthetic-journey-author"
RULE_KINDS: Final = ("SemanticRule", "TransformRule", "OperatorRegistryVersion", "EmissionRule")
NAMESPACE_PREFIX: Final = "D203:"
ISSUER: Final = "synthetic-publisher"
KEY_NAMESPACES: Final = frozenset(NAMESPACE_PREFIX + name for name in RELATIONS)


@dataclass(frozen=True, slots=True)
class HeldDecision:
    """A review decision body, as a decision book hands one out."""

    document: Mapping[str, Any]

    def body(self) -> dict[str, Any]:
        copied: dict[str, Any] = plain(self.document)
        return copied


class JourneyAnswers:
    """Every seam the owners ask, over one selection's bodies (module docstring)."""

    def __init__(self, bodies: JourneyBodies) -> None:
        self.bodies = bodies

    # --- identity --------------------------------------------------------------------------

    def holds(self, ref: Any) -> bool:
        return self.bodies.find(ref) is not None or ref == SOURCE_DOCUMENT

    def standing(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> Standing:
        """``PinnedArtifacts``: the exact body is held as fixture text, or it is absent."""
        return "reviewed" if self.holds(plain(ref)) else "absent"

    def view(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> tuple[Mapping[str, Any], str] | None:
        """``EvidenceSource``: the exact evidence view."""
        found = self.bodies.find(plain(ref))
        if found is None or found.kind != "SemanticEvidenceView":
            return None
        return found.body, "valid"

    def rule(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """``EmissionRules``: the exact emission rule."""
        found = self.bodies.find(plain(ref))
        return None if found is None or found.kind != "EmissionRule" else found.body

    def profile(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> Mapping[str, Any] | None:
        """``BudgetProfiles``: the exact budget profile."""
        found = self.bodies.find(plain(ref))
        return None if found is None or found.kind != "BudgetProfile" else found.body

    def decisions(self, realm: str, tenant_id: str | None) -> tuple[HeldDecision, ...]:
        """``ReviewDecisionBook``: the journey's review decisions, in journey order."""
        return tuple(HeldDecision(d.body) for d in self.bodies.of_kind("SemanticReviewDecision"))

    # --- references and statements ----------------------------------------------------------

    def resolves(self, realm: str, tenant_id: str, member: str, ref: Any) -> bool:
        """``CitedReferences``, ``ProfileReferences`` and ``ProposalReferences``."""
        value = plain(ref)
        if is_artifact_ref(value):
            return self.holds(value)
        if member == "workload_binding":
            return bool(value == plain(self.workload_binding()))
        if member == "grain":
            return self._states_grain(value)
        if member == "relation_endpoints":
            return self._states_endpoints(value)
        if member == "key_authority":
            return bool(value["issuer"] == ISSUER and value["namespace"] in KEY_NAMESPACES)
        return False

    def basis(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> str | None:
        """No ontology extension is proposed, so no independent evidence basis is stated."""
        return None

    def workload_binding(self) -> Any:
        return self.bodies.of_kind("SemanticEvidenceView")[0].body["workload_binding"]

    def _states_grain(self, value: Mapping[str, Any]) -> bool:
        found = self.bodies.find(value["grain_ref"])
        if found is None or found.kind != "SemanticMappingProfile":
            return False
        claims = {c["dimension"]: c for c in found.body["claims"]}
        return bool(
            claims["grain"]["claim_id"] == f"{value['grain']}-grain"
            and claims["namespace"]["statement"] == NAMESPACE_PREFIX + value["grain"]
        )

    def _states_endpoints(self, value: Mapping[str, Any]) -> bool:
        found = self.bodies.find(value["relation_predicate_ref"])
        subjects, targets = value["allowed_subject_types"], value["allowed_target_types"]
        if found is None or len(subjects) != 1 or len(targets) != 1:
            return False
        stated = f"Registered source_link {subjects[0]} -> {targets[0]};"
        return str(found.body["purpose"]).startswith(stated)


def _recorded(held: HeldBody, at: datetime) -> Recorded:
    return Recorded(
        held.kind, held.id, TENANT, freeze(held.ref), AUTHOR, held.id, held.id, at,
        freeze(held.body),
    )  # fmt: skip


def _version(held: HeldBody, at: datetime) -> Version:
    return Version(freeze(held.ref), AUTHOR, held.id, at, freeze(held.body))


class JourneyRules(SemanticRules):
    """The rule owner reading the journey's rules and registry; its own checks are unchanged."""

    def __init__(self, answers: JourneyAnswers, at: datetime) -> None:
        super().__init__(answers)
        self._bodies, self._at = answers.bodies, at

    def record(self, realm: str, kind: str, record_id: str, *, tenant_id: str) -> Recorded | None:
        held = self._bodies.named(kind, record_id) if kind in RULE_KINDS else None
        return None if held is None else _recorded(held, self._at)

    def records(self, realm: str, kind: str, *, tenant_id: str) -> tuple[Recorded, ...]:
        return tuple(_recorded(h, self._at) for h in self._bodies if h.kind == kind)

    def citation_depth(self, realm: str, recorded: Recorded) -> int:
        return 1  # the depth is the owner's stored one; every body here was authored together


class JourneyProfiles(SourceProfiles):
    """The profile owner reading the journey's profiles and their recorded decisions."""

    def __init__(self, answers: JourneyAnswers, at: datetime) -> None:
        super().__init__(answers, cast(Any, answers), references=answers, clock=lambda: at)
        self._answers, self._at = answers, at

    def profile(self, realm: str, profile_id: str, *, tenant_id: str) -> ProfileState | None:
        held = self._answers.bodies.named("SemanticMappingProfile", profile_id)
        if held is None:
            return None
        version = ProfileVersion(freeze(held.ref), AUTHOR, held.id, self._at, freeze(held.body))
        return self._state(realm, tenant_id, profile_id, (version,), set(), ())


class JourneyResolver(Resolver):
    """The proposal owner's resolver, going on past what the closing legs report on their own:
    an ontology reference it refuses is kept in ``refused`` and an unreviewed source profile is
    reported by the joinability leg (``reviewed``), so the rules behind both are still judged."""

    refused: list[tuple[str, str, ProposalRefusal]]  # (pointer, identifier, refusal)

    def ontology_ref(self, realm: str, ref: Any, pointer: str) -> None:
        try:
            super().ontology_ref(realm, ref, pointer)
        except ProposalRefusal as refusal:
            self.refused.append((pointer, str(ref["id"]), refusal))

    def reviewed(self, realm: str, ref: Any, pointer: str) -> bool:
        """The owner's own answer."""
        return super().profile_reviewed(realm, TENANT, ref, pointer)

    def profile_reviewed(self, realm: str, tenant_id: str, ref: Any, pointer: str) -> bool:
        super().profile_reviewed(realm, tenant_id, ref, pointer)  # still refuses an unknown one
        return True


class JourneyJoins(JoinabilityProposals):
    """The joinability owner reading the journey's proposals, each at the status it states (that
    a mere opportunity is not reviewed is ``review:decisions``'s: the owner asks it at the act)."""

    def __init__(self, resolver: Resolver, answers: JourneyAnswers, at: datetime) -> None:
        super().__init__(resolver, cast(Any, answers), clock=lambda: at)
        self._answers, self._at = answers, at

    def proposal(self, realm: str, proposal_id: str, *, tenant_id: str) -> RecordState | None:
        held = self._answers.bodies.named("JoinabilityProposal", proposal_id)
        if held is None:
            return None
        versions, status = (_version(held, self._at),), str(held.body["status"])
        return RecordState(held.id, tenant_id, held.kind, versions, status, (), ())


class JourneyConfigurations(TaskConfigurations):
    """The task-policy owner over the journey's budget. The owner recomputes a budget's identity
    with its own digest profile; a journey budget is identified by the declared fixture codec, so
    that one step is the codec's fixture check here. The decoding and the expiry are the same."""

    def budget(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> dict[str, Any]:
        raw = self.budgets.profile(realm, tenant_id, ref)
        if raw is None:
            raise ConfigurationRefusal("invalid", "budget_unresolved", "/budget_ref")
        body: dict[str, Any] = decode_budget(plain(raw))
        verify_fixture_identity(C202ArtifactRef(**plain(ref)), body)
        if utc_instant(body["expires_at"]) <= now:
            raise ConfigurationRefusal("conflict", "budget_expired", "/budget_ref")
        return body
