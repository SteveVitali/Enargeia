"""Independent comparison against the three frozen source stages and their owner index."""

import importlib.util
import json

import pytest

from tests.support.paths import REPO_ROOT

# The frozen planning oracle: its own reading of the three source stages and the owner index.
REGISTRY_INPUTS = REPO_ROOT / "docs/build/planning/v09/admin01a-split/registry_inputs.py"


@pytest.fixture(scope="module")
def original():
    """The oracle module, loaded from its file without changing ``sys.path`` or ``sys.modules``."""
    spec = importlib.util.spec_from_file_location("registry_inputs", REGISTRY_INPUTS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("index,stage", list(enumerate(("original", "O207", "O208"))))
def test_all_associations_and_versions(original, index, stage):
    from engine.workbench.capability_catalog import catalog

    actual = catalog(stage)
    expected = original.stages("E201-capabilities")[index]
    owners = json.loads((REPO_ROOT / "docs/build/planning/v09/operation-owners.json").read_bytes())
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
    from engine.workbench.capability_catalog import catalog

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
    from engine.workbench.capability_catalog import catalog

    c = catalog()
    for alias, target in original.stages("E201-capabilities")[-1]["operation_aliases"].items():
        assert c.alias(alias) is c.operation(target)
        assert alias not in c.operation_ids
    with pytest.raises(KeyError):
        c.alias("future-operation")


def test_association_refuses_mismatched_order_owner_permission_and_duplicate(original):
    import copy

    from engine.workbench.capability_catalog import _bindings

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
    from engine.workbench.capability_catalog import _replace
    from engine.workbench.documents import pinned_document

    path = tmp_path / "declared.json"
    path.write_bytes(b'{"x":true}')
    with pytest.raises(ValueError, match="sha256"):
        pinned_document(path, "0" * 64)
    doc = {"a/b": [{"~": True}]}
    with pytest.raises(ValueError, match="before-image"):
        _replace(doc, "/a~1b/0/~0", True, 1, False)
    with pytest.raises(ValueError, match="before-image"):
        _replace(doc, "/a~1b/0/~0", False, True, False)
    _replace(doc, "/a~1b/0/~0", True, True, False)
    assert doc == {"a/b": [{"~": False}]}


def test_old_pinned_version_never_resolves_to_new_stage():
    from engine.workbench.capability_catalog import catalog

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

    from engine.workbench.capability_catalog import _bindings

    book = copy.deepcopy(original.stages("E201-capabilities")[-1])
    row = book["capabilities"][0]["operations"][0]
    row[key] = value
    with pytest.raises(ValueError, match=diagnostic):
        _bindings(book, original.stages("E201-openapi")[-1])


def test_each_overlay_requires_the_named_base_and_result_digest(original):
    import copy

    from engine.workbench.capability_catalog import _version

    overlay = copy.deepcopy(original.indexed("O207-owner-overlay")[0])
    change = next(e for e in overlay["changes"] if e["file"].endswith("/E201-openapi.json"))
    change["baseline_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source mismatch"):
        _version("E201-openapi", "O207", [overlay])
    with pytest.raises(ValueError, match="sha256"):
        _version("E201-openapi", "O208", [])


def test_missing_owner_entry_refuses_whole_denominator(original):
    import copy

    from engine.workbench.capability_catalog import _bindings

    book = copy.deepcopy(original.stages("E201-capabilities")[-1])
    for cap in book["capabilities"]:
        cap["operations"] = [o for o in cap["operations"] if o["operation_id"] != "arch_c01_4"]
        cap["operation_ids"] = [o["operation_id"] for o in cap["operations"]]
    with pytest.raises(ValueError, match="denominator"):
        _bindings(book, original.stages("E201-openapi")[-1])


def test_account_registry_refuses_same_id_substituted_scheme(monkeypatch):
    import copy

    from engine.workbench import account_operations

    source = account_operations._source

    def drifted(name):
        doc = copy.deepcopy(source(name))
        if name == "account.openapi.json":
            doc["paths"]["/console/platform/v0.1/account/login"]["post"]["security"] = []
        return doc

    monkeypatch.setattr(account_operations, "_source", drifted)
    account_operations.account_operations.cache_clear()
    try:
        with pytest.raises(ValueError, match="account wire binding"):
            account_operations.account_operations()
    finally:
        account_operations.account_operations.cache_clear()


@pytest.mark.parametrize("stage", ["original", "O207", "O208"])
def test_study_enforcement_matches_the_exact_selected_contract(stage):
    from engine.workbench.capability_catalog import catalog

    design = REPO_ROOT / "docs/design/engine-phase2"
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


def test_account_operations_are_the_rows_the_reviewed_slices_selected():
    """Selecting by ``operation_id`` yields exactly the rows the reviewed positional slices took
    (``account-operations.json`` operations[:7], ``browser-permission-bindings.json``
    operations[18:25]), in the same order. The slices are a deliberate independent oracle of the
    reviewed selection (finding APP-16)."""
    from engine.workbench import account_operations

    rows = account_operations._source("account-operations.json")["operations"]
    bindings = account_operations._source("browser-permission-bindings.json")["operations"]
    assert account_operations._selected(rows) == rows[:7]
    assert account_operations._selected(bindings) == bindings[18:25]
    assert list(account_operations.account_operations()) == [r["operation_id"] for r in rows[:7]]


@pytest.mark.parametrize("change", ["missing", "repeated"])
def test_account_operation_selection_refuses_a_missing_or_repeated_row(change):
    """Each form operation must occur exactly once in a pinned document."""
    from engine.workbench import account_operations

    rows = account_operations._source("account-operations.json")["operations"][:7]
    changed = rows[1:] if change == "missing" else [*rows, rows[0]]
    with pytest.raises(ValueError, match="account operation rows differ"):
        account_operations._selected(changed)
