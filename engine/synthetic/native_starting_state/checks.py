"""The static checks of the native starting state: digests, references, joins, clocks, policy.

Each check reads the owned members only (``Slice``: member name -> stdlib-view body) and returns
its problems; a body whose shape a check cannot read is reported as ``unevaluable`` by that check,
never skipped. Every digest is recomputed under the journey's declared codec (``/codec``: Python
sorted compact ``ensure_ascii`` JSON SHA-256, the codec's ``fixture-python-json-ascii/1``) and
is a fixture identity only.

The checks are the journey's own recipe (``docs/design/engine-phase2/D203-execution-check.py``)
for these members (the source-document hash, each observation's preservation profile and
extraction digest, the packet/receipt binding, and the binding/handle/observation join without the
execution adapter's subject rows), plus the exact relations the members state among themselves:
every digest-bearing reference to a registry body, the locators' representation digests, the
batch manifest over its observations, the packet fingerprint over the packet, each observation's
captured row, the batch membership, the capture clocks and their order, and the recorded policy
bindings against the fixture authority; and (ADR-210 §4) the packet's binding to its batch, coverage
and continuity, the batch and admission locators, parser, projection and field-policy refs, the
recorded results and validity windows, and every evidence reference whatever its ``kind``. ADR-209
and ADR-210 state each relation's basis. Instants are strict RFC 3339 UTC (``...Z``). Pointers are
RFC 6901 escaped.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import escape
from engine.codec import fixture_python_json_ascii_sha256 as fixture_sha256

from .assignments import OTHER_PRODUCER_OBSERVATIONS, UNRESOLVED_IN_SOURCE
from .problems import StartingStateProblem

Slice = Mapping[str, Any]
Reader = Callable[[str], bytes]
_OBSERVATION_KIND: Final = "C201.NativeObservationV2"
_SOURCE_PREFIX: Final = "D203:"
# The recipe's bound: a native handle is created before the knowledge commit (sequence 10).
KNOWLEDGE_COMMIT_SEQUENCE: Final = 10
# The exceptions a check (or an owner leg) raises on a body whose shape it cannot read.
UNEVALUABLE: Final = (KeyError, TypeError, IndexError, AttributeError, ValueError)
# RFC 3339 ``date-time`` in UTC with the ``Z`` designator (seconds required, fraction optional).
_UTC_INSTANT: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z", re.ASCII)
# The evidence-reference kinds the members use (``{kind, id, locator_id}`` references).
EVIDENCE_KINDS: Final = frozenset({"evidence_object", "metadata_observation"})
# The journey's own spellings of the locators the intake owner reads (ADR-210 §4, D-DATA00J2-2).
HANDLE_BATCH_LOCATOR: Final = "synthetic://"
ADMISSION_LOCATOR: Final = "scenario://"


class _Checker:
    """Collects one check's problems."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.problems: list[StartingStateProblem] = []

    def require(self, condition: bool, pointer: str, detail: str) -> None:
        if not condition:
            self.problems.append(StartingStateProblem(self.name, pointer, detail))


def _digest_refs(value: Any, pointer: str) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Every object holding both ``id`` and ``digest`` (a typed digest-bearing reference)."""
    if isinstance(value, Mapping):
        if "id" in value and "digest" in value:
            yield pointer, value
        for name, item in value.items():
            yield from _digest_refs(item, f"{pointer}/{escape(str(name))}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _digest_refs(item, f"{pointer}/{index}")


def _evidence_refs(value: Any, pointer: str) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Every evidence reference (an object with a ``locator_id``), whatever its ``kind``."""
    if isinstance(value, Mapping):
        if "locator_id" in value:
            yield pointer, value
        for name, item in value.items():
            yield from _evidence_refs(item, f"{pointer}/{escape(str(name))}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _evidence_refs(item, f"{pointer}/{index}")


def _hex(digest: Any) -> Any:
    return digest.get("hex") if isinstance(digest, Mapping) else digest


def _instant(text: Any) -> datetime:
    if type(text) is not str or not text.endswith("Z") or not _UTC_INSTANT.fullmatch(text):
        raise ValueError(f"{text!r} is not an RFC 3339 UTC instant")
    return datetime.fromisoformat(text)


def check_source_document(s: Slice, c: _Checker) -> None:
    """The recipe's ``source-document-hash``."""
    document = s["source_document"]
    body = s["source_registry"].get(document["id"])
    c.require(body is not None, "/source_document/id", "no registry body")
    if body is not None:
        c.require(fixture_sha256(body) == document["digest"], "/source_document/digest", "digest")


def check_registry_refs(s: Slice, c: _Checker) -> None:
    """Every digest-bearing reference in the owned members whose id names a registry body hashes
    to that body (the recipe's preservation and extraction digests are among them); one naming no
    registry body is unresolved."""
    registry = s["source_registry"]
    for name, body in s.items():
        if name == "source_document":
            continue
        for pointer, ref in _digest_refs(body, f"/{name}"):
            target = registry.get(ref["id"])
            c.require(target is not None, f"{pointer}/id", f"no registry body {ref['id']}")
            if target is not None:
                c.require(
                    fixture_sha256(target) == _hex(ref["digest"]),
                    f"{pointer}/digest",
                    f"not the digest of registry body {ref['id']}",
                )


def check_evidence_refs(s: Slice, c: _Checker) -> None:
    """Every evidence-object reference names a registry body, except the journey's own pinned
    bodiless references (``UNRESOLVED_IN_SOURCE``), which must stay exactly those."""
    registry = s["source_registry"]
    seen: set[tuple[str, str]] = set()
    for name, body in s.items():
        for pointer, ref in _evidence_refs(body, f"/{name}"):
            c.require(ref["kind"] in EVIDENCE_KINDS, f"{pointer}/kind", "not an evidence kind")
            if ref["id"] in registry:
                continue
            seen.add((pointer, ref["id"]))
            c.require((pointer, ref["id"]) in UNRESOLVED_IN_SOURCE, pointer, f"no body {ref['id']}")
    for pointer, identifier in sorted(UNRESOLVED_IN_SOURCE - seen):
        c.require(False, pointer, f"pinned bodiless reference {identifier} changed")


def check_locators(s: Slice, c: _Checker) -> None:
    """Each locator's representation digest is its capture's registry body; a locator of an owned
    observation names that observation's capture and one of its fields; the others name exactly
    the pinned observations of the execution adapter's correction."""
    registry = s["source_registry"]
    observations = {o["id"]: o for o in s["native_observations"]}
    elsewhere: set[str] = set()
    for locator_id, locator in s["locators"].items():
        here = f"/locators/{escape(str(locator_id))}"
        capture = registry.get(locator["capture_id"])
        c.require(capture is not None, f"{here}/capture_id", "no registry body")
        if capture is not None:
            c.require(
                fixture_sha256(capture) == locator["representation_digest"],
                f"{here}/representation_digest",
                "not the digest of the capture",
            )
        observation = observations.get(locator["observation_id"])
        if observation is None:
            elsewhere.add(locator["observation_id"])
            continue
        c.require(
            observation["evidence_object_ref"] == locator["capture_id"],
            f"{here}/capture_id",
            "not the observation's capture",
        )
        field = str(locator["selector"]).removeprefix("/fields/")
        c.require(field in observation["fields"], f"{here}/selector", "not an observed field")
    c.require(
        elsewhere == OTHER_PRODUCER_OBSERVATIONS,
        "/locators",
        f"observations outside this state {sorted(elsewhere)} are not the pinned correction ones",
    )


def check_batch_manifest(s: Slice, c: _Checker) -> None:
    """The batch manifest hash is the digest of the batch's observations, in order."""
    c.require(
        fixture_sha256(s["native_observations"]) == s["accepted_batch"]["manifest_hash"],
        "/accepted_batch/manifest_hash",
        "not the digest of the native observations",
    )


def check_packet_fingerprint(s: Slice, c: _Checker) -> None:
    """The packet fingerprint is the digest of the packet without its fingerprint."""
    packet = s["parent_packet"]
    subject = {k: v for k, v in packet.items() if k != "fingerprint"}
    c.require(
        fixture_sha256(subject) == _hex(packet["fingerprint"]),
        "/parent_packet/fingerprint",
        "not the digest of the packet",
    )


def check_receipt(s: Slice, c: _Checker) -> None:
    """The recipe's ``packet-receipt-binding``; the receipt consumes exactly the packet's stream
    contract and native schema and claims no semantic activation."""
    packet = s["parent_packet"]
    receipt = s["consumer_receipt_boundary"]
    c.require(
        receipt["packet_fingerprint"] == packet["fingerprint"],
        "/consumer_receipt_boundary/packet_fingerprint",
        "not the packet's fingerprint",
    )
    c.require(
        receipt["packet_id"] == packet["envelope"]["id"],
        "/consumer_receipt_boundary/packet_id",
        "not the packet's id",
    )
    c.require(
        receipt["consumed_refs"] == [packet["stream_ref"], packet["schema_ref"]],
        "/consumer_receipt_boundary/consumed_refs",
        "not the packet's stream contract and native schema",
    )
    c.require(
        receipt["semantic_activation_claim"] is False,
        "/consumer_receipt_boundary/semantic_activation_claim",
        "an activation claim",
    )


def check_batch_members(s: Slice, c: _Checker) -> None:
    """The batch holds exactly the observations, in order, of its run, epoch and contract; the
    packet and every handle name the batch; the packet's extraction and evidence references are
    the members' own, in batch order."""
    batch = s["accepted_batch"]
    observations = s["native_observations"]
    packet = s["parent_packet"]
    c.require(
        batch["observation_refs"] == [o["id"] for o in observations],
        "/accepted_batch/observation_refs",
        "not the native observations in order",
    )
    for index, observation in enumerate(observations):
        here = f"/native_observations/{index}"
        c.require(observation["run_id"] == batch["run_id"], f"{here}/run_id", "not the run")
        c.require(
            observation["resource_epoch"] == batch["resource_epoch"],
            f"{here}/resource_epoch",
            "not the batch epoch",
        )
        c.require(
            observation["profile_ref"] == batch["contract_ref"],
            f"{here}/profile_ref",
            "not the batch contract",
        )
    c.require(
        packet["accepted_batch"]["id"] == batch["id"], "/parent_packet/accepted_batch/id", "batch"
    )
    cited = {
        "contract_owner": packet["accepted_batch"]["contract_owner"],
        "id": batch["id"],
        "evidence_locator": HANDLE_BATCH_LOCATOR + str(batch["id"]),
    }
    c.require(
        packet["accepted_batch"]["contract_owner"] == "C201." + str(batch["kind"]),
        "/parent_packet/accepted_batch/contract_owner",
        "not the batch's contract",
    )
    for index, handle in enumerate(s["native_handles"]):
        c.require(
            handle["accepted_batch_refs"] == [cited],
            f"/native_handles/{index}/accepted_batch_refs",
            "not the batch under its locator",
        )
    c.require(
        packet["extraction_refs"] == [o["extraction_ref"] for o in observations],
        "/parent_packet/extraction_refs",
        "not the members' extractions in batch order",
    )
    evidence = [{"kind": "evidence_object", "id": s["source_document"]["id"], "locator_id": None}]
    evidence += [
        {"kind": "evidence_object", "id": o["evidence_object_ref"], "locator_id": None}
        for o in observations
    ]
    for member in ("evidence_refs", "support", "temporal_evidence_refs"):
        c.require(
            packet[member] == evidence, f"/parent_packet/{member}", "not the members' evidence"
        )
    for owner in ("parent_packet", "consumer_receipt_boundary"):
        c.require(
            s[owner]["envelope"]["input_refs"] == evidence,
            f"/{owner}/envelope/input_refs",
            "not the members' evidence",
        )


def check_occurrences(s: Slice, c: _Checker) -> None:
    """Each observation is its captured row: the row at its locator has exactly the observed
    fields, which are the native schema's fields of its kind; each present cell preserves the
    captured literal unparsed; the native key values are the row's key cells."""
    registry = s["source_registry"]
    kinds = {h["observation_refs"][0]["id"]: h["record_kind"] for h in s["native_handles"]}
    schema = registry["D203-native-schema"]
    for index, observation in enumerate(s["native_observations"]):
        here = f"/native_observations/{index}"
        capture = registry.get(observation["evidence_object_ref"])
        c.require(capture is not None, f"{here}/evidence_object_ref", "no captured body")
        if capture is None:
            continue
        locator = str(observation["row_locator"])
        position = locator.removeprefix("/records/")
        records = capture["records"]
        c.require(
            locator.startswith("/records/") and position.isdigit() and int(position) < len(records),
            f"{here}/row_locator",
            "names no captured row",
        )
        if not (position.isdigit() and int(position) < len(records)):
            continue
        row = records[int(position)]
        fields = observation["fields"]
        c.require(list(row) == list(fields), f"{here}/fields", "not the captured row's fields")
        kind = kinds.get(observation["id"])
        c.require(
            kind is not None and sorted(fields) == sorted(schema.get(kind, [])),
            f"{here}/fields",
            "not the native schema's fields of the observation's kind",
        )
        for name, cell in fields.items():
            if cell["state"] != "present":
                continue
            c.require(
                cell["native_value"] == cell["representation_value"] == row.get(name)
                and cell["parse_state"] == "unparsed",
                f"{here}/fields/{escape(str(name))}",
                "not the captured literal",
            )
        c.require(
            observation["native_key_values"]
            == [row.get(k) for k in observation["native_key_fields"]],
            f"{here}/native_key_values",
            "not the row's key cells",
        )


def check_native_identity(s: Slice, c: _Checker) -> None:
    """The recipe's ``trusted-binding`` join (without the adapter's subject rows): one handle and
    one binding per observation, in order, with the same namespace, epoch and native key; the
    binding states the observation's grain and the handle's kind; the handle's namespace is its
    kind's; each handle is created before the knowledge commit."""
    observations = s["native_observations"]
    handles = s["native_handles"]
    bindings = s["bindings"]
    c.require(
        len(observations) == len(handles) == len(bindings),
        "/native_handles",
        "not one handle and one binding per observation",
    )
    for index, (observation, handle, binding) in enumerate(
        zip(observations, handles, bindings, strict=False)
    ):
        here = f"/native_handles/{index}"
        c.require(
            handle["observation_refs"] == [{"kind": _OBSERVATION_KIND, "id": observation["id"]}],
            f"{here}/observation_refs",
            "not the observation",
        )
        c.require(
            binding["observation_id"] == observation["id"],
            f"/bindings/{index}/observation_id",
            "not the observation",
        )
        c.require(
            binding["source_subject"] == {"kind": "source_record", "id": handle["id"]},
            f"/bindings/{index}/source_subject",
            "not the handle",
        )
        c.require(
            handle["namespace"] == binding["namespace"] == observation["namespace"],
            f"{here}/namespace",
            "namespaces differ",
        )
        c.require(
            handle["namespace"] == _SOURCE_PREFIX + handle["record_kind"],
            f"{here}/namespace",
            "not the record kind's namespace",
        )
        c.require(
            handle["native_key_values"]
            == binding["ordered_key_values"]
            == observation["native_key_values"],
            f"{here}/native_key_values",
            "native keys differ",
        )
        c.require(
            handle["native_key_fields"] == observation["native_key_fields"],
            f"{here}/native_key_fields",
            "key fields differ",
        )
        c.require(
            handle["resource_epoch"] == binding["resource_epoch"] == observation["resource_epoch"],
            f"{here}/resource_epoch",
            "epochs differ",
        )
        c.require(
            handle["resource_ref"] == observation["resource_ref"],
            f"{here}/resource_ref",
            "resources differ",
        )
        c.require(
            binding["native_grain"] == observation["grain"],
            f"/bindings/{index}/native_grain",
            "not the observation's grain",
        )
        c.require(
            binding["registered_type"] == handle["record_kind"],
            f"/bindings/{index}/registered_type",
            "not the handle's kind",
        )
        c.require(
            handle["created_commit"]["sequence"] < KNOWLEDGE_COMMIT_SEQUENCE,
            f"{here}/created_commit/sequence",
            "not before the knowledge commit",
        )


def check_extractions(s: Slice, c: _Checker) -> None:
    """Each observation's extraction record is of that observation and its capture, and its
    origin is its capture."""
    registry = s["source_registry"]
    for index, observation in enumerate(s["native_observations"]):
        here = f"/native_observations/{index}"
        record = registry.get(observation["extraction_ref"]["id"], {})
        c.require(
            record.get("observation") == observation["id"]
            and record.get("capture") == observation["evidence_object_ref"],
            f"{here}/extraction_ref",
            "not this observation's extraction",
        )
        c.require(
            observation["origin_observation_id"] == observation["evidence_object_ref"],
            f"{here}/origin_observation_id",
            "not the capture",
        )
        profile = registry.get(observation["native_preservation_profile_ref"]["id"], {})
        parser = profile.get("parser_ref", {})
        c.require(
            observation["parser_ref"] == {"id": parser.get("id"), "version": parser.get("version")}
            and parser.get("id") == record.get("parser"),
            f"{here}/parser_ref",
            "not the parser of its extraction and preservation profile",
        )
        projection = s["parent_packet"]["projection_ref"]
        c.require(
            observation["projection_ref"]
            == {"id": projection["id"], "version": projection["version"]},
            f"{here}/projection_ref",
            "not the packet's projection",
        )
        allowed = observation["policy_binding"]["f1_evaluation"]["request_scope"]
        for name, cell in observation["fields"].items():
            c.require(
                cell["policy_ref"]["id"] == record.get("field_policy")
                and cell["policy_ref"] in allowed["field_policy_versions"],
                f"{here}/fields/{escape(str(name))}/policy_ref",
                "not the extraction's field policy in the extract binding",
            )


def check_capture_clocks(s: Slice, c: _Checker) -> None:
    """Each observation clock is the instant of its own capture (the capture clock, distinct from
    the interpretation, acceptance, packet, receipt and handle clocks)."""
    for index, observation in enumerate(s["native_observations"]):
        clock = observation["observation_clock"]
        here = f"/native_observations/{index}/observation_clock"
        c.require(
            clock["evidence_refs"] == [observation["evidence_object_ref"]],
            f"{here}/evidence_refs",
            "not the observation's capture",
        )
        c.require(
            clock["role"] == "actual_capture_interval"
            and clock["precision"] == "instant"
            and clock["lower"] == clock["upper"],
            here,
            "not a capture instant",
        )


def check_clock_order(s: Slice, c: _Checker) -> None:
    """Capture, interpretation, acceptance, packet and receipt follow one another, and a handle is
    created no earlier than the acceptance of its batch."""
    accepted = _instant(s["accepted_batch"]["accepted_at"])
    packet = _instant(s["parent_packet"]["envelope"]["recorded_at"])
    receipt = _instant(s["consumer_receipt_boundary"]["envelope"]["recorded_at"])
    for index, observation in enumerate(s["native_observations"]):
        here = f"/native_observations/{index}"
        captured = _instant(observation["observation_clock"]["upper"])
        interpreted = _instant(observation["interpretation_created_at"])
        c.require(captured <= interpreted, f"{here}/interpretation_created_at", "before capture")
        c.require(interpreted <= accepted, "/accepted_batch/accepted_at", "before interpretation")
    c.require(accepted <= packet, "/parent_packet/envelope/recorded_at", "before acceptance")
    c.require(packet <= receipt, "/consumer_receipt_boundary/envelope/recorded_at", "before packet")
    for index, handle in enumerate(s["native_handles"]):
        c.require(
            accepted <= _instant(handle["created_at"]),
            f"/native_handles/{index}/created_at",
            "before the batch acceptance",
        )


def check_policy(s: Slice, c: _Checker) -> None:
    """The fixture authority is its registry body (fields, acts, environment; no real source);
    every recorded binding cites that authority's decision for its own act, the authority's
    resources, the registry retention and the batch's policy epoch. Recorded values only: nothing
    here is a current evaluation."""
    authority = s["policy_authority"]
    registered = s["source_registry"][authority["id"]]
    c.require(
        authority["allowed_fields"] == registered["fields"]
        and authority["act"] == registered["acts"]
        and authority["environment"] == registered["environment"]
        and authority["real_sources_allowed"] is False,
        "/policy_authority",
        "not the registry authority",
    )
    resource = registered["resource"]
    stream = s["source_registry"][s["parent_packet"]["stream_ref"]["id"]]
    catalogs = [s["source_registry"][r["id"]] for r in s["parent_packet"]["catalog_refs"]]
    c.require(
        [r["id"] for r in authority["resource_versions"]] == [resource]
        and stream["resource"] == resource
        and all(catalog["resource"] == resource for catalog in catalogs),
        "/policy_authority/resource_versions",
        "not the resource of the registry authority, the stream and the catalog",
    )
    epoch = s["accepted_batch"]["policy_epoch"]
    members = [("native_observations", "extract"), ("native_handles", "derive")]
    for name, act in members:
        for index, body in enumerate(s[name]):
            binding = body["policy_binding"]
            evaluation = binding["f1_evaluation"]
            here = f"/{name}/{index}/policy_binding"
            scope = evaluation["request_scope"]
            at = _instant(body["interpretation_created_at" if act == "extract" else "created_at"])
            c.require(
                evaluation["result"] == "permit", f"{here}/f1_evaluation/result", "not a permit"
            )
            c.require(
                _instant(scope["valid_from"]) <= at <= _instant(scope["valid_until"])
                and at <= _instant(evaluation["valid_until"])
                and _instant(evaluation["valid_until"]) <= _instant(registered["valid_until"]),
                f"{here}/f1_evaluation/valid_until",
                f"not valid at the {act} act within the authority",
            )
            c.require(
                binding["gate_act"] == act == evaluation["request_scope"]["act"]
                and act in authority["act"],
                f"{here}/gate_act",
                f"not the {act} act",
            )
            c.require(
                evaluation["decision_versions"] == [{"id": authority["id"], "version": "1"}]
                and evaluation["input_lineage_refs"] == [{"id": authority["id"], "version": "1"}],
                f"{here}/f1_evaluation/decision_versions",
                "not the authority's decision",
            )
            c.require(
                evaluation["request_scope"]["resource_versions"] == authority["resource_versions"],
                f"{here}/f1_evaluation/request_scope/resource_versions",
                "not the authority's resources",
            )
            c.require(
                binding["current_policy_epoch_at_gate"] == evaluation["policy_epoch"] == epoch,
                f"{here}/current_policy_epoch_at_gate",
                "not the batch policy epoch",
            )
            c.require(
                binding["retention_ref"]["id"] in s["source_registry"],
                f"{here}/retention_ref",
                "no registry retention",
            )


def check_packet_bindings(s: Slice, c: _Checker) -> None:
    """The packet is its batch's (ADR-210 §4): the packet's policy epoch is the batch's (the
    canonical decimal the intake owner compares), its coverage is the batch's and is complete over
    exactly the handles' native ids, its continuity epoch is the batch's and the stream's and its
    key selectors the stream's, its stream ref is the batch contract, and its admission is named
    under the journey's locator spelling."""
    packet = s["parent_packet"]
    batch = s["accepted_batch"]
    registry = s["source_registry"]
    c.require(
        type(packet["policy_epoch"]) is str
        and type(batch["policy_epoch"]) is int
        and packet["policy_epoch"] == str(batch["policy_epoch"]),
        "/parent_packet/policy_epoch",
        "not the batch policy epoch",
    )
    c.require(
        batch["coverage_ref"] == packet["coverage_ref"]["id"],
        "/accepted_batch/coverage_ref",
        "not the packet's coverage",
    )
    coverage = registry.get(packet["coverage_ref"]["id"], {})
    c.require(
        coverage.get("finite_ids") == [h["id"] for h in s["native_handles"]]
        and coverage.get("complete_in_this_invented_frame") is True,
        f"/source_registry/{escape(str(packet['coverage_ref']['id']))}/finite_ids",
        "not complete over exactly the batch's handles",
    )
    continuity = packet["native_continuity"]
    stream = registry.get(packet["stream_ref"]["id"], {})
    c.require(
        continuity["source_epoch"] == batch["resource_epoch"] == stream.get("epoch"),
        "/parent_packet/native_continuity/source_epoch",
        "not the batch's and the stream's epoch",
    )
    c.require(
        continuity["key_selectors"] == stream.get("key"),
        "/parent_packet/native_continuity/key_selectors",
        "not the stream's key",
    )
    c.require(
        {"id": packet["stream_ref"]["id"], "version": packet["stream_ref"]["version"]}
        == batch["contract_ref"],
        "/parent_packet/stream_ref",
        "not the batch contract",
    )
    admission = packet["admission"]
    c.require(
        admission["evidence_locator"] == ADMISSION_LOCATOR + str(admission["id"]),
        "/parent_packet/admission/evidence_locator",
        "not the admission's own locator",
    )


CHECKS: Final[tuple[tuple[str, Callable[[Slice, _Checker], None]], ...]] = (
    ("digest:source_document", check_source_document),
    ("digest:registry_refs", check_registry_refs),
    ("reference:evidence_objects", check_evidence_refs),
    ("digest:locators", check_locators),
    ("digest:batch_manifest", check_batch_manifest),
    ("digest:packet_fingerprint", check_packet_fingerprint),
    ("join:receipt_packet", check_receipt),
    ("join:batch_members", check_batch_members),
    ("join:occurrences", check_occurrences),
    ("join:native_identity", check_native_identity),
    ("join:extractions", check_extractions),
    ("join:packet_bindings", check_packet_bindings),
    ("clock:capture", check_capture_clocks),
    ("clock:order", check_clock_order),
    ("policy:bindings", check_policy),
)


def static_problems(selected: Slice) -> list[StartingStateProblem]:
    """Every check over the owned members, in ``CHECKS`` order."""
    problems: list[StartingStateProblem] = []
    for name, check in CHECKS:
        checker = _Checker(name)
        try:
            check(selected, checker)
        except UNEVALUABLE as exc:
            checker.require(False, "", f"unevaluable: {type(exc).__name__}: {exc}")
        problems += checker.problems
    return problems


def workload_file_problems(packet: Any, read: Reader) -> list[StartingStateProblem]:
    """The packet's workload binding names committed files by their SHA-256: each must hash so."""
    checker = _Checker("file:workload_binding")
    try:
        binding = packet["workload_binding"]
        for kind in ("charter", "manifest"):
            path, pinned = binding[f"{kind}_path"], binding[f"{kind}_sha256"]
            try:
                data = read(path)
            except OSError as exc:
                checker.require(False, f"/parent_packet/workload_binding/{kind}_path", str(exc))
                continue
            checker.require(
                hashlib.sha256(data).hexdigest() == pinned,
                f"/parent_packet/workload_binding/{kind}_sha256",
                f"not the SHA-256 of {path}",
            )
    except UNEVALUABLE as exc:
        checker.require(False, "/parent_packet/workload_binding", f"unevaluable: {exc}")
    return checker.problems
