"""Installation evidence names where the packaged SQL lives: evidence with an old path is refused.

``artifact_path`` is a binding field of the installation evidence. It names where the packaged
bytes live in the repository and was re-pinned when the SQL moved to ``engine/database``; the
content identity (SHA-256, lengths, statement counts, sequence digests) did not change. Evidence
recorded with a path from before the move no longer verifies, and each evidence verifier refuses
it with its existing error (ADR-069 §5). The old paths below are the input of these tests.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.database import core_contract, storage
from tests.support.paths import REPO_ROOT

pytestmark = pytest.mark.pg

# The paths the packaged SQL had before it moved (retained references, ADR-069 §5).
OLD_BASE_PATH = "engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql"
OLD_TAIL_PATH = "engine/foundation/fund01_2/sql/j1_tail_lines_1214_1853.sql"
OLD_OVERLAY_PATH = "engine/foundation/fund02_1/sql/platform_overlay.sql"
OLD_ENGINE_STORAGE_PATH = "engine/foundation/fund02_1/sql/d201_schema.sql"


def _core_record(core_contract_db: Any) -> dict[str, Any]:
    record = json.loads(core_contract_db.evidence.to_json())
    assert isinstance(record, dict)
    return record


def _storage_record(storage_db: Any) -> dict[str, Any]:
    record = json.loads(storage_db.evidence.to_json())
    assert isinstance(record, dict)
    return record


def test_current_evidence_names_the_current_paths_and_verifies(
    core_contract_db: Any, storage_db: Any
) -> None:
    """Positive control: evidence of a fresh installation names today's paths, the files are
    there, and both verifiers accept it."""
    core = _core_record(core_contract_db)
    assert core["manifest"]["base_binding"]["artifact_path"] == core_contract.BASE.artifact_path
    assert core["manifest"]["tail"]["artifact_path"] == core_contract.TAIL.artifact_path
    core_contract.verify_installation_evidence(core)
    stored = _storage_record(storage_db)
    paths = [a["artifact_path"] for a in stored["artifacts"]]
    assert paths == [a.artifact_path for a in storage.STORAGE_ARTIFACTS]
    storage.verify_installation_evidence(stored)
    current = [core_contract.BASE.artifact_path, core_contract.TAIL.artifact_path, *paths]
    old = [OLD_BASE_PATH, OLD_TAIL_PATH, OLD_OVERLAY_PATH, OLD_ENGINE_STORAGE_PATH]
    assert all((REPO_ROOT / path).is_file() for path in current)
    assert not any((REPO_ROOT / path).exists() for path in old)


def test_core_contract_evidence_with_the_old_base_path_is_refused(core_contract_db: Any) -> None:
    """The base binding is re-verified against the packaged base, so the old base path fails
    with the base's binding error, naming the field."""
    record = _core_record(core_contract_db)
    record["manifest"]["base_binding"]["artifact_path"] = OLD_BASE_PATH
    with pytest.raises(core_contract.BaseIntegrityError, match=r"\['artifact_path'\]"):
        core_contract.verify_installation_evidence(record)


def test_core_contract_evidence_with_the_old_tail_path_is_refused(core_contract_db: Any) -> None:
    """The recorded manifest must equal today's manifest record, which names the tail's path."""
    record = _core_record(core_contract_db)
    record["manifest"]["tail"]["artifact_path"] = OLD_TAIL_PATH
    with pytest.raises(ValueError, match="evidence manifest does not match"):
        core_contract.verify_installation_evidence(record)


@pytest.mark.parametrize(
    ("index", "old_path"),
    [
        pytest.param(0, OLD_OVERLAY_PATH, id="platform-overlay"),
        pytest.param(1, OLD_ENGINE_STORAGE_PATH, id="engine-storage"),
    ],
)
def test_storage_evidence_with_an_old_artifact_path_is_refused(
    storage_db: Any, index: int, old_path: str
) -> None:
    """Each recorded artifact must equal today's artifact record, path included, so evidence
    whose only difference is the old path is refused."""
    record = _storage_record(storage_db)
    record["artifacts"][index]["artifact_path"] = old_path
    with pytest.raises(ValueError, match="artifacts do not match"):
        storage.verify_installation_evidence(record)
