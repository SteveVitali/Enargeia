"""The command protocol's closed request shapes equal the pinned E201 definitions, its responses
carry exactly their declared members, and the ``http-command/1`` preimage vector reproduces."""

from __future__ import annotations

import pytest

from engine.codec import load_pinned_json, parse
from engine.workbench import catalog
from engine.workbench.commands import (
    CommandRefusal,
    PathParameter,
    command_fingerprint,
    command_preimage,
    decode_context,
    decode_lookup,
    decode_target,
)
from engine.workbench.commands.wire import PATH_PARAMETERS_MAX, REALMS, REASON_MAX
from tests.engine.workbench.commands.support import context_body, target
from tests.support.paths import DESIGN

# docs/design/engine-phase2/E201-journeys.json (original == effective, effective-index files/91).
JOURNEYS_SHA256 = "e17fa9eb33f8879fd72d03058d1444c23f74f98b3de81cbc93d5d5ec00dc9942"
DEFINITIONS = catalog().command_bootstrap()["definitions"]


def _vector():
    path = DESIGN / "engine-phase2/E201-journeys.json"
    # The exact codec value: the journeys file holds fractions no plain float reproduces.
    return load_pinned_json(path.read_bytes(), JOURNEYS_SHA256, path.name)[
        "http_fingerprint_vector"
    ]


def test_the_pinned_fingerprint_vector_reproduces_byte_for_byte():
    """The E201 executable preimage vector: exact preimage bytes and SHA-256."""
    vector = _vector()
    subject = vector["subject"]
    arguments = {
        **{k: subject[k] for k in ("principal_id", "tenant_id", "realm", "method")},
        "operation_id": subject["operation_id"],
        "path_parameters": [PathParameter(**p) for p in subject["path_parameters"]],
        "if_match": subject["if_match"],
        "input_body": subject["input_body"],
    }
    assert vector["profile"] == "http-command/1"
    assert command_preimage(**arguments).decode() == vector["preimage_utf8"]
    assert command_fingerprint(**arguments) == vector["sha256"]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"if_match": '"admit-other"'}, id="if-match"),
        pytest.param({"operation_id": "sem_c10_4"}, id="operation"),
        pytest.param({"path_parameters": [PathParameter("id", "activation-3")]}, id="path"),
        pytest.param({"input_body": parse(b'{"context":{}}')}, id="body"),
        pytest.param({"principal_id": "other"}, id="principal"),
    ],
)
def test_every_bound_field_changes_the_fingerprint(change):
    """Changing the path, body, If-Match, operation or principal never collides."""
    subject = _vector()["subject"]
    base = {
        **{k: subject[k] for k in ("principal_id", "tenant_id", "realm", "method")},
        "operation_id": subject["operation_id"],
        "path_parameters": [PathParameter(**p) for p in subject["path_parameters"]],
        "if_match": subject["if_match"],
        "input_body": subject["input_body"],
    }
    assert command_fingerprint(**base) != command_fingerprint(**{**base, **change})


@pytest.mark.parametrize(
    "name", ["CommandTarget", "LookupInput", "CommandContext", "Guard", "Scope", "VersionedRef"]
)
def test_decoded_shapes_require_exactly_the_declared_members(name):
    """Each closed request shape requires every declared member and nothing else, as pinned."""
    definition = DEFINITIONS[name]
    assert definition["additionalProperties"] is False
    assert set(definition["required"]) == set(definition["properties"])


def test_declared_bounds_and_enums_are_the_decoder_bounds():
    """The decoder's realm enum, reason and path-parameter bounds are the pinned ones."""
    target_def = DEFINITIONS["CommandTarget"]["properties"]
    assert tuple(target_def["realm"]["enum"]) == REALMS
    assert target_def["path_parameters"]["maxItems"] == PATH_PARAMETERS_MAX
    assert DEFINITIONS["CommandContext"]["properties"]["reason"]["maxLength"] == REASON_MAX
    lookup = DEFINITIONS["LookupInput"]["properties"]
    assert lookup["request_fingerprint"]["pattern"] == "^[a-f0-9]{64}$"


@pytest.mark.parametrize(
    ("mutate", "pointer"),
    [
        pytest.param(lambda t: t.pop("purpose"), "/purpose", id="missing"),
        pytest.param(lambda t: t.update(extra=1), "/extra", id="unexpected"),
        pytest.param(lambda t: t.update(realm="synthetic-fixture"), "/realm", id="realm-enum"),
        pytest.param(lambda t: t.update(operation_id=""), "/operation_id", id="empty"),
        pytest.param(lambda t: t.update(purpose="x" * 257), "/purpose", id="too-long"),
        pytest.param(
            lambda t: t.update(path_parameters=[{"name": "id"}]),
            "/path_parameters/0/value",
            id="param",
        ),
    ],
)
def test_target_refusals_name_the_offending_member(mutate, pointer):
    """A malformed target is refused (400) with the RFC 6901 pointer of each bad member."""
    value = target("t")
    mutate(value)
    with pytest.raises(CommandRefusal) as refusal:
        decode_target(value)
    assert refusal.value.status == 400
    assert pointer in [error.pointer for error in refusal.value.field_errors]


def test_lookup_fingerprint_must_be_a_lowercase_digest():
    """The lookup fingerprint is exactly 64 lowercase hex characters."""
    query = {"target": target("t"), "idempotency_key": "k", "request_fingerprint": "A" * 64}
    with pytest.raises(CommandRefusal):
        decode_lookup(query)
    query["request_fingerprint"] = "a" * 64
    assert decode_lookup(query).request_fingerprint == "a" * 64


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(
            lambda c: c["guard"].update(expected_control_generation=-1), id="negative-generation"
        ),
        pytest.param(
            lambda c: c["guard"].update(expected_control_generation=True), id="bool-generation"
        ),
        pytest.param(lambda c: c["guard"].update(budget_root_id=""), id="empty-budget-root"),
        pytest.param(
            lambda c: c["evidence_refs"].append(
                {"schema_uri": "u", "kind": "k", "id": "i", "version": "1", "digest": "z"}
            ),
            id="bad-ref-digest",
        ),
        pytest.param(lambda c: c["guard"]["scope"].update(realm="local"), id="scope-realm"),
    ],
)
def test_context_refusals(mutate):
    """The CommandContext guard has no placeholder: every member is exactly typed."""
    value = context_body(tenant_id="t")
    mutate(value)
    with pytest.raises(CommandRefusal):
        decode_context(value, "")


def test_responses_carry_exactly_their_declared_members(command_world, signed_in):
    """The precondition, receipt and lookup responses have exactly the declared members."""
    from tests.engine.workbench.commands.support import authoring_body

    session, _world, _owner = command_world
    tenant = signed_in[1].tenant_id
    precondition = session.precondition(target(tenant)).json()
    assert set(precondition) == set(DEFINITIONS["CommandPrecondition"]["required"])
    receipt = session.author(authoring_body(tenant), "k", precondition["admission_etag"]).json()
    assert set(receipt) == set(DEFINITIONS["Operation"]["required"])
    query = {"target": target(tenant), "idempotency_key": "none", "request_fingerprint": "a" * 64}
    result = session.lookup(query).json()
    branch = next(
        b
        for b in DEFINITIONS["LookupResult"]["oneOf"]
        if b["properties"]["state"]["const"] == result["state"]
    )
    assert set(result) == set(branch["required"])
    problem = session.author(authoring_body(tenant), "k2", None).json()
    assert set(problem) == set(DEFINITIONS["Problem"]["required"])
