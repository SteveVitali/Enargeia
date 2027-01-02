"""AC1/AC-AUTH: the check over the real landed registries (``LandedOwners``): programs, reviews,
joins, task policies and evaluation runs read by exact reference through their own interfaces.

Only the records nobody owns yet (activation, promotion, replay, authority; D-SEM04E-1) come from
the journey's stores, re-pointed at the landed records. Every landed run's result is
``inconclusive`` (no threshold is adopted), so the landed chain ends at ``evaluation_not_passed``:
that is the real answer today. ``Passing`` shows what follows it, with one hypothetical result.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

import pytest

from engine.evaluation_design import digest_of
from engine.evaluation_runs import ArmBinding, RunRefusal
from engine.semantic_eligibility import (
    EligibilityRefusal,
    LandedOwners,
    SemanticEligibility,
    StoredControls,
)
from engine.semantic_rules import artifact_digest, plain
from engine.task_configuration import POLICY_KIND
from tests.support import semantic_proposals
from tests.support.evaluation_runs import FixtureArtifacts, RunWorld, run_world
from tests.support.semantic_eligibility import (
    ACTIVATION,
    EVALUATION,
    PROMOTER,
    PROMOTION,
    REPLAY,
    Doc,
    FakeConnection,
    JourneyChain,
    Witness,
    journey_chain,
)
from tests.support.semantic_knowledge import profile_body
from tests.support.semantic_programs import AUTHOR, REALM, ProgramsWorld, programs_world
from tests.support.task_configuration import policy_body

START = datetime.fromisoformat("2026-12-28T12:00:00+00:00")
FAR = "2029-01-01T00:00:00Z"
AUTHORITY = "fixture-authority"


class Stores(JourneyChain):
    """The stores nobody landed, over records sealed as the landed owners seal theirs."""

    def held(self, name: str) -> Any:
        found = super().held(name)
        return replace(found, digest=artifact_digest(found.body))


@dataclass
class Landed:
    programs: ProgramsWorld
    runs: RunWorld
    run: Any
    policy: Any
    owners: Any
    stores: Stores
    now: datetime

    @property
    def scope(self) -> Doc:
        return plain(self.policy.head.document()["scope"])  # type: ignore[no-any-return]

    def check(self, owners: Any = None) -> SemanticEligibility:
        controls = StoredControls(Witness, self.stores)
        return SemanticEligibility(owners or self.owners, self.stores, self.stores, controls)

    def judge(self, owners: Any = None, *, at: datetime | None = None) -> Any:
        act = self.stores.act(realm=REALM, tenant_id=self.programs.tenant, now=at or self.now)
        ref = self.stores.records[ACTIVATION]["artifact"]
        return self.check(owners).require_current(FakeConnection(), dict(ref), act)

    def refused(self, owners: Any = None, **at: Any) -> tuple[str, str, str]:
        with pytest.raises(EligibilityRefusal) as caught:
            self.judge(owners, **at)
        return caught.value.kind, caught.value.code, caught.value.pointer


def seal(name: str, body: Doc) -> Doc:
    """``body`` as version 1 of ``name``, sealed as the landed C202 owners seal theirs."""
    ref = {k: v for k, v in body["artifact"].items() if k != "digest"} | {"id": name}
    record = plain(body | {"artifact": ref})
    return record | {"artifact": ref | {"digest": artifact_digest(record)}}  # type: ignore[no-any-return]


def settled_profile(evidence_view: Any) -> Doc:
    """The seam profile with its synthetic claim no longer a required unresolved one."""
    return profile_body(evidence_view) | {"required_unresolved_claims": []}


@pytest.fixture
def landed(offline: None, monkeypatch: pytest.MonkeyPatch) -> Landed:
    monkeypatch.setattr(semantic_proposals, "profile_body", settled_profile)
    return build_landed()


def build_landed() -> Landed:
    programs = programs_world(START)
    mapping, contract, compiled = programs.joined()
    scope = plain(contract.head.document()["scope"])
    programs.task_references.add(scope["population_ref"], tenant=programs.tenant)
    policy = programs.configurations.create(
        REALM, POLICY_KIND, policy_body(programs.budget_ref, scope=plain(scope)),
        tenant_id=programs.tenant, actor=AUTHOR, command_id=programs.command(),
        operation_id="fixture", now=programs.now(),
    )  # fmt: skip
    program = compiled.program.document()

    class Arms(FixtureArtifacts):
        """Every arm of the run is the landed program under the landed policy."""

        def arm(self, realm: str, tenant_id: str, ref: Any) -> ArmBinding | None:
            return ArmBinding(
                dict(compiled.program.ref), dict(program["dependency_manifest_ref"]),
                dict(policy.head.ref), copy.deepcopy(scope), frozenset({AUTHOR}),
            )  # fmt: skip

    runs = run_world(realm=REALM, tenant=programs.tenant, now=START)
    runs.artifacts.__class__ = Arms
    run, _ = runs.lock(runs.reviewed())
    now = max(programs.now(), runs.design.tick()) + timedelta(minutes=1)
    owners = LandedOwners(programs.programs, programs.configurations, runs.runs)
    stores = activation_over(landed_refs=dict(
        program_ref=dict(compiled.program.ref),
        dependency_manifest_ref=plain(program["dependency_manifest_ref"]),
        compile_record_ref=dict(compiled.compile_record.ref),
        task_policy_ref=dict(policy.head.ref),
    ), proposal=dict(mapping.head.ref), scope=scope, at=now, tenant=programs.tenant,
       profile_review=profile_review(programs, program),
       join_review=plain(contract.head.document()["review_ref"]),
       evaluation=dict(run.outcomes[0].binding.body["artifact"]))  # fmt: skip
    return Landed(programs, runs, run, policy, owners, stores, now)


def profile_review(world: ProgramsWorld, program: Doc) -> Doc:
    profiles = world.compiler.mappings.resolver.profiles
    state = profiles.profile(REALM, program["source_profile_ref"]["id"], tenant_id=world.tenant)
    assert state is not None
    return plain(state.all_decisions[-1]["artifact"])  # type: ignore[no-any-return]


def activation_over(
    *, landed_refs: Doc, proposal: Doc, scope: Doc, profile_review: Doc, join_review: Doc,
    evaluation: Doc, at: datetime, tenant: str,
) -> Stores:  # fmt: skip
    """The journey's replay, promotion and activation, naming the landed records instead."""
    journey = journey_chain()
    moment = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    pinned = {k: landed_refs[k] for k in ("program_ref", "dependency_manifest_ref")}
    replay = seal(REPLAY, journey.records[REPLAY] | pinned)
    promotion = seal(PROMOTION, journey.records[PROMOTION] | pinned | {
        "scope": scope, "proposal_ref": proposal, "readout_refs": [evaluation],
        "replay_ref": replay["artifact"], "impact_ref": replay["artifact"],
        "policy_ref": landed_refs["task_policy_ref"], "expires_at": FAR,
        "required_approval_refs": [profile_review, join_review],
    })  # fmt: skip
    activation = seal(ACTIVATION, journey.records[ACTIVATION] | landed_refs | {
        "scope": scope, "profile_review_ref": profile_review, "evaluation_refs": [evaluation],
        "replay_impact_ref": replay["artifact"], "promotion_decision_ref": promotion["artifact"],
        "effective_at": moment, "expires_at": FAR,
    })  # fmt: skip
    records = dict(journey.records)
    records |= {REPLAY: replay, PROMOTION: promotion, ACTIVATION: activation}
    stores = Stores(records, tenant=tenant, realm=REALM, authors={PROMOTION: PROMOTER})
    stores.head = stores.ref(ACTIVATION)
    stores.recorded = {REPLAY: at.replace(microsecond=0), PROMOTION: at.replace(microsecond=0)}
    stores.answers["may_review"] = True  # the landed reviewers hold the role
    return stores


PASSED = {"result": "pass", "evidence_class": "source_observed"}


def resealed(body: Doc) -> Doc:
    """An evaluation body at the identity its registry would have assigned it."""
    content = {k: v for k, v in body.items() if k != "artifact"}
    ref = dict(body["artifact"])
    ref["digest"] = digest_of(ref["kind"], ref["id"], ref["version"], content)
    return content | {"artifact": ref}


@dataclass
class Passing:
    """The landed evaluation owner as if this run had passed (hypothetical: no landed run can)."""

    runs: Any
    judged: Callable[[Any], Any] = lambda reasons: reasons
    unlocked: bool = False
    eligibility: str = "eligible_scoped"
    pending: tuple[str, ...] = ()

    def evaluation(self, realm: str, evaluation_id: str, *, tenant_id: str) -> Any:
        found = self.runs.evaluation(realm, evaluation_id, tenant_id=tenant_id)
        if found is None:
            return None
        run, outcome = found
        body = plain(outcome.binding.body) | PASSED
        binding = replace(outcome.binding, body=resealed(body))
        lock = outcome.lock
        head = lock.readout.document()
        head["document"]["current_eligibility"] = self.eligibility
        lock = replace(lock, readout=replace(lock.readout, body=head), pending=self.pending)
        if self.unlocked:
            return run, replace(outcome, binding=binding, readout=lock.readout, lock=None)
        return run, replace(outcome, binding=binding, lock=lock)

    def current_reliance(self, *args: Any) -> Any:
        return self.judged(self.runs.current_reliance(*args))


def passing(landed: Landed, **changes: Any) -> LandedOwners:
    """The owners with a passing result, the activation chain naming that result's identity."""
    ref = resealed(plain(landed.run.outcomes[0].binding.body) | PASSED)["artifact"]
    owner = Passing(landed.runs.runs, **changes)
    old = landed.stores.records
    promotion = seal(PROMOTION, old[PROMOTION] | {"readout_refs": [ref]})
    activation = seal(ACTIVATION, old[ACTIVATION] | {
        "evaluation_refs": [ref], "promotion_decision_ref": promotion["artifact"]})  # fmt: skip
    landed.stores.records = old | {PROMOTION: promotion, ACTIVATION: activation}
    landed.stores.head = landed.stores.ref(ACTIVATION)
    result: Any = replace(landed.owners, evaluations=owner)
    return result


def test_the_landed_chain_ends_at_its_inconclusive_evaluation(landed: Landed) -> None:
    """Program, manifest, compile, proposal, reviews, join, policy and evaluation all resolve;
    a locked but inconclusive result makes nothing eligible."""
    assert landed.run.outcomes[0].binding.body["result"] == "inconclusive"
    assert landed.refused() == ("forbidden", "evaluation_not_passed", "/evaluation_refs/0/result")


def test_an_approval_that_leaves_a_required_claim_open_activates_nothing(offline: None) -> None:
    """The landed owner lets an approval name what it leaves unresolved; a program may then be
    compiled and measured, but not activated (C202 pair SEAM-REVIEW-UNSUPPORTED)."""
    assert build_landed().refused() == (
        "stale", "review_unresolved_required", "/profile_review_ref",
    )  # fmt: skip


def test_a_passing_locked_result_would_complete_the_chain(landed: Landed) -> None:
    found = landed.judge(passing(landed))
    kinds = {line.split("|")[0] for line in found.basis}
    assert {"SemanticProgram", "DependencyManifest", "CompileRecord", "MappingProposal",
            "SemanticReviewDecision", "ApprovedJoinContract", "TaskPolicyVersion",
            "EvaluationBinding", "ReplayImpact", "PromotionDecision", "ActivationBinding",
            } <= kinds  # fmt: skip


def test_a_result_with_no_standing_lock_is_refused(landed: Landed) -> None:
    owners = passing(landed, unlocked=True)
    assert landed.refused(owners)[1] == "evaluation_not_locked"
    owners = passing(landed)
    ref = plain(landed.run.outcomes[0].binding.body["artifact"])
    tenant = landed.programs.tenant
    locked_at = landed.run.outcomes[0].lock.review.at
    assert landed.owners.evaluation(REALM, tenant, ref, landed.now).locked_at == locked_at
    landed.runs.evidence.held.clear()  # the impact the lock cited no longer resolves
    assert landed.refused(owners)[1] == "evaluation_invalidated:lock_impact_not_current"
    assert landed.owners.evaluation(REALM, tenant, ref, landed.now).locked_at is None


def test_an_invalidated_evaluation_and_an_owner_that_cannot_judge(landed: Landed) -> None:
    def cannot(reasons: Any) -> Any:
        raise RunRefusal("unavailable", "labels_unavailable")

    def withdrawn(reasons: Any) -> Any:
        return [*reasons, "invalidated:withdrawn"]

    assert landed.refused(passing(landed, judged=withdrawn))[:2] == (
        "stale", "evaluation_invalidated:withdrawn",
    )  # fmt: skip
    assert landed.refused(passing(landed, judged=cannot)) == (
        "unavailable", "labels_unavailable", "/evaluation_refs",
    )  # fmt: skip


def test_a_descriptive_readout_or_a_pending_duty_stops_a_passing_result(landed: Landed) -> None:
    for word in ("descriptive_only", "inconclusive"):
        assert landed.refused(passing(landed, eligibility=word))[1] == "readout_not_eligible"
    owners = passing(landed, pending=("milestone_readout",))
    assert landed.refused(owners)[1] == "evaluation_lock_pending:milestone_readout"


def test_only_the_reasons_known_to_name_something_let_a_result_stand(landed: Landed) -> None:
    ref = plain(landed.run.outcomes[0].binding.body["artifact"])
    tenant = landed.programs.tenant

    def held(reason: str) -> Any:
        owners = passing(landed, judged=lambda reasons: [*reasons, reason])
        return owners.evaluation(REALM, tenant, ref, landed.now)

    for reason in ("promotion_blocked:expires_after_seconds_undefined", "a_reason_added_later"):
        assert held(reason).against == (reason,)
    assert held("lock_milestone_readout_superseded").against == ()
    named = held("charter_superseded")
    assert named.against == () and named.charter_superseded
    assert not held("lock_milestone_readout_superseded").charter_superseded


def test_a_superseded_task_policy_is_stale(landed: Landed) -> None:
    world = landed.programs
    world.configurations.revise(
        REALM, POLICY_KIND, landed.policy.record_id,
        policy_body(world.budget_ref, scope=landed.scope, required_review_role="another"),
        expected=landed.policy.head.ref, tenant_id=world.tenant, actor=AUTHOR,
        command_id=world.command(), operation_id="fixture", now=world.now(),
    )  # fmt: skip
    assert landed.refused(at=landed.now + timedelta(hours=1))[:2] == (
        "stale", "task_policy_superseded",
    )  # fmt: skip


def test_the_task_policy_owners_own_omission_refuses(landed: Landed) -> None:
    world = landed.programs
    world.task_references.admitted.clear()
    found = landed.refused()
    assert found[0] in ("stale", "unavailable") and found[2] == "/task_policy_ref"


def test_a_dependency_revoked_since_the_compile_is_refused(landed: Landed) -> None:
    """The owner prepares the closure again now: an implementation it pinned no longer stands."""
    world = landed.programs
    for operator in world.registry.document()["operators"]:
        world.base.artifacts.unpin(world.tenant, operator["implementation_ref"])
    kind, code, pointer = landed.refused()
    assert (kind, pointer) == ("stale", "/program_ref"), code
    world.base.artifacts.unknown = True  # and an owner that cannot say is unavailable
    assert landed.refused()[0] == "unavailable"


def test_a_rule_the_program_pinned_and_its_owner_no_longer_holds_is_refused(landed: Landed) -> None:
    """R1-rule over the landed closure: the program's owner judges every pinned rule again now."""
    compiler = landed.programs.compiler
    rules = compiler.rules

    def resolve(realm: str, ref: Any, **where: Any) -> Any:
        changed = ref["kind"] == "SemanticRule"  # its body no longer has the pinned identity
        return None if changed else rules.resolve(realm, ref, **where)

    compiler.rules = Without(rules, "", resolve=resolve)
    assert landed.refused() == ("stale", "dependency_unresolved", "/program_ref")


def test_the_lock_of_a_landed_evaluation_may_not_follow_its_promotion(landed: Landed) -> None:
    """The lock time is the evaluation owner's own record of it (ADR-267 §4)."""
    owners = passing(landed)
    landed.judge(owners)
    completed = datetime.fromisoformat(
        landed.run.outcomes[0].binding.body["completed_at"].replace("Z", "+00:00")
    )
    lock = landed.run.outcomes[0].lock.review.at
    assert completed <= lock
    landed.stores.recorded[PROMOTION] = lock - timedelta(microseconds=1)
    assert landed.refused(owners)[1] == "promotion_precedes_evidence"


def test_nobody_is_a_promoter_for_citing_a_valid_authority(landed: Landed) -> None:
    owners = passing(landed)
    landed.stores.authors[PROMOTION] = "nobody-at-all"
    assert landed.refused(owners) == ("forbidden", "authority_denied", "/authority_ref")


def test_another_tenant_resolves_nothing(landed: Landed) -> None:
    landed.stores.tenant = "tenant-other"
    act = landed.stores.act(realm=REALM, tenant_id="tenant-other", now=landed.now)
    with pytest.raises(EligibilityRefusal) as caught:
        landed.check().require_current(FakeConnection(), landed.stores.ref(ACTIVATION), act)
    assert (caught.value.kind, caught.value.code) == ("absent", "program_unresolved")


def test_a_reference_with_another_digest_resolves_nothing(landed: Landed) -> None:
    owners, tenant, now = landed.owners, landed.programs.tenant, landed.now
    refs = landed.stores.records[ACTIVATION]
    program = owners.compiled(REALM, tenant, refs["program_ref"]).program.body
    other = {"digest": "9" * 64}
    assert owners.compiled(REALM, tenant, refs["program_ref"] | other) is None
    assert owners.policy(REALM, tenant, refs["task_policy_ref"] | other, now) is None
    assert owners.join(REALM, tenant, plain(program["approved_join_refs"][0]) | other, now) is None
    profile = plain(program["source_profile_ref"])
    assert owners.profile_review(REALM, tenant, profile | other) is None
    assert owners.profile_review(REALM, tenant, profile | {"kind": "MappingProposal"}) is None
    nobody = {"id": "nobody-recorded-this"}
    assert owners.compiled(REALM, tenant, refs["program_ref"] | nobody) is None
    assert owners.policy(REALM, tenant, refs["task_policy_ref"] | nobody, now) is None
    assert owners.join(REALM, tenant, plain(program["approved_join_refs"][0]) | nobody, now) is None
    assert owners.profile_review(REALM, tenant, profile | nobody) is None
    assert owners.profile_review(REALM, tenant, profile | {"version": "99"}) is None
    with pytest.raises(EligibilityRefusal) as caught:
        owners.require_program_current(REALM, tenant, refs["program_ref"] | nobody, now)
    assert caught.value.code == "program_unresolved"
    rule = plain(program["emission_rule_refs"][0])
    assert owners.emission_rule(REALM, tenant, rule | other) is None
    assert owners.emission_rule(REALM, tenant, rule).digest == rule["digest"]
    # An evaluation is found by its identity alone: the check compares its recomputed digest.
    found = owners.evaluation(REALM, tenant, refs["evaluation_refs"][0] | other, now)
    assert found.binding.digest == refs["evaluation_refs"][0]["digest"]
    assert owners.evaluation(REALM, tenant, {"id": EVALUATION}, now) is None


def test_the_recorded_author_of_a_revision_is_never_its_reviewer(landed: Landed) -> None:
    """Independence is judged from the versions' recorded authors, not from the decision."""
    owners, tenant = landed.owners, landed.programs.tenant
    program = owners.compiled(REALM, tenant, landed.stores.records[ACTIVATION]["program_ref"])
    contract = plain(program.program.body["approved_join_refs"][0])
    held = owners.join(REALM, tenant, contract, landed.now)
    decision = held.review.decisions[-1].body
    named = decision["subject_ref"]
    authors = held.review.authors[(named["id"], named["version"])]
    assert authors and decision["reviewer_id"] not in authors


def test_a_decision_on_another_version_decides_nothing_here(landed: Landed) -> None:
    owners, tenant = landed.owners, landed.programs.tenant
    program = owners.compiled(REALM, tenant, landed.stores.records[ACTIVATION]["program_ref"])
    ref, compiler = plain(program.program.body["source_profile_ref"]), landed.programs.compiler
    resolver = compiler.mappings.resolver
    state = resolver.profiles.profile(REALM, ref["id"], tenant_id=tenant)
    last = plain(state.all_decisions[-1])
    later = last | {"subject_ref": last["subject_ref"] | {"version": "99"}, "decision": "rejected"}
    state = replace(state, all_decisions=(*state.all_decisions, later))
    profiles = Without(resolver.profiles, "", profile=lambda *args, **where: state)
    mappings = Without(compiler.mappings, "", resolver=Without(resolver, "", profiles=profiles))
    programs = Without(owners.programs, "", compiler=Without(compiler, "", mappings=mappings))
    found = replace(owners, programs=programs).profile_review(REALM, tenant, ref)
    assert plain(found.decisions[-1].body) == last


def test_a_profile_whose_meaning_changed_is_superseded(landed: Landed) -> None:
    ref = landed.stores.records[ACTIVATION]["program_ref"]
    program = landed.owners.compiled(REALM, landed.programs.tenant, ref).program.body
    profile = plain(program["source_profile_ref"])
    semantic_proposals.change_profile_meaning(landed.programs.base, "permit")
    with pytest.raises(EligibilityRefusal) as caught:
        landed.owners.profile_review(REALM, landed.programs.tenant, profile)
    assert (caught.value.kind, caught.value.code) == ("stale", "profile_superseded")
    assert landed.refused()[2] == "/program_ref"  # the program's owner refuses it first


class Without:
    """``target`` whose question ``name`` answers ``None`` from its ``after``-th call on."""

    def __init__(self, target: Any, name: str, after: int = 0, **inner: Any) -> None:
        self.target, self.name, self.after, self.inner = target, name, after, inner

    def __getattr__(self, name: str) -> Any:
        if name in self.inner:
            return self.inner[name]
        if name == self.name and self.after == 0:
            return lambda *args, **where: None
        self.after -= name == self.name
        return getattr(self.target, name)


def test_everyone_who_authored_the_proposal_up_to_the_compiled_version_is_its_author(
    landed: Landed,
) -> None:
    """A promotion by the first author of a proposal someone else revised is not independent."""
    owners, tenant = landed.owners, landed.programs.tenant
    refs, compiler = landed.stores.records[ACTIVATION], landed.programs.compiler
    held = owners.compiled(REALM, tenant, refs["program_ref"]).proposal
    state = compiler.mappings.proposal(REALM, held.body["artifact"]["id"], tenant_id=tenant)
    (only,) = state.versions

    def version(number: str, author: str) -> Any:
        return replace(only, ref={**only.ref, "version": number}, author_id=author)

    def compiled(*versions: Any) -> Any:
        answer = replace(state, versions=versions)
        mappings = Without(compiler.mappings, "", proposal=lambda *args, **where: answer)
        programs = Without(owners.programs, "", compiler=Without(compiler, "", mappings=mappings))
        return replace(owners, programs=programs).compiled(REALM, tenant, refs["program_ref"])

    found = compiled(version("0", "first-author"), only, version("2", "later-author")).proposal
    assert found.author_ids == {"first-author", only.author_id} and found.body == held.body
    with pytest.raises(EligibilityRefusal) as caught:
        compiled(version("2", "later-author"))
    assert caught.value.code == "proposal_unresolved"


@pytest.mark.parametrize("gone", ["manifests", "mappings", "contracts", "evaluations"])
def test_a_record_its_owner_no_longer_answers_is_absent(landed: Landed, gone: str) -> None:
    """A record behind a found one that its owner does not return is no partial answer."""
    owners, tenant = landed.owners, landed.programs.tenant
    refs = landed.stores.records[ACTIVATION]
    compiler = landed.programs.compiler
    if gone == "evaluations":  # found, then gone at the second read
        without = replace(owners, evaluations=Without(owners.evaluations, "evaluation", 1))
        assert without.evaluation(REALM, tenant, refs["evaluation_refs"][0], landed.now) is None
        return
    if gone == "contracts":
        proposals = Without(compiler.contracts.proposals, "proposal")
        part: Any = Without(compiler.contracts, "", proposals=proposals)
    else:
        question = "proposal" if gone == "mappings" else "resolve"
        part = Without(getattr(compiler, gone), question)
    programs = Without(owners.programs, "", compiler=Without(compiler, "", **{gone: part}))
    without = replace(owners, programs=programs)
    if gone == "contracts":
        contract = owners.compiled(REALM, tenant, refs["program_ref"]).program.body
        ref = plain(contract["approved_join_refs"][0])
        assert without.join(REALM, tenant, ref, landed.now) is None
        return
    with pytest.raises(EligibilityRefusal) as caught:
        without.compiled(REALM, tenant, refs["program_ref"])
    found = (caught.value.kind, caught.value.code, caught.value.pointer)
    assert found == (
        ("absent", "proposal_unresolved", "/program_ref/mapping_proposal_ref")
        if gone == "mappings"
        else ("absent", "manifest_unresolved", "/dependency_manifest_ref")
    )
    if gone == "manifests":  # and the whole check names the record that is missing
        assert landed.refused(without) == found
