"""The mounted registration read refuses before any metadata lookup or protected serialization when
the current grant, witness, policy epoch, policy facts or evidence are absent, malformed or not
the exact declared type, keeps its refusal classification order (absent before unavailable), and
uses the unavailable problem for a dependency failure while a programming error stays diagnostic.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from engine.workbench.registration import Evidence, GrantScope
from tests.engine.workbench.support import T0, ControlWitness, TextSubclass


@pytest.mark.parametrize(
    ("field", "value", "status"),
    [
        ("realm", "other", 404),
        ("tenant_id", "other", 404),
        ("principal_id", "other", 404),
        ("principal_scope_ref", "other", 404),
        ("purpose", "other", 404),
        ("operations", frozenset(), 403),
        ("permissions", frozenset({"engine.operations.lookup"}), 403),
        ("policy_epoch", "", 503),
        ("policy_permits", False, 503),
        ("retention_permits", False, 503),
        ("lineage_complete", False, 503),
        ("expires_at", T0, 404),
    ],
)
def test_refusal_precedes_even_metadata_lookup(registration_reader, field, value, status):
    p, get = registration_reader
    p.scope = replace(p.scope, **{field: value})
    reply = get()
    assert reply.status_code == status and p.visits == []
    body = reply.json()
    assert "items" not in body and "ARCH-C01" not in str(body) and "next_cursor" not in body
    assert body["next_operation_ids"] == []


@pytest.mark.parametrize(
    ("missing", "changed", "value", "status"),
    [
        ("operations", "realm", "different", 503),
        ("permissions", "realm", "different", 503),
        ("expires_at", "realm", "different", 503),
        ("tenant_id", "realm", "different", 404),
        ("purpose", "expires_at", T0, 404),
        ("principal_scope_ref", "policy_epoch", None, 503),
        ("policy_permits", "realm", "different", 404),
    ],
)
def test_mixed_grant_evidence_preserves_classification_order(
    registration_reader, missing, changed, value, status
):
    p, get = registration_reader
    p.scope = replace(p.scope, **{changed: value})
    object.__delattr__(p.scope, missing)
    reply = get()
    assert (reply.status_code, reply.json()["code"]) == (
        status,
        "absent" if status == 404 else "current_authority_unknown",
    )
    assert not p.visits and b'"items"' not in reply.content


def test_unknown_epoch_cannot_disclose_an_inaccessible_subject(registration_reader, monkeypatch):
    provider, get = registration_reader
    provider.scope = replace(provider.scope, realm="elsewhere", policy_epoch=None)
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    response = get()
    assert response.status_code == 404 and response.json()["code"] == "absent"


def test_no_provider_no_control_and_release_recheck(registration_reader, workbench_mount):
    p, get = registration_reader
    workbench_mount.provider = None
    assert get().status_code == 503
    workbench_mount.provider = p
    workbench_mount.identity.control = ControlWitness(False)
    assert get().status_code == 503 and not p.visits
    workbench_mount.identity.control = ControlWitness()
    p.second = replace(p.scope, policy_epoch="changed")
    reply = get()
    assert p.visits and reply.status_code == 503 and b"ARCH-C01" not in reply.content


def test_typed_metadata_release_rejects_malformed_proof_and_lost_visibility(registration_reader):
    p, get = registration_reader
    original = p.scope
    for change in (
        {"permissions": "engine.operations.read"},
        {"operations": ["arch_c01_4"]},
        {"policy_permits": "denied"},
        {"lineage_complete": 1},
        {"retention_permits": "unknown"},
    ):
        p.scope = replace(original, **change)
        assert get().status_code == 503
    p.scope = original
    p.proof = replace(p.proof, quality_demonstrated="private-sentinel")
    refused = get()
    assert refused.status_code == 503 and b"private-sentinel" not in refused.content
    p.proof = None
    p.visible_capabilities = lambda _: "ARCH-C01"
    assert get().status_code == 503
    visibility = iter([frozenset({"ARCH-C01"}), frozenset()])
    p.visible_capabilities = lambda _: next(visibility)
    refused = get()
    assert refused.status_code == 503 and b"ARCH-C01" not in refused.content


@pytest.mark.parametrize("value", [None, True, 17, {}, TextSubclass("epoch"), "x" * 257])
def test_malformed_epoch_refuses_before_metadata_lookup(registration_reader, monkeypatch, value):
    provider, get = registration_reader
    provider.scope = replace(provider.scope, policy_epoch=value)
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    reply = get()
    assert reply.status_code == 503
    assert b'"items"' not in reply.content


def test_missing_policy_epoch_is_unavailable_after_exact_binding(registration_reader, monkeypatch):
    provider, get = registration_reader
    provider.scope = replace(provider.scope, policy_epoch="😀" * 256)
    assert get().status_code == 200
    object.__delattr__(provider.scope, "policy_epoch")
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    response = get()
    assert response.status_code == 503 and response.json()["code"] == "current_authority_unknown"


@pytest.mark.parametrize(
    "field",
    [
        "principal_id",
        "tenant_id",
        "principal_scope_ref",
        "purpose",
        "realm",
        "operations",
        "permissions",
    ],
)
def test_grant_fact_types_are_checked_before_metadata_lookup(
    registration_reader, monkeypatch, field
):
    provider, get = registration_reader
    previous = getattr(provider.scope, field)
    bad = (
        frozenset(TextSubclass(v) for v in previous)
        if isinstance(previous, frozenset)
        else TextSubclass(previous)
    )
    provider.scope = replace(provider.scope, **{field: bad})
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("malformed grant reached lookup")
    )
    assert get().status_code in {403, 404, 503}


@pytest.mark.parametrize("field", tuple(GrantScope.__dataclass_fields__))
def test_absent_grant_member_fails_before_metadata_or_bytes(registration_reader, field):
    provider, get = registration_reader
    good = provider.scope
    assert get().status_code == 200
    provider.scope = replace(good)
    object.__delattr__(provider.scope, field)
    provider.visits.clear()
    reply = get()
    assert (reply.status_code, reply.json()["code"]) == (503, "current_authority_unknown")
    assert reply.json()["status"] == 503 and not provider.visits
    assert "no-store" in reply.headers["Cache-Control"] and b'"items"' not in reply.content


@pytest.mark.parametrize("field", ["policy_permits", "lineage_complete", "retention_permits"])
@pytest.mark.parametrize(
    "boundary", ["initial", "other_realm", "buffered", "first_chunk", "later_chunk"]
)
def test_missing_policy_fact_refuses_before_lookup_or_release(
    registration_reader, monkeypatch, field, boundary
):
    from engine.workbench import registration as production

    provider, get = registration_reader
    if boundary == "other_realm":
        provider.scope = replace(provider.scope, realm="unrelated")

    def lose_fact():
        object.__delattr__(provider.scope, field)
        monkeypatch.setattr(
            provider, "visible_capabilities", lambda *_: pytest.fail("lookup reached")
        )

    if boundary in ("first_chunk", "later_chunk"):
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        chunks = iter(get().streaming_content)
        if boundary == "later_chunk":
            assert len(next(chunks)) == 64
        lose_fact()
        assert next(chunks, None) is None
        return
    if boundary == "buffered":
        response = production.RegistrationRead.release

        def before_response(read):
            lose_fact()
            return response(read)

        monkeypatch.setattr(production.RegistrationRead, "release", before_response)
    else:
        lose_fact()
    refused = get()
    expected = (404, "absent") if boundary == "other_realm" else (503, "current_authority_unknown")
    assert (refused.status_code, refused.json()["code"]) == expected
    assert (
        refused.headers["Content-Type"] == "application/problem+json"
        and "items" not in refused.json()
    )


@pytest.mark.parametrize(
    "field",
    [
        "control",
        "expiry_type",
        "expiry_zone",
        "visibility",
        "late_visibility",
        "scope_type",
        "epoch_scalar",
        "empty_permission",
    ],
)
def test_malformed_current_proof_is_unavailable_before_protected_serialization(
    registration_reader, workbench_mount, monkeypatch, field
):
    from engine.workbench import registration as production

    provider, get = registration_reader
    if field == "control":
        workbench_mount.identity.control = ControlWitness(1)
    elif field.startswith("expiry"):
        provider.scope = replace(
            provider.scope,
            expires_at=("tomorrow" if field == "expiry_type" else T0.replace(tzinfo=None)),
        )
    elif field == "scope_type":

        class DerivedScope(GrantScope):
            pass

        from dataclasses import fields

        provider.scope = DerivedScope(
            **{f.name: getattr(provider.scope, f.name) for f in fields(GrantScope)}
        )
    elif field == "epoch_scalar":
        provider.scope = replace(provider.scope, policy_epoch=chr(0xD800))
    elif field == "empty_permission":
        provider.scope = replace(provider.scope, permissions=provider.scope.permissions | {""})
    else:
        good = frozenset({"ARCH-C01"})
        bad = frozenset({TextSubclass("ARCH-C01")})
        provider.visible_capabilities = lambda _: (
            bad if field == "visibility" or provider.calls > 1 else good
        )

    if field == "visibility":

        def no_row_lookup(*_):
            pytest.fail("malformed visibility reached row lookup")

        monkeypatch.setattr(provider, "subject", no_row_lookup)
    dumps = production.json.dumps

    def before_bytes(value, *args, **kwargs):
        if isinstance(value, dict) and "items" in value and "policy_epoch" in value:
            pytest.fail("malformed proof reached protected serialization")
        return dumps(value, *args, **kwargs)

    monkeypatch.setattr(production.json, "dumps", before_bytes)
    response = get()
    assert response.status_code in {404, 503} and b'"items"' not in response.content


@pytest.mark.parametrize("field", tuple(Evidence.__dataclass_fields__))
def test_supplied_incomplete_maturity_refuses_whole_result(registration_reader, field):
    p, get = registration_reader
    assert get().status_code == 200
    object.__delattr__(p.proof, field)
    reply = get()
    assert reply.status_code == 503 and reply.json()["code"] == "current_authority_unknown"
    assert b"ARCH-C01" not in reply.content


@pytest.mark.parametrize(
    "method", ["available", "current", "visible_capabilities", "subject", "evidence"]
)
@pytest.mark.parametrize("error", [TimeoutError, ConnectionError])
def test_dependency_failure_uses_the_unavailable_problem(
    registration_reader, workbench_mount, workbench_client, monkeypatch, method, error
):
    provider, get = registration_reader
    assert get().status_code == 200
    with monkeypatch.context() as unavailable:
        unavailable.setattr(provider, "current", lambda *_: None)
        absent = get().json()
    assert (absent["status"], absent["code"]) == (503, "current_authority_unknown")

    def offline(*_):
        raise error("fixture dependency unavailable")

    target = workbench_mount.identity.control if method == "available" else provider
    monkeypatch.setattr(target, method, offline)
    workbench_client.raise_request_exception = False
    response = get()
    assert response.status_code == 503
    assert response.headers["Content-Type"] == "application/problem+json"
    assert "no-store" in response.headers["Cache-Control"]
    problem = response.json()
    assert problem.pop("request_id").startswith("req_")
    assert absent.pop("request_id").startswith("req_")
    assert problem == absent


def test_provider_programming_error_remains_diagnostic(registration_reader, monkeypatch):
    provider, get = registration_reader

    def broken(*_):
        raise TypeError("fixture provider implementation error")

    monkeypatch.setattr(provider, "current", broken)
    with pytest.raises(TypeError, match="fixture provider implementation error"):
        get()
