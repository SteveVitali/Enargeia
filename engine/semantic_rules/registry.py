"""``SemanticRules``: the in-process registry of a tenant's typed rules, transforms and pinned
operator registry versions (D-SEM02A-1).

Every record is one immutable version with a server-assigned opaque identity (``seal``): equal
bytes never merge, and a changed rule, transform or registry is a new record ("a codebook or rule
update under the same ref is not a cache refresh; it is an artifact mismatch requiring a
successor", C202). Nothing here executes, compiles, activates or evaluates: an operator is a
closed name (``OPERATORS``) bound by a registry version to exact reviewed contract and
implementation artifacts, and no operator, rule or transform runs against any data (ADR-185).

Every reference resolves exactly or the act is refused, never by ID alone and never to a newer or
other version (no "latest" fallback): a reference to a kind this owner records (``SemanticRule``,
``TransformRule``, ``OperatorRegistryVersion``) must name a recorded version of the same tenant by
kind, ID, version, digest and schema version; any other is judged by the ``PinnedArtifacts`` seam
(an operator's contract and implementation must be **reviewed**, 10_admin_api: "Creating an
operator-registry version references reviewed implementation/contract artifacts; it does not
execute uploaded code").

**Operator registry versions** (C202 ``OperatorRegistryVersion``): each operator is a closed
operator name, listed once; a model invocation is never deterministic and every other operator
is (C202 "SemanticProgram.deterministic is true iff no stochastic/model-dependent node exists");
network access and native preservation are the schema's constants.

**Transforms** (C202 ``TransformRule``): the parameter variant is the operator's own
(``CONFIG_OF``); ``operator_contract_ref`` is a reviewed pinned artifact and exactly the contract a
recorded registry version of the tenant binds for that operator, and at least one such registry
version is itself current (it pins the implementation and its input and output schemas): judged
at create and again at every read (ADR-186 §1); per variant: a lookup maps each native code once,
``no_supported_mapping`` exactly when the target is null; a decimal grammar groups exactly when it
names a group separator other than its decimal separator, and its scale fits its precision; a date
grammar lists each format once, every format reaches its declared precision, and it names a zone
and tz database exactly when the basis is documented (an ``instant`` takes an offset format, or a
local-time format under a documented zone); a unit conversion has a non-zero factor and an error
bound exactly when it may round; a key names each selector once and never the trusted handle.

**Rules** (C202 ``SemanticRule``): a condition is walked by ``expressions`` (bounded, typed slots,
structurally parsed selectors, no derived native-subject handle; a ``parse_date``/
``parse_decimal``/``convert_unit``/``lookup_codebook`` node bound to a recorded transform agrees
with its grammar or codebook); an evidence selector names each selector once and never the handle;
a ``valid_extent`` rule's selectors follow its mode, never name the handle, and an ``unknown``
extent claims no known endpoint ("no proposal invents known intervals"); a multiplicity rule has a
measure rule exactly when it aggregates a declared measure and deduplicates each witness once. A
measure rule and a geometry uncertainty rule are pinned artifacts: no rule body kind or transform
operator of this owner is either (ADR-186 §4).

**Currentness.** Cited pinned artifacts are judged again at every read (``omissions``), and so are
the records a record cites and a transform's operator binding: a stale dependency is named, never
hidden; a transform whose binding no longer holds, and a record citing a stale record of this
owner, are ``disabled``. A create refuses what a read would name. The record itself never changes.

**Citation depth.** A record's citation depth is 1 when it cites no record of this owner, else one
more than the deepest record it cites (a transform's binding registry versions included: a
registry version cites only pinned artifacts, so a transform is 2 deep). A record deeper than
``MAX_CITATION_DEPTH`` is refused ``citation_too_deep`` at the citation that makes it so, before
anything it cites is re-judged; so a chain of ``case`` citations is bounded and every read
re-judges at most that many records deep (ADR-187).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from .documents import (
    decode_registry,
    decode_rule,
    decode_transform,
    freeze,
    plain,
    same,
    scoped_id,
    seal,
)
from .expressions import condition_citations, require_selector
from .records import Citation, PinnedArtifacts, RefusalKind, RuleRefusal
from .vocabulary import (
    CONFIG_OF,
    FORMAT_PRECISION,
    KINDS,
    MAX_CITATION_DEPTH,
    MODEL_OPERATORS,
    OPERATORS,
    PRECISION_ORDER,
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
)

_PREFIX: Final = {
    RULE_KIND: "semantic-rule",
    TRANSFORM_KIND: "transform-rule",
    REGISTRY_KIND: "operator-registry",
}
_NAME: Final = {RULE_KIND: "rule", TRANSFORM_KIND: "transform", REGISTRY_KIND: "registry"}
_REGISTRY_REFS: Final = (
    ("contract_ref", "reviewed"),
    ("implementation_ref", "reviewed"),
    ("input_schema_ref", "pinned"),
    ("output_schema_ref", "pinned"),
)
Problem = tuple[RefusalKind, str, str]


@dataclass(frozen=True, slots=True)
class Recorded:
    """One immutable record: its C202 ``ArtifactRef`` (``ref``), who recorded it under which
    command and when, and its exact body (``document()`` is a private copy)."""

    kind: str
    record_id: str
    tenant_id: str
    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    operation_id: str
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class _Binding:
    """A transform's operator binding now: the first problem of its contract (or that no
    registry version binds it), the binding registry versions when every one is stale, and
    whether an authority answer was unknown."""

    problem: Problem | None
    stale: tuple[str, ...]
    unknown: bool


@dataclass(frozen=True, slots=True)
class Currentness:
    """What no longer holds for a record now (``omissions``: ``<code>:<pointer>``, a stale cited
    record or binding registry version ``cited_stale:<id>``), whether an authority answer was
    unknown, and whether the record can no longer be bound at all (``disabled``: a transform
    whose operator binding no longer holds, or a record citing a stale record of this owner;
    ADR-186 §1)."""

    omissions: tuple[str, ...]
    unknown: bool
    disabled: bool = False


class CurrentnessWalk:
    """One currentness walk shared by several judgments of one tenant's records in one realm:
    each record is judged at most once however many of the judged records reach it, so judging
    a set of records costs their combined closure, never one closure per record (the value
    runtime's re-judge before each evaluation, ADR-198). ``judged`` counts the distinct records
    this walk has begun judging.

    A walk spans one replay: every judgment through it answers each record as the record stood
    when the walk first judged it (a change made later is seen only by a new walk), so start a
    new walk for each call that must see the registry afresh. A judgment that raises leaves the
    records it had begun half-judged, so the walk is then spent: every later ``currentness``
    raises ``ValueError``, never answering a half-judged record as current (re-review round 2
    NIT-3, ADR-202 §5)."""

    __slots__ = ("_owner", "_realm", "_seen", "_spent", "_tenant")

    def __init__(self, owner: SemanticRules, realm: str, tenant_id: str) -> None:
        self._owner = owner
        self._realm = realm
        self._tenant = tenant_id
        self._seen: dict[str, Currentness] = {}
        self._spent = False

    @property
    def judged(self) -> int:
        return len(self._seen)

    @property
    def spent(self) -> bool:
        """Whether a judgment raised in this walk (it then answers nothing more)."""
        return self._spent

    def currentness(self, recorded: Recorded) -> Currentness:
        """What no longer holds for ``recorded`` now, as ``SemanticRules.currentness`` answers."""
        if self._spent:
            raise ValueError("a currentness walk is spent: a judgment raised in it")
        if recorded.tenant_id != self._tenant:
            raise ValueError("a currentness walk judges one tenant's records")
        try:
            return self._owner._currentness(self._realm, recorded, self._seen)
        except BaseException:
            self._spent = True
            raise


def _ordinal(precision: str) -> int:
    return PRECISION_ORDER.index(precision)


class SemanticRules:
    """The in-process registry (module docstring)."""

    def __init__(
        self, artifacts: PinnedArtifacts, *, clock: Callable[[], datetime] | None = None
    ) -> None:
        self.artifacts = artifacts
        self.clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str, str, str], Recorded] = {}
        self._depths: dict[tuple[str, str, str, str], int] = {}

    # --- reads ----------------------------------------------------------------------------

    def record(self, realm: str, kind: str, record_id: str, *, tenant_id: str) -> Recorded | None:
        with self._lock:
            return self._records.get((realm, tenant_id, kind, record_id))

    def records(self, realm: str, kind: str, *, tenant_id: str) -> tuple[Recorded, ...]:
        with self._lock:
            found = [r for k, r in self._records.items() if k[:3] == (realm, tenant_id, kind)]
        return tuple(sorted(found, key=lambda r: r.record_id))

    def resolve(self, realm: str, ref: Mapping[str, Any], *, tenant_id: str) -> Recorded | None:
        """The tenant's record named exactly by ``ref`` (kind, ID, version, digest and schema
        version), else ``None``: never another version of the same ID."""
        kind, identifier = ref.get("kind"), ref.get("id")
        if kind not in KINDS or type(identifier) is not str:
            return None
        found = self.record(realm, str(kind), identifier, tenant_id=tenant_id)
        # ``same`` already requires the schema version when the record carries one (every record
        # does); the explicit test is kept deliberately so that neither guard rests on the other
        # (review NIT-3).
        if found is None or not same(ref, found.ref) or "schema_version" not in ref:
            return None
        return found

    def registrations(
        self, realm: str, operator: str, contract: Mapping[str, Any], *, tenant_id: str
    ) -> tuple[Recorded, ...]:
        """The tenant's registry versions that bind exactly ``contract`` for ``operator``."""
        return tuple(
            r
            for r in self.records(realm, REGISTRY_KIND, tenant_id=tenant_id)
            if any(
                entry["op"] == operator and same(entry["contract_ref"], contract)
                for entry in r.document()["operators"]
            )
        )

    def citation_depth(self, realm: str, recorded: Recorded) -> int:
        """``recorded``'s citation depth (module docstring, "Citation depth"), fixed at create."""
        key = (realm, recorded.tenant_id, recorded.kind, recorded.record_id)
        with self._lock:
            return self._depths[key]

    def currentness(self, realm: str, recorded: Recorded) -> Currentness:
        """What no longer holds for ``recorded`` now (module docstring, "Currentness")."""
        return self._currentness(realm, recorded, {})

    def currentness_walk(self, realm: str, *, tenant_id: str) -> CurrentnessWalk:
        """A walk that judges several of ``tenant_id``'s records sharing one ``seen`` set
        (``CurrentnessWalk``)."""
        return CurrentnessWalk(self, realm, tenant_id)

    def _currentness(
        self, realm: str, recorded: Recorded, seen: dict[str, Currentness]
    ) -> Currentness:
        key = recorded.record_id
        if key in seen:
            return seen[key]
        seen[key] = Currentness((), False)  # records cite only earlier records: never re-entered
        omissions: list[str] = []
        unknown = disabled = False
        body = recorded.document()
        if recorded.kind == TRANSFORM_KIND:
            binding = self._binding(realm, recorded.tenant_id, body, seen)
            unknown = binding.unknown
            if binding.problem is not None:
                omissions.append(f"{binding.problem[1]}:{binding.problem[2]}")
            omissions.extend(f"cited_stale:{r}" for r in binding.stale)
            disabled = binding.problem is not None or bool(binding.stale)
        for citation in self._citations(recorded.kind, body):
            owned = self.resolve(realm, citation.ref, tenant_id=recorded.tenant_id)
            if owned is not None:
                inner = self._currentness(realm, owned, seen)
                unknown = unknown or inner.unknown
                if inner.omissions:
                    omissions.append(f"cited_stale:{owned.record_id}")
                    disabled = True
                continue
            try:
                problem = self._judge(realm, recorded.tenant_id, citation)
            except RuleRefusal as refusal:
                if refusal.kind != "unavailable":
                    raise
                unknown = True
                continue
            if problem is not None:
                omissions.append(f"{problem[1]}:{problem[2]}")
        result = Currentness(tuple(omissions), unknown, disabled)
        seen[key] = result
        return result

    def _binding(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], seen: dict[str, Currentness]
    ) -> _Binding:
        """Whether a transform's operator binding holds now: its ``operator_contract_ref`` is a
        reviewed pinned artifact, and at least one of the tenant's registry versions that bind
        exactly that contract for its operator is itself current (so the implementation, input
        and output schemas that version binds are too). ``stale`` names every binding registry
        version when none is current and none is unknown (ADR-186 §1)."""
        contract = body["operator_contract_ref"]
        bound = self.registrations(realm, body["operator"], contract, tenant_id=tenant_id)
        if not bound:
            unregistered: Problem = (
                "invalid",
                "operator_contract_unregistered",
                "/operator_contract_ref",
            )
            return _Binding(unregistered, (), False)
        unknown = False
        problem: Problem | None = None
        try:
            problem = self._judge(
                realm, tenant_id, Citation("/operator_contract_ref", contract, "reviewed")
            )
        except RuleRefusal as refusal:
            if refusal.kind != "unavailable":
                raise
            unknown = True
        judged = [(r, self._currentness(realm, r, seen)) for r in bound]
        if any(not j.omissions and not j.unknown for _, j in judged):
            return _Binding(problem, (), unknown)
        if any(j.unknown and not j.omissions for _, j in judged):
            return _Binding(problem, (), True)
        return _Binding(problem, tuple(r.record_id for r, _ in judged), unknown)

    # --- citations ------------------------------------------------------------------------

    @staticmethod
    def _citations(kind: str, body: Mapping[str, Any]) -> list[Citation]:
        """Every exact reference a decoded record makes, with its slot."""
        if kind == REGISTRY_KIND:
            return [
                Citation(f"/operators/{i}/{member}", entry[member], slot)
                for i, entry in enumerate(body["operators"])
                for member, slot in _REGISTRY_REFS
            ]
        if kind == TRANSFORM_KIND:
            config = body["config"]
            if config["kind"] == "geometry":
                return [
                    Citation("/config/pipeline_ref", config["pipeline_ref"], "pinned"),
                    Citation(
                        "/config/uncertainty_rule_ref", config["uncertainty_rule_ref"], "pinned"
                    ),
                ]
            parameters = config.get("parameters", {})
            if config["kind"] == "unit":
                ref = parameters["conversion_evidence_ref"]
                return [Citation("/config/parameters/conversion_evidence_ref", ref, "pinned")]
            if config["kind"] == "key":
                return [
                    Citation(f"/config/parameters/{m}", parameters[m], "pinned")
                    for m in ("namespace_ref", "epoch_ref")
                ]
            return []
        rule = body["body"]
        if rule["kind"] == "condition":
            return condition_citations(rule["expression"], "/body/expression")
        if rule["kind"] == "multiplicity_policy" and rule["measure_rule_ref"] is not None:
            return [Citation("/body/measure_rule_ref", rule["measure_rule_ref"], "pinned")]
        return []

    def judge_citations(self, realm: str, citations: Sequence[Citation], *, tenant_id: str) -> None:
        """Judge another owner's expression citations exactly as this owner judges its own (a
        mapping edge's or an emission's ``value_citations``): the first problem is raised as a
        ``RuleRefusal``; unknown authority raises ``unavailable`` (ADR-188 §1)."""
        for citation in citations:
            problem = self._judge(realm, tenant_id, citation)
            if problem is not None:
                raise RuleRefusal(*problem)

    def _judge(self, realm: str, tenant_id: str, citation: Citation) -> Problem | None:
        """Why ``citation`` does not resolve as its slot expects now, else ``None`` (unknown
        authority raises ``unavailable``)."""
        ref, slot, pointer = citation.ref, citation.slot, citation.pointer
        if ref.get("kind") in KINDS:
            if slot in ("reviewed", "pinned"):
                return ("invalid", "reference_kind_not_allowed", pointer)
            owned = self.resolve(realm, ref, tenant_id=tenant_id)
            if owned is None:
                return ("invalid", "reference_unresolved", pointer)
            return self._binds(owned, citation)
        if slot.startswith("transform:") or slot == "condition_rule":
            return ("invalid", "reference_kind_not_allowed", pointer)
        standing = self.artifacts.standing(realm, tenant_id, pointer.rsplit("/", 1)[-1], ref)
        if standing == "absent":
            return ("invalid", "reference_unresolved", pointer)
        if slot == "reviewed" and standing != "reviewed":
            return ("invalid", "reference_not_reviewed", pointer)
        return None

    @staticmethod
    def _binds(owned: Recorded, citation: Citation) -> Problem | None:
        """Whether a recorded rule or transform is what its slot expects (an operator's own
        transform, a condition rule, a grammar that agrees with its node)."""
        slot, pointer, body = citation.slot, citation.pointer, owned.document()
        if slot == "condition_rule":
            if owned.kind != RULE_KIND or body["body"]["kind"] != "condition":
                return ("invalid", "condition_rule_not_condition", pointer)
            return None
        if slot.startswith(("transform:", "bound:")):
            operator = slot.split(":", 1)[1]
            if owned.kind != TRANSFORM_KIND or body["operator"] != operator:
                return ("invalid", "transform_operator_mismatch", pointer)
            node = citation.node or {}
            return _grammar_agrees(operator, node, body["config"], pointer)
        return ("invalid", "reference_kind_not_allowed", pointer)  # no other slot takes a record

    # --- checks ---------------------------------------------------------------------------

    def _check(self, realm: str, tenant_id: str, kind: str, body: Mapping[str, Any]) -> int:
        """Refuse what a read would name; else the new record's citation depth."""
        depth = 1
        if kind == REGISTRY_KIND:
            _check_registry(body)
        elif kind == TRANSFORM_KIND:
            _check_transform(body)
            binding = self._binding(realm, tenant_id, body, {})
            if binding.problem is not None:
                raise RuleRefusal(*binding.problem)
            if binding.stale:
                raise RuleRefusal(
                    "invalid", "operator_registration_stale", "/operator_contract_ref"
                )
            if binding.unknown:
                raise RuleRefusal(
                    "unavailable", "current_authority_unknown", "/operator_contract_ref"
                )
            bound = self.registrations(
                realm, body["operator"], body["operator_contract_ref"], tenant_id=tenant_id
            )
            depth = 1 + max(self.citation_depth(realm, r) for r in bound)
        else:
            _check_rule(body)
        for citation in self._citations(kind, body):
            problem = self._judge(realm, tenant_id, citation)
            if problem is not None:
                raise RuleRefusal(*problem)
            owned = self.resolve(realm, citation.ref, tenant_id=tenant_id)
            if owned is not None:  # a record of this owner is cited only while it is current
                cited = self.citation_depth(realm, owned)
                if cited >= MAX_CITATION_DEPTH:  # judged first: the re-judgement below is bounded
                    raise RuleRefusal("invalid", "citation_too_deep", citation.pointer)
                depth = max(depth, cited + 1)
                judged = self.currentness(realm, owned)
                if judged.omissions:
                    raise RuleRefusal("invalid", "cited_stale", citation.pointer)
                if judged.unknown:
                    raise RuleRefusal("unavailable", "current_authority_unknown", citation.pointer)
        return depth

    def _decoded(self, kind: str, raw: Any) -> dict[str, Any]:
        if kind == RULE_KIND:
            return decode_rule(raw)
        if kind == TRANSFORM_KIND:
            return decode_transform(raw)
        if kind == REGISTRY_KIND:
            return decode_registry(raw)
        raise RuleRefusal("invalid", "kind_unknown")

    # --- acts -----------------------------------------------------------------------------

    def create(
        self,
        realm: str,
        kind: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> Recorded:
        """Record one immutable version (``e201_semantic_rules_post``/``transforms_post``/
        ``operator_registries_post``) under a server-assigned identity; the client's
        ``artifact`` member is replaced."""
        body = self._decoded(kind, raw)
        depth = self._check(realm, tenant_id, kind, body)
        record_id = scoped_id(_PREFIX[kind], realm, tenant_id, command_id)
        sealed = seal(body, record_id, "1", kind)
        recorded = Recorded(
            kind,
            record_id,
            tenant_id,
            freeze(sealed["artifact"]),
            actor,
            command_id,
            operation_id,
            now,
            freeze(sealed),
        )
        with self._lock:
            key = (realm, tenant_id, kind, record_id)
            if key in self._records:
                raise RuleRefusal("conflict", "identifier_exhausted")
            self._records[key] = recorded
            self._depths[key] = depth
        return recorded

    def require(self, realm: str, kind: str, record_id: str, *, tenant_id: str) -> Recorded:
        found = self.record(realm, kind, record_id, tenant_id=tenant_id)
        if found is None:
            raise RuleRefusal("absent", f"{_NAME[kind]}_absent")
        return found


def _repeated(values: Sequence[str], pointer: str, code: str) -> None:
    """Refuse the first text that repeats an earlier one (linear: each text is seen once)."""
    seen: set[str] = set()
    for i, value in enumerate(values):
        if value in seen:
            raise RuleRefusal("invalid", code, f"{pointer}/{i}")
        seen.add(value)


def _check_registry(body: Mapping[str, Any]) -> None:
    operators = body["operators"]
    _repeated([entry["op"] for entry in operators], "/operators", "operator_repeated")
    for i, entry in enumerate(operators):
        if entry["op"] not in OPERATORS:
            raise RuleRefusal("invalid", "operator_unknown", f"/operators/{i}/op")
        if entry["deterministic"] is (entry["op"] in MODEL_OPERATORS):
            raise RuleRefusal(
                "invalid", "operator_determinism_mismatch", f"/operators/{i}/deterministic"
            )


def _check_transform(body: Mapping[str, Any]) -> None:
    config = body["config"]
    if CONFIG_OF[body["operator"]] != config["kind"]:
        raise RuleRefusal("invalid", "config_kind_mismatch", "/config/kind")
    if config["kind"] == "lookup":
        entries = config["entries"]
        _repeated([e["native_code"] for e in entries], "/config/entries", "native_code_repeated")
        for i, entry in enumerate(entries):
            unsupported = entry["relation"] == "no_supported_mapping"
            if unsupported != (entry["target_code"] is None):
                raise RuleRefusal("invalid", "lookup_target_mismatch", f"/config/entries/{i}")
        return
    parameters = config.get("parameters")
    at = "/config/parameters"
    if config["kind"] == "decimal":
        grouped = parameters["grouping"] == "groups_of_three"
        separator = parameters["group_separator"]
        if grouped != (separator is not None):
            raise RuleRefusal("invalid", "grouping_separator_mismatch", f"{at}/group_separator")
        if separator is not None and separator == parameters["decimal_separator"]:
            raise RuleRefusal("invalid", "separators_ambiguous", f"{at}/group_separator")
        if parameters["max_scale"] > parameters["max_precision"]:
            raise RuleRefusal("invalid", "scale_exceeds_precision", f"{at}/max_scale")
    elif config["kind"] == "date":
        _check_date(parameters, at)
    elif config["kind"] == "unit":
        if parameters["factor_numerator"].lstrip("-") == "0":
            raise RuleRefusal("invalid", "factor_zero", f"{at}/factor_numerator")
        exact_only = parameters["rounding_mode"] == "exact_only"
        if exact_only != (parameters["absolute_error_bound"] is None):
            raise RuleRefusal("invalid", "error_bound_mismatch", f"{at}/absolute_error_bound")
    elif config["kind"] == "key":
        selectors = [c["selector"] for c in parameters["components"]]
        for i, selector in enumerate(selectors):  # a key derives an identity: never the handle's
            here = f"{at}/components/{i}/selector"
            require_selector(selector, here, handle="source_handle_derived")
        _repeated(selectors, f"{at}/components", "component_repeated")


def _check_date(parameters: Mapping[str, Any], at: str) -> None:
    formats = parameters["formats"]
    _repeated(formats, f"{at}/formats", "format_repeated")
    documented = parameters["timezone_basis"] == "documented"
    for member in ("timezone_id", "tzdb_version"):
        if documented != (parameters[member] is not None):
            raise RuleRefusal("invalid", "timezone_basis_mismatch", f"{at}/{member}")
    precision = parameters["precision"]
    for item in formats:  # every format the grammar allows states the declared precision
        reached = _ordinal(FORMAT_PRECISION[item])
        if precision == "instant":
            # an offset format, or a local-time format under a documented zone
            holds = reached == _ordinal("instant") or (
                reached == _ordinal("local_datetime") and documented
            )
        else:
            holds = reached >= _ordinal(precision)
        if not holds:
            raise RuleRefusal("invalid", "precision_unreachable", f"{at}/precision")


def _check_rule(body: Mapping[str, Any]) -> None:
    rule = body["body"]
    kind = rule["kind"]
    if kind == "evidence_selector":
        selectors = rule["cell_or_region_selectors"]
        for i, selector in enumerate(selectors):  # a cell or region, never the handle
            here = f"/body/cell_or_region_selectors/{i}"
            require_selector(selector, here, handle="source_handle_not_allowed")
        _repeated(selectors, "/body/cell_or_region_selectors", "selector_repeated")
    elif kind == "valid_extent":
        _check_extent(rule)
    elif kind == "multiplicity_policy":
        witnesses = rule["deduplicate_witnesses_by"]
        _repeated(witnesses, "/body/deduplicate_witnesses_by", "witness_repeated")
        measured = rule["aggregate"] == "declared_measure"
        if measured != (rule["measure_rule_ref"] is not None):
            raise RuleRefusal("invalid", "measure_rule_mismatch", "/body/measure_rule_ref")


# Each valid_extent mode's selectors: (start present, end present).
_EXTENT_SELECTORS: Final = {
    "unknown": (False, False),
    "point_from_field": (True, False),
    "interval_from_fields": (True, True),
    "explicit_relation_scope": (False, False),
}


def _check_extent(rule: Mapping[str, Any]) -> None:
    start, end = _EXTENT_SELECTORS[rule["mode"]]
    if start != (rule["start_selector"] is not None):
        raise RuleRefusal("invalid", "extent_selector_mismatch", "/body/start_selector")
    if end != (rule["end_selector"] is not None):
        raise RuleRefusal("invalid", "extent_selector_mismatch", "/body/end_selector")
    for member in (
        "start_selector",
        "end_selector",
    ):  # an endpoint derives a time: never the handle
        if rule[member] is not None:
            require_selector(rule[member], f"/body/{member}", handle="source_handle_derived")
    extent = rule["extent"]
    if rule["mode"] == "unknown":
        if extent["kind"] != "unknown":
            raise RuleRefusal("invalid", "extent_invents_known_interval", "/body/extent/kind")
        for member in ("start", "end"):
            if extent[member]["state"] == "known":
                raise RuleRefusal(
                    "invalid", "extent_invents_known_interval", f"/body/extent/{member}/state"
                )


def _grammar_agrees(
    operator: str, node: Mapping[str, Any], config: Mapping[str, Any], pointer: str
) -> Problem | None:
    """A node bound to a recorded grammar or conversion states the same meaning as it (the
    node's precision, zone basis, invalid behaviour or units never silently override it)."""
    parameters = config.get("parameters", {})
    pairs: list[tuple[str, str]] = []
    if operator == "lookup_codebook":  # the codebook's own member, not a parameter
        parameters = config
        pairs = [("unknown_behavior", "unknown_behavior")]
    elif operator == "parse_decimal":
        pairs = [("invalid_behavior", "on_invalid")]
    elif operator == "parse_date":
        pairs = [
            ("precision", "precision"),
            ("timezone_basis", "timezone_basis"),
            ("invalid_behavior", "on_invalid"),
        ]
    elif operator == "convert_unit":
        pairs = [("source_unit", "source_unit"), ("target_unit", "target_unit"), ("basis", "basis")]
    for member, parameter in pairs:
        if node.get(member) != parameters.get(parameter):
            return ("invalid", "grammar_mismatch", pointer)
    return None
