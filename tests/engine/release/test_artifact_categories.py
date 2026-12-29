"""A public artifact file's category comes from its file name's extensions wherever it sits;
an unknown extension is refused, never software by default (ADR-223 §8)."""

from __future__ import annotations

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
)
from engine.release.licenses import manifest_digest, path_category
from tests.engine.release.support import T0, hexdigest


class Authorizing:
    def authorization(self, artifact_digest):
        return PublicationAuthorization(artifact_digest, "publisher", "dest", T0 + timedelta(1))


def inventory():
    found = LicenseInventory()
    found.record(LicenseEntry("software", "engine", "1", "MIT", None, None))
    found.record(LicenseEntry("data", "events", "1", None, "rights-1", True))
    return found


def check(*files, publications=None):
    manifest = ArtifactManifest(manifest_digest(files), tuple(files), "deployer")
    return check_public_artifact(manifest, inventory(), publications or Authorizing(), T0)


def software(path):
    return ArtifactFile(path, hexdigest(path), "software", "engine", "1")


PROBES = ["exports/customer-events.csv.gz", "exports/customers.json", "dumps/events.sql",
          "archive/events.zip"]  # fmt: skip


@pytest.mark.parametrize("path", PROBES)
def test_a_data_file_outside_a_data_directory_never_rides_a_software_license(path):
    """Re-review MINOR-3: each probe path published as software."""
    assert path_category(path) == "data"
    assert "category_mismatch" in check(software(path))


EXTENSIONS = [".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".parquet", ".sql", ".zip", ".gz",
              ".xlsx", ".geojson", ".sqlite", ".db", ".arrow", ".feather"]  # fmt: skip


@pytest.mark.parametrize("extension", EXTENSIONS)
@pytest.mark.parametrize("where", ["x", "engine/release/x", "a/b/c/d/x"])
def test_every_data_extension_is_data_wherever_it_sits(extension, where):
    assert path_category(where + extension) == "data"
    assert path_category(where + extension.upper()) == "data"


@pytest.mark.parametrize(
    "path",
    ["a/x.csv.gz", "a/x.json.zip", "a/x.tar.gz", "a/v1.2.parquet", "a/x.json.txt", "a/x.sql.enc"],
)
def test_a_compound_extension_is_data(path):
    """Any suffix counts, not only the last (``x.json.txt`` is data, not software)."""
    assert path_category(path) == "data"


@pytest.mark.parametrize("path", ["bin/tool.exe", "deploy/run", "a/x.unknownext", "deploy/.env"])
def test_an_unknown_extension_is_refused_never_software(path):
    assert path_category(path) is None
    assert "category_unknown" in check(software(path))


@pytest.mark.parametrize("path", ["engine/x.py", "frontend/src/a.tsx", "LICENSE", "docs/a.md"])
def test_software_stays_software(path):
    assert path_category(path) == "software"
    assert check(software(path)) == ()


def test_no_publication_still_refuses_a_permitted_data_file():
    data = ArtifactFile("exports/events.csv.gz", hexdigest("e"), "data", "events", "1")
    assert check(data) == ()
    assert check(data, publications=NO_PUBLICATION) == ("publication_unauthorized",)
