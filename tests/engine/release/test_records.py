"""The closed G4 record decoders and the G4 proposal digest and time guard (OPS04 AC2).

The G4 contract is not in the schema registry (a nested schema root needs its own ADR), so the
decoders are checked structurally against the pinned G4 definitions: exactly their members,
each required member refused when absent, an undeclared one refused, and the enum vocabularies
equal to G4's."""

from __future__ import annotations

import hashlib
import json
from functools import cache

import pytest

from engine.codec import load_pinned_views
from engine.release import RecordError, decode_proposal, parse_instant, proposal_digest, records
from engine.release.records import PROPOSAL_DIGEST_FIELDS
from tests.engine.release.support import (
    OTHER,
    ReleaseWorld,
    approval_body,
    decision_body,
    proposal_body,
    result_body,
    task_body,
)
from tests.support.paths import REPO_ROOT

G4_PATH = "docs/design/G4_artifacts/P01_contract.json"
G4_SHA256 = "40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e"
LIMITS = {"max_attempts": 1}  # the kernel owns the closed G4 Limits body


@cache
def g4_defs():
    raw = (REPO_ROOT / G4_PATH).read_bytes()
    return load_pinned_views(raw, G4_SHA256, G4_PATH).plain["design_schema"]["$defs"]


DECODERS = {
    "RepairProposal": records.decode_proposal,
    "ApprovalEvidence": records.decode_approval,
    "ReleaseDecision": records.decode_decision,
    "AgentTask": records.decode_agent_task,
    "AgentResult": records.decode_agent_result,
}
ENUMS = {
    ("RepairProposal", "classification"): records.CLASSIFICATIONS,
    ("RepairProposal", "state"): records.PROPOSAL_STATES,
    ("ReleaseDecision", "state"): records.DECISION_STATES,
    ("ApprovalEvidence", "kind"): records.APPROVAL_KINDS,
    ("ApprovalEvidence", "status"): records.APPROVAL_STATUSES,
    ("AgentTask", "role"): records.AGENT_ROLES,
    ("AgentTask", "dispatch_state"): records.DISPATCH_STATES,
    ("AgentResult", "outcome"): records.AGENT_OUTCOMES,
}


def full_body(definition):
    proposal = ReleaseWorld().proposal_record
    return {
        "RepairProposal": proposal_body(),
        "ApprovalEvidence": approval_body("semantic", proposal),
        "ReleaseDecision": decision_body(proposal),
        "AgentTask": task_body(limits=LIMITS),
        "AgentResult": result_body(),
    }[definition]


def test_the_record_vocabularies_are_the_pinned_g4_enums():
    defs = g4_defs()
    for (definition, member), values in ENUMS.items():
        assert tuple(defs[definition]["properties"][member]["enum"]) == values, (definition, member)
    tools = defs["AgentTask"]["properties"]["allowed_tools"]["items"]["enum"]
    assert tuple(tools) == records.AGENT_TOOLS


@pytest.mark.parametrize("definition", list(DECODERS))
def test_each_decoder_requires_exactly_the_pinned_members(definition):
    """Removing a required member, or adding an undeclared one, is refused at that member."""
    schema = g4_defs()[definition]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    decode = DECODERS[definition]
    body = full_body(definition)
    assert set(body) == set(schema["required"])
    decode(body)
    for member in schema["required"]:
        with pytest.raises(RecordError) as refused:
            decode({k: v for k, v in body.items() if k != member})
        assert (refused.value.pointer, refused.value.code) == (f"/{member}", "required")
    with pytest.raises(RecordError, match="unexpected"):
        decode(body | {"undeclared": 1})


@pytest.mark.parametrize(
    ("definition", "changes"),
    [
        ("RepairProposal", {"failing_results_preserved": False}),
        ("RepairProposal", {"classification": "cosmetic"}),
        ("RepairProposal", {"artifact_digest": "A" * 64}),
        ("RepairProposal", {"state": "replayed", "replay_manifest_digest": None}),
        ("RepairProposal", {"state": "approved", "impact_complete": False}),
        ("RepairProposal", {"impact_complete": 1}),
        ("ApprovalEvidence", {"status": "pending"}),
        ("ApprovalEvidence", {"policy_epoch": -1}),
        ("ApprovalEvidence", {"signer_generation": True}),
        ("ApprovalEvidence", {"approved_at": "2026-12-28T12:00:00"}),
        ("ReleaseDecision", {"state": "approved", "actual_deployed_artifact_digest": OTHER}),
        ("ReleaseDecision", {"state": "deployed", "actual_deployed_artifact_digest": None}),
        ("ReleaseDecision", {"current_policy_epoch": 1.5}),
        ("ReleaseDecision", {"rollback_artifact_digest": "short"}),
        ("AgentResult", {"accepted_by": "someone"}),
        ("AgentResult", {"outcome": "accepted"}),
        ("AgentResult", {"support_locators": ["a", "a"]}),
        ("AgentTask", {"production_authority": True}),
        ("AgentTask", {"allowed_tools": ["read_supplied", "network"]}),
        ("AgentTask", {"limits": []}),
    ],
)
def test_the_decoders_refuse_what_g4_refuses(definition, changes):
    with pytest.raises(RecordError):
        DECODERS[definition](full_body(definition) | changes)


def test_the_proposal_digest_is_g4s_exact_serialization():
    proposal = decode_proposal(proposal_body())
    subject = {name: proposal_body()[name] for name in PROPOSAL_DIGEST_FIELDS}
    text = json.dumps(subject, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    assert proposal_digest(proposal) == hashlib.sha256(text.encode()).hexdigest()
    assert len(PROPOSAL_DIGEST_FIELDS) == 13 and "state" not in PROPOSAL_DIGEST_FIELDS


def test_the_proposal_digest_excludes_only_the_lifecycle_state():
    base = proposal_digest(decode_proposal(proposal_body()))
    assert proposal_digest(decode_proposal(proposal_body(state="released"))) == base
    for name, value in (("author_id", "x"), ("task_id", "t"), ("impact_complete", False),
                        ("semantic_evidence_ref", None), ("classification", "policy")):  # fmt: skip
        changed = proposal_body(**{name: value}, state="proposed")
        assert proposal_digest(decode_proposal(changed)) != base, name


def test_a_non_ascii_member_hashes_escaped():
    proposal = decode_proposal(proposal_body(author_id="é"))
    subject = proposal.digest_subject()
    raw = json.dumps(subject, sort_keys=True, separators=(",", ":")).encode()
    assert b"\\u00e9" in raw and proposal_digest(proposal) == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize(
    "text",
    ["2026-12-28T12:00:00", "2026-12-28", "2026-12-28 12:00:00Z", "28/12/2026", "", 5,
     "2026-12-28T12:00:00+0100", "2026-13-28T12:00:00Z"],
)  # fmt: skip
def test_a_naive_or_malformed_instant_is_refused(text):
    with pytest.raises(RecordError):
        parse_instant(text)


def test_instants_compare_as_instants_not_strings():
    early = parse_instant("2026-12-28T13:00:00+02:00")
    late = parse_instant("2026-12-28T12:00:00Z")
    assert early < late and "2026-12-28T13:00:00+02:00" > "2026-12-28T12:00:00Z"
