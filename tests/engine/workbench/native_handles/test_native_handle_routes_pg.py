"""The ARCH-C09 native handle read over the shared transport: the exact stored V2 handle with its
E201 state, the uniform absence of another tenant's or an unknown record, current refusals
(permission, platform scope, unknown grant, control) and the unverified-body refusal."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.native_handles import handle_digest
from engine.workbench.commands import CommandRefusal
from tests.engine.workbench.native_handles.support import NativeHandleRouteWorld
from tests.engine.workbench.support import T0
from tests.support.native_handle_routes import SOURCE_RECORDS, native_handle_grant
from tests.support.native_handles import native_trace

pytestmark = pytest.mark.pg

PERMIT = "source-record-permit-0007"


def problem(response: Any) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(response.content)
    return body


def test_the_read_serves_the_exact_stored_handle_and_its_state(
    native_handle_routes: NativeHandleRouteWorld,
) -> None:
    response = native_handle_routes.get(SOURCE_RECORDS + PERMIT)
    assert response.status_code == 200, response.content
    assert response["Cache-Control"] == "no-store, private"
    read = json.loads(response.content)
    assert set(read) == {"state", "document"}
    document, state = read["document"], read["state"]
    expected = native_trace()["validated_record_rows"][0]["body"]
    assert {**document, "created_at": expected["created_at"]} == expected
    assert state == {
        "ref": {"schema_uri": "urn:enargeia:phase2:D201:contracts:1",
                "kind": "SourceRecordHandleV2", "id": PERMIT},
        "etag": handle_digest(document),
        "lifecycle": "registered",
        "observed_at": state["observed_at"],
        "policy_epoch": "5",
        "availability": "available",
        "omissions": [],
        "actions": [],
        "links": [{"rel": "registration", "operation_id": "arch_c03_2", "resource_id": "G1"}],
    }  # fmt: skip


def test_another_tenant_and_an_unknown_record_are_the_same_absence(
    native_handle_routes: NativeHandleRouteWorld,
) -> None:
    other = native_handle_routes.get(SOURCE_RECORDS + PERMIT, "other")
    unknown = native_handle_routes.get(SOURCE_RECORDS + "no-such-record")
    assert other.status_code == unknown.status_code == 404
    assert problem(other) | {"request_id": ""} == problem(unknown) | {"request_id": ""}
    assert problem(other)["code"] == "absent"
    grant = native_handle_grant("principal", "t-other", "scope", T0)
    with pytest.raises(CommandRefusal) as caught:
        native_handle_routes.owner.read(grant, PERMIT, T0)
    assert (caught.value.status, caught.value.guard) == (404, "source_record_absent")


def test_current_refusals_precede_any_read(native_handle_routes: NativeHandleRouteWorld) -> None:
    provider = native_handle_routes.provider
    provider.removed = frozenset({"engine.knowledge.read"})
    assert native_handle_routes.get(SOURCE_RECORDS + PERMIT).status_code == 403
    provider.removed = frozenset()
    provider.platform = True  # the shared scope check refuses it, and so does the owner
    assert native_handle_routes.get(SOURCE_RECORDS + PERMIT).status_code in (403, 404)
    with pytest.raises(CommandRefusal) as caught:
        native_handle_routes.owner.read(native_handle_grant("p", None, "s", T0), PERMIT, T0)
    assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")
    provider.platform = False
    provider.unknown = True
    assert native_handle_routes.get(SOURCE_RECORDS + PERMIT).status_code == 503
    provider.unknown = False
    native_handle_routes.mount.native_handles = None
    unavailable = native_handle_routes.get(SOURCE_RECORDS + PERMIT)
    assert (unavailable.status_code, problem(unavailable)["code"]) == (
        503, "dependency_unavailable",
    )  # fmt: skip


def test_an_unverified_body_is_unavailable_never_served(
    native_handle_routes: NativeHandleRouteWorld,
) -> None:
    """A stored body that no longer hashes to its native-handle/1 digest is a 503, not a document
    (the installation owner rewrites the row here to stand for corruption)."""
    native_handle_routes.x(
        "UPDATE g2_contract.validated_record SET body = jsonb_set(body, '{namespace}', '\"x\"')"
        " WHERE object_id = %s",
        PERMIT,
    )
    response = native_handle_routes.get(SOURCE_RECORDS + PERMIT)
    assert (response.status_code, problem(response)["code"]) == (503, "dependency_unavailable")
    assert "document" not in problem(response)
    grant = native_handle_grant("principal", native_handle_routes.tenant, "scope", T0)
    with pytest.raises(CommandRefusal) as caught:
        native_handle_routes.owner.read(grant, PERMIT, T0)
    assert caught.value.guard == "handle_body_unverified"


def test_a_query_parameter_or_an_engine_key_is_refused(
    native_handle_routes: NativeHandleRouteWorld,
) -> None:
    assert native_handle_routes.get(SOURCE_RECORDS + PERMIT + "?cursor=x").status_code == 400
    keyed = native_handle_routes.get(SOURCE_RECORDS + PERMIT, HTTP_X_ENARGEIA_ENGINE_KEY="k")
    assert keyed.status_code == 400


def test_the_capability_read_names_the_read_installed_only_with_its_owner(
    native_handle_routes: NativeHandleRouteWorld,
) -> None:
    mount = native_handle_routes.mount
    assert mount.installed("e201_native_handle_read")
    assert mount.purpose_of("e201_native_handle_read") == "native handles"
    mount.native_handles = None
    assert not mount.installed("e201_native_handle_read")
