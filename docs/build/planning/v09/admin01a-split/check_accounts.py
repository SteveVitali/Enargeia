"""Compare documentary account outputs to the original source rows. No product imports."""

import copy
import hashlib
import json
from pathlib import Path

import registry_inputs as reg
import smaller_inputs as s
from check_repair import reject

ROOT = Path("docs/design/platform_v0_5")
BROWSER_BINDINGS_DIGEST = "2d8977bb73d49e1cf09bb285dedd248c4606ca870ab986e6a081af4ef9914f68"
DIGESTS = {
    "browser-permission-bindings.json": BROWSER_BINDINGS_DIGEST,
    "account-operations.json": "334dae65f32731de598159234ee710039f206025a19020d637c0f050b87d1f44",
    "account.openapi.json": "a2805b84ccaf455d3ab96194441b306a559a16d96e3d28b39f7827b9f2e314d1",
    "activation.schema.json": "37aefb39eda8beb6bcb956d41fc69f83e312255f1a0f81f6a8e0558a88b11737",
}
# Independently read the seven fixed account rows, not the producer's filter or operation list.
INPUT_SCHEMAS = (
    "SignupRequest",
    "VerifyMailboxRequest",
    "SessionRequest",
    "EmptyRequest",
    "ReauthenticationRequest",
    "RecoveryRequest",
    "CompleteRecoveryRequest",
)
OUTPUT_SCHEMAS = ("AcceptedRequest", "AccountResult")
LIFECYCLE = {
    "docs/2_canonical_design_spec_v0.5_draft.md": (
        (984, 984),
        (1129, 1129),
        (1357, 1434),
        (1697, 1709),
        (1715, 1715),
    ),
    "docs/design/platform_v0_5/browser-security.md": ((1, 58),),
    "docs/design/G3_security-tenancy-accounts-and-access.md": ((76, 84), (88, 90)),
    "docs/design/H2_discovery-purchase-and-activation.md": ((128, 146),),
}


def same(value, expected, name):
    if json.dumps(value, ensure_ascii=False) != json.dumps(expected, ensure_ascii=False):
        raise ValueError(name)


def original(name):
    data = (ROOT / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGESTS[name]:
        raise ValueError(name)
    return json.loads(data)


def verify(shapes, clauses):
    b = original("browser-permission-bindings.json")
    doc = original("account-operations.json")
    api = original("account.openapi.json")
    schema = original("activation.schema.json")
    rows = doc["operations"][:7]
    refs = b["operations"][18:25]
    same([r["operation_id"] for r in refs], [r["operation_id"] for r in rows], "browser/owner")
    for row, proof in zip(rows, refs, strict=True):
        if (row["path"], row["method"]) != (proof["path"], proof["method"]):
            raise ValueError("source binding")
    expected_browser = {"/" + k: v for k, v in b.items() if k not in ("html_routes", "operations")}
    expected_browser.update({f"/html_routes/{i}": b["html_routes"][i] for i in range(3, 7)})
    expected_browser.update({f"/operations/{i}": b["operations"][i] for i in range(18, 25)})
    same(shapes["browser_permission_bindings"], expected_browser, "browser rows")
    same(shapes["bindings"], rows, "owner rows")
    same(shapes["account_semantics"], doc["semantics"], "owner lifecycle")
    wires = [api["paths"][r["path"]][r["method"]] for r in rows]
    same(reg.expand_table(shapes["wire_operations_in_binding_order"]), wires, "wire envelopes")
    same(shapes["components"], api["components"], "AccountError and security schemes")
    same(shapes["schema_uri"], schema["$id"], "schema namespace")
    if shapes["source_digests"] != DIGESTS:
        raise ValueError("source digests")
    names = set(INPUT_SCHEMAS + OUTPUT_SCHEMAS + ("ArtifactRef",))
    if shapes["definitions"].keys() != names:
        raise ValueError("definition closure")
    for name in names:
        same(shapes["definitions"][name], schema["$defs"][name], name)
    expected = {}
    for path, spans in LIFECYCLE.items():
        original_bytes = Path(path).read_bytes()
        digest = hashlib.sha256(original_bytes).hexdigest()
        lines = original_bytes.decode().splitlines(True)
        for first, last in spans:
            expected[f"{path} sha256 {digest} lines {first}-{last}"] = "".join(
                lines[first - 1 : last]
            )
    same(clauses, expected, "documentary lifecycle")


def main():
    ops = [r["operation_id"] for r in original("account-operations.json")["operations"][:7]]
    shapes = s.account_shapes(ops)
    clauses = s.account_clauses()
    verify(shapes, clauses)
    for role in (1, 2):
        portfolio = s.portfolio(role)
        emitted = json.loads(portfolio["existing account owner shapes for fixed form adapters"])
        verify(emitted, {key: portfolio[key] for key in clauses})
        same(
            portfolio["account flow and mounted acceptance"],
            (s.HERE / "account-flow.md").read_text(),
            "contract",
        )
        ports = "".join(s.ports(role).values())
        for marker in (
            "def test_signup_cannot_be_pre_claimed_or_squatted(",
            "password is set only at",
            "def validate_password(",
            "def _effect_key(",
            "def _redeemable(",
            "def _cancel_challenges(",
            "def _consume(",
        ):
            if marker not in ports:
                raise ValueError(f"missing decision input: {marker}")
    # Mutate only in-memory projections, keeping the raw documents intact as the oracle.
    edits = [
        ("same-path form rule", ("browser_permission_bindings", "/form_adapters"), "POST anywhere"),
        (
            "recover action",
            ("browser_permission_bindings", "/form_adapters"),
            original("browser-permission-bindings.json")["form_adapters"].replace(
                "closed server routing", "caller routing"
            ),
        ),
        ("HTML sign in", ("browser_permission_bindings", "/html_routes/5", "path"), "/login"),
        ("GET class", ("browser_permission_bindings", "/html_routes/4", "class"), "safe_json"),
        ("neutral GET", ("browser_permission_bindings", "/html_routes/6", "authority"), "may send"),
        (
            "proof",
            ("browser_permission_bindings", "/operations/19", "permission_or_proof"),
            "signup.request",
        ),
        (
            "transport",
            ("browser_permission_bindings", "/operations/24", "browser_request_class"),
            "safe_json",
        ),
        ("logout method", ("browser_permission_bindings", "/operations/21", "method"), "post"),
        ("reauth owner", ("bindings", 4, "owner_session_required"), False),
        ("signup status", ("bindings", 0, "success_status"), 200),
        (
            "verify request",
            ("definitions", "VerifyMailboxRequest", "required"),
            ["token", "password", "request_key"],
        ),
        ("closed response", ("definitions", "AccountResult", "additionalProperties"), True),
        ("privacy term", ("definitions", "ArtifactRef", "required"), ["id", "version"]),
        (
            "purpose",
            ("definitions", "RecoveryRequest", "properties", "purpose", "enum"),
            ["password", "any"],
        ),
        (
            "reset password",
            ("definitions", "CompleteRecoveryRequest", "required"),
            ["token", "request_key"],
        ),
        ("source proof", ("source_digests", "browser-permission-bindings.json"), "0" * 64),
    ]
    for label, path, value in edits:
        sample = copy.deepcopy(shapes)
        node = sample
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
        reject(label, lambda sample=sample: verify(sample, clauses))
    count = len(edits)
    for clause in (
        "current declared privacy terms",
        "another browser",
        "does not auto-login",
        "Create your account",
        "Recovery initiation never changes account privilege",
    ):
        modified = {k: body.replace(clause, "[omitted]") for k, body in clauses.items()}
        if modified == clauses:
            raise ValueError(f"missing control subject: {clause}")
        reject(clause, lambda modified=modified: verify(shapes, modified))
        count += 1
    print(
        "Account source comparison passed for seven-ticket A1/A2 and the two-ticket union. "
        f"4 HTML routes, 7 wire/proof/owner rows, 10 schema definitions, complete errors/schemes "
        f"and lifecycle spans. {count} documentary substitutions rejected."
    )


if __name__ == "__main__":
    main()
