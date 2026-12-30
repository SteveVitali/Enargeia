"""The admitted semantic program executed over the admitted observations: what it asserts and what
it does not.

``run_program`` (the pure runtime) evaluates every mapping edge; this module adds only what the
runtime leaves to its executor: which observations are read under which alias, the emission rules,
the approved joins and the closed C202 ``AssertionProposalV2`` each emission becomes. An edge that
is broader than its target never states the target, and says so as an abstention while its rule may
still emit the source's own native value. Whatever cannot be asserted is an abstention with its
reason (never a null, a guess or a silent gap), and nothing here decides identity, commits or
restates a clock of the source.

Every edge has a scope of its own: one that does not cover an observation's placement does not
stand for it, whatever the activation covers, and says so. A list an edge's scope leaves empty
restricts nothing by itself, so there the activation's own restriction holds. An observation an
accepted correction supersedes is mapped by no edge.

An edge states something only by a value that stands (``_refusal``), its own target predicate and a
relation it is behind alike: an unknown condition, an abstention or an absent cell is never a yes.
One pair of records takes one assertion of a relation, from the first of its approved contracts
that supports it and can state it.

Outputs follow the program's emission-rule order, then the bytewise UTF-8 order of the observation
IDs, whatever order the records arrived in.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.interpreter import (
    BROAD_RELATIONS,
    AdmittedRecord,
    BoundExpression,
    Interpreter,
    PinnedInputs,
    Present,
    ProgramValue,
    Result,
    RuntimeRefusal,
    StepBudget,
    SubjectHandle,
    admitted_record,
    execution_frame,
    run_program,
    value_result,
)
from engine.native_acceptance import BATCH_OWNER
from engine.semantic_programs import EMISSION_KIND
from engine.semantic_rules import parse_selector, plain, same

from .admission import SUPERSEDED, Admission, Admitted
from .documents import effect_identity, version_of
from .joins import PAIR_UNSUPPORTED, JoinRun, Side, Witnessed, cells, rule_body
from .ports import ExecutionFacts, ExecutionRules
from .records import (
    Connection,
    Doc,
    EmissionWords,
    asked,
    document,
    known,
    require,
    texts,
)

OBSERVATION_REF: Final = "C201.NativeObservationV2"
OWNER: Final = "semantic normalization"
BROADER_CODE: Final = "BROADER_CODE_NOT_NARROWED"
INTERVAL_UNKNOWN: Final = "VALID_INTERVAL_UNKNOWN"
WITHHELD: Final = "observation_withheld"
CLOCK_UNREADABLE: Final = "observation_clock_unreadable"
OUT_OF_SCOPE: Final = "mapping_edge_out_of_scope"


class _Judged:
    """The compiled program the eligibility check just judged, as the runtime's program seam: the
    program judged is the program run, never a second read of a registry."""

    def __init__(self, program: Doc) -> None:
        self._program = program

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        if not same(self._program["artifact"], ref):
            raise RuntimeRefusal("absent", "program_not_judged")
        return self._program


@dataclass(slots=True)
class Emitted:
    """What one run produced, in emission order."""

    proposals: list[dict[str, Any]] = field(default_factory=list)
    abstentions: list[dict[str, str]] = field(default_factory=list)
    values: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: list[dict[str, Any]] = field(default_factory=list)
    said: set[tuple[str, str, str]] = field(default_factory=set)

    def abstain(self, item: Admitted, selectors: Iterable[str], reason: str) -> None:
        """Once per observation, selector and reason."""
        for selector in selectors:
            said = (item.observation_id, selector, reason)
            if said not in self.said:
                self.said.add(said)
                members = ("observation_id", "selector", "reason")
                self.abstentions.append(dict(zip(members, said, strict=True)))

    def note(self, code: str, reason: str, items: Iterable[str], selectors: Sequence[str]) -> None:
        self.diagnostics.append(
            {
                "code": code,
                "reason": reason,
                "owner": OWNER,
                "input_refs": [observation_ref(i) for i in items],
                "selectors": list(selectors),
                "severity": "warning",
                "next_action": None,
            }
        )


def observation_ref(observation_id: str) -> dict[str, str]:
    return {"kind": OBSERVATION_REF, "id": observation_id}


def selectors_of(expression: Any) -> list[str]:
    """Every selector an IR expression reads, in document order."""
    if isinstance(expression, Mapping):
        own = [str(expression["selector"])] if expression.get("op") == "read" else []
        return own + [s for v in expression.values() for s in selectors_of(v)]
    if isinstance(expression, (list, tuple)):
        return [s for v in expression for s in selectors_of(v)]
    return []


def _ordered(items: Iterable[Admitted]) -> list[Admitted]:
    return sorted(items, key=lambda i: i.observation_id.encode("utf-8"))


@dataclass(frozen=True, slots=True)
class _Rule:
    ref: Doc
    action: Doc
    subject: BoundExpression | None = None
    value: BoundExpression | None = None
    words: EmissionWords | None = None


@dataclass(frozen=True, slots=True)
class _Edge:
    """One mapping edge: the scope it stands in and, by each alias it is tried for, every cell its
    source expression reads there, in order (its own ID when it reads none)."""

    body: Doc
    rule: _Rule
    scope: Doc
    reads: Mapping[str, tuple[str, ...]]

    @property
    def edge_id(self) -> str:
        return str(self.body["edge_id"])

    def targets(self, predicate: Doc) -> bool:
        target = self.body["target_predicate_ref"]
        return target is not None and same(target, predicate)


def _no_value(result: Result) -> str | None:
    """Why ``result`` is no value an assertion could state, or ``None``."""
    if isinstance(result, SubjectHandle):
        return "source_handle_not_a_value"
    if isinstance(result, Present):
        return None
    reason = getattr(result, "reason", None) or result.state
    return f"{getattr(result, 'native_state', result.state)}:{reason}"


def _between(pair: Witnessed) -> tuple[str, str]:
    """The two records a pair relates."""
    return pair.left[0].subject_id, pair.right[0].subject_id


def _refusal(edge: _Edge, value: ProgramValue) -> str | None:
    """Why the edge's value does not stand for the observation it was tried for, or ``None``. The
    one rule for what an edge emits and for the relations it is behind."""
    if edge.rule.action["op"] == "abstain":
        return str(edge.rule.action["reason"])
    return _no_value(value.result)


@dataclass(slots=True)
class Emission:
    """One run of one judged program (module docstring). ``rule_of`` reads a recorded C202
    ``EmissionRule`` body exactly; ``stopped`` answers whether the run's time is over;
    ``approved`` is the activation's scope, which every admitted observation lies within."""

    conn: Connection
    realm: str
    tenant_id: str
    request: Doc
    program: Doc
    approved: Doc
    joins: tuple[Doc, ...]
    admission: Admission
    rules: ExecutionRules
    facts: ExecutionFacts
    pinned: PinnedInputs
    rule_of: Callable[[Doc], Doc]
    max_steps: int
    stopped: Callable[[], bool]
    source_alias: str = ""
    out: Emitted = field(default_factory=Emitted)
    pairs: int = 0
    values: dict[tuple[str, str], ProgramValue] = field(default_factory=dict)
    edges: list[_Edge] = field(default_factory=list)

    def run(self) -> Emitted:
        program, limits = self.program, self.request["limits"]
        require(program["deterministic"] is True, "unavailable", "model_execution_unavailable",
                "/program_ref")  # fmt: skip
        aliased = self._aliases()
        records = {
            i.observation_id: admitted_record(observation_ref(i.observation_id), cells(i.body))
            for i in self.admission.admitted
        }
        budget = StepBudget(self.max_steps, limits["max_input_records"], self.stopped)
        interpreter = Interpreter(self.rules, program["operator_registry_ref"], self.pinned, budget)
        rules = self._rules(interpreter)
        ran = run_program(
            _Judged(program), self.rules, self.pinned, budget, realm=self.realm,
            tenant_id=self.tenant_id, program_ref=program["artifact"],
            run_effect=self.request["execution_request"]["effect_key"],
            observations={
                i.observation_id: execution_frame(
                    {alias: records[i.observation_id]}, default_alias=alias, subject=i.binding
                )
                for alias, items in aliased.items() for i in items
            },
        )  # fmt: skip
        self.values = {(v.effect[1], v.effect[2]): v for v in ran.values}
        self.edges = self._mapping_edges(rules)
        joins = JoinRun(
            self.realm, self.tenant_id, self.rules, self.facts, interpreter, records,
            self.admission.gap, self._charge, self._tick, self._behind,
        )  # fmt: skip
        for name in self.admission.withheld:
            self.out.note(WITHHELD, "outside the current use or approved scope",
                          [name], [])  # fmt: skip
        for item in self.admission.admitted:
            if item.clock_unreadable:
                said = "a bound of its clock names no time that can be read"
                self.out.note(CLOCK_UNREADABLE, said, [item.observation_id], [])
        self._superseded(aliased)
        self._uncovered(aliased)
        for rule in rules:
            if rule.action["op"] == "emit_native_relation":
                self._relations(rule, joins, aliased)
            else:
                self._values(rule, aliased, records, interpreter)
        return self.out

    # --- the declared inputs -------------------------------------------------------------------

    def _aliases(self) -> dict[str, list[Admitted]]:
        """Every admitted observation under the one alias its source profile's streams give it."""
        profiles: dict[str, Doc] = {}
        for join in self.joins:
            for side in ("left", "right"):
                alias, ref = str(join[f"{side}_alias"]), join[f"{side}_profile_ref"]
                require(same(profiles.setdefault(alias, ref), ref), "invalid", "alias_ambiguous",
                        "/approved_join_refs")  # fmt: skip
        source = self.program["source_profile_ref"]
        # what a selector without an alias reads: the program's own source
        own = [alias for alias, ref in profiles.items() if same(ref, source)]
        for edge in self.program["mapping_edges"]:
            for selector in selectors_of(edge["source_expression"]):
                named = parse_selector(selector, "/mapping_edges").alias
                if named is not None and named not in profiles:
                    profiles[named] = source
                    own.append(named)
        if not own:
            profiles["source"] = source
            own = ["source"]
        require(len(own) == 1, "invalid", "alias_ambiguous", "/mapping_edges")
        self.source_alias = own[0]
        streams = {alias: self._streams(ref) for alias, ref in profiles.items()}
        out: dict[str, list[Admitted]] = {alias: [] for alias in profiles}
        for item in _ordered(self.admission.admitted):
            under = [alias for alias, held in streams.items() if item.stream in held]
            pointer = f"/execution_request/observation_ids/{item.observation_id}"
            require(bool(under), "invalid", "observation_not_mapped", pointer)
            require(len(under) == 1, "unavailable", "alias_ambiguous", pointer)
            out[under[0]].append(item)
        return out

    def _streams(self, profile_ref: Doc) -> frozenset[tuple[str, str]]:
        code, at = "profile_streams_unknown", "/program_ref"
        found = known(
            lambda: self.facts.streams(self.realm, self.tenant_id, plain(profile_ref)), frozenset,
            code, at,
        )  # fmt: skip
        exact = all(type(s) is tuple and len(s) == 2 and texts(*s) for s in found)
        require(exact, "unavailable", code, at)
        return found

    def _rules(self, interpreter: Interpreter) -> list[_Rule]:
        """Every emission rule of the program, read and bound before any value is produced."""
        declared = list(self.program["emission_rule_refs"])
        reached = [e["emission_rule_ref"] for e in self.program["mapping_edges"]]
        for i, ref in enumerate(reached):
            at = f"/mapping_edges/{i}"
            require(any(same(d, ref) for d in declared), "invalid", "emission_rule_not_in_program",
                    f"{at}/emission_rule_ref")  # fmt: skip
            # the edge takes its cells as the source states them, by a rule that still stands
            kept = self.program["mapping_edges"][i]["native_preservation_rule_ref"]
            rule_body(self.rules, kept, "native_preservation",
                      f"{at}/native_preservation_rule_ref")  # fmt: skip
        out = []
        for i, ref in enumerate(declared):
            at = f"/emission_rule_refs/{i}"
            require(ref["kind"] == EMISSION_KIND, "invalid", "emission_rule_not_in_program", at)
            action = self.rule_of(ref)["action"]
            if action["op"] == "abstain":
                out.append(_Rule(ref, action))
                continue
            relation = action["op"] == "emit_native_relation"
            named = any(same(e, ref) for e in reached)
            require(relation != named, "invalid", "emission_rule_not_reached", at)
            value = action["target_expression" if relation else "value_expression"]
            words = known(
                lambda ref=ref: self.facts.words(self.realm, self.tenant_id, plain(ref)),  # type: ignore[misc]
                EmissionWords, "emission_words_unknown", at,
            )  # fmt: skip
            require(not relation or words.relation_scope is not None, "unavailable",
                    "emission_words_unknown", at)  # fmt: skip
            out.append(
                _Rule(
                    ref,
                    action,
                    interpreter.bind(action["subject_expression"], f"{at}/subject_expression"),
                    interpreter.bind(value, f"{at}/value"),
                    words,
                )
            )
        return out

    def _mapping_edges(self, rules: Sequence[_Rule]) -> list[_Edge]:
        """Every edge under its rule. An edge that reads no cell (a literal) is tried only for the
        records its rule reads: the program's own source unless the rule names another alias."""
        out = []
        for edge in self.program["mapping_edges"]:
            rule = next(r for r in rules if same(r.ref, edge["emission_rule_ref"]))
            reads: dict[str, tuple[str, ...]] = {}
            for text in selectors_of(edge["source_expression"]):
                read = parse_selector(text, "/")
                alias = read.alias or self.source_alias
                reads[alias] = tuple(dict.fromkeys((*reads.get(alias, ()), read.target)))
            if not reads:
                named = {
                    parse_selector(s, "/").alias or self.source_alias
                    for member in ("subject_expression", "value_expression")
                    for s in selectors_of(rule.action.get(member))
                } or {self.source_alias}
                reads = dict.fromkeys(named, (str(edge["edge_id"]),))
            # an empty list claims no restriction (ADR-190 section 3): the activation's holds there
            scope = {m: stated or self.approved[m] for m, stated in edge["scope"].items()}
            out.append(_Edge(edge, rule, scope, reads))
        return out

    def _charge(self, members: int, pairs: int) -> None:
        """One key group's members and pairs of witnesses, before any of them is judged."""
        self._tick()
        self.pairs += pairs
        limits = self.request["limits"]
        for used, limit, code in (
            (members, "max_group_members", "group_members_exhausted"),
            (pairs, "max_group_pair_checks", "group_pair_checks_exhausted"),
            (self.pairs, "max_candidate_pairs", "candidate_pairs_exhausted"),
        ):
            require(used <= limits[limit], "exhausted", code, f"/limits/{limit}")

    def _tick(self) -> None:
        require(not self.stopped(), "exhausted", "run_timeout", "/limits/max_elapsed_ms")

    # --- values --------------------------------------------------------------------------------

    def _superseded(self, aliased: Mapping[str, list[Admitted]]) -> None:
        """An observation an accepted correction supersedes: named, and abstained for every cell an
        edge would read. Nothing is said of the corrections, which nobody judged for this run."""
        for alias, items in aliased.items():
            for item in items:
                if not item.superseded:
                    continue
                self.out.note(SUPERSEDED, "not current", [item.observation_id], [])
                for edge in self.edges:
                    self.out.abstain(item, edge.reads.get(alias, ()), SUPERSEDED)

    def _uncovered(self, aliased: Mapping[str, list[Admitted]]) -> None:
        """Every edge whose own scope does not cover an observation it reads; each cell it reads
        is abstained when no edge that reads it covers the observation."""
        for alias, items in aliased.items():
            tried = [e for e in self.edges if alias in e.reads]
            for item in items:
                if item.superseded:
                    continue
                covered = {s for e in tried if item.within(e.scope) for s in e.reads[alias]}
                for edge in tried:
                    if item.within(edge.scope):
                        continue
                    self.out.note(OUT_OF_SCOPE, f"mapping edge {edge.edge_id} is for another scope",
                                  [item.observation_id], edge.reads[alias])  # fmt: skip
                    left = [s for s in edge.reads[alias] if s not in covered]
                    self.out.abstain(item, left, OUT_OF_SCOPE)

    def _applied(self, edge: _Edge, alias: str, item: Admitted) -> ProgramValue | None:
        """The edge's value for this observation, or ``None`` when the edge is not about it:
        another source, a corrected observation, another scope, or conditions that are false. A
        value here may still be an abstention: ``_refusal`` says whether it stands."""
        if alias not in edge.reads or item.superseded or not item.within(edge.scope):
            return None
        return self.values.get((item.observation_id, edge.edge_id))

    def _behind(self, contract: Doc, alias: str, item: Admitted) -> str | None:
        """Why the edges behind the contract's relation do not state it for this record, or
        ``None``. Behind it are the edges that target the relation, and those that abstain on one
        of its key cells: the mapping's reviewers say that cell has no supported meaning there. Any
        of the latter refuses. Of the former one that stands is enough, as for a value (09 section
        4.5 step 6: "true OR unknown=true"); when none does, the first one's own reason refuses."""
        relation = contract["relation_predicate_ref"]
        side = "left_selector" if alias == contract["left_alias"] else "right_selector"
        keys = {parse_selector(k[side], "/").target for k in contract["key_pairs"]}
        tried = [e for e in self.edges if alias in e.reads]
        found = [(e, self._applied(e, alias, item)) for e in tried]
        applied = [(e, value) for e, value in found if value is not None]
        for edge, _ in applied:
            about = edge.targets(relation) or not keys.isdisjoint(edge.reads[alias])
            if about and edge.rule.action["op"] == "abstain":
                return f"relation_edge_abstains:{edge.edge_id}"
        if not any(e.targets(relation) for e in tried):
            return None
        refused = []
        for edge, value in applied:
            if not edge.targets(relation):
                continue
            reason = _refusal(edge, value)
            if reason is None and value.emits_target:
                return None
            refused.append(reason or f"target_not_emitted:{value.relation}")
        return refused[0] if refused else "relation_edge_does_not_apply"

    def _values(
        self, rule: _Rule, aliased: Mapping[str, list[Admitted]],
        records: Mapping[str, AdmittedRecord], interpreter: Interpreter,
    ) -> None:  # fmt: skip
        edges = [e for e in self.edges if same(e.rule.ref, rule.ref)]
        alias_of = {i.observation_id: alias for alias, items in aliased.items() for i in items}
        for item in _ordered(i for items in aliased.values() for i in items):
            alias = alias_of[item.observation_id]
            standing: list[_Edge] = []
            for edge in edges:
                value = self._applied(edge, alias, item)
                if value is not None and self._stands(edge, value, item, edge.reads[alias]):
                    standing.append(edge)
            if standing:  # one assertion of the rule, however many of its edges stand
                frame = execution_frame(
                    {alias: records[item.observation_id]}, default_alias=alias,
                    subject=item.binding,
                )  # fmt: skip
                assert rule.subject is not None and rule.value is not None
                subject = interpreter.evaluate(rule.subject, frame).result
                found = interpreter.evaluate(rule.value, frame).result
                self._assert(rule, standing, item, alias, subject, found)

    def _stands(
        self, edge: _Edge, value: ProgramValue, item: Admitted, read: tuple[str, ...]
    ) -> bool:
        """Whether the edge's rule may emit for this observation; a refusal is recorded for every
        cell it read."""
        refused = _refusal(edge, value)
        if refused is not None:
            self.out.abstain(item, read, refused)
            if edge.rule.action["op"] != "abstain":
                self._keep(value.result)
            return False
        if value.relation in BROAD_RELATIONS:
            self.out.abstain(item, read, f"target_not_emitted:{value.relation}")
        # a broad edge's rule may emit another predicate, never the edge's own target
        return value.emits_target or not edge.targets(edge.rule.action["predicate_ref"])

    def _keep(self, result: Result) -> None:
        """A result that is no value, whole, beside the abstention that names it; a native-subject
        handle has no value document."""
        if not isinstance(result, SubjectHandle):
            self.out.values.append(value_result(result))

    def _assert(
        self, rule: _Rule, standing: Sequence[_Edge], item: Admitted, alias: str, subject: Result,
        found: Result,
    ) -> None:  # fmt: skip
        predicate, reason = rule.action["predicate_ref"], _no_value(found)
        targeted = any(e.targets(predicate) for e in standing)
        if not isinstance(found, Present):
            self._keep(found)
        elif found.value["kind"] != "inherited_native" and not targeted:
            # a predicate no edge targets takes only the source's own native value
            reason = "derived_value_of_another_predicate"
        elif not isinstance(subject, SubjectHandle):
            reason = "subject_not_native"
        else:
            broad = any(e.body["relation"] in BROAD_RELATIONS for e in standing)
            reason = self._propose(
                rule, predicate, {alias: (item,)}, [], plain(found.value), None,
                [BROADER_CODE] if broad else [],
            )  # fmt: skip
        if reason is not None:
            self.out.abstain(item, [s for e in standing for s in e.reads[alias]], reason)

    # --- relations -----------------------------------------------------------------------------

    def _relations(
        self, rule: _Rule, joins: JoinRun, aliased: Mapping[str, list[Admitted]]
    ) -> None:
        relation = rule.action["relation_ref"]
        approved = [j for j in self.joins if same(j["relation_predicate_ref"], relation)]
        require(bool(approved), "forbidden", "relation_without_approved_join",
                "/emission_rule_refs")  # fmt: skip
        assert rule.words is not None
        scope = str(rule.words.relation_scope)
        stated: set[tuple[str, str]] = set()
        for contract in approved:
            require(
                same(contract["valid_extent_rule_ref"], rule.action["valid_extent_rule_ref"]),
                "invalid", "extent_rule_differs", "/approved_join_refs",
            )  # fmt: skip
            left = Side(contract["left_alias"], tuple(aliased[contract["left_alias"]]))
            right = Side(contract["right_alias"], tuple(aliased[contract["right_alias"]]))
            key = parse_selector(contract["key_pairs"][0]["left_selector"], "/").target
            for side, member in ((left, "left_selector"), (right, "right_selector")):
                read = [parse_selector(k[member], "/").target for k in contract["key_pairs"]]
                for item in side.items:
                    if item.superseded:  # said of the corrected record itself, at either end
                        self.out.abstain(item, read, SUPERSEDED)
            joined = joins.run(contract, left, right, scope)
            for item, reason in joined.abstained:
                self.out.abstain(item, [key], reason)
            for note in joined.notes:
                self.out.note(note.code, note.reason, [i.observation_id for i in note.items],
                              [key])  # fmt: skip
            for group in joined.groups:
                # whether a pair of this group is stated: by another contract, wherever it stands
                # in the group, or by this one once its proposal is made
                settled = any(_between(pair) in stated for pair in group)
                for pair in group:
                    between = _between(pair)
                    named = [i.observation_id for i in (*pair.left, *pair.right)]
                    if between in stated:  # one assertion names one approved contract
                        said = f"approved join {contract['artifact']['id']} supports it too"
                        self.out.note("relation_already_stated", said, named, [key])
                    elif settled:
                        self.out.note("join_pair_collapsed", joined.grain, named, [key])
                    else:
                        refused = self._relate(rule, contract, joins, left, right, pair, scope)
                        if refused is None:
                            stated.add(between)
                            settled = True
                        else:
                            self.out.abstain(pair.left[0], [key], refused)
                            self.out.note(PAIR_UNSUPPORTED, refused, named, [key])

    def _relate(
        self, rule: _Rule, contract: Doc, joins: JoinRun, left: Side, right: Side, pair: Witnessed,
        scope: str,
    ) -> str | None:  # fmt: skip
        """Propose the relation of one supported pair; why it cannot be stated, or ``None``."""
        items = {left.alias: pair.left[0], right.alias: pair.right[0]}
        assert rule.subject is not None and rule.value is not None
        subject = joins.interpreter.evaluate(rule.subject, joins.frame(items, left.alias)).result
        target = joins.interpreter.evaluate(rule.value, joins.frame(items, right.alias)).result
        ends = [
            isinstance(r, SubjectHandle) and plain(r.binding) == plain(items[alias].binding)
            for r, alias in ((subject, left.alias), (target, right.alias))
        ]
        if not all(ends):
            return "relation_endpoint_not_native"
        value = {
            "kind": "inherited_native",
            "value": {
                "kind": "EntityLinkValue",
                "target": plain(items[right.alias].binding["source_subject"]),
                "target_type": items[right.alias].registered_type,
                "relation_scope": scope,
            },
        }
        keys = [(left.alias, k["left_selector"]) for k in contract["key_pairs"]]
        keys += [(right.alias, k["right_selector"]) for k in contract["key_pairs"]]
        return self._propose(
            rule, rule.action["relation_ref"], {left.alias: pair.left, right.alias: pair.right},
            keys, value, contract, [INTERVAL_UNKNOWN],
        )  # fmt: skip

    # --- the proposal --------------------------------------------------------------------------

    def _propose(
        self, rule: _Rule, predicate: Doc, witnesses: Mapping[str, tuple[Admitted, ...]],
        keys: Sequence[tuple[str, str]], value: dict[str, Any], contract: Doc | None,
        anomalies: list[str],
    ) -> str | None:  # fmt: skip
        """One ``AssertionProposalV2``; or why there is none, when its evidence or extent is not
        there, which the caller records. ``witnesses`` holds the subject's observations first."""
        action, execution = rule.action, self.request["execution_request"]
        items = [i for side in witnesses.values() for i in side]
        first = items[0]
        refs = list(action["support_selector_refs"])
        refs += (contract or {}).get("evidence_selector_refs", ())
        support = self._evidence(witnesses, keys, refs)
        contrary = self._evidence(witnesses, (), action["contrary_selector_refs"])
        if support is None or contrary is None:
            return "evidence_unavailable"
        if any(c in support for c in contrary):
            return "evidence_both_ways"
        extent = rule_body(
            self.rules, action["valid_extent_rule_ref"], "valid_extent", "/valid_extent_rule_ref"
        )
        inherited = extent["extent"]
        ends = (inherited["start"], inherited["end"])
        if extent["mode"] != "unknown" or (inherited["kind"], inherited["bounds"]) != (
            "unknown", "unknown",
        ) or any(e["state"] != "unknown" for e in ends):  # fmt: skip
            # no rule states the grammar that reads an endpoint cell (D-RES01B-4): never a guess
            return "valid_extent_not_readable"
        assert rule.words is not None
        observed = list({i.observation_id: i for i in items}.values())
        names = [i.observation_id for i in observed]
        preserved = [version_of(i.body["native_preservation_profile_ref"]) for i in observed]
        self.out.proposals.append(
            {
                "effect_id": effect_identity(execution["effect_key"], names, rule.ref, 0),
                "operation": "assert",
                "subject": plain(first.binding["source_subject"]),
                "predicate": {"id": predicate["id"], "version": predicate["version"]},
                "value": value,
                "object": None,
                "polarity": "asserts",
                "origin": "source_semantic_mapping",
                "valid_extent": {
                    "shape": "unknown",
                    "lower": None,
                    "upper": None,
                    "lower_state": "unknown",
                    "upper_state": "unknown",
                    "bounds": "unknown",
                    "uncertainty_reason": rule.words.uncertainty_reason,
                },
                "support": support,
                "contrary": contrary,
                "program_ref": plain(execution["program_ref"]),
                "emission_rule_ref": plain(rule.ref),
                "replaces": [],
                "cause": "initial",
                "produced_at": execution["inference_at"],
                "knowledge_commit": None,
                "extraction_ref": version_of(first.body["extraction_ref"]),
                "mapping_ref": version_of(self.program["source_profile_ref"]),
                "rule_model_ref": None,
                "anomaly_codes": anomalies,
                "conflict_group": None,
                "current_policy_binding": plain(execution["current_policy_binding"]),
                "activation_ref": plain(execution["activation_ref"]),
                "approved_join_ref": None if contract is None else plain(contract["artifact"]),
                "native_preservation_refs": [
                    p for n, p in enumerate(preserved) if p not in preserved[:n]
                ],
                "observation_clocks": [
                    {
                        "observation_ref": observation_ref(i.observation_id),
                        "clock": plain(i.body["observation_clock"]),
                    }
                    for i in observed
                ],
                "output_grain": rule.words.output_grain,
                "inherited_valid_extent": plain(inherited),
            }
        )
        require(
            len(self.out.proposals) <= self.request["limits"]["max_output_assertions"],
            "exhausted", "output_assertions_exhausted", "/limits/max_output_assertions",
        )  # fmt: skip
        return None

    def _evidence(
        self, witnesses: Mapping[str, tuple[Admitted, ...]], keys: Sequence[tuple[str, str]],
        refs: Sequence[Doc],
    ) -> list[dict[str, Any]] | None:  # fmt: skip
        """The registered locators of ``keys``, then of every cell the selector rules name, each
        once; ``None`` when a named cell is not a present native value of its observation."""
        named = [(alias, parse_selector(s, "/").target) for alias, s in keys]
        for ref in refs:
            body = rule_body(self.rules, ref, "evidence_selector", "/support_selector_refs")
            named += [
                (body["observation_alias"], parse_selector(s, "/").target)
                for s in body["cell_or_region_selectors"]
            ]
        out: list[dict[str, Any]] = []
        for alias, target in named:
            for item in witnesses.get(alias, ()):
                cell = cells(item.body).get(target)
                if cell is None or cell["state"] != "present":
                    return None
                located = self._located(item, target)
                if located not in out:
                    out.append(located)
            if alias not in witnesses:
                return None
        return out

    def _located(self, item: Admitted, target: str) -> dict[str, Any]:
        pointer = f"/support/{item.observation_id}{target}"
        found = document(
            lambda: self.facts.locator(
                self.conn, self.tenant_id, item.observation_id, item.batch_id, target
            ),
            "evidence_locator_unknown",
            pointer,
        )
        exact = (
            found.get("observation_ref") == observation_ref(item.observation_id)
            and found.get("batch_ref") == {"kind": BATCH_OWNER, "id": item.batch_id}
            and found.get("selector") == target
        )
        require(exact, "invalid", "evidence_locator_differs", pointer)
        return found


def emitted(run: Emission) -> Emitted:
    """``run``, with the runtime's and rule owner's refusals as this kernel's own."""
    return asked(run.run, "execution_unjudged")


__all__ = ["Emission", "Emitted", "emitted", "observation_ref"]
