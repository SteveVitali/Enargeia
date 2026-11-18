"""Exact documentary worker inputs for the seven held tickets. Run in the repository root."""

import argparse
import json
from pathlib import Path

import current_inputs as current
import inputs
import registry_inputs as registry

HERE = Path(__file__).parent
SMALL = HERE / "smaller"
OVERLAY = SMALL / "ownership.json"
TICKETS = tuple("ADMIN01A" + str(i) for i in range(1, 8))
(PARENT,) = Path("docs/tickets").glob("115_ADMIN01A__*.md")
BASE = ("FUND01.2", "FUND02.1", "FUND02", "FUND03", "FUND04", "AMEND01")
# Semantic dependencies. The stack predecessor is also included in every ticket header.
PRIOR = ((), (1,), (), (1, 3), (1, 4), (1, 3, 4, 5), (1, 2, 3, 4, 5, 6))
PROSE = (
    "## 1. Decision and boundaries",
    "## 2. Architecture and technology choice",
    "## 5. Information architecture and precise interaction",
    "## 7. Shared design system and accessibility",
    "### 17.7 Acceptance and implementation ordering",
    "## HTML bootstrap and browser behavior",
)
PROSE_READS = (
    (1, 5),
    (1, 5),
    (0, 4),
    (0, 1, 2, 3, 4, 5),
    (1, 3, 5),
    (0, 1, 2, 4, 5),
    (0, 1, 2, 3, 4, 5),
)
NORM_READS = (
    (1, 4),
    (1,),
    tuple(range(11)),
    (1, 3, 5, 9, 10),
    (0, 1, 2, 3, 5, 6, 7, 8, 10),
    tuple(range(11)),
    tuple(range(11)),
)
H6 = Path("docs/design/H6_design-system-accessibility-and-prototypes.md")
H6_HEADINGS = (
    "2. Deliberate visual language and reusable components",
    "4. Accessibility acceptance and honest observed results",
    "5. Performance, security boundaries and build placement",
)
H6_READS = ((), (), (), (0, 1, 2), (2,), (), (0, 1, 2))
SEC = "engine/foundation/fund03/"
SEC_TEST = "tests/engine/foundation/fund03/"


def prior(n):
    return [TICKETS[i - 1] for i in sorted(set(PRIOR[n - 1]) | ({n - 1} if n > 1 else set()))]


def contract(n):
    (file,) = SMALL.glob(f"115?_{TICKETS[n - 1]}__*.md")
    return file


def ownership():
    overlay = inputs.read(OVERLAY)
    src = inputs.read(inputs.PACKET / "requirements-owner.json")["roots"]
    rows = overlay["requirements"]
    if set(rows) != {row["id"] for row in src} or overlay["handler_owner_changes"]:
        raise ValueError("original requirement IDs or handlers differ")
    for key, row in rows.items():
        contributors = row["contributors"]
        if (
            row["owner"] not in TICKETS
            or row["owner"] in contributors
            or not contributors
            or set(contributors) - set(TICKETS)
            or not all(contributors.values())
        ):
            raise ValueError(f"invalid ownership for {key}")
    return rows


def ids(n, owned):
    ticket = TICKETS[n - 1]
    return [
        k
        for k, v in ownership().items()
        if (ticket == v["owner"] if owned else ticket in v["contributors"])
    ]


def unpack(v, nodes):
    if isinstance(v, list):
        return [unpack(item, nodes) for item in v]
    if isinstance(v, dict):
        if set(v) == {"$pack"}:
            return unpack(nodes[v["$pack"]], nodes)
        return {key: unpack(val, nodes) for key, val in v.items()}
    return v


def contributions(n):
    rows = ownership()
    src = inputs.read(inputs.PACKET / "requirements-owner.json")
    clauses = {}
    for row in src["roots"]:
        key = row["id"]
        if key not in ids(n, False):
            continue
        original = unpack(row, src["nodes"])
        duty = (
            "/full_conserved_row/meaning"
            if key.startswith("REQ-UX-")
            else "/full_definition/" + ("new_duty" if "-ADMIN-" in key else "proposal")
        )
        if rows[key]["source_clauses"] != [duty, "/required_acceptance_layers"]:
            raise ValueError("contributing source selection differs")
        selected = {}
        for pointer in rows[key]["source_clauses"]:
            obj, field = registry.parent(original, pointer)
            selected[pointer] = obj[field]
        clauses[key] = {
            "contribution": rows[key]["contributors"][TICKETS[n - 1]],
            "source_clauses": selected,
        }
    return clauses


def normative(n):
    data = inputs.read(inputs.PACKET / "normative.json")
    selected = NORM_READS[n - 1]
    used = set()
    roots = {i: data["roots"][i] for i in selected}
    inputs.closure(list(roots.values()), data["dictionary"], used, "dictionary")
    return {
        "encoding": data["encoding"],
        "decode_rule": data["decode_rule"],
        "dictionary": {k: v for k, v in data["dictionary"].items() if k in used},
        "roots_by_original_index": roots,
        "sources": data["sources"],
        "root_selectors": {i: data["root_selectors"][i] for i in selected},
        "proof": data["proof"],
    }


def prose(n):
    chunks = (inputs.PACKET / "prose.md").read_text().split("<!-- exact ")[1:]
    return "".join(
        "<!-- exact "
        + current.one((b for b in chunks if f"selector={PROSE[i]} -->" in b), PROSE[i])
        for i in PROSE_READS[n - 1]
    )


ACCOUNT_HTML = {
    "requestSignup": "/signup",
    "verifyMailbox": "/verify",
    "createSession": "/signin",
    "requestRecovery": "/recover",
    "completeRecovery": "/recover",
}
ACCOUNT_OPS = (
    "requestSignup",
    "verifyMailbox",
    "createSession",
    "endSession",
    "reauthenticate",
    "requestRecovery",
    "completeRecovery",
)
ACCOUNT_CLAUSES = {
    "docs/2_canonical_design_spec_v0.5_draft.md": (
        "68169e73abd47900c9c959d68fb55a87bed9a1807e831ba1b3a688f5352f8b0e",
        ((984, 984), (1129, 1129), (1357, 1434), (1697, 1709), (1715, 1715)),
    ),
    "docs/design/platform_v0_5/browser-security.md": (
        "01b2fabfb26559c3d74d24cb1af99d721c7ebd5855dff7631a59130b3bf3b497",
        ((1, 58),),
    ),
    "docs/design/G3_security-tenancy-accounts-and-access.md": (
        "7ad262c0e2a74e5ea05c7a871c658ea380d62704a4acb363d27f2a2e22ff9687",
        ((76, 84), (88, 90)),
    ),
    "docs/design/H2_discovery-purchase-and-activation.md": (
        "5d219c7f1b77d8aa4cdb7e11287dcec4774226ceaff0ad7448adbcf97b41a088",
        ((128, 146),),
    ),
}


def account_clauses():
    rows = {}
    for path, (digest, spans) in ACCOUNT_CLAUSES.items():
        original = Path(path).read_bytes()
        if registry.sha(original) != digest:
            raise ValueError(f"account lifecycle source changed: {path}")
        lines = original.decode().splitlines(keepends=True)
        for first, last in spans:
            rows[f"{path} sha256 {digest} lines {first}-{last}"] = "".join(lines[first - 1 : last])
    return rows


def account_shapes(operations):
    """Select exact pre-existing form-owner schemas; this creates no additional HTTP routes."""
    files = {}
    identities = {}
    for name in (
        "account-operations.json",
        "account.openapi.json",
        "activation.schema.json",
        "browser-permission-bindings.json",
    ):
        path = Path("docs/design/platform_v0_5") / name
        entry = current.one((r for r in registry.INDEX if r["path"] == str(path)), name)
        original = path.read_bytes()
        if registry.sha(original) != entry["original_sha256"] or entry["applied_selectors"]:
            raise ValueError("account input changed; reclassify effective sources before use")
        identities[name] = entry["original_sha256"]
        files[name] = json.loads(original)
    catalog = files["account-operations.json"]
    api = files["account.openapi.json"]
    schemas = files["activation.schema.json"]
    bindings = [r for r in catalog["operations"] if r["operation_id"] in operations]
    if {r["operation_id"] for r in bindings} != set(operations):
        raise ValueError("missing account operation")
    definitions = {}

    def include(name):
        if name in definitions:
            return
        body = schemas["$defs"][name]
        definitions[name] = body
        queue = [body]
        while queue:
            item = queue.pop()
            if isinstance(item, dict):
                if "$ref" in item:
                    uri, fragment = item["$ref"].split("#/$defs/")
                    if uri not in ("", schemas["$id"]):
                        raise ValueError("classify imported account schema before use")
                    include(fragment)
                queue.extend(item.values())
            elif isinstance(item, list):
                queue.extend(item)

    wires = []
    for row in bindings:
        operation = api["paths"][row["path"]][row["method"]]
        if operation["operationId"] != row["operation_id"]:
            raise ValueError("account wire identity differs")
        wires.append(operation)
        for field in ("request_schema", "response_schema"):
            include(row[field])
    browser = files["browser-permission-bindings.json"]
    paths = {ACCOUNT_HTML[op] for op in operations if op in ACCOUNT_HTML}
    html = {
        f"/html_routes/{i}": row
        for i, row in enumerate(browser["html_routes"])
        if row["path"] in paths
    }
    proofs = {
        f"/operations/{i}": row
        for i, row in enumerate(browser["operations"])
        if row["operation_id"] in operations
    }
    if (
        len(html) != len(paths)
        or len(proofs) != len(operations)
        or any(row["openapi"] != "account.openapi.json" for row in proofs.values())
    ):
        raise ValueError("missing or ambiguous original browser binding")
    return {
        "source_digests": identities,
        "browser_permission_bindings": {
            **{
                "/" + key: value
                for key, value in browser.items()
                if key not in {"operations", "html_routes"}
            },
            **html,
            **proofs,
        },
        "schema_uri": schemas["$id"],
        "definitions": definitions,
        "bindings": bindings,
        "account_semantics": catalog["semantics"],
        "wire_operations_in_binding_order": registry.table(wires),
        "components": api["components"],
    }


def portfolio(n):
    rows = {
        "original prose selection": prose(n),
        "original normative roots": registry.raw(normative(n)),
    }
    for doc in ("requirements.json", "requirements-owner.json"):
        rows[doc + " owned roots and closure"] = registry.raw(
            inputs.requirements_for_ids(set(ids(n, True)), doc)
        )
    rows["contributing original clauses"] = registry.raw(contributions(n))
    if n in (1, 2):
        # The shared form/authority seam is interpreted by both roles. Carry all seven
        # owner operations and all four HTML paths, with one owner per mounted form.
        operations = ACCOUNT_OPS
        rows.update(account_clauses())
        rows["account flow and mounted acceptance"] = (HERE / "account-flow.md").read_text()
        rows["existing account owner shapes for fixed form adapters"] = registry.raw(
            account_shapes(operations)
        )
    if H6_READS[n - 1]:
        rows["H6 exact sections"] = current.select(H6, [H6_HEADINGS[i] for i in H6_READS[n - 1]])
    if n in (3, 6):
        p = registry.DESIGN
        rows["E201 HTTP/current authority §§4,17"] = current.select(
            p / "10_admin_api.md",
            (
                "4. Permission and current-state model",
                "17. Grouped review correction: actual editable and inspectable domains",
            ),
        )
        rows["E201-corrections §§R3,R4"] = current.select(
            p / "E201-corrections.md",
            (
                "R3 — capability discovery equality",
                "R4 — exact permission and independence closure",
            ),
        )
        rows["complete reader rules and stage associations"] = registry.raw(
            registry.consumer_bindings()
        )
    if n == 3:
        semantic = registry.semantic_registration()
        # These two complete views are already charged above, including typed_bootstrap.
        del semantic["http_source_associations_and_interpreted_rules"], semantic["bootstrap"]
        rows["immutable source projection semantics"] = registry.raw(semantic)
    if n in (5, 7):
        adapter = registry.read_adapter()
        registry.verify_adapter(adapter)
        rows["typed bootstrap and seven schemas"] = registry.raw(adapter)
    return rows


def ports(n):
    rows = {}

    def entire(path):
        rows[str(path)] = Path(path).read_text()

    def symbols(path, names):
        rows[str(path) + " :: " + names] = current.symbols(path, names)

    def adr(number):
        (path,) = Path("docs/adr").glob(f"ADR-{number}-*")
        rows[str(path) + " Decision + Consequences"] = current.select(
            path, ("Decision", "Consequences")
        )

    if n in (1, 2, 4, 5, 6, 7):
        entire(SEC + "browser.py")
        entire(SEC + "context.py")
        symbols("engine/foundation/amend01/installer.py", "require_amended_installation")
        adr("008")
    if n in (1, 2, 6):
        entire(SEC + "catalog.py")
        entire(SEC_TEST + "conftest.py")
        symbols(
            SEC + "authorization.py",
            "ReleaseRequest CurrentAuthority Decision context_problem evaluate",
        )
        for k, v in current.identity_inputs().items():
            if k.startswith("test_browser") or k.startswith("test_authorization"):
                rows[k] = v
    if n in (1, 2):
        rows.update(current.account_ports())
        entire(HERE / "check_accounts.py")
        functions = (
            "Grant IdentityAuthority.login IdentityAuthority.reauthenticate "
            "IdentityAuthority.logout "
            "IdentityAuthority.authenticate_session IdentityAuthority.authorize "
            "IdentityAuthority.current_authority"
        )
        functions += (
            " Delivery IdentityAuthority.begin_signup IdentityAuthority.verify_mailbox "
            "IdentityAuthority.request_password_reset "
            "IdentityAuthority.complete_password_reset "
            "IdentityAuthority.neutral_link"
        )
        symbols(SEC + "identity.py", functions)
        rows["existing authentication and challenge cases"] = current.identity_inputs()[
            "test_identity authentication/reauth/recovery/realm"
        ]
    if n in (3, 6):
        entire(SEC + "__init__.py")
        if n == 3:
            symbols(SEC + "catalog.py", "authoring_permission")
            # The catalog owner implements and tests the exhaustive immutable join.
            entire(HERE / "registry_inputs.py")
            entire(HERE / "check_envelopes.py")
        else:
            symbols(
                "engine/foundation/fund04/evaluate.py",
                "PolicySource UseRequest gate release_policy",
            )
            adr("009")
    if n in (4, 5, 7):
        entire("Makefile")
        entire(".github/workflows/ci.yml")
        entire("pyproject.toml")
    if n == 4:
        entire("tests/conftest.py")
        entire("tests/test_harness_config.py")
        adr("001")
    if n in (1, 6, 7):
        adr("014")
        adr("015")
    if n == 7:
        symbols(SEC + "authorization.py", "ReleaseRequest CurrentAuthority Decision evaluate")
        symbols("engine/foundation/fund04/evaluate.py", "gate release_policy")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticket", choices=TICKETS)
    parser.add_argument("part", choices=("packet", "ports", "list"))
    args = parser.parse_args()
    n = TICKETS.index(args.ticket) + 1
    parts = portfolio(n)
    anchors = ports(n)
    if args.part == "list":
        print(
            json.dumps(
                {
                    "packet": list(parts),
                    "ports": list(anchors),
                    "owned": ids(n, True),
                    "contributing": ids(n, False),
                },
                indent=2,
            )
        )
    else:
        for label, body in (parts if args.part == "packet" else anchors).items():
            print("##", label)
            print(body)
