"""Repair round 1 (ADR-222 §§3-5): configuration secrets are judged by value and never recorded,
evidence classes are minted only where this package may mint them, incidents resolve only on
evidence recorded after their detection, a later failure invalidates a pass, and the public
artifact control normalizes held paths, checks categories and binds its manifest. Regressions of
the OPS04 review (MAJOR-3, MAJOR-4, MINOR-6, MINOR-9) and audit (M4, M5, M6, M7)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.release import (
    FIXTURE,
    HUMAN,
    LIVE,
    NO_PUBLICATION,
    STAGING,
    ArtifactFile,
    ArtifactManifest,
    LicenseEntry,
    LicenseInventory,
    OperationalBook,
    OperationalRefused,
    PublicationAuthorization,
    build_matrix,
    check_public_artifact,
)
from engine.release.compatibility import REDACTED, secret_reason
from engine.release.evidence import EvidenceClassError
from engine.release.licenses import manifest_digest, normalize_path, path_category
from tests.engine.release.support import T0, hexdigest

# --- configuration secrets ----------------------------------------------------------------

SECRETS = {
    "API_KEY": ("sk-live-abcdefghijklmnopqrstuv", "name"),
    "AWS_ACCESS_KEY_ID": ("AKIAABCDEFGHIJKLMNOP", "name"),
    "DATABASE_URL": ("postgres://u:hunter2@db/x", "url_userinfo"),
    "BROKER": ("amqp://admin@broker.internal:5672/", "url_userinfo"),
    "UPSTREAM": ("sk_live_51HxAbCdEfGhIjKlMn", "key_shape"),
    "CLOUD": ("AKIAIOSFODNN7EXAMPLE", "key_shape"),
    "WEBHOOK": ("ghp_0123456789abcdefghijABCDEFGHIJ", "key_shape"),
    "BLOB": ("q8Zr1Vx0Lk3mN7bT2wY9pE4sH6cJ5aDf", "high_entropy"),
}


@pytest.mark.parametrize("name", sorted(SECRETS))
def test_a_secret_like_entry_is_a_mismatch_and_its_value_is_never_recorded(name):
    """Review MAJOR-3, audit M4: by name or by value; observed, wire and digest carry the
    redaction marker and the reason only."""
    value, why = SECRETS[name]
    m = build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                     configuration={name: value})  # fmt: skip
    entry = m.entry(f"config:{name}")
    assert entry is not None
    assert (entry.state, entry.observed) == ("mismatch", REDACTED)
    assert entry.reason == f"secret_value_in_configuration:{why}"
    assert value not in repr(m.wire()) and value not in repr(entry)
    clean = build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                         configuration={name: REDACTED})  # fmt: skip
    assert m.digest != clean.digest or why == "name"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DATABASE_HOST", "db.internal.example"),
        ("POOL_MAX", "20"),
        ("SERVICE_URL", "https://api.example.invalid/v1/events"),
        ("REGION", "ca-central-1"),
    ],
)
def test_endpoints_and_bounds_stay_verified(name, value):
    assert secret_reason(name, value) is None
    m = build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                     configuration={name: value})  # fmt: skip
    entry = m.entry(f"config:{name}")
    assert entry is not None and (entry.state, entry.observed) == ("verified", value)


# --- evidence classes -----------------------------------------------------------------------


@pytest.mark.parametrize("evidence_class", [STAGING, LIVE, HUMAN])
def test_an_observed_class_is_never_the_callers_word(evidence_class):
    """Review MINOR-9, audit M5: no owner seam is connected, so nothing here mints it."""
    with pytest.raises(EvidenceClassError, match="evidence_owner_unconnected"):
        build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                     evidence_class=evidence_class)  # fmt: skip
    with pytest.raises(EvidenceClassError, match="evidence_owner_unconnected"):
        OperationalBook().record("canary", "r", evidence_class, observed=True,
                                 outcome="passed", observer_id="o", at=T0,
                                 evidence_refs=("e",))  # fmt: skip


# --- operational records --------------------------------------------------------------------


def _record(book, kind, subject, at, outcome="passed", observed=True):
    refs = ("e",) if observed else ()
    return book.record(kind, subject, FIXTURE, observed=observed, outcome=outcome,
                       observer_id="op", at=at, evidence_refs=refs)  # fmt: skip


def _to_canary(book, incident="inc-1", subject="release-A"):
    book.detect(incident, subject, "P0", "op", T0)
    for state in ("contained", "assessed", "recovering", "scoped_canary"):
        book.advance(incident, state, "op", T0, evidence_class=FIXTURE)


def test_a_canary_and_review_from_before_the_detection_never_resolve_it():
    """Review MAJOR-4, audit M6."""
    book = OperationalBook()
    _record(book, "canary", "release-A", T0 - timedelta(days=30))
    _record(book, "incident_review", "inc-1", T0 - timedelta(days=29))
    _to_canary(book)
    later = T0 + timedelta(hours=1)
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        book.advance("inc-1", "resolved", "op", later, evidence_class=FIXTURE)
    _record(book, "canary", "release-A", T0 + timedelta(minutes=5))
    with pytest.raises(OperationalRefused, match="review_unobserved"):
        book.advance("inc-1", "resolved", "op", later, evidence_class=FIXTURE)
    canary_at = T0 + timedelta(minutes=5)
    _record(book, "incident_review", "inc-1", canary_at)  # not after the canary
    with pytest.raises(OperationalRefused, match="review_unobserved"):
        book.advance("inc-1", "resolved", "op", later, evidence_class=FIXTURE)


def test_a_resolved_incident_keeps_its_class_and_evidence():
    """Review MAJOR-4: the class it was resolved under and the records it relied on."""
    book = OperationalBook()
    _to_canary(book)
    canary = _record(book, "canary", "release-A", T0 + timedelta(minutes=5))
    review = _record(book, "incident_review", "inc-1", T0 + timedelta(minutes=6))
    done = book.advance("inc-1", "resolved", "op", T0 + timedelta(hours=1),
                        evidence_class=FIXTURE)  # fmt: skip
    assert (done.state, done.resolved_class) == ("resolved", FIXTURE)
    assert done.resolved_on == (canary.sequence, review.sequence)
    assert book.incident("inc-1").resolved_class == FIXTURE


@pytest.mark.parametrize(
    ("outcome", "observed"), [("failed", False), ("unknown", True), ("failed", True)]
)
def test_a_later_failed_or_unobserved_canary_invalidates_a_pass(outcome, observed):
    """Audit M6: an earlier pass never stays green."""
    book = OperationalBook()
    _record(book, "canary", "r", T0)
    assert book.passes("canary", "r", FIXTURE)
    _record(book, "canary", "r", T0 + timedelta(hours=1), outcome=outcome, observed=observed)
    assert not book.passes("canary", "r", FIXTURE)


def test_a_later_design_failure_of_another_class_still_invalidates():
    book = OperationalBook()
    _record(book, "canary", "r", T0)
    book.record("canary", "r", "design", observed=False, outcome="failed", observer_id="p",
                at=T0 + timedelta(hours=1))  # fmt: skip
    assert not book.passes("canary", "r", FIXTURE)


# --- licenses and public artifacts ----------------------------------------------------------


class Authorizing:
    def authorization(self, artifact_digest):
        return PublicationAuthorization(artifact_digest, "publisher", "dest", T0 + timedelta(1))


def _inventory():
    inventory = LicenseInventory()
    inventory.record(LicenseEntry("software", "engine", "1", "MIT", None, None))
    return inventory


def _check(*files, digest=None, publications=None):
    files = tuple(files)
    manifest = ArtifactManifest(digest or manifest_digest(files), files, "deployer")
    return check_public_artifact(manifest, _inventory(), publications or Authorizing(), T0)


def _software(path):
    return ArtifactFile(path, hexdigest(path), "software", "engine", "1")


@pytest.mark.parametrize(
    "path",
    [
        "docs//research/D2_artifacts/private/p31.json",
        "docs/research/D2_artifacts//private/p31.json",
        "docs/research/d2_artifacts/PRIVATE/p31.json",
        "docs\\research\\D2_artifacts\\private\\p31.json",
        "docs/research/C11_artifacts/x/private\u200b/a.json",
        "docs/./research/x/../C11_artifacts/y/private/a.json",
        "/docs/research/D2_artifacts/private/p31.json",
    ],
)
def test_a_held_path_spelled_differently_is_still_held(path):
    """Review MINOR-6, audit M7."""
    assert "restricted_data" in _check(_software(path))


def test_normalization_collapses_every_spelling():
    assert normalize_path("Docs\\\\Research/./x/../D2_artifacts//Private\u200b/a") == (
        "docs/research/d2_artifacts/private/a"
    )


@pytest.mark.parametrize(
    ("path", "category"),
    [
        ("data/customer-events.csv", "data"),
        ("engine/events.parquet", "data"),
        ("tests/fixtures/sample.json", "fixture"),
        ("engine/x.py", "software"),
    ],
)
def test_a_files_category_is_its_paths(path, category):
    assert path_category(path) == category


def test_a_data_file_never_rides_a_software_license():
    """Audit M7."""
    assert "category_mismatch" in _check(_software("data/customer-events.csv"))
    assert _check(_software("engine/x.py")) == ()


def test_the_manifest_is_checked():
    """Review MINOR-6, audit M7: an empty manifest, a repeated path and digests that do not
    reproduce the artifact digest are refused."""
    assert "manifest_empty" in _check(digest=hexdigest("a"))
    assert "manifest_empty" in _check()
    assert "artifact_digest_mismatch" in _check(_software("engine/x.py"), digest=hexdigest("a"))
    twice = (_software("engine/x.py"), _software("engine//x.py"))
    assert "file_repeated" in _check(*twice)


def test_no_publication_still_refuses_everything():
    assert _check(_software("engine/x.py"), publications=NO_PUBLICATION) == (
        "publication_unauthorized",
    )
