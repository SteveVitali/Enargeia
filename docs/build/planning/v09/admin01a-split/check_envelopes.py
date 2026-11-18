"""Independent fixed-identity adverse controls on the planning interface, never engine data."""

import copy
import json
from functools import partial
from unittest.mock import patch

import registry_inputs as registry
from check_repair import reject


def run():
    actual = registry.registry_view()
    registry.verify_registry(actual)
    registry.verify_adapter(registry.read_adapter())
    ids = [op["operation_id"] for op in registry.expand_table(actual["operation_table"])]
    staged = registry.stages
    source = staged("E201-openapi")
    binary = next(
        key
        for key, row in registry.operation_rows(source[0]).items()
        if any(
            media["schema"] == {"type": "string", "format": "binary"}
            for response in row["operation"]["responses"].values()
            for media in response.get("content", {}).values()
        )
    )
    cases = [
        (
            0,
            "e201_authoring_create",
            "/x-kind-permissions/StudyProtocolV1",
            "engine.artifact.author",
        ),
        (
            2,
            "e201_authoring_read",
            "/x-kind-permissions/KnowledgeDefinition",
            "engine.artifact.read",
        ),
        (0, "e201_ops_2", "/x-effect-contract/current_checks", "lookup permission alone"),
        (
            2,
            "e201_precondition_read",
            "/x-effect-contract/current_checks",
            "ignore the selected original scope",
        ),
        (1, "e201_precondition_read", "/x-read-only", False),
        (
            2,
            "e201_artifact_content",
            "/x-current-projection",
            "ignore current policy between chunks",
        ),
        (0, "sem_c07_4", "/x-study-protocol-binding", "different nonempty protocol"),
        (1, "sem_c07_4", "/x-milestone-binding", "different nonempty milestone"),
        (2, "sem_c07_4", "/x-mandatory-handler-guards/0", "different nonempty guard"),
        (
            2,
            "sem_c07_4",
            "/responses/202/content/application~1json/schema/$ref",
            "urn:wrong:receipt",
        ),
        (2, "sem_c07_4", "/x-result-schema/$ref", "urn:wrong:eventual"),
        (1, binary, "/responses/200/content", {"application/json": {"schema": {"type": "string"}}}),
        (0, "arch_c01_4", "/security/0", {"ownerSession": []}),
        (
            2,
            "e201_ops_2",
            "/requestBody/content/application~1json/schema/$ref",
            "urn:wrong:request",
        ),
    ]
    for index, key, pointer, value in cases:
        copies = list(source)
        copies[index] = copy.deepcopy(source[index])
        operation = registry.operation_rows(copies[index])[key]["operation"]
        parent, field = registry.parent(operation, pointer)
        assert parent[field] != value
        parent[field] = value
        assert operation["operationId"] == key
        with patch.object(
            registry,
            "stages",
            lambda name, copies=copies: copies if name == "E201-openapi" else staged(name),
        ):
            changed = registry.http_envelopes(ids)
            assert registry.raw(changed) != registry.raw(actual["http_envelopes"])
            reject(pointer, partial(registry.verify_http, changed, ids))
            reject(pointer, registry.consumer_bindings)
            if (key, pointer) in {
                ("e201_authoring_read", "/x-kind-permissions/KnowledgeDefinition"),
                ("e201_artifact_content", "/x-current-projection"),
                ("sem_c07_4", "/x-study-protocol-binding"),
                ("sem_c07_4", "/x-milestone-binding"),
            }:
                candidate = registry.registry_view()
                assert registry.raw(candidate) != registry.raw(actual)
                reject(
                    "complete registry with substituted source object",
                    partial(registry.verify_registry, candidate),
                )
                reject("semantic selection with substituted object", registry.semantic_registration)
                # These four edits do not alter the independent typed capability GET.
                registry.verify_adapter(registry.read_adapter())
        print(registry.STAGES[index], key, pointer)
    # A new opaque extension must be carried even when no interpreter recognizes its name.
    copies = list(source)
    copies[2] = copy.deepcopy(source[2])
    registry.operation_rows(copies[2])[ids[-1]]["operation"]["x-opaque-test"] = {
        "order": [False, None, 0]
    }
    with patch.object(
        registry,
        "stages",
        lambda name, copies=copies: copies if name == "E201-openapi" else staged(name),
    ):
        changed = registry.http_envelopes(ids)
        reject("unknown extension omitted", partial(registry.verify_http, changed, ids))
    for stage in ("O207", "O208"):
        view = json.loads(registry.raw(actual))
        bindings = view["milestone_guard_stages"][stage]
        key = next(k for k, v in bindings.items() if v)
        bindings[key][0] = "different existing binding"
        reject(stage, partial(registry.verify_registry, view))
    schema = copy.deepcopy(registry.read_adapter())
    schema["definitions"]["Problem"]["required"] = []
    reject("typed Problem body substitution", lambda: registry.verify_adapter(schema))
    # Mutate the delivered factored packet itself, keeping source documents intact.
    semantic = registry.consumer_bindings()
    controls = [
        ("kind-closure", lambda q: q["effective_contract_kind_permissions"].clear()),
        ("typed reader", lambda q: q["typed_bootstrap"]["operation"]["responses"].pop("200")),
        ("wire-method join", lambda q: q["stages"][0]["interpreted_examples"]["ids"].reverse()),
        (
            "original protocol join",
            lambda q: q["stages"][0]["protocol_by_operation"]["ids"].reverse(),
        ),
        (
            "nonempty applied era",
            lambda q: q["stages"][1]["protocol_by_operation"]["edits_by_id"].pop("sem_c07_4"),
        ),
    ]
    for label, edit in controls:
        copy_of_packet = copy.deepcopy(semantic)
        edit(copy_of_packet)
        reject(label, partial(registry.verify_consumer_bindings, copy_of_packet))
    print(
        f"{len(cases) + 4 + len(controls)} full-envelope, capability-era, typed-schema "
        "and decoded consumer substitutions rejected."
    )


if __name__ == "__main__":
    run()
