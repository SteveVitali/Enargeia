"""The admitted semantic program executed over the admitted observations: what it asserts and what
it does not.

``run_program`` (the pure runtime) evaluates every mapping edge; this module adds only what the
runtime leaves to its executor: which observations are read under which alias, the emission rules,
the approved joins and the closed C202 ``AssertionProposalV2`` each emission becomes. An edge that
is broader than its target never states the target, and says so as an abstention while its rule may
still emit the source's own native value. Whatever cannot be asserted is an abstention with its
reason (never a null, a guess or a silent gap), and nothing here decides identity, commits or
restates a clock of the source.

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

from .admission import Admission, Admitted
from .documents import effect_identity, version_of
from .joins import JoinRun, Side, Witnessed, cells
from .ports import ExecutionFacts, ExecutionRules
from .records import Connection, Doc, EmissionWords, asked, known, require

OBSERVATION_REF: Final = "C201.NativeObservationV2"
OWNER: Final = "semantic normalization"
BROADER_CODE: Final = "BROADER_CODE_NOT_NARROWED"
INTERVAL_UNKNOWN: Final = "VALID_INTERVAL_UNKNOWN"
WITHHELD: Final = "observation_withheld"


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

    def abstain(self, item: Admitted, selector: str, reason: str) -> None:
        """Once per observation, selector and reason."""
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


@dataclass(slots=True)
class Emission:
    """One run of one judged program (module docstring). ``rule_of`` reads a recorded C202
    ``EmissionRule`` body exactly; ``stopped`` answers whether the run's time is over."""

    conn: Connection
    realm: str
    tenant_id: str
    request: Doc
    program: Doc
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
        values = {(v.effect[1], v.effect[2]): v for v in ran.values}
        joins = JoinRun(
            self.realm, self.tenant_id, self.rules, self.facts, interpreter, records,
            self.admission.complete, self._charge,
        )  # fmt: skip
        for name in self.admission.withheld:
            self.out.note(WITHHELD, "outside the current use or approved scope",
                          [name], [])  # fmt: skip
        for rule in rules:
            if rule.action["op"] == "emit_native_relation":
                self._relations(rule, joins, aliased)
            else:
                self._edges(rule, values, aliased, records, interpreter)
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
        streams = {
            alias: known(
                lambda ref=ref: self.facts.streams(self.realm, self.tenant_id, plain(ref)),  # type: ignore[misc]
                frozenset, "profile_streams_unknown", "/program_ref",
            )
            for alias, ref in profiles.items()
        }  # fmt: skip
        out: dict[str, list[Admitted]] = {alias: [] for alias in profiles}
        for item in _ordered(self.admission.admitted):
            under = [alias for alias, held in streams.items() if item.stream in held]
            pointer = f"/execution_request/observation_ids/{item.observation_id}"
            require(bool(under), "invalid", "observation_not_mapped", pointer)
            require(len(under) == 1, "unavailable", "alias_ambiguous", pointer)
            out[under[0]].append(item)
        return out

    def _rules(self, interpreter: Interpreter) -> list[_Rule]:
        """Every emission rule of the program, read and bound before any value is produced."""
        declared = list(self.program["emission_rule_refs"])
        reached = [e["emission_rule_ref"] for e in self.program["mapping_edges"]]
        for i, ref in enumerate(reached):
            require(any(same(d, ref) for d in declared), "invalid", "emission_rule_not_in_program",
                    f"/mapping_edges/{i}/emission_rule_ref")  # fmt: skip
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

    def _charge(self, pairs: int) -> None:
        self.pairs += pairs
        require(self.pairs <= self.request["limits"]["max_candidate_pairs"], "exhausted",
                "candidate_pairs_exhausted", "/limits/max_candidate_pairs")  # fmt: skip

    # --- values --------------------------------------------------------------------------------

    def _edges(
        self, rule: _Rule, values: Mapping[tuple[str, str], ProgramValue],
        aliased: Mapping[str, list[Admitted]], records: Mapping[str, AdmittedRecord],
        interpreter: Interpreter,
    ) -> None:  # fmt: skip
        edges = [e for e in self.program["mapping_edges"] if same(e["emission_rule_ref"], rule.ref)]
        alias_of = {i.observation_id: alias for alias, items in aliased.items() for i in items}
        for item in _ordered(i for items in aliased.values() for i in items):
            alias = alias_of[item.observation_id]
            standing: list[tuple[Doc, str]] = []
            for edge in edges:
                read = [parse_selector(s, "/") for s in selectors_of(edge["source_expression"])]
                if read and alias not in {s.alias or self.source_alias for s in read}:
                    continue  # the edge reads another source
                value = values.get((item.observation_id, str(edge["edge_id"])))
                if value is None:
                    continue  # its conditions are false of this observation
                selector = read[0].target if read else str(edge["edge_id"])
                if self._stands(edge, value, item, selector, rule.action):
                    standing.append((edge, selector))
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
        self, edge: Doc, value: ProgramValue, item: Admitted, selector: str, action: Doc
    ) -> bool:
        """Whether the edge's rule may emit for this observation; its refusals are recorded."""
        result = value.result
        if action["op"] == "abstain":
            self.out.abstain(item, selector, str(action["reason"]))
            return False
        if not isinstance(result, Present):
            self._unasserted(item, selector, result)
            return False
        target = edge["target_predicate_ref"]
        if value.relation in BROAD_RELATIONS:
            self.out.abstain(item, selector, f"target_not_emitted:{value.relation}")
        # a broad edge's rule may emit another predicate, never the edge's own target
        states_target = target is not None and same(target, action["predicate_ref"])
        return value.emits_target or not states_target

    def _unasserted(self, item: Admitted, selector: str, result: Result) -> None:
        """A result that is no value is kept whole beside the abstention that names it."""
        if isinstance(result, SubjectHandle):
            self.out.abstain(item, selector, "source_handle_not_a_value")
            return
        reason = getattr(result, "reason", None) or result.state
        state = getattr(result, "native_state", result.state)
        self.out.abstain(item, selector, f"{state}:{reason}")
        self.out.values.append(value_result(result))

    def _assert(
        self, rule: _Rule, standing: Sequence[tuple[Doc, str]], item: Admitted, alias: str,
        subject: Result, found: Result,
    ) -> None:  # fmt: skip
        selector, predicate = standing[0][1], rule.action["predicate_ref"]
        if not isinstance(found, Present):
            self._unasserted(item, selector, found)
            return
        targets = [e["target_predicate_ref"] for e, _ in standing]
        native = found.value["kind"] == "inherited_native"
        if not native and not any(t is not None and same(t, predicate) for t in targets):
            # a predicate no edge targets takes only the source's own native value
            self.out.abstain(item, selector, "derived_value_of_another_predicate")
            return
        if not isinstance(subject, SubjectHandle):
            self.out.abstain(item, selector, "subject_not_native")
            return
        broad = any(e["relation"] in BROAD_RELATIONS for e, _ in standing)
        self._propose(
            rule, predicate, {alias: (item,)}, [], plain(found.value), None,
            [BROADER_CODE] if broad else [], selector,
        )  # fmt: skip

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
        for contract in approved:
            require(
                same(contract["valid_extent_rule_ref"], rule.action["valid_extent_rule_ref"]),
                "invalid", "extent_rule_differs", "/approved_join_refs",
            )  # fmt: skip
            left = Side(contract["left_alias"], tuple(aliased[contract["left_alias"]]))
            right = Side(contract["right_alias"], tuple(aliased[contract["right_alias"]]))
            key = parse_selector(contract["key_pairs"][0]["left_selector"], "/").target
            joined = joins.run(contract, left, right, scope)
            for item, reason in joined.abstained:
                self.out.abstain(item, key, reason)
            for item in joined.unmatched:
                self.out.note("join_unmatched", "no counterpart in the declared frame",
                              [item.observation_id], [key])  # fmt: skip
            for pair in joined.pairs:
                self._relate(rule, contract, joins, left, right, pair, key, scope)

    def _relate(
        self, rule: _Rule, contract: Doc, joins: JoinRun, left: Side, right: Side, pair: Witnessed,
        key: str, scope: str,
    ) -> None:  # fmt: skip
        items = {left.alias: pair.left[0], right.alias: pair.right[0]}
        assert rule.subject is not None and rule.value is not None
        subject = joins.interpreter.evaluate(rule.subject, joins.frame(items, left.alias)).result
        target = joins.interpreter.evaluate(rule.value, joins.frame(items, right.alias)).result
        ends = [
            isinstance(r, SubjectHandle) and plain(r.binding) == plain(items[alias].binding)
            for r, alias in ((subject, left.alias), (target, right.alias))
        ]
        if not all(ends):
            self.out.abstain(items[left.alias], key, "relation_endpoint_not_native")
            return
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
        self._propose(
            rule, rule.action["relation_ref"], {left.alias: pair.left, right.alias: pair.right},
            keys, value, contract, [INTERVAL_UNKNOWN], key,
        )  # fmt: skip

    # --- the proposal --------------------------------------------------------------------------

    def _propose(
        self, rule: _Rule, predicate: Doc, witnesses: Mapping[str, tuple[Admitted, ...]],
        keys: Sequence[tuple[str, str]], value: dict[str, Any], contract: Doc | None,
        anomalies: list[str], selector: str,
    ) -> None:  # fmt: skip
        """One ``AssertionProposalV2``, or its abstention when its evidence or extent is not
        there. ``witnesses`` holds the subject's observations first."""
        action, execution = rule.action, self.request["execution_request"]
        items = [i for side in witnesses.values() for i in side]
        first = items[0]
        refs = list(action["support_selector_refs"])
        refs += [r for r in (contract or {}).get("evidence_selector_refs", ())
                 if not any(same(r, known_ref) for known_ref in refs)]  # fmt: skip
        support = self._evidence(witnesses, keys, refs)
        contrary = self._evidence(witnesses, (), action["contrary_selector_refs"])
        if support is None or contrary is None:
            self.out.abstain(first, selector, "evidence_unavailable")
            return
        if any(c in support for c in contrary):
            self.out.abstain(first, selector, "evidence_both_ways")
            return
        extent = self.rules.rule(action["valid_extent_rule_ref"], "valid_extent",
                                 "/valid_extent_rule_ref")["body"]  # fmt: skip
        inherited = extent["extent"]
        ends = (inherited["start"], inherited["end"])
        if extent["mode"] != "unknown" or (inherited["kind"], inherited["bounds"]) != (
            "unknown", "unknown",
        ) or any(e["state"] != "unknown" for e in ends):  # fmt: skip
            # no rule states the grammar that reads an endpoint cell (D-RES01B-4): never a guess
            self.out.abstain(first, selector, "valid_extent_not_readable")
            return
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

    def _evidence(
        self, witnesses: Mapping[str, tuple[Admitted, ...]], keys: Sequence[tuple[str, str]],
        refs: Sequence[Doc],
    ) -> list[dict[str, Any]] | None:  # fmt: skip
        """The registered locators of ``keys``, then of every cell the selector rules name, each
        once; ``None`` when a named cell is not a present native value of its observation."""
        named = [(alias, parse_selector(s, "/").target) for alias, s in keys]
        for ref in refs:
            body = self.rules.rule(ref, "evidence_selector", "/support_selector_refs")["body"]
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
        found = plain(
            known(
                lambda: self.facts.locator(
                    self.conn, self.tenant_id, item.observation_id, item.batch_id, target
                ),
                Mapping,
                "evidence_locator_unknown",
                pointer,
            )
        )
        exact = (
            found.get("observation_ref") == observation_ref(item.observation_id)
            and found.get("batch_ref") == {"kind": BATCH_OWNER, "id": item.batch_id}
            and found.get("selector") == target
        )
        require(exact, "invalid", "evidence_locator_differs", pointer)
        located: dict[str, Any] = found
        return located


def emitted(run: Emission) -> Emitted:
    """``run``, with the runtime's and rule owner's refusals as this kernel's own."""
    return asked(run.run, "execution_unjudged")


__all__ = ["Emission", "Emitted", "emitted", "observation_ref"]
