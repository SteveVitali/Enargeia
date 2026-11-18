"""Reprice the old two-contract proposal and its explicit generic-source reading."""

import json
import math

import current_inputs as cur
import measure as base
import registry_inputs as reg
import smaller_inputs as s
from smaller_measure import clock, dynamic_authority


def estimate(ticket, variant, original, reader_rules, semantic):
    result = {}
    for role, value in original.items():
        rows = list(value["items"])
        rows.append(base.full("reference clarification", s.HERE / "reference-variants.md"))
        rows.append(base.full("account contract", s.HERE / "account-flow.md"))
        if ticket == "A1":
            extra = [
                base.full("account oracle", s.HERE / "check_accounts.py"),
                *(base.size("packet", k, f"## {k}\n{v}\n") for k, v in s.account_clauses().items()),
                base.full("integration", s.SEC + "context.py"),
                base.full("integration", s.SEC + "catalog.py"),
                base.full("integration", s.HERE / "check_envelopes.py"),
                base.size(
                    "packet",
                    "E201 §§4/17 and E201 corrections §§R3/R4",
                    cur.select(
                        reg.DESIGN / "10_admin_api.md",
                        (
                            "4. Permission and current-state model",
                            "17. Grouped review correction: actual editable and "
                            "inspectable domains",
                        ),
                    )
                    + cur.select(
                        reg.DESIGN / "E201-corrections.md",
                        (
                            "R3 — capability discovery equality",
                            "R4 — exact permission and independence closure",
                        ),
                    ),
                ),
                base.size(
                    "packet",
                    "H6 §§4/5 shell and browser duties",
                    cur.select(s.H6, s.H6_HEADINGS[1:]),
                ),
                base.size(
                    "integration",
                    "FUND04 evaluation/gate public ports",
                    cur.symbols(
                        "engine/foundation/fund04/evaluate.py",
                        "PolicySource UseRequest gate release_policy",
                    ),
                ),
            ]
            for number in ("009", "014", "015"):
                (path,) = s.PARENT.parents[1].joinpath("adr").glob(f"ADR-{number}-*")
                extra.append(
                    base.size(
                        "integration",
                        str(path) + " Decision and Consequences",
                        cur.select(path, ("Decision", "Consequences")),
                    )
                )
            extra.append(
                base.size(
                    "packet",
                    "existing account owner shapes for all mounted forms",
                    reg.raw(
                        s.account_shapes(
                            (
                                "createSession",
                                "endSession",
                                "reauthenticate",
                                "requestSignup",
                                "verifyMailbox",
                                "requestRecovery",
                                "completeRecovery",
                            )
                        )
                    ),
                )
            )
            if role == "author":
                extra.append(base.full("integration", s.HERE / "registry_inputs.py"))
            if variant == "generic":
                rows = [
                    r
                    for r in rows
                    if r["source"] != "complete decoded-from-source indexed registry"
                ]
                extra.append(
                    base.size(
                        "registration",
                        "generic semantic registration excluding separately charged views",
                        reg.raw(semantic),
                    )
                )
            # Literal/full already includes all HTTP operation objects, the original/O207/O208
            # metadata
            # and typed GET. Its additional semantic input is the effective E201 kind table
            # and prose.
            rules = (
                {
                    "effective_contract_kind_permissions": reader_rules[
                        "effective_contract_kind_permissions"
                    ]
                }
                if variant == "literal"
                else {k: v for k, v in reader_rules.items() if k != "typed_bootstrap"}
            )
            extra.append(
                base.size(
                    "registration",
                    "interpreted permission rules and applicable stage readings",
                    reg.raw(rules),
                )
            )
            rows.extend(extra)
        else:
            rows += [
                base.full("integration", s.SEC + "browser.py"),
                base.size(
                    "integration",
                    "FUND03 current decision",
                    cur.symbols(
                        s.SEC + "authorization.py",
                        "CurrentAuthority ReleaseRequest Decision evaluate",
                    ),
                ),
                base.size(
                    "integration",
                    "amended installation",
                    cur.symbols(
                        "engine/foundation/amend01/installer.py", "require_amended_installation"
                    ),
                ),
            ]
            for number in ("008", "014", "015"):
                (path,) = s.PARENT.parents[1].joinpath("adr").glob(f"ADR-{number}-*")
                rows.append(
                    base.size(
                        "integration",
                        str(path) + " Decision and Consequences",
                        cur.select(path, ("Decision", "Consequences")),
                    )
                )
        reserves = dict(value["reserves"])
        if ticket == "A1":
            reserves[
                "token-only commit, independent reset proof, signed form intents and replay"
            ] = 4200 if role == "reviewer" else 6500
        if ticket == "A2":
            reserves["changed A1 account form, tests and ADR at landing"] = 1500
        reserves["companion reread"] = math.ceil(
            0.1 * sum(r["charged"] for r in rows if r["group"] in ("registration", "packet"))
        )
        charged = sum(r["charged"] for r in rows)
        projected = sum(reserves.values())
        margin = (8 * (charged + projected) + 99) // 100
        result[role] = {
            "items": rows,
            "measured_input": charged,
            "allowances": reserves,
            "allowance_sum": projected,
            "margin8": margin,
            "total": charged + projected + margin,
        }
    return result


if __name__ == "__main__":
    import subprocess

    dynamic_authority()
    rules = reg.consumer_bindings()
    semantic = reg.semantic_registration()
    del semantic["http_source_associations_and_interpreted_rules"], semantic["bootstrap"]
    originals = {t: base.estimate(t) for t in ("A1", "A2")}
    variants = {
        variant: {t: estimate(t, variant, originals[t], rules, semantic) for t in originals}
        for variant in ("literal", "generic")
    }
    print(
        json.dumps(
            {
                "at": clock(),
                "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "admitted": False,
                "variants": variants,
            },
            indent=2,
        )
    )
