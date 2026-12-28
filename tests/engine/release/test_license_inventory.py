"""Separate software, data and fixture inventories and the exact public-artifact release control:
restricted data, secret-bearing locators and unpermitted samples are refused, and public G7
activation stays conditional (OPS04 AC5; REQ-POL-0010)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.release import (
    NO_PUBLICATION,
    ArtifactFile,
    ArtifactManifest,
    LicenseEntry,
    LicenseInventory,
    PublicationAuthorization,
    check_public_artifact,
    software_from_lock,
)
from engine.release.licenses import LicenseRefused, manifest_digest
from tests.engine.release.support import T0, hexdigest
from tests.support.paths import REPO_ROOT

DIGEST = hexdigest("public-artifact")


class Publications:
    def __init__(self, authorization=None):
        self.answer = authorization

    def authorization(self, artifact_digest):
        return self.answer


def authorization(**changes):
    base = PublicationAuthorization(DIGEST, "publisher", "destination-1", T0 + timedelta(days=1))
    return replace(base, **changes)


@pytest.fixture
def inventory():
    book = LicenseInventory()
    book.record(LicenseEntry("software", "django", "5.2.19", "BSD-3-Clause", None, None))
    book.record(LicenseEntry("software", "unknown-lib", "1.0", None, None, None))
    book.record(LicenseEntry("data", "permits", "1", None, "rights-1", True))
    book.record(LicenseEntry("data", "restricted", "1", None, "rights-2", False))
    book.record(LicenseEntry("fixture", "sample", "1", None, None, None))
    book.record(LicenseEntry("fixture", "permitted-sample", "1", None, "rights-3", True))
    return book


def file(path, category="software", name="django", version="5.2.19", locator=None):
    return ArtifactFile(path, hexdigest(path), category, name, version, locator)


def manifest(*files, products=()):
    """A manifest whose artifact digest its files reproduce (ADR-222 §5)."""
    return ArtifactManifest(manifest_digest(files), tuple(files), "deployer", products)


def check(inventory, m, publications=None):
    answer = Publications(authorization(artifact_digest=m.artifact_digest))
    return check_public_artifact(m, inventory, publications or answer, T0)


def test_a_clean_authorized_artifact_may_be_published(inventory):
    m = manifest(file("engine/x.py"), file("data/a.json", "data", "permits", "1"),
                 file("tests/fixtures/f.json", "fixture", "permitted-sample", "1"))  # fmt: skip
    assert check(inventory, m) == ()


def test_the_shipped_publication_source_authorizes_nothing(inventory):
    assert check(inventory, manifest(file("engine/x.py")), NO_PUBLICATION) == (
        "publication_unauthorized",
    )


def test_the_inventories_are_separate(inventory):
    """A software license never stands for a data or fixture right."""
    with pytest.raises(LicenseRefused, match="data_entry_with_software_license"):
        inventory.record(LicenseEntry("data", "x", "1", "MIT", None, None))
    with pytest.raises(LicenseRefused, match="software_entry_with_data_rights"):
        inventory.record(LicenseEntry("software", "x", "1", "MIT", "rights-1", True))
    m = manifest(file("data/django.json", "data", "django", "5.2.19"))
    assert check(inventory, m) == ("file_uninventoried",)
    assert {e.name for e in inventory.entries("data")} == {"permits", "restricted"}


def test_a_recorded_entry_is_never_rewritten(inventory):
    with pytest.raises(LicenseRefused, match="entry_recorded"):
        inventory.record(LicenseEntry("data", "restricted", "1", None, "rights-2", True))
    with pytest.raises(LicenseRefused, match="category_unknown"):
        inventory.record(LicenseEntry("customer", "x", "1", None, None, None))


@pytest.mark.parametrize(
    ("artifact_file", "reason"),
    [
        (file("engine/y.py", name="unknown-lib", version="1.0"), "license_unknown"),
        (file("data/b.json", "data", "restricted", "1"), "data_rights_unpermitted"),
        (file("tests/fixtures/s.json", "fixture", "sample", "1"), "sample_unpermitted"),
        (file("docs/research/C11_artifacts/x/private/a.json"), "restricted_data"),
        (file("docs/research/D2_artifacts/private/receipt.zip"), "restricted_data"),
        (
            file("engine/z.py", locator="https://user:pw@example.invalid/x"),
            "secret_bearing_locator",
        ),
        (
            file("engine/z.py", locator="https://example.invalid/x?token=abc"),
            "secret_bearing_locator",
        ),
        (file("deploy/.env"), "secret_bearing_locator"),
        (file("deploy/server.pem"), "secret_bearing_locator"),
        (file("engine/q.py", category="customer"), "file_uninventoried"),
    ],
)
def test_each_prohibited_content_case_is_refused(inventory, artifact_file, reason):
    assert reason in check(inventory, manifest(artifact_file))


def test_no_customer_or_payment_product_is_activated(inventory):
    m = manifest(file("engine/x.py"), products=("payment",))
    assert check(inventory, m) == ("product_not_activated",)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"artifact_digest": hexdigest("other")}, "publication_artifact_mismatch"),
        ({"expires_at": T0}, "publication_expired"),
        ({"publisher_id": "deployer"}, "publisher_is_deployer"),
    ],
)
def test_publication_is_authorized_for_exactly_this_artifact(inventory, changes, reason):
    m = manifest(file("engine/x.py"))
    changes = {"artifact_digest": m.artifact_digest, **changes}
    assert check(inventory, m, Publications(authorization(**changes))) == (reason,)


def test_an_unanswering_publication_source_authorizes_nothing(inventory):
    class Broken:
        def authorization(self, artifact_digest):
            raise TimeoutError

    assert check(inventory, manifest(file("engine/x.py")), Broken()) == (
        "publication_unauthorized",
    )
    assert check(inventory, manifest(file("engine/x.py")), Publications({"yes": True})) == (
        "publication_unauthorized",
    )


def test_the_lock_seeds_the_software_inventory_with_unknown_licenses():
    book = LicenseInventory()
    count = software_from_lock((REPO_ROOT / "uv.lock").read_bytes(), book)
    assert count == len(book.entries("software")) > 10
    django = book.entry("software", "django", "5.2.19")
    assert django is not None and django.license_id is None
    assert not {"stripe", "svix"} & {e.name for e in book.entries("software")}
