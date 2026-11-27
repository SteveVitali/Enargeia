"""Static integrity of the C202 populated journey: the full original recipe, plus typed checks.

``journey_problems`` runs every check of the adopted recipe
(``C202-contracts.json /x_journey_consistency_recipe``) against ``/x_review_journey`` and
collects every failure instead of stopping at the first, so each guard is exercised on its own:

* every artifact digest (subject: the whole instance minus only ``artifact.digest``) and every
  scenario-registry digest (subject: ``body``; the envelope is outside it), under the declared
  fixture codec owned by ``engine.codec`` (``verify_fixture_identity``), never a second serializer;
* every versioned reference occurrence ({id, kind, version, digest} anywhere in the journey):
  resolves, same digest/kind/version, one digest per (kind, id, version); no misplaced
  ``synthetic_fixture`` placeholder;
* packet fingerprint (packet minus its own fingerprint), packet/view/receipt binding, claim
  support inside the admitted packet and view, nonempty JSON-pointer codebook definition,
  ``derive`` use covering the captured resource;
* every PolicyBinding: gate act equals the F1 act, epoch 3, permit, evaluated inside validity;
* observation/batch/packet membership and clock order, ``extract`` binding;
* ordered scenario events; one interpreted program/activation/request/output chain with the
  current ``derive`` binding, matching epoch and control generation; emitted support locators.

The recipe keys artifacts and records by id in a dict, so a duplicated id would silently
collapse; here it is a ``duplicate-identity`` problem. Added typed checks: each reference
parses as exactly one codec typed form (C202 ArtifactRef, C201 Ref with structured digest,
D201/port VersionRef, or a registry envelope), C202 refs carry the target ``schema_version``, a
C201 identity keeps one digest subject, native and evidence refs resolve to their exact
registered kind, journey copies equal their registered bodies, sidecars bind their batch and
store decision, artifacts keep their synthetic evidence class and no descriptor claims runtime
authority, and the 12:15 execution-use authority is not a dependency of the 12:12 manifest.

These are deterministic fixture-consistency checks: no schema validation (the contract cases), no
execution, no factual entailment, no source/human/runtime evidence.
"""

from __future__ import annotations

import copy
import re
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Literal

from engine.codec import (
    C202_PORT_NATIVE_KINDS,
    BindingError,
    C201Ref,
    C202ArtifactRef,
    PortNativeRef,
    PortVersionRef,
    RefError,
    escape,
    fixture_python_json_ascii_sha256,
    unescape,
    verify_fixture_identity,
)

# Constants of the original recipe (C202 /x_journey_consistency_recipe/function_source).
SKIPPED_KEYS: Final = ("consistency_check", "consistency_recipe")
PLACEHOLDER: Final = "synthetic_fixture"
PACKET_TRIPLES: Final = (
    ("permit-profile-1", "view-permit-0007", "native_ready_packet"),
    ("licence-profile-1", "view-licence-L001", "complementary_packet"),
)
NATIVE_TRIPLES: Final = (
    ("primary_native_observation", "primary_native_batch", "native_ready_packet"),
    ("complementary_native_observation", "complementary_native_batch", "complementary_packet"),
)
FIXTURE_POLICY_EPOCH: Final = 3
SEMANTIC_RECEIPT_BOUND: Final = "2026-11-12T12:03:00Z"
# The journey's artifact evidence class (every /artifacts/*/evidence_class).
ARTIFACT_EVIDENCE_CLASS: Final = "synthetic_design_expected_unexecuted"

RefForm = Literal["C202.ArtifactRef", "C201.Ref", "Port_D201_VersionRef", "registry-envelope"]
_INSTANT: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z")
_REF_KEYS: Final = frozenset({"id", "kind", "version", "digest"})
_ENVELOPE_KEYS: Final = ("id", "version", "kind", "schema_version", "digest")


@dataclass(frozen=True, slots=True)
class IntegrityProblem:
    """One failed check: ``code`` names the guard, ``path`` the journey node."""

    code: str
    path: str
    detail: str


class FixtureIntegrityError(ValueError):
    """The journey failed static integrity. Every problem found is in ``problems``."""

    def __init__(self, problems: tuple[IntegrityProblem, ...]) -> None:
        head = "; ".join(f"{p.code} at {p.path}: {p.detail}" for p in problems[:5])
        super().__init__(f"{len(problems)} fixture integrity problem(s): {head}")
        self.problems = problems

    @property
    def codes(self) -> frozenset[str]:
        return frozenset(p.code for p in self.problems)


@dataclass(frozen=True, slots=True)
class JourneyReport:
    """Counts of a passing walk. ``recipe_result`` has the original recipe's return shape."""

    versioned_ref_occurrences: int
    distinct_identities: int
    local_artifacts: int
    external_registry_records: int
    ref_forms: Mapping[str, int]
    native_ref_occurrences: int
    evidence_ref_occurrences: int
    unregistered_native_subjects: int

    def recipe_result(self) -> dict[str, object]:
        return {
            "versioned_ref_occurrences": self.versioned_ref_occurrences,
            "distinct_identities": self.distinct_identities,
            "local_artifacts": self.local_artifacts,
            "external_registry_records": self.external_registry_records,
            "status": "PASS",
        }


class _Missing(Exception):
    def __init__(self, path: str) -> None:
        super().__init__(path)
        self.path = path


def _instant(text: object) -> datetime:
    if not isinstance(text, str) or _INSTANT.fullmatch(text) is None:
        raise ValueError(f"{text!r} is not an RFC 3339 UTC instant")
    return datetime.fromisoformat(text)


@dataclass
class _Walk:
    journey: Any
    problems: list[IntegrityProblem] = field(default_factory=list)
    arts: dict[str, Any] = field(default_factory=dict)
    external: dict[str, Any] = field(default_factory=dict)
    seen: dict[tuple[str, str, str], str] = field(default_factory=dict)
    subjects: dict[tuple[str, str, str], set[str]] = field(default_factory=dict)
    forms: Counter[str] = field(default_factory=Counter)
    count: int = 0
    natives: int = 0
    evidence: int = 0
    unregistered: int = 0

    def fail(self, code: str, path: str, detail: str) -> None:
        self.problems.append(IntegrityProblem(code, path, detail))

    @contextmanager
    def section(self, name: str, path: str = "") -> Iterator[None]:
        """One check unit: a missing node or a node of the wrong JSON type is recorded as a
        problem and the walk continues with the next unit (never an uncaught exception)."""
        try:
            yield
        except _Missing as exc:
            self.fail("missing-node", exc.path, f"needed by the {name} check")
        except (TypeError, AttributeError, KeyError, IndexError, ValueError) as exc:
            self.fail("malformed-node", path, f"{name} check: {type(exc).__name__}: {exc}")

    def at(self, value: Any, *keys: str | int, path: str = "") -> Any:
        node = value
        for key in keys:
            path = f"{path}/{escape(str(key))}"
            if isinstance(key, int):
                if not isinstance(node, list) or not 0 <= key < len(node):
                    raise _Missing(path)
            elif not isinstance(node, dict) or key not in node:
                raise _Missing(path)
            node = node[key]
        return node

    def j(self, *keys: str | int) -> Any:
        return self.at(self.journey, *keys)

    def ext(self, ident: object, path: str) -> Any:
        if not isinstance(ident, str) or ident not in self.external:
            raise _Missing(f"{path} -> scenario_registry[{ident!r}]")
        return self.external[ident]

    def art(self, ident: object) -> Any:
        if not isinstance(ident, str) or ident not in self.arts:
            raise _Missing(f"/artifacts[{ident!r}]")
        return self.arts[ident]

    def check(self, ok: bool, code: str, path: str, detail: str) -> None:
        if not ok:
            self.fail(code, path, detail)


def journey_problems(journey: Any) -> tuple[list[IntegrityProblem], JourneyReport]:
    """Every integrity problem of ``journey`` (stdlib view) and the walk's counts."""
    w = _Walk(journey)
    if not isinstance(journey, dict):
        w.fail("missing-node", "", "the journey is not an object")
        return w.problems, _report(w)
    with w.section("identity"):
        _identities(w)
    with w.section("artifact-digest"):
        _artifact_digests(w)
    with w.section("registry-digest"):
        _registry_digests(w)
    _visit(w, journey, "")
    for check in _CHECKS:
        with w.section(check.__name__.strip("_")):
            check(w)
    for (kind, ident, version), subjects in w.subjects.items():
        w.check(len(subjects) == 1, "c201-subject", ident, f"{kind}@{version}: {sorted(subjects)}")
    return w.problems, _report(w)


def validate_journey(journey: Any) -> JourneyReport:
    """The passing report, or ``FixtureIntegrityError`` with every problem found."""
    problems, report = journey_problems(journey)
    if problems:
        raise FixtureIntegrityError(tuple(problems))
    return report


def _report(w: _Walk) -> JourneyReport:
    return JourneyReport(
        versioned_ref_occurrences=w.count,
        distinct_identities=len(w.seen),
        local_artifacts=len(w.arts),
        external_registry_records=len(w.external),
        ref_forms=MappingProxyType(dict(w.forms)),
        native_ref_occurrences=w.natives,
        evidence_ref_occurrences=w.evidence,
        unregistered_native_subjects=w.unregistered,
    )


def _identities(w: _Walk) -> None:
    artifacts = w.j("artifacts")
    registry = w.j("scenario_registry")
    for i, row in enumerate(artifacts):
        with w.section("identity", f"/artifacts/{i}"):
            _artifact_identity(w, i, row)
    for i, record in enumerate(registry):
        with w.section("identity", f"/scenario_registry/{i}"):
            _registry_identity(w, i, record)


def _artifact_identity(w: _Walk, i: int, row: Any) -> None:
    ident = w.at(row, "id", path=f"/artifacts/{i}")
    instance = w.at(row, "instance", path=f"/artifacts/{i}")
    if not isinstance(ident, str) or not isinstance(instance, dict):
        w.fail("malformed-node", f"/artifacts/{i}", "an artifact needs a string id and an object")
        return
    w.check(ident not in w.arts, "duplicate-identity", f"/artifacts/{i}", f"artifact id {ident!r}")
    w.arts.setdefault(ident, instance)
    own = w.at(instance, "artifact", "id", path=f"/artifacts/{i}/instance")
    w.check(own == ident, "duplicate-identity", f"/artifacts/{i}", f"artifact.id {own!r}")
    w.check(
        row.get("evidence_class") == ARTIFACT_EVIDENCE_CLASS and row.get("expected_valid"),
        "evidence-class",
        f"/artifacts/{i}",
        f"{row.get('evidence_class')!r} / expected_valid {row.get('expected_valid')!r}",
    )
    if row.get("schema_def") == "ArtifactDescriptor":
        w.check(
            instance.get("runtime_authority") is False,
            "runtime-authority",
            f"/artifacts/{i}/instance/runtime_authority",
            "a fixture descriptor never carries runtime authority",
        )


def _registry_identity(w: _Walk, i: int, record: Any) -> None:
    ident = w.at(record, "id", path=f"/scenario_registry/{i}")
    if not isinstance(ident, str):
        w.fail("malformed-node", f"/scenario_registry/{i}", "a registry id must be a string")
        return
    w.check(
        ident not in w.external and ident not in w.arts,
        "duplicate-identity",
        f"/scenario_registry/{i}",
        f"registry id {ident!r} already names another fixture body",
    )
    w.external.setdefault(ident, record)


def _artifact_digests(w: _Walk) -> None:
    for i, row in enumerate(w.j("artifacts")):
        with w.section("artifact-digest", f"/artifacts/{i}"):
            _artifact_digest(w, i, row)


def _artifact_digest(w: _Walk, i: int, row: Any) -> None:
    path = f"/artifacts/{i}/instance"
    body = copy.deepcopy(w.at(row, "instance", path=f"/artifacts/{i}"))
    envelope = w.at(body, "artifact", path=path)
    try:
        ref = C202ArtifactRef.from_json(envelope)
    except RefError as exc:
        w.fail("typed-ref", f"{path}/artifact", str(exc))
        return
    del envelope["digest"]
    try:
        verify_fixture_identity(ref, body)
    except BindingError as exc:
        w.fail("artifact-digest", path, str(exc))


def _registry_digests(w: _Walk) -> None:
    for i, record in enumerate(w.j("scenario_registry")):
        path = f"/scenario_registry/{i}"
        try:
            if not isinstance(record, dict) or set(record) != {*_ENVELOPE_KEYS, "body"}:
                raise RefError("registry envelope", "keys are not id/version/kind/schema/body")
            ref = C202ArtifactRef.from_json({k: record[k] for k in _ENVELOPE_KEYS})
        except RefError as exc:
            w.fail("typed-ref", path, str(exc))
            continue
        try:
            verify_fixture_identity(ref, record["body"])
        except BindingError as exc:
            w.fail("registry-digest", path, str(exc))


def _ref_form(v: dict[str, Any]) -> RefForm:
    if "body" in v:
        C202ArtifactRef.from_json({k: v.get(k) for k in _ENVELOPE_KEYS})
        return "registry-envelope"
    if isinstance(v["digest"], dict):
        C201Ref.from_json(v)
        return "C201.Ref"
    if "schema_version" in v:
        C202ArtifactRef.from_json(v)
        return "C202.ArtifactRef"
    PortVersionRef.from_json(v)
    return "Port_D201_VersionRef"


def _visit(w: _Walk, v: Any, path: str) -> None:
    if isinstance(v, list):
        for i, z in enumerate(v):
            _visit(w, z, f"{path}/{i}")
    elif isinstance(v, dict):
        with w.section("reference", path):
            if set(v) >= _REF_KEYS:
                _versioned(w, v, path)
            _unversioned(w, v, path)
        for k, z in v.items():
            if k not in SKIPPED_KEYS:
                _visit(w, z, f"{path}/{escape(k)}")
    elif isinstance(v, str):
        w.check(
            v != PLACEHOLDER or path.endswith("/content_status"),
            "placeholder",
            path,
            f"{PLACEHOLDER!r} outside a content_status",
        )


def _versioned(w: _Walk, v: dict[str, Any], path: str) -> None:
    try:
        form = _ref_form(v)
        w.forms[form] += 1
    except RefError as exc:
        w.fail("typed-ref", path, str(exc))
    ident = v["id"]
    digest = v["digest"]
    h = digest.get("hex") if isinstance(digest, dict) else digest
    if not isinstance(ident, str) or (ident not in w.arts and ident not in w.external):
        w.fail("unresolved-ref", path, f"{ident!r} names no fixture body")
        return
    target = w.arts[ident].get("artifact", {}) if ident in w.arts else w.external[ident]
    expected = target.get("digest")
    w.check(h == expected, "ref-digest", path, f"{ident}: {h} != {expected}")
    w.check(
        v["kind"] == target.get("kind") and v["version"] == target.get("version"),
        "ref-type-version",
        path,
        f"{ident}: {v['kind']}@{v['version']} != {target.get('kind')}@{target.get('version')}",
    )
    if "schema_version" in v:
        w.check(
            v["schema_version"] == target.get("schema_version"),
            "ref-schema-version",
            path,
            f"{ident}: schema_version {v['schema_version']!r}",
        )
    key = (str(v["kind"]), ident, str(v["version"]))
    w.check(key not in w.seen or w.seen[key] == h, "ambiguous-ref", path, f"{key} has two digests")
    w.seen[key] = str(h)
    if isinstance(digest, dict):
        w.subjects.setdefault(key, set()).add(str(digest.get("subject")))
    w.count += 1


def _unversioned(w: _Walk, v: dict[str, Any], path: str) -> None:
    keys = set(v)
    if not isinstance(v.get("id"), str):
        if keys in ({"kind", "id"}, {"contract_owner", "id", "evidence_locator"},
                    {"kind", "id", "locator_id"}):  # fmt: skip
            w.fail("malformed-node", path, "a reference id must be a string")
        return
    if keys == {"kind", "id"} and v["kind"] in C202_PORT_NATIVE_KINDS:
        w.natives += 1
        try:
            ref = PortNativeRef.from_json(v)
        except RefError as exc:
            w.fail("typed-ref", path, str(exc))
            return
        record = w.external.get(ref.id)
        w.check(
            record is not None and record.get("kind") == ref.kind,
            "native-ref",
            path,
            f"{ref.kind}/{ref.id} is not a registered body of that kind",
        )
    elif keys == {"kind", "id"}:
        w.unregistered += 1  # source subjects (e.g. source_record): D201 handles, not here
    elif keys == {"contract_owner", "id", "evidence_locator"}:
        w.natives += 1
        record = w.external.get(v["id"])
        w.check(
            record is not None and record.get("kind") == v["contract_owner"],
            "native-ref",
            path,
            f"{v['contract_owner']}/{v['id']} is not a registered body of that kind",
        )
    elif keys == {"kind", "id", "locator_id"}:
        w.evidence += 1
        w.check(v["id"] in w.external, "evidence-ref", path, f"{v['id']!r} is not registered")
        locator = v["locator_id"]
        if locator is not None:
            record = w.external.get(locator) if isinstance(locator, str) else None
            w.check(
                record is not None and record.get("kind") == "evidence_locator",
                "evidence-ref",
                path,
                f"locator {locator!r} is not a registered evidence_locator",
            )


def _packets(w: _Walk) -> None:
    for profile, view_id, key in PACKET_TRIPLES:
        with w.section("packets", f"/{key}"):
            _packet(w, profile, view_id, key)


def _packet(w: _Walk, profile: str, view_id: str, key: str) -> None:
    packet = w.j(key)
    view = w.art(view_id)
    fingerprint = w.at(packet, "fingerprint", path=f"/{key}")
    w.check(
        fingerprint == view.get("parent_packet_fingerprint"),
        "packet-fingerprint",
        f"/{key}/fingerprint",
        f"{view_id} parent_packet_fingerprint differs",
    )
    body = {k: z for k, z in packet.items() if k != "fingerprint"}
    hexdigest = w.at(fingerprint, "hex", path=f"/{key}/fingerprint")
    w.check(
        fixture_python_json_ascii_sha256(body) == hexdigest,
        "packet-fingerprint",
        f"/{key}",
        "fingerprint does not hash the packet minus its own fingerprint",
    )
    receipt_id = w.at(view, "consumer_receipt_ref", "id", path=f"/artifacts[{view_id}]")
    receipt = w.at(w.ext(receipt_id, view_id), "body", path=f"/scenario_registry[{receipt_id}]")
    w.check(
        receipt.get("packet_id") == w.at(packet, "envelope", "id", path=f"/{key}")
        and receipt.get("packet_fingerprint") == fingerprint,
        "receipt-binding",
        f"/scenario_registry[{receipt_id}]",
        f"receipt does not bind /{key}",
    )
    admitted = {r.get("id") for r in w.at(packet, "evidence_refs", path=f"/{key}")}
    claims = w.at(w.art(profile), "claims", path=f"/artifacts[{profile}]")
    w.check(bool(claims), "expected-state", f"/{profile}/claims", "profile has no claims")
    for c, claim in enumerate(claims):
        supports = w.at(claim, "support", path=f"/{profile}/claims/{c}")
        w.check(bool(supports), "expected-state", f"/{profile}/claims/{c}", "no support")
        for s, support in enumerate(supports):
            _claim_support(w, profile, view, admitted, support, f"/{profile}/claims/{c}/{s}")


def _claim_support(
    w: _Walk, profile: str, view: Any, admitted: set[Any], support: Any, path: str
) -> None:
    capture_id = w.at(support, "capture_ref", "id", path=path)
    w.check(
        support in w.at(view, "evidence", path=path) and capture_id in admitted,
        "claim-outside-view",
        path,
        f"{profile} support {capture_id!r} is not inside the admitted packet and view",
    )
    body = w.at(w.ext(capture_id, path), "body", path=path)
    try:
        definition = _locate(body, w.at(support, "locator", path=path))
    except _Missing:
        definition = None
    w.check(
        isinstance(definition, str) and definition != "",
        "empty-source-definition",
        f"{path}/locator",
        f"{profile} locator does not resolve to a nonempty codebook definition",
    )
    use = w.at(w.ext(w.at(support, "current_use_ref", "id", path=path), path), "body", path=path)
    w.check(use.get("gate_act") == "derive", "act-scope", path, "claim use is not derive")
    resources = w.at(use, "f1_evaluation", "request_scope", "resource_versions", path=path)
    w.check(
        body.get("resource") in {r.get("id") for r in resources},
        "act-scope",
        path,
        f"captured resource {body.get('resource')!r} is outside the derive scope",
    )


def _locate(body: Any, locator: Any) -> Any:
    """RFC 6901 through object members only: a codebook definition is never an array item
    (the recipe walks dict keys; ADR-016 records the stricter pointer grammar)."""
    if not isinstance(locator, str) or not locator.startswith("/"):
        raise _Missing("locator")
    node = body
    for raw in locator[1:].split("/"):
        token = unescape(raw)
        if not isinstance(node, dict) or token not in node:
            raise _Missing(f"locator {locator!r}")
        node = node[token]
    return node


def _policy_bindings(w: _Walk) -> None:
    for ident, record in w.external.items():
        if isinstance(record, dict) and record.get("kind") == "PolicyBinding":
            with w.section("policy-bindings", f"/scenario_registry[{ident}]"):
                _policy_binding(w, ident, record)


def _policy_binding(w: _Walk, ident: str, record: Any) -> None:
    path = f"/scenario_registry[{ident}]/body"
    po = w.at(record, "body", path=path)
    ev = w.at(po, "f1_evaluation", path=path)
    _binding_scope(w, po, ev, path)
    w.check(
        po.get("current_policy_epoch_at_gate") == ev.get("policy_epoch") == FIXTURE_POLICY_EPOCH
        and ev.get("result") == "permit",
        "policy-epoch",
        path,
        "binding epoch/result is not the fixture epoch 3 permit",
    )
    start = w.at(ev, "request_scope", "valid_from", path=f"{path}/f1_evaluation")
    _ordered(w, path, "validity-window", start, ev.get("evaluated_at"), ev.get("valid_until"))


def _binding_scope(w: _Walk, po: Any, ev: Any, path: str) -> None:
    act = w.at(ev, "request_scope", "act", path=f"{path}/f1_evaluation")
    w.check(po.get("gate_act") == act, "act-scope", path, f"gate_act {po.get('gate_act')!r}")


def _ordered(w: _Walk, path: str, code: str, *instants: Any) -> None:
    try:
        times = [_instant(t) for t in instants]
    except ValueError as exc:
        w.fail("clock-format", path, str(exc))
        return
    w.check(times == sorted(times), code, path, f"{list(instants)} is out of order")


def _natives(w: _Walk) -> None:
    for obs_key, batch_key, packet_key in NATIVE_TRIPLES:
        with w.section("natives", f"/{obs_key}"):
            _native(w, obs_key, batch_key, packet_key)


def _native(w: _Walk, obs_key: str, batch_key: str, packet_key: str) -> None:
    obs, batch, packet = w.j(obs_key), w.j(batch_key), w.j(packet_key)
    w.check(
        obs.get("id") in batch.get("observation_refs", ())
        and batch.get("id") == w.at(packet, "accepted_batch", "id", path=f"/{packet_key}"),
        "native-membership",
        f"/{batch_key}",
        f"{obs.get('id')!r} / {batch.get('id')!r} membership",
    )
    _ordered(
        w,
        f"/{obs_key}",
        "clock-order",
        w.at(obs, "observation_clock", "lower", path=f"/{obs_key}"),
        obs.get("interpretation_created_at"),
        batch.get("accepted_at"),
        w.at(packet, "envelope", "recorded_at", path=f"/{packet_key}"),
        SEMANTIC_RECEIPT_BOUND,
    )
    gate = w.at(obs, "policy_binding", "gate_act", path=f"/{obs_key}")
    w.check(gate == "extract", "act-scope", f"/{obs_key}/policy_binding", f"{gate!r}")


def _events(w: _Walk) -> None:
    events = w.j("scenario_events")
    w.check(bool(events), "expected-state", "/scenario_events", "no scenario events")
    instants = (w.at(e, "at", path=f"/scenario_events/{i}") for i, e in enumerate(events))
    _ordered(w, "/scenario_events", "event-order", *instants)


def _program_chain(w: _Walk) -> None:
    program = w.at(w.art("program-1"), "artifact", path="/artifacts[program-1]")
    activation = w.art("activation-1")
    req = w.j("execution_request")
    w.check(
        req.get("program_ref") == program == activation.get("program_ref"),
        "program-chain",
        "/execution_request/program_ref",
        "request, program and activation name different programs",
    )
    w.check(
        req.get("activation_ref") == activation.get("artifact"),
        "program-chain",
        "/execution_request/activation_ref",
        "request names a different activation",
    )
    w.check(
        req.get("dependency_manifest_ref") == activation.get("dependency_manifest_ref"),
        "program-chain",
        "/execution_request/dependency_manifest_ref",
        "request names a different dependency manifest than the activation",
    )
    w.check(
        req.get("current_control_generation") == activation.get("control_generation"),
        "control-generation",
        "/execution_request/current_control_generation",
        "request control generation differs from the activation",
    )
    po = w.at(req, "current_policy_binding", path="/execution_request")
    ev = w.at(po, "f1_evaluation", path="/execution_request/current_policy_binding")
    _binding_scope(w, po, ev, "/execution_request/current_policy_binding")
    w.check(
        po.get("gate_act") == "derive"
        and ev.get("result") == "permit"
        and po.get("current_policy_epoch_at_gate") == activation.get("policy_epoch"),
        "act-scope",
        "/execution_request/current_policy_binding",
        "execution needs a current derive permit at the activation epoch",
    )
    _ordered(w, "/execution_request/inference_at", "validity-window",
             ev.get("evaluated_at"), req.get("inference_at"), ev.get("valid_until"))  # fmt: skip
    _request_inputs(w, req)
    _emission(w, program, activation, req, po)
    _authority_outside_manifest(w, req, ev)


def _request_inputs(w: _Walk, req: Any) -> None:
    """The request's observations are exactly its batches' observations, in batch order."""
    observed: list[Any] = []
    for i, ref in enumerate(w.at(req, "native_batch_refs", path="/execution_request")):
        batch_path = f"/execution_request/native_batch_refs/{i}"
        batch = w.ext(w.at(ref, "id", path=batch_path), batch_path)
        observed += w.at(batch, "body", "observation_refs", path=f"/scenario_registry[{ref['id']}]")
    w.check(
        bool(observed) and req.get("observation_ids") == observed,
        "expected-state",
        "/execution_request/observation_ids",
        f"{req.get('observation_ids')!r} are not the batches' observations {observed!r}",
    )


def _emission(w: _Walk, program: Any, activation: Any, req: Any, po: Any) -> None:
    effective = activation.get("effective_at")
    emission = w.j("expected_emission")
    for name in ("request_id", "program_ref", "activation_ref", "current_policy_binding"):
        w.check(
            name in emission and emission[name] == req.get(name),
            "emission-binding",
            f"/expected_emission/{name}",
            "the emission envelope does not bind the execution request",
        )
    proposals = w.at(emission, "proposals", path="/expected_emission")
    w.check(bool(proposals), "expected-state", "/expected_emission/proposals", "no proposals")
    counted = w.at(emission, "processed_observations", path="/expected_emission")
    withheld = w.at(emission, "withheld_observations", path="/expected_emission")
    w.check(
        type(counted) is int
        and type(withheld) is int
        and counted + withheld == len(req.get("observation_ids") or ()),
        "expected-state",
        "/expected_emission/processed_observations",
        "processed + withheld observations differ from the request's observations",
    )
    subjects = [b.get("source_subject") for b in req.get("native_subject_bindings") or ()]
    evaluation = po.get("f1_evaluation") or {}
    for i, out in enumerate(proposals):
        with w.section("emission", f"/expected_emission/proposals/{i}"):
            _proposal(w, i, out, program, activation, po, effective, subjects, evaluation)


def _proposal(
    w: _Walk,
    i: int,
    out: Any,
    program: Any,
    activation: Any,
    po: Any,
    effective: Any,
    subjects: list[Any],
    evaluation: Any,
) -> None:
    path = f"/expected_emission/proposals/{i}"
    w.check(
        out.get("subject") in subjects,
        "expected-state",
        f"{path}/subject",
        "proposal subject is not a bound native subject of the request",
    )
    _ordered(w, f"{path}/produced_at", "validity-window", evaluation.get("evaluated_at"),
             out.get("produced_at"), evaluation.get("valid_until"))  # fmt: skip
    w.check(
        out.get("program_ref") == program
        and out.get("activation_ref") == activation.get("artifact"),
        "program-chain",
        path,
        "emission names a different program or activation",
    )
    w.check(
        out.get("current_policy_binding") == po and out.get("knowledge_commit", 0) is None,
        "emission-binding",
        path,
        "emission must carry the request's current binding and no knowledge commit",
    )
    _ordered(w, path, "clock-order", effective, out.get("produced_at"))
    supports = w.at(out, "support", path=path)
    w.check(bool(supports), "expected-state", f"{path}/support", "proposal has no support")
    for s, support in enumerate(supports):
        _support_locator(w, support, f"{path}/support/{s}")


def _support_locator(w: _Walk, s: Any, path: str) -> None:
    locator = w.at(w.ext(w.at(s, "locator_ref", "id", path=path), path), "body", path=path)
    w.check(
        locator.get("observation_id") == w.at(s, "observation_ref", "id", path=path)
        and locator.get("batch_id") == w.at(s, "batch_ref", "id", path=path)
        and locator.get("selector") == s.get("selector"),
        "support-locator",
        path,
        "support observation/batch/selector differ from its locator",
    )
    capture = w.ext(locator.get("capture"), f"{path}/locator_ref")
    w.check(
        s.get("representation_digest") == capture.get("digest"),
        "support-locator",
        f"{path}/representation_digest",
        "representation digest differs from the captured body",
    )


def _authority_outside_manifest(w: _Walk, req: Any, ev: Any) -> None:
    if not isinstance(ev.get("id"), str) or not ev["id"]:
        raise _Missing("/execution_request/current_policy_binding/f1_evaluation/id")
    current = {ev["id"]}
    current |= {
        ident
        for ident, record in w.external.items()
        if isinstance(record.get("body"), dict)
        and (
            record["body"].get("id") == ev.get("id")
            or (record["body"].get("f1_evaluation") or {}).get("id") == ev.get("id")
        )
    }
    manifest = w.art(w.at(req, "dependency_manifest_ref", "id", path="/execution_request"))
    named = set(_ids(manifest))
    w.check(
        not (current & named),
        "current-authority-in-manifest",
        "/execution_request/dependency_manifest_ref",
        f"current execution-use authority {sorted(current & named)} is a compiled dependency",
    )


def _ids(v: Any) -> Iterator[Any]:
    if isinstance(v, dict):
        if "id" in v:
            yield v["id"]
        for z in v.values():
            yield from _ids(z)
    elif isinstance(v, list):
        for z in v:
            yield from _ids(z)


def _registered_copies(w: _Walk) -> None:
    for key in ("native_ready_packet", "complementary_packet"):
        packet = w.j(key)
        ident = w.at(packet, "envelope", "id", path=f"/{key}")
        record = w.ext(ident, f"/{key}")
        w.check(
            record.get("kind") == "native_batch_ready"
            and record.get("body") == {k: z for k, z in packet.items() if k != "fingerprint"}
            and record.get("digest") == w.at(packet, "fingerprint", "hex", path=f"/{key}"),
            "registered-copy",
            f"/{key}",
            f"packet differs from registered body {ident!r}",
        )
    for key in (*(t[0] for t in NATIVE_TRIPLES), *(t[1] for t in NATIVE_TRIPLES)):
        value = w.j(key)
        record = w.ext(value.get("id"), f"/{key}")
        w.check(
            record.get("body") == value and record.get("kind") == f"C201.{value.get('kind')}",
            "registered-copy",
            f"/{key}",
            f"journey copy differs from registered body {value.get('id')!r}",
        )
    receipts = [r["body"] for r in w.external.values() if r.get("kind") == "ConsumerReceipt"]
    journey_receipts = w.j("consumer_receipts")
    w.check(
        bool(receipts) and len(journey_receipts) == len(receipts),
        "expected-state",
        "/consumer_receipts",
        "the journey does not carry every registered consumer receipt",
    )
    for i, receipt in enumerate(journey_receipts):
        w.check(
            receipts.count(receipt) == 1,
            "registered-copy",
            f"/consumer_receipts/{i}",
            "receipt is not exactly one registered ConsumerReceipt body",
        )


def _sidecars(w: _Walk) -> None:
    sidecars = w.j("native_acceptance_sidecars")
    batches = [w.j(batch_key).get("id") for _, batch_key, _ in NATIVE_TRIPLES]
    w.check(
        [c.get("batch_id") if isinstance(c, dict) else None for c in sidecars] == batches,
        "expected-state",
        "/native_acceptance_sidecars",
        "every accepted batch needs exactly one acceptance sidecar",
    )
    for i, sidecar in enumerate(sidecars):
        with w.section("sidecars", f"/native_acceptance_sidecars/{i}"):
            _sidecar(w, i, sidecar)


def _sidecar(w: _Walk, i: int, sidecar: Any) -> None:
    path = f"/native_acceptance_sidecars/{i}"
    batch_id = w.at(sidecar, "batch_id", path=path)
    batch = w.ext(batch_id, path)
    decision_id = w.at(sidecar, "acceptance_decision_ref", path=path)
    decision = w.ext(decision_id, path)
    po = w.at(sidecar, "policy_binding", path=path)
    ev = w.at(po, "f1_evaluation", path=f"{path}/policy_binding")
    _binding_scope(w, po, ev, f"{path}/policy_binding")
    w.check(
        batch.get("kind") == "C201.NativeAcceptedBatchV2"
        and w.at(batch, "body", "acceptance_decision_ref", path=path) == decision_id
        and decision.get("kind") == "native_acceptance_decision"
        and w.at(decision, "body", "batch", path=path) == batch_id
        and decision["body"].get("store_evaluation") == ev.get("id")
        and po.get("gate_act") == "store",
        "sidecar-binding",
        path,
        "sidecar does not bind its batch, store decision and store evaluation",
    )


# The fixed inline binding locations, as journey key paths: they are walked with the journey's own
# ``at`` (which reports the first missing node), never parsed from a pointer string.
INLINE_BINDINGS: Final = (
    ("execution_request", "current_policy_binding"),
    ("expected_emission", "current_policy_binding"),
    ("primary_native_observation", "policy_binding"),
    ("complementary_native_observation", "policy_binding"),
)


def _pointer(keys: tuple[str | int, ...]) -> str:
    """The RFC 6901 pointer of a journey key path (the reported problem path)."""
    return "".join(f"/{escape(str(key))}" for key in keys)


def _inline_bindings(w: _Walk) -> None:
    """Every inline policy binding is exactly one registered PolicyBinding body (same F1
    evaluation id), so the registry's act/epoch/permit/validity checks cover it too."""
    registered = [
        r.get("body")
        for r in w.external.values()
        if isinstance(r, dict) and r.get("kind") == "PolicyBinding"
    ]
    paths: list[tuple[str | int, ...]] = list(INLINE_BINDINGS)
    paths += [("expected_emission", "proposals", i, "current_policy_binding")
              for i in range(len(w.j("expected_emission", "proposals")))]  # fmt: skip
    paths += [("native_acceptance_sidecars", i, "policy_binding")
              for i in range(len(w.j("native_acceptance_sidecars")))]  # fmt: skip
    for keys in paths:
        pointer = _pointer(keys)
        with w.section("inline-bindings", pointer):
            inline = w.j(*keys)
            ident = w.at(inline, "f1_evaluation", "id", path=pointer)
            same = [b for b in registered if (b or {}).get("f1_evaluation", {}).get("id") == ident]
            w.check(
                len(same) == 1 and same[0] == inline,
                "inline-binding",
                pointer,
                f"inline binding {ident!r} is not exactly one registered PolicyBinding body",
            )


JOURNEY_EVIDENCE_CLASS: Final = (
    "populated synthetic contract fixture; expected unexecuted; no source/human/runtime pass"
)
J01_STATUS: Final = "unpassed; actual source/review/association evidence remains required"
ACTIVATION_ENVIRONMENT: Final = "synthetic_contract_fixture"


def _synthetic_claims(w: _Walk) -> None:
    """The journey says of itself that it is synthetic, unexecuted and J01-unpassed."""
    w.check(
        w.j("evidence_class") == JOURNEY_EVIDENCE_CLASS,
        "synthetic-claim",
        "/evidence_class",
        "the journey no longer declares itself a synthetic unexecuted fixture",
    )
    j01 = w.j("integrated_J01")
    w.check(
        j01 == J01_STATUS,
        "synthetic-claim",
        "/integrated_J01",
        "a fixture never records J01 as passed",
    )
    w.check(
        w.art("activation-1").get("environment") == ACTIVATION_ENVIRONMENT,
        "synthetic-claim",
        "/artifacts[activation-1]/environment",
        "the activation environment is not the synthetic contract fixture",
    )


def _remap(w: _Walk) -> None:
    """A mapping-only remap keeps the original capture clock (R1-time)."""
    remap = w.j("mapping_only_remap")
    obs = w.j("primary_native_observation")
    w.check(
        remap.get("observation") == obs.get("id")
        and remap.get("batch") == w.j("primary_native_batch").get("id")
        and remap.get("capture_at")
        == w.at(obs, "observation_clock", "lower", path="/primary_native_observation")
        and remap.get("source_event") is False,
        "remap-binding",
        "/mapping_only_remap",
        "a mapping-only remap must keep the original observation, batch and capture time",
    )
    _ordered(w, "/mapping_only_remap", "clock-order", remap.get("capture_at"),
             remap.get("new_inference_at"))  # fmt: skip


_CHECKS: Final[tuple[Callable[[_Walk], None], ...]] = (
    _inline_bindings,
    _synthetic_claims,
    _remap,
    _packets,
    _policy_bindings,
    _natives,
    _events,
    _program_chain,
    _registered_copies,
    _sidecars,
)
