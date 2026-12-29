"""The admission boundary runs the pinned D203 ``profile_cases`` oracle in guard order over owner
receipts only; registration never admits a source (D203 §2; REQ-P2-NYC-0002, REQ-NYCPERMIT-0001)."""

from __future__ import annotations

from datetime import datetime

import pytest

from engine.workload_profiles import (
    ACTIVATION_STEPS,
    ADMISSION_GUARDS,
    ELIGIBLE,
    UNAVAILABLE,
    UNCHECKED_STEPS,
    AdmissionReceipt,
    AdmissionRefusal,
    admission_outcome,
)
from tests.support.workload_profiles import T0, FixtureOwners, profile_cases, ref

PROFILE = ref("SemanticMappingProfile", "nyc-now-profile", "1")


def test_the_guards_are_exactly_the_oracles_facts_in_the_d203_order():
    # The oracle lists metadata first; D203 §2 orders current authority first, and the oracle's
    # own "authority-wins-over-metadata" case requires it.
    cases = profile_cases()
    for case in cases:
        assert {k for k in case["input"] if k != "id"} == set(ADMISSION_GUARDS)
    assert ADMISSION_GUARDS[:2] == ("current_authority", "metadata_match")


@pytest.mark.parametrize("case", profile_cases(), ids=lambda c: c["input"]["id"])
def test_every_pinned_profile_case(case):
    owners = FixtureOwners(case["input"])
    outcome = admission_outcome(owners, "synthetic", "tenant-a", PROFILE, T0)
    assert outcome.outcome == case["expected"]
    stop = outcome.outcome.removeprefix("blocked:")
    asked = (
        ADMISSION_GUARDS if outcome.eligible
        else ADMISSION_GUARDS[: ADMISSION_GUARDS.index(stop) + 1]
    )  # fmt: skip
    assert tuple(owners.asked) == asked
    held = asked if outcome.eligible else asked[:-1]
    assert [guard for guard, _ in outcome.receipts] == list(held)


def test_eligibility_is_only_for_the_owners_activation():
    outcome = admission_outcome(FixtureOwners(profile_cases()[0]["input"]), "synthetic", "t",
                                PROFILE, T0)  # fmt: skip
    assert outcome.outcome == ELIGIBLE == "eligible_for_owner_activation"


def test_no_owner_connected_is_unavailable_never_a_verdict():
    outcome = admission_outcome(None, "synthetic", "tenant-a", PROFILE, T0)
    assert (outcome.outcome, outcome.receipts) == (UNAVAILABLE, ())


class _Booleans:
    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        return True


class _Inexact:
    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        return AdmissionReceipt(guard, realm, tenant_id, profile_ref, ref("OwnerReceipt", guard))


class _BareRef:
    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        return ref("OwnerReceipt", guard, "1")


class _Failing:
    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        raise ConnectionError("owner unreachable")


@pytest.mark.parametrize("owners", [_Booleans(), _Inexact(), _BareRef()],
                         ids=["boolean", "unversioned", "unbound-ref"])  # fmt: skip
def test_a_client_fact_is_never_an_owner_receipt(owners):
    with pytest.raises(AdmissionRefusal) as refused:
        admission_outcome(owners, "synthetic", "tenant-a", PROFILE, T0)
    assert refused.value.code == "receipt_not_exact"


def test_a_failing_owner_leaves_the_outcome_unknown():
    with pytest.raises(ConnectionError):
        admission_outcome(_Failing(), "synthetic", "tenant-a", PROFILE, T0)


@pytest.mark.parametrize(
    ("profile", "now", "code"),
    [
        (ref("SemanticMappingProfile", "nyc-now-profile"), T0, "profile_ref_not_exact"),
        (PROFILE, datetime(2026, 12, 1), "naive_time"),
        (ref("OntologyType", "nyc-first-h3/NYCDOBPermitOccurrence", "1"), T0, "profile_ref_kind"),
    ],
    ids=["unversioned-profile", "naive-time", "type-as-profile"],
)
def test_inexact_inputs_are_refused(profile, now, code):
    with pytest.raises(AdmissionRefusal) as refused:
        admission_outcome(FixtureOwners(profile_cases()[0]["input"]), "s", "t", profile, now)
    assert refused.value.code == code


@pytest.mark.parametrize(("realm", "tenant"), [("", "t"), ("s", ""), (None, "t")],
                         ids=["no-realm", "no-tenant", "realm-not-text"])  # fmt: skip
def test_the_scope_is_named(realm, tenant):
    with pytest.raises(AdmissionRefusal) as refused:
        admission_outcome(FixtureOwners(profile_cases()[0]["input"]), realm, tenant, PROFILE, T0)
    assert refused.value.code == "scope_missing"


class _Echo:
    """The audit's attack: the profile ref echoed back as every guard's receipt."""

    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        return AdmissionReceipt(guard, realm, tenant_id, profile_ref, profile_ref)


class _Same:
    """One receipt ref returned for all six guards."""

    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        return AdmissionReceipt(guard, realm, tenant_id, profile_ref,
                                ref("OwnerReceipt", "same", "1"))  # fmt: skip


class _Altered:
    def __init__(self, **changes):
        self.changes = changes

    def receipt(self, guard, realm, tenant_id, profile_ref, now):
        fields = {"guard": guard, "realm": realm, "tenant_id": tenant_id,
                  "profile_ref": profile_ref,
                  "receipt_ref": ref("OwnerReceipt", f"{guard}-r", "1")} | self.changes  # fmt: skip
        return AdmissionReceipt(**fields)


@pytest.mark.parametrize(
    ("owners", "code"),
    [
        (_Echo(), "receipt_is_the_profile"),
        (_Same(), "receipt_reused"),
        (_Altered(guard="reviewed"), "receipt_guard_differs"),
        (_Altered(realm="other"), "receipt_scope_differs"),
        (_Altered(tenant_id="tenant-b"), "receipt_scope_differs"),
        (_Altered(profile_ref=ref("SemanticMappingProfile", "other", "1")),
         "receipt_profile_differs"),
        # ADR-236 §1: a receipt of the profile's own kind, any version or id, proves no guard.
        (_Altered(receipt_ref=ref("SemanticMappingProfile", PROFILE.id, "2")),
         "receipt_is_a_profile"),
        (_Altered(receipt_ref=ref("SemanticMappingProfile", "NYC-DOB-BIS-PERMIT", "1")),
         "receipt_is_a_profile"),
    ],
    ids=["echoed-profile", "one-ref-for-all", "other-guard", "other-realm", "other-tenant",
         "other-profile", "profile-version-as-receipt", "other-profile-as-receipt"],
)  # fmt: skip
def test_each_receipt_is_bound_to_its_guard_scope_and_profile(owners, code):
    with pytest.raises(AdmissionRefusal) as refused:
        admission_outcome(owners, "synthetic", "tenant-a", PROFILE, T0)
    assert refused.value.code == code


def test_eligibility_names_the_activation_steps_it_never_asked():
    outcome = admission_outcome(FixtureOwners(profile_cases()[0]["input"]), "synthetic",
                                "tenant-a", PROFILE, T0)  # fmt: skip
    assert outcome.eligible
    assert outcome.unchecked_steps == UNCHECKED_STEPS == (
        "population_and_temporal_coverage", "complete_dependency_closure",
        "evaluation_replay_impact_and_current_activation_authority",
    )  # fmt: skip
    assert len(ACTIVATION_STEPS) == 8
    assert ACTIVATION_STEPS[4] == UNCHECKED_STEPS[0] and ACTIVATION_STEPS[7] == UNCHECKED_STEPS[2]
