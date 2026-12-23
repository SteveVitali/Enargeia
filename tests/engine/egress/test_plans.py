"""An ``EgressPlan`` names one exact canonical host, https/443, typed templates and admitted
limits; anything looser is refused at construction, and its digest is its identity."""

from __future__ import annotations

import pytest

from engine.egress import (
    AdmittedLimits,
    EgressPlan,
    ParameterType,
    PathTemplate,
    PlanRefused,
    RedirectHop,
    canonical_host,
)
from tests.support.egress import HOST, LIMITS_WITHIN, SHOW, egress_plan


@pytest.mark.threat("G3-SEC-02")
@pytest.mark.parametrize(
    "host",
    [
        pytest.param("*.example.org", id="wildcard"),
        pytest.param(".example.org", id="leading-dot"),
        pytest.param("example.org.", id="trailing-dot"),
        pytest.param("Example.org", id="upper-case"),
        pytest.param("ex" + chr(0x430) + "mple.org", id="unicode"),
        pytest.param("org", id="single-label"),
        pytest.param("127.0.0.1", id="ip"),
        pytest.param("2130706433.example.1", id="numeric-last-label"),
        pytest.param("xn--zz.example.org", id="invalid-a-label"),
        pytest.param("ab--cd.example.org", id="reserved-label"),
        pytest.param("-a.example.org", id="hyphen-start"),
        pytest.param("localhost", id="localhost"),
        pytest.param("metadata.google.internal", id="metadata-name"),
        pytest.param("printer.local", id="mdns"),
        pytest.param("a" * 64 + ".example.org", id="long-label"),
        pytest.param("", id="empty"),
    ],
)
def test_a_plan_host_is_one_exact_canonical_public_name(host: str) -> None:
    """Wildcards, suffixes, trailing dots, Unicode, IP forms and local or metadata names are
    never a plan host."""
    with pytest.raises(PlanRefused):
        canonical_host(host)


def test_a_valid_a_label_host_is_accepted() -> None:
    """A lower-case A-label that decodes is a canonical host."""
    assert canonical_host("xn--bcher-kva.example") == "xn--bcher-kva.example"


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"port": 8443}, id="port"),
        pytest.param({"scheme": "http"}, id="scheme"),
        pytest.param({"templates": ()}, id="no-template"),
        pytest.param({"templates": (SHOW, SHOW)}, id="duplicate-template"),
        pytest.param({"encodings": frozenset({"gzip"})}, id="no-identity"),
        pytest.param({"encodings": frozenset({"identity", "br"})}, id="unmeasurable-coding"),
        pytest.param({"denied_hostnames": frozenset({HOST})}, id="host-denied-by-plan"),
        pytest.param({"denied_networks": ("not a network",)}, id="bad-network"),
        pytest.param({"plan_ref": ""}, id="no-plan-ref"),
    ],
)
def test_a_plan_outside_https_443_exact_templates_is_refused(changes: dict[str, object]) -> None:
    """A plan is https on 443 with at least one uniquely named template, identity among its
    measurable codings and a named source plan."""
    values: dict[str, object] = {
        "plan_ref": "fixture:plan/1",
        "host": HOST,
        "templates": (SHOW,),
        "limits": LIMITS_WITHIN,
        **changes,
    }
    with pytest.raises(PlanRefused):
        EgressPlan(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("path", "query", "parameters"),
    [
        pytest.param("relative/path", (), {}, id="relative"),
        pytest.param("/a/../b", (), {}, id="dot-segment"),
        pytest.param("/a/%2e", (), {}, id="percent"),
        pytest.param("/a//b", (), {}, id="empty-segment"),
        pytest.param("/a/{x}", (), {}, id="untyped-placeholder"),
        pytest.param("/a", ("q",), {}, id="untyped-query"),
        pytest.param("/a/{x}", ("x",), {"x": ParameterType("token")}, id="name-twice"),
        pytest.param("/a/b{x}", (), {"x": ParameterType("token")}, id="partial-segment"),
        pytest.param("/a", (), {"unused": ParameterType("token")}, id="unused-type"),
    ],
)
def test_a_template_is_canonical_and_fully_typed(
    path: str, query: tuple[str, ...], parameters: dict[str, ParameterType]
) -> None:
    """Templates are absolute, canonical literal segments plus whole-segment placeholders, and
    every placeholder and query name has exactly one type."""
    with pytest.raises(PlanRefused):
        PathTemplate("t", path, query, parameters)


@pytest.mark.parametrize(
    "kind",
    [
        pytest.param({"kind": "regex"}, id="unknown-kind"),
        pytest.param({"kind": "enum"}, id="enum-without-values"),
        pytest.param({"kind": "token", "values": frozenset({"a"})}, id="values-on-token"),
        pytest.param({"kind": "enum", "values": frozenset({"a/b"})}, id="non-token-value"),
        pytest.param({"kind": "token", "max_length": 0}, id="zero-length"),
    ],
)
def test_a_parameter_type_is_closed(kind: dict[str, object]) -> None:
    """Parameter types are integer, token or enum, with bounded lengths and token values."""
    with pytest.raises(PlanRefused):
        ParameterType(**kind)  # type: ignore[arg-type]


def test_admitted_limits_are_non_negative_integers() -> None:
    """A negative, float or boolean admitted limit is refused."""
    for bad in (-1, 1.5, True):
        with pytest.raises(PlanRefused):
            AdmittedLimits(wire_bytes=bad)  # type: ignore[arg-type]


def test_the_digest_identifies_the_capability() -> None:
    """Two plans with the same capability share a digest; any change to it changes the digest."""
    one, same = egress_plan(), egress_plan()
    assert one.digest == same.digest and len(one.digest) == 64
    other_hop = egress_plan(redirects=(RedirectHop(host="mirror.example.net", path="/p"),))
    other_limits = egress_plan(limits=AdmittedLimits(wire_bytes=1))
    other_networks = egress_plan(denied_networks=("10.1.0.0/16",))
    digests = {p.digest for p in (one, other_hop, other_limits, other_networks)}
    assert len(digests) == 4
    assert one.document()["profile"] == "egress-plan/1"


def test_a_plan_is_immutable() -> None:
    """The plan and its parts cannot be changed after construction."""
    plan = egress_plan()
    with pytest.raises(AttributeError):
        plan.host = "evil.example"  # type: ignore[misc]
    with pytest.raises(TypeError):
        SHOW.parameters["id"] = ParameterType("integer")  # type: ignore[index]
