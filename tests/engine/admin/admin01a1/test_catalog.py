"""Independent comparison against the three frozen source stages and their owner index."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="module")
def original():
    sys.path.insert(0, str(ROOT / "docs/build/planning/v09/admin01a-split"))
    try:
        import registry_inputs

        yield registry_inputs
    finally:
        sys.path.remove(str(ROOT / "docs/build/planning/v09/admin01a-split"))


@pytest.mark.parametrize("index,stage", list(enumerate(("original", "O207", "O208"))))
def test_all_associations_and_versions(original, index, stage):
    from engine.admin.admin01a1.catalog import catalog

    actual = catalog(stage)
    expected = original.stages("E201-capabilities")[index]
    owners = json.loads((ROOT / "docs/build/planning/v09/operation-owners.json").read_bytes())
    http = original.original_http_oracle()[index]
    assert original.raw(actual.manifest()) == original.raw(expected)
    assert original.raw(actual.http_metadata()) == http[0]
    assert actual.source_identities() == original.header()
    for descriptor in expected["capabilities"]:
        for binding in descriptor["operations"]:
            key = binding["operation_id"]
            op = actual.operation(key)
            assert op.handler == owners[key]
            assert original.raw(op.binding()) == original.raw(binding)
            assert original.raw(op.http()) == http[1][key]
    assert set(actual.operation_ids) == set(owners) == set(http[1])
    assert actual.guard_definitions() == {
        name: original.indexed(name + "-owner-overlay")[0]["handler_guards"]
        for name in ("O207", "O208")[:index]
    }
    assert (
        actual.kind_permissions()
        == original.stages("E201-contracts")[index]["x-authoring-kind-permissions"]
    )


def test_bootstrap_complete_and_copies_private(original):
    from engine.admin.admin01a1.catalog import catalog

    current = catalog()
    assert current.bootstrap() == original.read_adapter()
    current.manifest()["capabilities"].clear()
    first = current.operation("arch_c01_4").http()
    first["operation"].clear()
    assert current.bootstrap()["operation"]["operationId"] == "arch_c01_4"
    assert current.manifest()["capabilities"]
    assert current.operation("arch_c01_4").http() != first
    with pytest.raises(ValueError):
        catalog("latest")


def test_alias_is_same_handler_and_never_an_extra_operation(original):
    from engine.admin.admin01a1.catalog import catalog

    c = catalog()
    for alias, target in original.stages("E201-capabilities")[-1]["operation_aliases"].items():
        assert c.alias(alias) is c.operation(target)
        assert alias not in c.operation_ids
    with pytest.raises(KeyError):
        c.alias("future-operation")


def test_association_refuses_mismatched_order_owner_permission_and_duplicate(original):
    import copy

    from engine.admin.admin01a1.catalog import _bindings

    api = original.stages("E201-openapi")[-1]
    source = original.stages("E201-capabilities")[-1]
    for field in ("operation_id", "permission", "effect_owner"):
        book = copy.deepcopy(source)
        cap = book["capabilities"][0]
        cap["operations"][0][field] = "different"
        if field == "operation_id":
            cap["operation_ids"][0] = "different"
        with pytest.raises(ValueError, match="association"):
            _bindings(book, api)
    book = copy.deepcopy(source)
    book["capabilities"][0]["operation_ids"].reverse()
    with pytest.raises(ValueError, match="ordered"):
        _bindings(book, api)
    book = copy.deepcopy(source)
    cap = book["capabilities"][-1]
    common = copy.deepcopy(book["capabilities"][0]["operations"][0])
    common["response_schema"] = {"type": "null"}
    cap["operations"].append(common)
    cap["operation_ids"].append(common["operation_id"])
    with pytest.raises(ValueError, match="inconsistent"):
        _bindings(book, api)


def test_source_pin_and_typed_overlay_before_images(tmp_path):
    from engine.admin.admin01a1.catalog import _document, _replace

    path = tmp_path / "declared.json"
    path.write_bytes(b'{"x":true}')
    with pytest.raises(ValueError, match="sha256"):
        _document(path, "0" * 64)
    doc = {"a/b": [{"~": True}]}
    with pytest.raises(ValueError, match="before-image"):
        _replace(doc, "/a~1b/0/~0", True, 1, False)
    with pytest.raises(ValueError, match="before-image"):
        _replace(doc, "/a~1b/0/~0", False, True, False)
    _replace(doc, "/a~1b/0/~0", True, True, False)
    assert doc == {"a/b": [{"~": False}]}


def test_old_pinned_version_never_resolves_to_new_stage():
    from engine.admin.admin01a1.catalog import catalog

    old = catalog("original")
    assert catalog("original", expected_version=old.version).version == old.version
    with pytest.raises(ValueError, match="version unavailable"):
        catalog(expected_version=old.version)


@pytest.mark.parametrize(
    ("key", "value", "diagnostic"),
    [
        ("request_schema", {"$ref": "elsewhere"}, "schema"),
        ("response_schema", {"type": "boolean"}, "schema"),
        ("milestone_guards", ["different"], "guard"),
    ],
)
def test_binding_requires_source_request_result_and_secondary_guard(
    original, key, value, diagnostic
):
    import copy

    from engine.admin.admin01a1.catalog import _bindings

    book = copy.deepcopy(original.stages("E201-capabilities")[-1])
    row = book["capabilities"][0]["operations"][0]
    row[key] = value
    with pytest.raises(ValueError, match=diagnostic):
        _bindings(book, original.stages("E201-openapi")[-1])


def test_each_overlay_requires_the_named_base_and_result_digest(original):
    import copy

    from engine.admin.admin01a1.catalog import _version

    overlay = copy.deepcopy(original.indexed("O207-owner-overlay")[0])
    change = next(e for e in overlay["changes"] if e["file"].endswith("/E201-openapi.json"))
    change["baseline_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source mismatch"):
        _version("E201-openapi", "O207", [overlay])
    with pytest.raises(ValueError, match="sha256"):
        _version("E201-openapi", "O208", [])


def test_missing_owner_entry_refuses_whole_denominator(original):
    import copy

    from engine.admin.admin01a1.catalog import _bindings

    book = copy.deepcopy(original.stages("E201-capabilities")[-1])
    for cap in book["capabilities"]:
        cap["operations"] = [o for o in cap["operations"] if o["operation_id"] != "arch_c01_4"]
        cap["operation_ids"] = [o["operation_id"] for o in cap["operations"]]
    with pytest.raises(ValueError, match="denominator"):
        _bindings(book, original.stages("E201-openapi")[-1])


def test_account_registry_refuses_same_id_substituted_scheme(monkeypatch):
    import copy

    from engine.admin.admin01a1 import account_contract

    source = account_contract._source

    def drifted(name):
        doc = copy.deepcopy(source(name))
        if name == "account.openapi.json":
            doc["paths"]["/console/platform/v0.1/account/login"]["post"]["security"] = []
        return doc

    monkeypatch.setattr(account_contract, "_source", drifted)
    account_contract.account_operations.cache_clear()
    try:
        with pytest.raises(ValueError, match="account wire binding"):
            account_contract.account_operations()
    finally:
        account_contract.account_operations.cache_clear()


@pytest.mark.parametrize("stage", ["original", "O207", "O208"])
def test_study_enforcement_matches_the_exact_selected_contract(stage):
    from engine.admin.admin01a1.catalog import catalog

    design = ROOT / "docs/design/engine-phase2"
    raw = json.loads((design / "E201-contracts.json").read_bytes())
    expected = raw["x-study-enforcement"]
    for name in ("O207", "O208")[: ("original", "O207", "O208").index(stage)]:
        for change in json.loads((design / f"{name}-owner-overlay.json").read_bytes())["changes"]:
            if change["file"].endswith("/E201-contracts.json") and change["selector"].startswith(
                "/x-study-enforcement/"
            ):
                slot = int(change["selector"].split("/")[-1])
                assert expected[slot] == change["old_value"]
                expected[slot] = change["new_value"]
    selected = catalog(stage)
    actual = selected.study_enforcement()
    assert json.dumps(actual, ensure_ascii=False) == json.dumps(expected, ensure_ascii=False)
    for guard in actual:
        for key in guard["operations"]:
            assert (
                guard["id"]
                in selected.operation(key).http()["operation"]["x-mandatory-handler-guards"]
            )
    actual.clear()
    assert selected.study_enforcement() == expected
