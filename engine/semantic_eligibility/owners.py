"""``LandedOwners``: the check's ``ChainOwners`` over the landed registries.

Every record is read from its one owner by exact reference and its digest recomputed here under
that owner's own identity (``Held.sealed``; an evaluation binding under
``engine.evaluation_design.digest_of``, the identity its registry assigned). Nothing is stored
and nothing is judged twice in another way: the compiled closure is judged by
``SemanticPrograms.rejudge``, a join by ``JoinContracts.current_use``, a policy by
``TaskConfigurations.policy_omissions`` and an evaluation by ``EvaluationRuns.current_reliance``.

These registries are in process, each under its own lock: none of them is isolated by the
caller's transaction (ADR-265 §6, D-SEM04E-2). An owner's refusal is mapped to this check's
(``unavailable`` stays unavailable: the owner could not judge); anything else it raises is the
caller's ``answered``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from engine.evaluation_design import digest_of
from engine.evaluation_runs import EvaluationRuns, RunRefusal
from engine.semantic_programs import ProgramRefusal, SemanticPrograms
from engine.semantic_programs import Recorded as ProgramRecord
from engine.semantic_proposals import ProposalRefusal, meaning_lineage
from engine.semantic_rules import same
from engine.task_configuration import POLICY_KIND, ConfigurationRefusal, TaskConfigurations

from .records import (
    CompiledHeld,
    DecidedSubject,
    EligibilityRefusal,
    EvaluationHeld,
    Held,
    JoinHeld,
    PolicyHeld,
    Ref,
    RefusalKind,
)
from .vocabulary import CHARTER_SUPERSEDED, NAMED_ONLY

_OWNER_REFUSALS = (ProgramRefusal, ProposalRefusal, ConfigurationRefusal, RunRefusal)


def _judged[Answer](ask: Callable[[], Answer], pointer: str) -> Answer:
    """An owner's own judgement: its refusal says the record does not hold now (``stale``; or
    ``forbidden``), or that it could not judge (``unavailable``, a misconfigured owner too)."""
    try:
        return ask()
    except _OWNER_REFUSALS as refusal:
        kind: RefusalKind = "stale"
        if refusal.kind in ("unavailable", "misconfigured"):
            kind = "unavailable"
        elif refusal.kind == "forbidden":
            kind = "forbidden"
        raise EligibilityRefusal(kind, refusal.code, pointer) from None


def _held(record: ProgramRecord) -> Held:
    return Held.sealed(record.document(), frozenset({record.author_id}), record.recorded_at)


def _decided(
    versions: Sequence[Any], refs: Sequence[Ref], decisions: Sequence[Mapping[str, Any]]
) -> DecidedSubject:
    """``refs``: the versions a decision may name; ``versions``: the subject's, oldest first."""
    authors: dict[tuple[str, str], frozenset[str]] = {}
    seen: frozenset[str] = frozenset()
    for version in versions:
        seen |= {version.author_id}
        authors[(str(version.ref["id"]), str(version.ref["version"]))] = seen
    held = tuple(
        Held.sealed(d, frozenset({str(d["reviewer_id"])}))
        for d in decisions
        if any(same(d["subject_ref"], r) for r in refs)
    )
    return DecidedSubject(tuple(refs), authors, held)


@dataclass(frozen=True, slots=True)
class LandedOwners:
    programs: SemanticPrograms
    configurations: TaskConfigurations
    evaluations: EvaluationRuns

    def compiled(self, realm: str, tenant_id: str, program_ref: Ref) -> CompiledHeld | None:
        found = self.programs.resolve(realm, program_ref, tenant_id=tenant_id)
        if found is None:
            return None
        record = found.compile_record.document()
        manifest = self.programs.compiler.manifests.resolve(
            realm, record["dependency_manifest_ref"], tenant_id=tenant_id
        )
        wanted = record["proposal_ref"]
        state = self.programs.compiler.mappings.proposal(realm, wanted["id"], tenant_id=tenant_id)
        versions = () if state is None else state.versions
        upto = next((i for i, v in enumerate(versions, 1) if v.version == wanted["version"]), 0)
        if manifest is None:
            raise EligibilityRefusal("absent", "manifest_unresolved", "/dependency_manifest_ref")
        if not upto:
            raise EligibilityRefusal(
                "absent", "proposal_unresolved", "/program_ref/mapping_proposal_ref"
            )
        proposal = versions[upto - 1]  # the check compares its digest
        authors = frozenset(v.author_id for v in versions[:upto])
        return CompiledHeld(
            _held(found.program),
            _held(manifest),
            _held(found.compile_record),
            Held.sealed(proposal.document(), authors, proposal.recorded_at),
        )

    def require_program_current(
        self, realm: str, tenant_id: str, program_ref: Ref, now: datetime
    ) -> None:
        found = self.programs.resolve(realm, program_ref, tenant_id=tenant_id)
        if found is None:
            raise EligibilityRefusal("absent", "program_unresolved", "/program_ref")
        _judged(lambda: self.programs.rejudge(realm, found, now), "/program_ref")

    def profile_review(self, realm: str, tenant_id: str, profile_ref: Ref) -> DecidedSubject | None:
        profiles = self.programs.compiler.mappings.resolver.profiles
        state = profiles.profile(realm, str(profile_ref["id"]), tenant_id=tenant_id)
        if state is None:
            return None
        version = state.version(str(profile_ref["version"]))
        if version is None or not same(version.ref, profile_ref):
            return None
        lineage = meaning_lineage(state, version)
        if lineage is None:
            raise EligibilityRefusal("stale", "profile_superseded", "/profile_review_ref")
        return _decided(state.versions, [v.ref for v in lineage], state.all_decisions)

    def join(self, realm: str, tenant_id: str, contract_ref: Ref, now: datetime) -> JoinHeld | None:
        contracts = self.programs.compiler.contracts
        state = contracts.contract(realm, str(contract_ref.get("id")), tenant_id=tenant_id)
        if state is None or not same(state.head.ref, contract_ref):
            return None  # a contract is relied on only at its head
        body = state.head.document()
        proposal_ref = body["proposal_ref"]
        proposal = contracts.proposals.proposal(realm, proposal_ref["id"], tenant_id=tenant_id)
        if proposal is None:
            return None
        _judged(
            lambda: contracts.current_use(realm, tenant_id, state, now),
            "/program_ref/approved_join_refs",
        )
        return JoinHeld(
            Held.sealed(body, frozenset({state.head.author_id}), state.head.recorded_at),
            _decided(proposal.versions, [proposal_ref], proposal.all_decisions),
        )

    def emission_rule(self, realm: str, tenant_id: str, ref: Ref) -> Held | None:
        found = self.programs.compiler.emissions.resolve(realm, ref, tenant_id=tenant_id)
        return None if found is None else _held(found)

    def policy(self, realm: str, tenant_id: str, ref: Ref, now: datetime) -> PolicyHeld | None:
        found = self.configurations.resolve(realm, POLICY_KIND, ref, tenant_id=tenant_id)
        if found is None:
            return None
        state, version = found
        if not same(state.head.ref, ref):  # another version is current
            raise EligibilityRefusal("stale", "task_policy_superseded", "/task_policy_ref")
        omissions = _judged(
            lambda: self.configurations.policy_omissions(realm, state, now), "/task_policy_ref"
        )
        return PolicyHeld(
            Held.sealed(version.document(), frozenset({version.author_id}), version.recorded_at),
            tuple(omissions),
        )

    def evaluation(
        self, realm: str, tenant_id: str, ref: Ref, now: datetime
    ) -> EvaluationHeld | None:
        found = self.evaluations.evaluation(realm, str(ref.get("id")), tenant_id=tenant_id)
        if found is None:
            return None
        run, outcome = found
        reasons = _judged(
            lambda: self.evaluations.current_reliance(realm, tenant_id, run, outcome, now),
            "/evaluation_refs",
        )
        # Read again: the judgement above may have recorded a fallen lock as ended.
        again = self.evaluations.evaluation(realm, str(ref["id"]), tenant_id=tenant_id)
        if again is None:
            return None
        run, outcome = again
        lock, readout = outcome.lock, outcome.head_readout
        against = [r for r in reasons if r not in NAMED_ONLY]
        against += [] if lock is None else [f"lock_pending:{duty}" for duty in lock.pending]
        body = dict(outcome.binding.body)
        artifact = body["artifact"]
        content = {k: v for k, v in body.items() if k != "artifact"}
        digest = digest_of(artifact["kind"], artifact["id"], artifact["version"], content)
        recorded = outcome.binding
        return EvaluationHeld(
            Held(body, digest, frozenset({recorded.author_id}), recorded.at),
            None if lock is None or lock.ended else lock.review.at,
            str(run.request.body["environment"]),
            tuple(against),
            None if readout is None else str(readout.body["document"]["current_eligibility"]),
            CHARTER_SUPERSEDED in reasons,
        )
