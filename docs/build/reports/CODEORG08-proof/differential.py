# ruff: noqa: B023 - every lambda is called by record() inside its own loop iteration
"""Base-vs-head differential of the use-policy evaluator (CODEORG08 evidence, scratch only).

Usage: python differential.py <tree-root> <base|head> <seed> <out.json>

Drives the same synthetic corpus through the tree's evaluator, gate, registry writes and
policy-record validator, with ``secrets.token_hex`` made deterministic, and writes one trace.
"""

from __future__ import annotations

import dataclasses
import json
import random
import secrets
import sys
from datetime import timedelta
from types import MappingProxyType
from typing import Any

root, mode, seed, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
sys.path.insert(0, root)

counter = [0]


def token_hex(n: int = 32) -> str:
    counter[0] += 1
    return f"{counter[0]:0{2 * n}x}"


secrets.token_hex = token_hex  # type: ignore[assignment]

import engine  # noqa: E402

if mode == "base":
    import engine.foundation.fund04 as P
    from engine.foundation.fund04 import catalog as V
    from engine.foundation.fund04 import schemas as S
    from engine.foundation.fund04.entitlement import entitlement_excess
    from engine.foundation.fund04.evaluate import (
        artifact_ref,
        evaluation_ref,
        storage_identity,
    )

    sys.path.insert(0, root + "/tests/engine/foundation/fund04")
    import conftest as W
else:
    import engine.use_policy as P
    from engine.use_policy import (
        artifact_ref,
        entitlement_excess,
        evaluation_ref,
        storage_identity,
    )
    from engine.use_policy import record_schemas as S
    from engine.use_policy import vocabulary as V
    from tests.support import use_policy as W

import os  # noqa: E402

if os.environ.get("DIFF_MUTATE") == "date-time":  # sensitivity control: one validator rule off
    S._date_time = lambda text: True  # type: ignore[attr-defined]
trace: list[Any] = []
rng = random.Random(seed)


def norm(value: Any) -> Any:
    if isinstance(value, dict | MappingProxyType):
        return {str(k): norm(v) for k, v in value.items()}
    if isinstance(value, list | tuple | frozenset | set):
        items = [norm(v) for v in value]
        return sorted(items, key=repr) if isinstance(value, frozenset | set) else items
    if hasattr(value, "id") and hasattr(value, "version") and dataclasses.is_dataclass(value):
        return {"ref": [value.id, value.version]}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: norm(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value if isinstance(value, str | int | float | bool | type(None)) else repr(value)


def record(label: str, fn: Any) -> Any:
    try:
        result = fn()
    except Exception as error:
        trace.append([label, "raise", type(error).__name__, str(error)])
        return None
    trace.append([label, "ok", norm(outcome_view(result))])
    return result


def outcome_view(result: Any) -> Any:
    if isinstance(result, P.Evaluation):
        return {
            "kind": "Evaluation",
            "record": result.to_json(),
            "sealed": result.sealed,
            "result": result.result,
            "epoch": result.epoch,
            "valid_until": result.valid_until,
            "projection": result.projection,
            "tenant": result.tenant_id,
            "release": None,
            "ids": [evaluation_ref(result).id, artifact_ref(result), storage_identity(result)],
        }
    if isinstance(result, P.Binding):
        return {
            "kind": "Binding",
            "record": result.to_json(),
            "sealed": result.sealed,
            "executable": result.executable,
            "release": P.release_policy(result),
        }
    if isinstance(result, P.GateFailure):
        return {
            "kind": "GateFailure",
            "record": result.to_json(),
            "release": P.release_policy(result),
        }
    return result


DIMS = sorted(V.DIMENSIONS)
ACTS = sorted(V.ACTS)
STATUSES = ["allowed_for_defined_use", "conditional", "withheld", "unknown", "not_applicable"]


def scenario(i: int) -> None:
    w = W.World()
    t1 = W.T1
    kw: dict[str, Any] = {}
    act = rng.choice(["serve", "serve", "download", "derive", "access_document", "notify_service"])
    channels = rng.choice(
        [["pull_api"], ["internal_research"], ["csv_download"], ["service_notice"]]
    )
    dims: dict[str, Any] = {}
    for _ in range(rng.randint(0, 3)):
        name = rng.choice(DIMS)
        status = rng.choice(STATUSES)
        conds = (
            [W.condition(rng.choice(["satisfied", "unsatisfied"]))]
            if status == "conditional" or rng.random() < 0.2
            else []
        )
        dims[name] = W.dim(
            name,
            status,
            conditions=conds,
            review_by=W.T0 + rng.randint(1, 90) * W.DAY,
            blocked_act=rng.choice([None, None, act]),
        )
    if rng.random() < 0.3:
        kw["unresolved"] = rng.sample(["U01", "U02", "U04", "U05", "U06"], rng.randint(1, 2))
    if rng.random() < 0.2:
        kw["prohibited"] = [rng.choice([act, "reference-sync", "general"])]
    purpose_class = rng.choice(["general", "general", "general", "campaign", "eligibility"])
    if i % 3 == 0:  # a near-baseline scenario: mostly permits, then one-fact changes downstream
        act, channels, dims, kw, purpose_class = "serve", ["pull_api"], {}, {}, "general"
    record(
        f"{i}:decide",
        lambda: w.decide(act=act, channels=channels, dims=dims, purpose_class=purpose_class, **kw),
    )
    if rng.random() < 0.6:
        record(
            f"{i}:entitle",
            lambda: w.entitle(
                acts=frozenset({act}) if act in V.CUSTOMER_ACTS else frozenset({"serve"}),
                channels=frozenset(channels),
            ),
        )
    if rng.random() < 0.2:
        hold = P.SourceHold(
            "H1", frozenset({W.R1}), frozenset(), "synthetic", rng.random() < 0.5, "collector", W.T0
        )
        record(f"{i}:hold", lambda: w.registry.install_hold(hold, now=W.T0))
    fields = rng.choice(
        [
            ["PERMIT_NUM"],
            ["PERMIT_NUM", "OWNER_NAME"],
            ["DESCRIPTION"],
            ["GEO_ID"],
            ["PERMIT_NUM", "UNLISTED"],
        ]
    )
    roles = rng.choice([["value"], ["value"], ["selection"], ["value", "join"]])
    required = rng.choice([[], [fields[0]]])
    inputs = [
        W.value_input(
            W.R1,
            fields,
            roles=roles,
            required=required,
            tenant_id=rng.choice([None, "tenant-a", "tenant-b"]),
        )
    ]
    if rng.random() < 0.3:
        inputs.append(W.value_input(W.R2, ["PERMIT_NUM"]))
    request = record(
        f"{i}:request",
        lambda: w.request(
            inputs,
            act=act,
            channels=channels,
            purpose_class=purpose_class,
            lineage_complete=rng.random() < 0.9,
            entitlement=W.ENT if rng.random() < 0.8 else None,
        ),
    )
    if request is None:
        return
    now = t1 + timedelta(days=rng.choice([0, 0, 5, 40, 100]))
    control = w.control if rng.random() < 0.9 else engine_control().CONTROL_UNAVAILABLE
    policy = w.registry if rng.random() < 0.95 else P.UNAVAILABLE_POLICY
    ev = record(f"{i}:evaluate", lambda: P.evaluate_use(request, policy, control, now))
    if isinstance(ev, P.Evaluation):
        if rng.random() < 0.3:
            record(
                f"{i}:resource",
                lambda: w.registry.record_resource(W.resource_json("RX"), actor="agent", now=W.T0),
            )
        for stage in ("serve", "publication", "cache"):
            record(
                f"{i}:gate:{stage}",
                lambda: P.gate(
                    ev,
                    act=rng.choice([act, act, "download"]),
                    stage=stage,
                    policy=w.registry,
                    control=w.control,
                    retention_ref=W.ref("RD-1"),
                    retention_allowed=rng.random() < 0.8,
                    evidence_locator="locator",
                    now=now,
                ),
            )
        forged = dataclasses.replace(ev)
        record(
            f"{i}:forged",
            lambda: (
                forged.sealed,
                P.gate(
                    forged,
                    act=act,
                    stage="serve",
                    policy=w.registry,
                    control=w.control,
                    retention_ref=W.ref("RD-1"),
                    retention_allowed=True,
                    evidence_locator="x",
                    now=now,
                ).to_json()["reason_code"],
            ),
        )
    snap = w.registry.snapshot()
    for ent in snap.entitlements.values():
        record(f"{i}:excess", lambda: entitlement_excess(ent, snap, now))
    record(
        f"{i}:history",
        lambda: [
            norm(x)
            for k in ("decision", "field_policy", "resource", "transitions", "hold", "entitlement")
            for x in w.registry.history(k, "D1" if k == "decision" else "R1")
        ],
    )


def engine_control() -> Any:
    import engine.control

    return engine.control


def mutants(instance: Any) -> Any:
    if isinstance(instance, dict):
        for key in instance:
            yield {k: v for k, v in instance.items() if k != key}
            for child in mutants(instance[key]):
                yield {**instance, key: child}
        yield {**instance, "unexpected_member": "x"}
        yield [instance]
    elif isinstance(instance, list):
        for i, item in enumerate(instance):
            for child in mutants(item):
                yield [*instance[:i], child, *instance[i + 1 :]]
        yield {}
    elif isinstance(instance, str):
        yield from (
            5,
            "zz-not-an-enum-member",
            "2030-01-01 00:00:00",
            "2030-13-45T25:61:61Z",
            "",
            "\ud800",
        )
    elif isinstance(instance, bool) or instance is None:
        yield "true"
    elif isinstance(instance, int):
        yield from (-1, "1", True)


def validator_corpus() -> None:
    w = W.World()
    w.decide()
    w.entitle()
    for purpose_class in ("general", "sensitive_unknown"):
        ev = P.evaluate_use(w.request(purpose_class=purpose_class), w.registry, w.control, W.T1)
        rec = ev.to_json()
        b = P.gate(
            ev,
            act="serve",
            stage="serve",
            policy=w.registry,
            control=w.control,
            retention_ref=W.ref("RD-1"),
            retention_allowed=True,
            evidence_locator="e",
            now=W.T1,
        )
        corpus = [
            ("F2", "F1UseEvaluation", rec),
            ("F2", "F1UseScope", rec["request_scope"]),
            ("F1", "UseEvaluation", rec),
            ("F1", "UseScope", rec["request_scope"]),
            ("F2", "PolicyBinding", b.to_json())
            if isinstance(b, P.Binding)
            else ("F3", "PolicyGateFailure", b.to_json()),
        ]
        for owner, name, base in corpus:
            uri = f"urn:enargeia:schema:{owner}:1.0.0#/$defs/{name}"
            for j, instance in enumerate([base, *mutants(base)]):
                record(f"validate:{purpose_class}:{name}:{j}", lambda: S.validate(uri, instance))
    for uri in sorted(S.SCHEMAS):
        for name in sorted(S.SCHEMAS[uri].get("$defs", {})):
            record(f"resolve:{uri}:{name}", lambda: S.validate(S.definition_uri(uri, name), {}))


for i in range(int(sys.argv[5]) if len(sys.argv) > 5 else 400):
    scenario(i)
validator_corpus()
with open(out, "w") as handle:
    json.dump({"engine": engine.__file__, "entries": trace}, handle, sort_keys=True, default=repr)
print(engine.__file__, len(trace))
