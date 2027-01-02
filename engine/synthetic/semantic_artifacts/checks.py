"""The relations the semantic bodies must have among themselves, each a named check.

They restate what the journey's recipe and the owners' act-time judgements rest on, over recorded
values only: nothing here is a current evaluation, an authority or a transaction. The codes an
owner uses for the same relation are kept (``engine.semantic_eligibility`` for the activation
chain). A check over a list looks at each item; a body it cannot read is unevaluable, never a pass.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from types import MappingProxyType
from typing import Any, Final

from engine.codec import escape, typed_problems
from engine.semantic_programs import LATER_KINDS, exact_key, is_artifact_ref
from engine.synthetic.execution_journey import (
    Checker,
    JourneyProblem,
    run_checks,
    utc_instant,
)

from .bodies import HeldBody, JourneyBodies, is_batch_ref, references
from .other_producers import (
    ACCEPTED_ASSERTIONS,
    EMISSION_UNMAPPED,
    OTHER_PRODUCER_REFS,
    POLICY_EPOCH,
    POPULATIONS,
    PROPOSED_EFFECTS,
    RECEIVED_AT,
    SOURCE_DOCUMENT,
)
from .source import JOURNEY_DOCUMENT, RELATIONS

UNEXECUTED: Final = "design_expected_unexecuted"
# What each source profile claims, in order.
CLAIM_DIMENSIONS: Final = ("grain", "key", "namespace", "time_role", "relationship", "codebook")
SYNTHETIC: Final = "synthetic_contract_fixture"


def _same(left: Any, right: Any) -> bool:
    return not typed_problems(left, right)


def _nodes(value: Any, pointer: str) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Every object inside ``value``, with its pointer."""
    stack = [(value, pointer)]
    while stack:
        node, at = stack.pop()
        if isinstance(node, Mapping):
            yield at, node
            stack.extend((v, f"{at}/{escape(str(k))}") for k, v in node.items())
        elif isinstance(node, list):
            stack.extend((v, f"{at}/{i}") for i, v in enumerate(node))


def _differing(stated: Sequence[tuple[Any, str]], wanted: Sequence[tuple[Any, str]]) -> str:
    """How a list of ``(identity, name)`` differs from the exact one: everything it leaves out,
    adds and repeats, and whether what it does name stands in another order; empty when equal. One
    fault never hides another, so a pinned one never stands for more than it says."""
    held, needed = {key for key, _ in stated}, {key for key, _ in wanted}
    found = [f"without {name}" for key, name in wanted if key not in held]
    found += [f"with {name}" for key, name in stated if key not in needed]
    once = dict(stated)
    if len(once) < len(stated):
        found.append("an item again")
    if [key for key in once if key in needed] != [key for key, _ in wanted if key in held]:
        found.append("in another order")
    return ", ".join(found)


def _cited_list(refs: Sequence[Mapping[str, Any]]) -> list[tuple[Any, str]]:
    return [(exact_key(ref), str(ref["id"])) for ref in refs]


def check_references(b: JourneyBodies, c: Checker) -> None:
    """Every reference of every body, owned or imported, names exactly one held body or exactly
    one body of another producer (``unresolved_problems`` reports those); every import is cited."""
    cited = set()
    for held in b:
        for at, ref in references(held.body, held.pointer):
            found = b.find(ref)
            if found is not None:
                cited.add(exact_key(found.ref))
            elif not any(_same(ref, other) for other in OTHER_PRODUCER_REFS):
                c.require(False, at, "no exact body")
    for held in b.imported:
        c.require(exact_key(held.ref) in cited, held.pointer, "an import nothing cites")


def check_evidence_views(b: JourneyBodies, c: Checker) -> None:
    """Each view is one source type's whole finite population of the one native packet, received
    once, under the scope, frame and use it cites; each profile rests on its own type's view."""
    views, profiles = b.of_kind("SemanticEvidenceView"), b.of_kind("SemanticMappingProfile")
    first = views[0].body
    for held in views:
        view, at = held.body, held.pointer
        sample = view["sample"]
        for member in ("parent_packet_ref", "parent_packet_kind", "consumer_receipt_ref"):
            c.require(_same(view[member], first[member]), f"{at}/{member}", "not the one packet's")
        c.require(
            view["parent_packet_kind"] == view["parent_packet_ref"]["kind"],
            f"{at}/parent_packet_kind", "not the packet's kind",
        )  # fmt: skip
        c.require(
            _same(view["parent_packet_fingerprint"], view["parent_packet_ref"]["digest"]),
            f"{at}/parent_packet_fingerprint", "not the packet's digest",
        )  # fmt: skip
        c.require(
            sample["availability"] == "admitted"
            and sample["selection_method"] == "census"
            and sample["selected_count"] == sample["population_count"]
            and sample["selected_count"] > 0
            and sample["truncated"] is False
            and sample["seed"] is None
            and sample["missing_reason"] is None,
            f"{at}/sample", "not a complete census",
        )  # fmt: skip
        frame = view["scope"]["population_ref"]
        c.require(_same(sample["frame_ref"], frame), f"{at}/sample/frame_ref", "not the frame")
        c.require(_same(view["coverage_refs"], [frame]), f"{at}/coverage_refs", "not the frame")
        c.require(
            _same(view["source_contracts"], view["scope"]["source_refs"]),
            f"{at}/source_contracts", "not the scope's sources",
        )  # fmt: skip
        uses = [item["current_use_ref"] for item in view["evidence"]]
        c.require(
            _same(view["current_use_refs"], uses), f"{at}/current_use_refs", "not the evidence's"
        )
        c.require(_same(view["retention_refs"], uses), f"{at}/retention_refs", "not the use's")
        for member in ("excluded_scope_reasons", "extraction_versions"):
            c.require(view[member] == [], f"{at}/{member}", "not empty in a whole population")
    c.require(len(views) == len(profiles), "/artifacts", "not one profile per view")
    for view_held, held in zip(views, profiles, strict=False):
        kind = view_held.id.removeprefix("view-")
        at = held.pointer
        c.require(held.id == f"profile-{kind}", at, "not its view's source type")
        c.require(_same(held.body["packet_ref"], view_held.ref), f"{at}/packet_ref", "not its view")
        c.require(
            tuple(claim["dimension"] for claim in held.body["claims"]) == CLAIM_DIMENSIONS,
            f"{at}/claims", "not one claim of each dimension",
        )  # fmt: skip
        c.require(held.body["source_semantics_effective_interval"] is None,
                  f"{at}/source_semantics_effective_interval",
                  "an effective interval no source states")  # fmt: skip
        for i, claim in enumerate(held.body["claims"]):
            c.require(
                claim["claim_id"] == f"{kind}-{claim['dimension']}",
                f"{at}/claims/{i}/claim_id", "not the source type's claim of its dimension",
            )  # fmt: skip
            c.require(
                claim["contrary"] == claim["alternatives"] == claim["unknowns"] == [],
                f"{at}/claims/{i}", "an open claim in a profile that states none",
            )  # fmt: skip


def check_evidence_items(b: JourneyBodies, c: Checker) -> None:
    """Every evidence item any body rests on is the views' one item: the source document's
    definitions, under the fixture authority."""
    (item,) = b.of_kind("SemanticEvidenceView")[0].body["evidence"]
    for held in b.owned:
        for at, node in _nodes(held.body, held.pointer):
            if "capture_ref" in node or "representation_ref" in node:
                c.require(_same(node, item), at, "not the journey's one evidence item")
    c.require(
        _same(item["capture_ref"], SOURCE_DOCUMENT)
        and _same(item["representation_ref"], SOURCE_DOCUMENT),
        "/artifacts/13/instance/evidence/0", "not the source document",
    )  # fmt: skip


def check_scope(b: JourneyBodies, c: Checker) -> None:
    """Every body that states a scope states the mapping's: nothing is judged, approved or
    activated over more or less than was mapped."""
    scope = b.only("MappingProposal").body["scope"]
    for held in b.owned:
        for at, node in _nodes(held.body, held.pointer):
            for member in ("scope", "eligible_scope"):
                if member in node:
                    c.require(_same(node[member], scope), f"{at}/{member}", "scope_beyond")


def check_workloads(b: JourneyBodies, c: Checker) -> None:
    """Every workload binding is the views' one, and the replay's queries are its workloads."""
    binding = b.of_kind("SemanticEvidenceView")[0].body["workload_binding"]
    for held in b.owned:
        if "workload_binding" in held.body:
            c.require(
                _same(held.body["workload_binding"], binding),
                f"{held.pointer}/workload_binding", "not the journey's one binding",
            )  # fmt: skip
    replay = b.only("ReplayImpact")
    for i, query in enumerate(replay.body["affected_query_ids"]):
        c.require(
            query in binding["workload_ids"],
            f"{replay.pointer}/affected_query_ids/{i}", "not a workload of the binding",
        )  # fmt: skip


def check_other_producers(b: JourneyBodies, c: Checker) -> None:
    """What the journey's other members state of the same thing: how many occurrences of a source
    type were received, which selectors the emission left unmapped and the batch's policy epoch."""
    for held in b.of_kind("SemanticEvidenceView"):
        kind = held.id.removeprefix("view-")
        c.require(_same(held.body["sample"]["population_count"], POPULATIONS.get(kind)),
                  f"{held.pointer}/sample/population_count", "not the native handles'")  # fmt: skip
    mapping, activation = b.only("MappingProposal"), b.only("ActivationBinding")
    unmapped = mapping.body["unmapped_selectors"]
    c.require(_same(unmapped, list(EMISSION_UNMAPPED)), f"{mapping.pointer}/unmapped_selectors",
              f"not the emission batch's: {', '.join(unmapped)}")  # fmt: skip
    c.require(_same(activation.body["policy_epoch"], POLICY_EPOCH),
              f"{activation.pointer}/policy_epoch", "not the accepted batch's")  # fmt: skip


def check_reviews(b: JourneyBodies, c: Checker) -> None:
    """Every decision is one independent approval, by one who authored nothing here, of one
    profile or join proposal, on the source document; none claims an activation. A proposal that
    is a mere opportunity is not reviewed (the joinability owner's rule at the act)."""
    author = b.only("MappingProposal").body["author_task_id"]
    subjects = []
    for held in b.of_kind("SemanticReviewDecision"):
        review, at = held.body, held.pointer
        subject = b.cited(review["subject_ref"])
        subjects.append(exact_key(subject.ref))
        for member, holds, code in (
            ("subject_ref", subject.kind in ("SemanticMappingProfile", "JoinabilityProposal"),
             "review_of_another"),
            ("decision", review["decision"] == "reviewed", "review_not_approving"),
            ("independent_of_author", review["independent_of_author"] is True,
             "review_not_independent"),
            ("reviewer_id", review["reviewer_id"] != author, "review_not_independent"),
            ("required_unresolveds", review["required_unresolveds"] == [],
             "review_unresolved_required"),
            ("evidence_refs", _same(review["evidence_refs"], [SOURCE_DOCUMENT]),
             "not the source document"),
            ("canonical_activation", review["canonical_activation"] is False,
             "an activation claim"),
            ("reviewer_authority_ref",
             review["reviewer_authority_ref"]["id"] == "nyc-review-authority",
             "not the review authority"),
        ):  # fmt: skip
            c.require(holds, f"{at}/{member}", code)
        if subject.kind == "JoinabilityProposal":
            c.require(subject.body["status"] == "proposed", f"{subject.pointer}/status",
                      "opportunity_not_reviewable")  # fmt: skip
    c.require(len(set(subjects)) == len(subjects), "/artifacts", "a subject decided twice")


def _joins(b: JourneyBodies) -> list[tuple[HeldBody, Mapping[str, Any], str]]:
    """Each approved join with the mapping edge at its position and that edge's pointer."""
    mapping = b.only("MappingProposal")
    edges = mapping.body["edges"]
    contracts = b.of_kind("ApprovedJoinContract")
    return [
        (held, edge, f"{mapping.pointer}/edges/{i}")
        for i, (held, edge) in enumerate(zip(contracts, edges, strict=True))
    ]


def check_join_rules(b: JourneyBodies, c: Checker) -> None:
    """The recipe's join rules: a join equates no nulls, picks no first match, aggregates
    nothing and grants no identity, and the mapping applies when its extent rule, resting on the
    source document, says."""
    mapping = b.only("MappingProposal")
    extents: dict[str, HeldBody] = {}
    for held, _, _ in _joins(b):
        join = held.body
        rule = b.cited(join["valid_extent_rule_ref"])
        extents[rule.pointer] = rule
        wanted: tuple[tuple[str, str, Any], ...] = (
            ("null", "null_equals_null", False),
            ("ambiguity", "auto_select_first", False),
            ("multiplicity", "aggregate", "none"),
            ("multiplicity", "measure_rule_ref", None),
        )
        for name, member, value in wanted:
            rule = b.cited(join[f"{name}_rule_ref"])
            c.require(_same(rule.body["body"][member], value), f"{rule.pointer}/body/{member}",
                      "widens the join")  # fmt: skip
        c.require(join["grants_identity_equivalence"] is False,
                  f"{held.pointer}/grants_identity_equivalence", "grants identity")  # fmt: skip
    applies = mapping.body["meaning_applicability"]
    for rule in extents.values():
        extent = rule.body["body"]["extent"]
        c.require(extent["evidence_refs"] == [SOURCE_DOCUMENT["id"]],
                  f"{rule.pointer}/body/extent/evidence_refs",
                  "not the source document")  # fmt: skip
        for member in extent:
            named = f": {', '.join(applies[member])}" if member == "evidence_refs" else ""
            c.require(_same(applies[member], extent[member]),
                      f"{mapping.pointer}/meaning_applicability/{member}",
                      f"not the valid-extent rule's{named}")  # fmt: skip


def check_join_statements(b: JourneyBodies, c: Checker) -> None:
    """One relation per join: its review, condition, evidence selectors, emission rule and
    mapping edge all state the contract's own keys, rules and predicate."""
    mapping = b.only("MappingProposal")
    joins = _joins(b)
    c.require(
        len(joins) == len(b.of_kind("EmissionRule")) == len(RELATIONS),
        f"{mapping.pointer}/edges", "not one join, edge and emission rule per relation",
    )  # fmt: skip
    proposals = [held.body["proposal_ref"] for held, _, _ in joins]
    c.require(_same(mapping.body["joinability_proposal_refs"], proposals),
              f"{mapping.pointer}/joinability_proposal_refs", "not the joins'")  # fmt: skip
    for held, edge, where in joins:
        join, at = held.body, held.pointer
        for side, types in (("left", "allowed_subject_types"), ("right", "allowed_target_types")):
            c.require(_same(join[types], [join[f"{side}_grain"]]), f"{at}/{types}",
                      "not its side's source type")  # fmt: skip
        c.require(_same(b.cited(join["review_ref"]).body["subject_ref"], join["proposal_ref"]),
                  f"{at}/review_ref", "review_of_another")  # fmt: skip
        single = [m for m in ("key_pairs", "condition_rule_refs") if len(join[m]) == 1]
        for member in ("key_pairs", "condition_rule_refs"):
            c.require(member in single, f"{at}/{member}", "not one, for the join's one key")
        if len(single) < 2:
            continue
        pair, condition_ref = join["key_pairs"][0], join["condition_rule_refs"][0]
        sides = [
            (join["left_alias"], pair["left_selector"]),
            (join["right_alias"], pair["right_selector"]),
        ]
        read, other = ({"op": "read", "selector": f"{alias}:{cell}"} for alias, cell in sides)
        condition = b.cited(condition_ref)
        c.require(
            _same(condition.body["body"]["expression"], {"op": "eq", "left": read, "right": other}),
            f"{condition.pointer}/body/expression", "not the key pair",
        )  # fmt: skip
        selectors = join["evidence_selector_refs"]
        c.require(len(selectors) == len(sides), f"{at}/evidence_selector_refs",
                  "not one selector per side")  # fmt: skip
        for (alias, cell), ref in zip(sides, selectors, strict=False):
            evidence = b.cited(ref)
            stated = evidence.body["body"]
            c.require(
                stated["observation_alias"] == alias
                and stated["cell_or_region_selectors"] == [cell],
                f"{evidence.pointer}/body", "not the side's key cell",
            )  # fmt: skip
        emission = b.cited(edge["emission_rule_ref"])
        action: Mapping[str, Any] = {
            "relation_ref": join["relation_predicate_ref"],
            "support_selector_refs": selectors,
            "contrary_selector_refs": [],
            "valid_extent_rule_ref": join["valid_extent_rule_ref"],
            "subject_expression": {"op": "read", "selector": "left:$source_record"},
            "target_expression": {"op": "read", "selector": "right:$source_record"},
        }
        mapped: Mapping[str, Any] = {
            "target_predicate_ref": join["relation_predicate_ref"],
            "condition_rule_refs": join["condition_rule_refs"],
            "source_expression": read,
            "native_preservation_rule_ref": pair["key_rule_ref"],
            "contrary": [],
            "unresolveds": [],
        }
        for body, pointer, members in (
            (emission.body["action"], f"{emission.pointer}/action", action),
            (edge, where, mapped),
        ):
            for member, value in members.items():
                c.require(_same(body[member], value), f"{pointer}/{member}",
                          "not the approved join's")  # fmt: skip


def check_descriptors(b: JourneyBodies, c: Checker) -> None:
    """Every descriptor is fixture text without runtime authority; an owned one describes itself
    (by its own identifier, or its relation's endpoints without identity)."""
    owned = [held for held in b.of_kind("ArtifactDescriptor")]
    for held in b:
        if held.kind == "ArtifactDescriptor":
            c.require(held.body["runtime_authority"] is False, f"{held.pointer}/runtime_authority",
                      "claims runtime authority")  # fmt: skip
            c.require(held.body["content_status"] == "synthetic_fixture",
                      f"{held.pointer}/content_status", "not fixture text")  # fmt: skip
    for held in owned:
        for member in ("owner", "contract"):
            c.require(held.body[member] == owned[0].body[member], f"{held.pointer}/{member}",
                      "not the journey's one descriptor form")  # fmt: skip
        purpose = str(held.body["purpose"])
        named = f" {held.id};" in purpose
        relation = held.id in RELATIONS.values() and purpose.endswith("grants_identity=false.")
        c.require(named or relation, f"{held.pointer}/purpose", "does not describe itself")


def check_closure(b: JourneyBodies, c: Checker) -> None:
    """The manifest pins every held body and the source document exactly once, except itself, what
    is made from it and the profile review, the imports and the owned bodies each in the journey's
    order. An entry states its body's citations in their order, native ones included: one by one,
    as every entry of both journeys does, or each once, which the closure owner takes as well.
    That it leaves one out altogether is that owner's refusal, asked for every entry. An entry of
    a kind that owner has no name for (a descriptor, another producer's document) states its own
    kind.

    The profile review is cited by the promotion and the activation alone, which follow the
    program. The C202 journey's manifest also lists its own; the closure rule (C202
    ``x_digest_contract``) asks for what the program needs at run time and names no review."""
    held = b.only("DependencyManifest")
    entries = held.body["entries"]
    review = b.only("ActivationBinding").body["profile_review_ref"]
    later = {exact_key(h.ref) for h in b if h.kind in {*LATER_KINDS, held.kind}}
    later |= {exact_key(review)}
    wanted = {exact_key(h.ref) for h in b} - later | {exact_key(SOURCE_DOCUMENT)}
    stated = [exact_key(e["ref"]) for e in entries]
    seen: set[Any] = set()
    for i, key in enumerate(stated):
        c.require(key in wanted, f"{held.pointer}/entries/{i}/ref", "not a body the program needs")
        c.require(key not in seen, f"{held.pointer}/entries/{i}/ref", "an entry repeated")
        seen.add(key)
    missing = sorted(key[1] for key in wanted - set(stated))
    c.require(not missing, f"{held.pointer}/entries", f"without {missing}")
    for group in (b.imported, b.owned):
        order = {exact_key(h.ref): place for place, h in enumerate(group)}
        kept = [order[key] for key in stated if key in order]
        c.require(kept == sorted(kept), f"{held.pointer}/entries",
                  "not in the journey's order")  # fmt: skip
    for i, entry in enumerate(entries):
        found = b.find(entry["ref"])
        kind, label = entry["ref"]["kind"], entry["schema_def"]
        if found is None or found.kind == "ArtifactDescriptor":
            c.require(label.rsplit("/", 1)[-1] == kind, f"{held.pointer}/entries/{i}/schema_def",
                      f"{label}, not its kind {kind}")  # fmt: skip
        named = {_citation(ref) for ref in entry["requires"]}
        body = {} if found is None else found.body
        cited = [ref for _, ref in references(body, "") if _citation(ref) in named]
        once = list({_citation(ref): ref for ref in cited}.values())
        c.require(_same(entry["requires"], cited) or _same(entry["requires"], once),
                  f"{held.pointer}/entries/{i}/requires",
                  "not its body's citations in their order")  # fmt: skip


def _citation(ref: Mapping[str, Any]) -> tuple[str, ...]:
    """The identity of a citation of either shape: a C202 ``ArtifactRef`` or a C201 ``Ref``."""
    digest = ref["digest"]
    text = digest if is_artifact_ref(ref) else "/".join(f"{k}={digest[k]}" for k in sorted(digest))
    return (*exact_key({**ref, "digest": text}),)


# --- the activation chain -----------------------------------------------------------------

_PROGRAM: Final = "program_ref"
_MANIFEST: Final = "dependency_manifest_ref"


def check_chain(b: JourneyBodies, c: Checker) -> None:
    """The compile record, evaluation, replay, promotion and activation name one program, its
    manifest and one policy, and each other, by exact identity."""
    program, manifest = b.only("SemanticProgram"), b.only("DependencyManifest")
    policy, activation = b.only("TaskPolicyVersion"), b.only("ActivationBinding")
    evaluation, replay = b.only("EvaluationBinding"), b.only("ReplayImpact")
    promotion, record = b.only("PromotionDecision"), b.only("CompileRecord")
    c.require(_same(program.body[_MANIFEST], manifest.ref),
              f"{program.pointer}/{_MANIFEST}", "manifest_of_another")  # fmt: skip
    review = b.cited(activation.body["profile_review_ref"])
    for held, member, wanted, code in (
        (record, _PROGRAM, program.ref, "compile_of_another"),
        (record, _MANIFEST, manifest.ref, "compile_of_another"),
        (evaluation, _PROGRAM, program.ref, "evaluation_of_another"),
        (evaluation, _MANIFEST, manifest.ref, "evaluation_of_another"),
        (evaluation, "task_policy_ref", policy.ref, "evaluation_of_another"),
        (replay, _PROGRAM, program.ref, "replay_of_another"),
        (replay, _MANIFEST, manifest.ref, "replay_of_another"),
        (activation, _PROGRAM, program.ref, "activation_of_another"),
        (activation, _MANIFEST, manifest.ref, "activation_of_another"),
        (activation, "compile_record_ref", record.ref, "activation_of_another"),
        (activation, "evaluation_refs", [evaluation.ref], "activation_of_another"),
        (activation, "replay_impact_ref", replay.ref, "activation_of_another"),
        (activation, "promotion_decision_ref", promotion.ref, "activation_of_another"),
        (activation, "task_policy_ref", policy.ref, "activation_of_another"),
    ):
        c.require(_same(held.body[member], wanted), f"{held.pointer}/{member}", code)
    c.require(_same(review.body["subject_ref"], program.body["source_profile_ref"]),
              f"{activation.pointer}/profile_review_ref", "review_of_another")  # fmt: skip


def check_targets(b: JourneyBodies, c: Checker) -> None:
    """The program and the policy cite each external dependency at the member its own imported
    descriptor says it is the contract of, so two of them exchanged is not the same program; the
    program's operators come from an operator registry."""
    program, policy = b.only("SemanticProgram"), b.only("TaskPolicyVersion")
    program_members = (
        "compiler_ref", "runtime_ref", "transform_library_ref", "input_schema_ref",
        "output_schema_ref",
    )  # fmt: skip
    cited = [(program, name, f"program-{name}") for name in program_members]
    cited += [
        (policy, name, f"task-policy-1-{name}")
        for name in ("input_schema_ref", "result_schema_ref")
    ]
    for held, member, contract in cited:
        c.require(b.cited(held.body[member]).body["contract"] == contract,
                  f"{held.pointer}/{member}", "the contract of another member")  # fmt: skip
    registry = b.cited(program.body["operator_registry_ref"])
    c.require(registry.kind == "OperatorRegistryVersion",
              f"{program.pointer}/operator_registry_ref", "not an operator registry")  # fmt: skip


def check_policy(b: JourneyBodies, c: Checker) -> None:
    """The policy runs the program as it is: its budget, its method and its models, writing
    proposals only."""
    policy, program = b.only("TaskPolicyVersion"), b.only("SemanticProgram")
    models = program.body["model_program_refs"]
    for held, member, holds, code in (
        (policy, "budget_ref",
         _same(policy.body["budget_ref"], program.body["budget_profile_ref"]),
         "not the program's budget"),
        (policy, "method", (policy.body["method"] == "deterministic") == (not models),
         "method_mismatch"),
        (policy, "allowed_model_program_refs",
         _same(policy.body["allowed_model_program_refs"], models), "model_not_allowed"),
        (policy, "allowed_tools", policy.body["allowed_tools"] == [], "a tool nothing uses"),
        (policy, "canonical_write_authority", policy.body["canonical_write_authority"] is False,
         "claims canonical write authority"),
        (policy, "output_sink", policy.body["output_sink"] == "proposal_registry",
         "writes past proposals"),
        (program, "deterministic", program.body["deterministic"] is (not models),
         "deterministic_mismatch"),
    ):  # fmt: skip
        c.require(holds, f"{held.pointer}/{member}", code)


def check_evaluation(b: JourneyBodies, c: Checker) -> None:
    """The evaluation is the designed expectation, unexecuted: it claims no result, no truth but
    the synthetic one, no completion and no measured readout."""
    held = b.only("EvaluationBinding")
    for member, wanted in (
        ("evidence_class", UNEXECUTED),
        ("result", "unexecuted"),
        ("truth_basis", "synthetic_expected"),
        ("completed_at", None),
        ("metric_readout_refs", []),
    ):
        c.require(_same(held.body[member], wanted), f"{held.pointer}/{member}",
                  "claims an executed evaluation")  # fmt: skip
    for member, wanted in (
        ("charter_ref", "nyc-charter"),
        ("oracle_ref", "nyc-oracle"),
        ("input_manifest_ref", "nyc-input-manifest"),
    ):
        c.require(held.body[member]["id"] == wanted, f"{held.pointer}/{member}",
                  "not the journey's own")  # fmt: skip


def check_replay(b: JourneyBodies, c: Checker) -> None:
    """The replay is a first mapping's designed impact, unexecuted. It says it is complete, so it
    names the program's source profile and every approved join, as the C202 replay does for its
    one join, and every assertion of this program; what else it names is a dependency too."""
    held, activation = b.only("ReplayImpact"), b.only("ActivationBinding")
    replay, at = held.body, held.pointer
    first = replay["correction_cause"] == "first_mapping"
    previous = activation.body["expected_previous_binding_ref"]
    for member, holds, code in (
        ("replay_status", replay["replay_status"] == UNEXECUTED, "claims an executed replay"),
        ("baseline_program_ref", replay["baseline_program_ref"] is None and previous is None,
         "replay_baseline_changed"),
        ("correction_cause", first == (replay["baseline_program_ref"] is None),
         "replay_cause_mismatch"),
        ("withheld_count", _same(replay["withheld_count"], 0), "impact_incomplete"),
        ("unavailable_reasons", replay["unavailable_reasons"] == [], "impact_incomplete"),
        ("complete_scope", replay["complete_scope"] is True, "impact_incomplete"),
        ("expected_head_refs", replay["expected_head_refs"] == [],
         "a head a first mapping replaces"),
        ("repair_plan_ref", replay["repair_plan_ref"]["id"] == "nyc-repair-plan",
         "not the journey's own"),
        ("input_batch_refs", len(replay["input_batch_refs"]) == 1
         and all(is_batch_ref(r) for r in replay["input_batch_refs"]), "not the one batch"),
    ):  # fmt: skip
        c.require(holds, f"{at}/{member}", code)
    entries = {exact_key(e["ref"]) for e in b.only("DependencyManifest").body["entries"]}
    program = b.only("SemanticProgram").body
    wanted = _cited_list([program["source_profile_ref"], *program["approved_join_refs"]])
    stated = _cited_list(replay["affected_dependency_refs"])
    needed, seen = {key for key, _ in wanted}, set[Any]()
    for i, (key, _) in enumerate(stated):
        c.require(key in entries, f"{at}/affected_dependency_refs/{i}",
                  "not a dependency of the program")  # fmt: skip
        c.require(key not in seen, f"{at}/affected_dependency_refs/{i}", "a dependency again")
        seen.add(key)
    differing = _differing([item for item in stated if item[0] in needed], wanted)
    c.require(not differing, f"{at}/affected_dependency_refs", f"impact_incomplete: {differing}")
    differing = _assertions_differ(replay["affected_assertion_ids"])
    c.require(not differing, f"{at}/affected_assertion_ids", differing)


def _assertions_differ(stated: Sequence[str]) -> str:
    """How the replay's assertions differ from all the program's, under either name the journey
    gives them (``other_producers``); empty when they are exactly those."""
    for own in (PROPOSED_EFFECTS, ACCEPTED_ASSERTIONS):
        if set(own) & set(stated):
            differing = _differing([(n, n) for n in stated], [(n, n) for n in own])
            return differing and f"impact_incomplete: {differing}"
    return f"names no assertion of this program: {', '.join(stated)}"


def check_promotion(b: JourneyBodies, c: Checker) -> None:
    """The promotion allows exactly this activation, for proposals only and without a model, and
    names exactly the reviews the program rests on, each once: the profile's, then the joins' in
    the program's order (the owner at the act compares them as a set)."""
    held, activation = b.only("PromotionDecision"), b.only("ActivationBinding")
    program = b.only("SemanticProgram").body
    promotion, binding, at = held.body, activation.body, held.pointer
    c.require(promotion["decision"] == "allow", f"{at}/decision", "promotion_not_allowed")
    for member, wanted in (
        ("program_ref", binding["program_ref"]),
        ("proposal_ref", program["mapping_proposal_ref"]),
        ("dependency_manifest_ref", binding["dependency_manifest_ref"]),
        ("readout_refs", binding["evaluation_refs"]),
        ("replay_ref", binding["replay_impact_ref"]),
        ("impact_ref", binding["replay_impact_ref"]),
        ("policy_ref", binding["task_policy_ref"]),
        ("authority_ref", binding["authority_ref"]),
        ("prior_binding_ref", binding["expected_previous_binding_ref"]),
        ("current_control_generation", binding["control_generation"]),
    ):
        c.require(_same(promotion[member], wanted), f"{at}/{member}", "promotion_of_another")
    for member, holds, code in (
        ("discretion_mode", promotion["discretion_mode"] == "D0"
         and not program["model_program_refs"], "discretion_exceeded"),
        ("allowed_effects", promotion["allowed_effects"] == ["emit_proposal"],
         "effect_not_allowed"),
        ("rollback_plan_ref", promotion["rollback_plan_ref"]["id"] == "nyc-rollback",
         "not the journey's own"),
        ("authority_ref", promotion["authority_ref"]["id"] == "nyc-authority",
         "not the journey's own"),
    ):  # fmt: skip
        c.require(holds, f"{at}/{member}", code)
    reviews = [binding["profile_review_ref"]]
    reviews += [b.cited(ref).body["review_ref"] for ref in program["approved_join_refs"]]
    differing = _differing(_cited_list(promotion["required_approval_refs"]), _cited_list(reviews))
    c.require(not differing, f"{at}/required_approval_refs",
              f"approvals_not_exact: {differing}")  # fmt: skip


def check_effect(b: JourneyBodies, c: Checker) -> None:
    """The activation is the synthetic environment's, and its effect is its own: no other
    program's activation has the same key or fingerprint."""
    held = b.only("ActivationBinding")
    binding, at = held.body, held.pointer
    for member, wanted, code in (
        ("state", "active", "activation_not_active"),
        ("environment", SYNTHETIC, "environment_mismatch"),
        ("writer", "trusted_canonical_writer", "another writer"),
    ):
        c.require(binding[member] == wanted, f"{at}/{member}", code)
    c.require(bool(b.other_activations), at, "no other activation to compare with")
    for other in b.other_activations:
        if _same(other["program_ref"], binding["program_ref"]):
            continue
        for member, name in (("effect_key", "key"), ("effect_fingerprint", "fingerprint")):
            c.require(binding[member] != other[member], f"{at}/{member}",
                      f"the effect {name} of another activation")  # fmt: skip


def check_clock_order(b: JourneyBodies, c: Checker) -> None:
    """The reviews follow the receipt of what they review and precede the compile, the compile the
    activation, and the activation ends no later than the promotion, the policy and the budget it
    rests on."""
    record, activation = b.only("CompileRecord"), b.only("ActivationBinding")
    compiled = utc_instant(record.body["compiled_at"])
    effective = utc_instant(activation.body["effective_at"])
    expires = utc_instant(activation.body["expires_at"])
    for held in b.of_kind("SemanticReviewDecision"):
        decided, at = utc_instant(held.body["decided_at"]), f"{held.pointer}/decided_at"
        c.require(decided <= compiled, at, "after the compile that rests on it")
        c.require(utc_instant(RECEIVED_AT) <= decided, at, "before the receipt of what it reviews")
    c.require(compiled <= effective, f"{activation.pointer}/effective_at",
              "activation_precedes_evidence")  # fmt: skip
    c.require(effective < expires, f"{activation.pointer}/expires_at", "activation_expired")
    policy, promotion = b.only("TaskPolicyVersion"), b.only("PromotionDecision")
    budget = b.cited(policy.body["budget_ref"])
    for held, member, code in (
        (policy, "expiry", "activation_outlives_policy"),
        (promotion, "expires_at", "activation_outlives_promotion"),
        (budget, "expires_at", "activation_outlives_budget"),
    ):
        c.require(expires <= utc_instant(held.body[member]), f"{held.pointer}/{member}", code)


CHECKS: Final[tuple[tuple[str, Callable[[JourneyBodies, Checker], None]], ...]] = (
    ("reference:bodies", check_references),
    ("evidence:views", check_evidence_views),
    ("evidence:items", check_evidence_items),
    ("scope:one", check_scope),
    ("workload:one", check_workloads),
    ("producer:statements", check_other_producers),
    ("review:decisions", check_reviews),
    ("relation:join_rules", check_join_rules),
    ("relation:join_statements", check_join_statements),
    ("descriptor:fixture_only", check_descriptors),
    ("closure:members", check_closure),
    ("chain:identities", check_chain),
    ("chain:targets", check_targets),
    ("chain:policy", check_policy),
    ("chain:evaluation", check_evaluation),
    ("chain:replay", check_replay),
    ("chain:promotion", check_promotion),
    ("chain:effect", check_effect),
    ("clock:order", check_clock_order),
)


def relation_problems(bodies: JourneyBodies) -> list[JourneyProblem]:
    """Every check over the bodies, in ``CHECKS`` order."""
    return run_checks(CHECKS, bodies)


# --- what the bodies name without a body --------------------------------------------------


def _describe(ref: Mapping[str, Any]) -> str:
    return f"{ref.get('kind', ref.get('contract_owner'))} {ref['id']}"


def unresolved_problems(b: JourneyBodies) -> list[JourneyProblem]:
    """What the owned bodies name and nothing held here states: each other producer's body at the
    first place that cites it, the place each descriptor says its body is at unless that is its
    own (its row of the journey, or the C202 form ``design://<identifier>``), each key authority,
    and the authoring task and the outbox, of which no journey member holds any."""
    found = []
    for other in OTHER_PRODUCER_REFS:
        places = (
            at for h in b.owned for at, ref in references(h.body, h.pointer) if _same(ref, other)
        )
        first = next(places, None)
        if first is not None:
            found.append(JourneyProblem("unresolved:reference", first, _describe(other)))
    for held in b.of_kind("ArtifactDescriptor"):
        location = held.body["schema_location"]
        if location not in (f"design://{held.id}", f"{JOURNEY_DOCUMENT}#{held.pointer}"):
            at = f"{held.pointer}/schema_location"
            found.append(JourneyProblem("unresolved:place", at, str(location)))
    for held in b.of_kind("ApprovedJoinContract"):
        for i, pair in enumerate(held.body["key_pairs"]):
            stated = f"{pair['namespace']} of {pair['issuer']}"
            at = f"{held.pointer}/key_pairs/{i}/namespace"
            found.append(JourneyProblem("unresolved:statement", at, stated))
    for held, member in (
        (b.only("MappingProposal"), "author_task_id"),
        (b.only("ActivationBinding"), "outbox_ref"),
    ):
        name = str(held.body[member])
        found.append(JourneyProblem("unresolved:name", f"{held.pointer}/{member}", name))
    return found


# --- what no check reads ------------------------------------------------------------------

_PROSE: Final = "prose: nothing states what it must say"
_ENTRY: Final = "any held body: only the manifest entry repeats the citation"
_ONLY: Final = "no other body states it"
# The members with a schema-valid change that passes every check above and every owner: for those
# values the exact oracle (the file's pinned hash) alone holds them. ``(kind, member) -> why``, a
# semantic rule by its body's kind; where only some values pass, the text begins with them.
ORACLE_ONLY: Final[Mapping[tuple[str, str], str]] = MappingProxyType(
    {
        ("ArtifactDescriptor", "purpose"): "prose around the identifier or endpoints it names",
        ("SemanticEvidenceView", "limits"): _PROSE,
        ("SemanticEvidenceView", "sample/coverage_limits"): _PROSE,
        ("SemanticMappingProfile", "claims/statement"): "prose, but for the namespace claim",
        ("SemanticMappingProfile", "claims/basis"): f"hypothesis or unresolved: {_ONLY}",
        ("SemanticMappingProfile", "assurance_policy_ref"): _ENTRY,
        ("SemanticMappingProfile", "mapping_proposal_refs"): _ENTRY,
        ("SemanticMappingProfile", "joinability_proposal_refs"): _ENTRY,
        ("SemanticMappingProfile", "review_state"): f"draft or needs_evidence: {_ONLY}",
        ("SemanticRule:valid_extent", "body/mode"): f"explicit_relation_scope: {_ONLY}",
        ("SemanticRule:valid_extent", "body/source_time_role"): _ONLY,
        ("SemanticRule:null_policy", "body/missing_key"): f"exclude_with_reason: {_ONLY}",
        ("SemanticRule:ambiguity_policy", "body/multiple_matches"): f"abstain: {_ONLY}",
        ("SemanticRule:multiplicity_policy", "body/output_grain"): (
            "prose: the emission batch words its grain otherwise"
        ),
        ("SemanticRule:multiplicity_policy", "body/deduplicate_witnesses_by"): _ONLY,
        ("JoinabilityProposal", "temporal_predicate"): _ONLY,
        ("JoinabilityProposal", "diagnostic_manifest_ref"): _ENTRY,
        ("JoinabilityProposal", "counterexample_refs"): _ENTRY,
        ("JoinabilityProposal", "source_profile_refs"): "another order: the owner takes a set",
        ("SemanticReviewDecision", "reviewer_id"): "a person: standing is judged at the act",
        ("SemanticReviewDecision", "decided_at"): "any instant from the receipt to the compile",
        ("MappingProposal", "production_trace_refs"): _ENTRY,
        ("TaskPolicyVersion", "task_kind"): _ONLY,
        ("TaskPolicyVersion", "required_review_role"): "the reviewer's role is judged at the act",
        ("TaskPolicyVersion", "fallback"): _ONLY,
        ("TaskPolicyVersion", "expiry"): "a later instant outlives the activation as well",
        ("DependencyManifest", "entries/role"): f"another C202 role: {_ONLY}",
        ("CompileRecord", "compiled_at"): "any instant from the last review to the activation",
        ("EvaluationBinding", "limits"): _PROSE,
        ("ReplayImpact", "affected_query_ids"): "any of the workload's queries, in any order",
        ("ReplayImpact", "affected_dependency_refs"): "a further dependency of the program",
        ("PromotionDecision", "expires_at"): "a later instant outlives the activation as well",
    }
)
