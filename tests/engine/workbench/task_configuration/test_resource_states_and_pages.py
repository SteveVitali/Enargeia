"""SEM-C06 reads over direct HTTP: the ``ResourceState`` availability of expired, disabled,
unpermitted and partial records (ADR-183 §7), a model view of its own version's receipts, the
byte-bounded model page and its truncations, the model read's query refusal, an author-reported
revision never yet observed, and exact decimals over the transport (ADR-183 §§8-10)."""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import owner_digest
from engine.task_configuration import PROGRAM_KIND, RecordState
from engine.task_configuration.documents import scoped_id
from engine.workbench.resources import wire_time
from engine.workbench.task_configuration import owner as owner_module
from tests.engine.workbench.support import T0
from tests.engine.workbench.task_configuration.support import (
    MODELS,
    POLICIES,
    POSTS,
    PROGRAMS,
    TaskRouteWorld,
    artifact,
    command_target,
    context_body,
)
from tests.support.task_configuration import policy_body, program_body

BINARY = "0.1000000000000000055511151231257827021181583404541015625"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def state_of(world: TaskRouteWorld, program_id: str) -> RecordState:
    found = world.world.configurations.record(
        "synthetic", PROGRAM_KIND, program_id, tenant_id=world.tenant
    )
    assert found is not None
    return found


def receipt(world: TaskRouteWorld, program_id: str, number: int = 1, **changes: Any) -> Any:
    """A receipt of the program head observed now (never before its version)."""
    state = state_of(world, program_id)
    observed = wire_time(world.mount.now())
    return world.world.configurations.record_receipt(
        "synthetic",
        world.world.observation(
            state, observed_at=observed, provider_response_id=f"resp-{number}", **changes
        ),
        tenant_id=world.tenant,
        actor="executor",
        command_id=f"receipt-{program_id}-{number}",
        operation_id="sem_c06_4",
        now=world.mount.now(),
    )


def test_an_expired_policy_is_unavailable_and_a_blocked_one_partial(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    program = world.program()
    soon = wire_time(T0 + timedelta(minutes=5))
    expiring = world.created(
        "sem_c06_10", policy_body(world.world.budget(), [artifact(program)], expiry=soon)
    )
    paid = world.created(
        "sem_c06_10", policy_body(world.world.budget(cash_minor_units=5), [artifact(program)])
    )
    assert world.json(f"{POLICIES}/{expiring['id']}")["state"]["availability"] == "available"
    assert world.json(f"{POLICIES}/{paid['id']}")["state"]["availability"] == "partial"
    later = T0 + timedelta(minutes=10)
    world.mount.now = lambda: later
    state = world.json(f"{POLICIES}/{expiring['id']}")["state"]
    assert (state["availability"], state["omissions"]) == ("unavailable", ["policy_expired"])


def test_a_disabled_program_is_unavailable_and_unknown_authority_partial(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    program = world.program()
    receipt(world, program["id"], returned_model_id="synthetic-model-next")
    for path in (f"{PROGRAMS}/{program['id']}", f"{MODELS}/{program['id']}"):
        assert world.json(path)["state"]["availability"] == "unavailable"
    other = world.program()
    world.world.processor.unknown = True
    for path in (f"{PROGRAMS}/{other['id']}", f"{MODELS}/{other['id']}"):
        assert world.json(path)["state"]["availability"] == "partial"
    world.world.processor.unknown = False
    assert world.json(f"{PROGRAMS}/{other['id']}")["state"]["availability"] == "available"


def test_a_model_view_lists_only_its_own_versions_receipts(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    program = world.program()
    receipt(world, program["id"], 1, returned_model_id="synthetic-model")
    receipt(world, program["id"], 2, returned_model_id="synthetic-model-next")
    head = world.json(f"{PROGRAMS}/{program['id']}")
    body = head["document"] | {"model_id": "synthetic-model-next"}
    response, _, _, _ = world.command("sem_c06_16", body, program["id"])
    assert response.status_code == 202, response.content
    model = world.json(f"{MODELS}/{program['id']}")
    assert model["document"]["program"]["artifact"]["version"] == "2"
    assert model["document"]["observable_receipts"] == []
    assert "receipts_of_other_versions:2" in model["state"]["omissions"]
    assert model["state"]["availability"] == "partial"


def test_the_model_page_is_byte_bounded_and_names_truncations(
    task_routes: TaskRouteWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = task_routes
    crowded, quiet = world.program(), world.program()
    for number in range(1, 1003):
        receipt(world, crowded["id"], number)
    page = world.json(MODELS)
    assert page["completeness"] == "partial"
    assert page["omission_codes"] == [f"receipts_truncated:{crowded['id']}"]
    assert {i["program"]["artifact"]["id"] for i in page["items"]} == {crowded["id"], quiet["id"]}
    shown = [i for i in page["items"] if i["program"]["artifact"]["id"] == crowded["id"]]
    assert len(shown[0]["observable_receipts"]) == 1000
    monkeypatch.setattr(owner_module, "PAGE_BYTES", 2000)
    first = world.json(MODELS)
    assert len(first["items"]) == 1 and first["next_cursor"] is not None
    rest = world.json(f"{MODELS}?cursor={first['next_cursor']}")
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None


def test_a_model_read_refuses_a_query(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    program = world.program()
    assert world.get(f"{MODELS}/{program['id']}?limit=1").status_code == 400
    assert world.get(f"{MODELS}/{program['id']}").status_code == 200


def test_an_author_reported_revision_is_declared_until_observed(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    observed = wire_time(world.mount.now())
    program = world.program(
        provider_revision_state="reported",
        resolved_provider_version="r1",
        revision_observed_at=observed,
    )
    path = f"{MODELS}/{program['id']}"
    assert "provider_revision:declared_not_observed" in world.json(path)["state"]["omissions"]
    receipt(world, program["id"], reported_revision="r1")
    assert "provider_revision:declared_not_observed" not in world.json(path)["state"]["omissions"]


def test_an_exactly_binary_decimal_is_recorded_exactly(task_routes: TaskRouteWorld) -> None:
    world = task_routes
    prompt = world.prompt()
    ref = artifact(prompt)
    body = program_body(ref, generation={"temperature": 0, "max_output_tokens": 8, "seed": None})
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, "sem_c06_15", None))
    if_match = json.loads(pre.content)["admission_etag"]
    sent = json.dumps({"context": context_body(signed.tenant_id), "input": body})
    raw = sent.replace('"temperature": 0', f'"temperature": {BINARY}').encode()
    response = session.post(
        POSTS["sem_c06_15"], raw, HTTP_IDEMPOTENCY_KEY="exact-1", HTTP_IF_MATCH=if_match
    )
    assert response.status_code == 202, response.content
    target = _body(response)["target_ref"]
    stored = state_of(world, target["id"]).head.document()
    assert stored["generation"]["temperature"] == Decimal(BINARY)
    subject = stored | {"artifact": {k: v for k, v in stored["artifact"].items() if k != "digest"}}
    assert owner_digest("logical-artifact/1", subject).hex == target["digest"]
    served = world.json(f"{PROGRAMS}/{target['id']}")["document"]["generation"]
    assert served["temperature"] == 0.1 and Decimal(served["temperature"]) == Decimal(BINARY)


def test_a_decimal_with_no_equal_float_is_never_served_as_another(
    task_routes: TaskRouteWorld,
) -> None:
    world = task_routes
    prompt = world.prompt()
    seven = {"temperature": Decimal("0.7"), "max_output_tokens": 8, "seed": None}
    state = world.world.configurations.create(
        "synthetic", PROGRAM_KIND, program_body(artifact(prompt), generation=seven),
        tenant_id=world.tenant, actor="author", command_id="library-0.7", operation_id="fixture",
        now=world.mount.now(),
    )  # fmt: skip
    response = world.get(f"{PROGRAMS}/{state.record_id}")
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def _walk(world: TaskRouteWorld, path: str, query: str = "limit=1") -> tuple[list[str], list[str]]:
    """Every item ID and omission of ``path`` paged with ``query`` (each page 200)."""
    seen: list[str] = []
    omitted: list[str] = []
    cursor: str | None = None
    for _ in range(20):
        page = world.json(f"{path}?{query}" + (f"&cursor={cursor}" if cursor else ""))
        seen += [i["artifact"]["id"] if "artifact" in i else i["program"]["artifact"]["id"]
                 for i in page["items"]]  # fmt: skip
        omitted += page["omission_codes"]
        cursor = page["next_cursor"]
        if cursor is None:
            return seen, omitted
    raise AssertionError("paging never ended")


@pytest.mark.parametrize("path", [PROGRAMS, MODELS])
def test_a_record_with_an_unservable_decimal_is_withheld_from_list_pages(
    task_routes: TaskRouteWorld, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Re-review MINOR-C: a list page withholds the record and names it (``partial``) and pages
    on past it; its item read alone is 503 (ADR-184 §3)."""
    world = task_routes
    servable = [world.program()["id"] for _ in range(3)]
    prompt = world.prompt()
    seven = {"temperature": Decimal("0.7"), "max_output_tokens": 8, "seed": None}
    configurations = world.world.configurations
    for attempt in range(4096):  # the withheld record lies between two shown ones in list order:
        command_id = f"library-0.7-list-{attempt}"  # chosen by its derived id, never by chance
        if (
            min(servable)
            < scoped_id("model-program", "synthetic", world.tenant, command_id)
            < max(servable)
        ):
            break
    poisoned = configurations.create(
        "synthetic", PROGRAM_KIND, program_body(artifact(prompt), generation=seven),
        tenant_id=world.tenant, actor="author", command_id=command_id,
        operation_id="fixture", now=world.mount.now(),
    ).record_id  # fmt: skip
    assert min(servable) < poisoned < max(servable)
    named = f"exact_number_unservable:{poisoned}"
    whole = world.json(path)
    ids = [i["artifact"]["id"] if "artifact" in i else i["program"]["artifact"]["id"]
           for i in whole["items"]]  # fmt: skip
    assert sorted(ids) == sorted(servable) and whole["next_cursor"] is None
    assert (whole["completeness"], whole["omission_codes"]) == ("partial", [named])
    seen, omitted = _walk(world, path)
    assert seen == sorted(servable) and omitted == [named]
    # Pages stopped by size: a withheld record is named once, by the page that passed it.
    bound = owner_module.PAGE_BYTES
    monkeypatch.setattr(owner_module, "PAGE_BYTES", 1)
    assert _walk(world, path, "limit=50") == (sorted(servable), [named])
    monkeypatch.setattr(owner_module, "PAGE_BYTES", bound)
    only = world.json(f"{path}?filter_ref={poisoned}")
    assert (only["items"], only["omission_codes"]) == ([], [named])
    assert world.json(path, who="other")["omission_codes"] == []  # tenant-safe
    item = f"{PROGRAMS}/{poisoned}" if path == PROGRAMS else f"{MODELS}/{poisoned}"
    response = world.get(item)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")
