"""Repair round 2 of the sandbox's fixture controls (ADR-149): path arguments of exactly the
built-in types, a strict import allowlist that covers the standard library, refusals that end
the child whatever building their record does, and a completion record the entry point cannot
simply write itself (AC6, G3-SEC-08).

Every refused vector here was a reproduced escape that ended ``Completed``. These stay engineered
fixture controls, not an isolation boundary (``FIXTURE_BYPASSES``; the OS sandbox is OPS04's,
D-SEC01-1). Directories outside scratch are synthetic (``tmp_path``), never a checkout path.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from engine.parser_sandbox import (
    FIXTURE_CONTROLS,
    Completed,
    Crashed,
    Rejected,
    SandboxOutcome,
    bootstrap,
)

Run = Callable[..., SandboxOutcome]
SECRET = b'{"token": "s3cret"}'
IMPORTS = "tests.support.sandbox_imports"


def no_output(outcome: SandboxOutcome) -> bool:
    return not hasattr(outcome, "output") and getattr(outcome, "quarantine", False) is True


@pytest.fixture
def outside(tmp_path: Path) -> Path:
    """A synthetic directory outside scratch holding a secret and a held-looking file."""
    directory = tmp_path / "outside"
    directory.mkdir()
    (directory / "secret.json").write_bytes(SECRET)
    (directory / "held.json").write_bytes(b"{}")
    return directory


def untouched(directory: Path) -> bool:
    return sorted(p.name for p in directory.iterdir()) == ["held.json", "secret.json"]


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    "entrypoint",
    [
        "subclass_write_outside",
        "subclass_read_outside",
        "bytes_subclass_read_outside",
        "subclass_list_outside",
        "bytes_subclass_list_outside",
        "subclass_rename_outside",
        "bytes_subclass_rename_outside",
        "subclass_stat_outside",
        "subclass_symlink_target",
        "pathlike_outside_scratch",
    ],
)
def test_a_path_argument_that_is_not_exactly_text_is_refused(
    sandbox: Run, outside: Path, entrypoint: str
) -> None:
    """A ``str`` or ``bytes`` subclass that lies to ``os.path.join`` or ``os.fsdecode`` is never
    judged by its own methods: writes, renames, reads, listings, stats and symlink targets
    through one are refused, and nothing outside scratch is read, listed or created. A caller's
    ``os.PathLike`` is judged by what ``os.fspath`` gives."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome), outcome
    assert "s3cret" not in outcome.reason and "held.json" not in outcome.reason
    assert untouched(outside)


def test_an_os_pathlike_inside_scratch_still_works(sandbox: Run) -> None:
    """Positive control: ``pathlib`` and a caller's ``os.PathLike`` naming a scratch file work."""
    outcome = sandbox("pathlike_inside_scratch")
    assert isinstance(outcome, Completed), outcome
    assert outcome.output == b"inside6"


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused"),
    [
        pytest.param("unrenderable_read", "read", id="raising-str-path"),
        pytest.param("unrenderable_import", "import", id="raising-str-module-name"),
        pytest.param("refusal_record_unbuildable", "os.system", id="broken-record-encoder"),
        pytest.param("audit_event_the_hook_cannot_judge", "os.symlink", id="unjudgeable-event"),
    ],
)
def test_a_refusal_ends_the_child_even_when_its_record_cannot_be_built(
    sandbox: Run, outside: Path, entrypoint: str, refused: str
) -> None:
    """A path or module name whose ``__str__`` raises, a broken JSON encoder or an event the
    hook cannot judge no longer turns a refusal into an exception the entry point catches and
    carries on from: the fixed-format marker is written first and the child ends from a
    ``finally``."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome), outcome
    assert outcome.reason.startswith(refused)


@pytest.mark.threat("G3-SEC-08")
def test_a_report_line_that_cannot_be_parsed_is_a_refusal(sandbox: Run) -> None:
    """A line on the report descriptor that is not a JSON object (a torn marker, or text the
    entry point wrote) makes the run refused, never ignored."""
    outcome = sandbox("unreadable_report_line")
    assert isinstance(outcome, Rejected) and outcome.reason == "report_unreadable"


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize("entrypoint", ["forged_completion", "exit_before_completion"])
def test_completion_needs_the_bootstrap_record_with_the_runs_token(
    sandbox: Run, entrypoint: str
) -> None:
    """Exit 0 with output is not completion: without the bootstrap's completion record carrying
    this run's token (a forged ``{"done": true}`` or an early ``os._exit(0)``) the run crashed
    and publishes nothing."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Crashed) and outcome.returncode == 0 and no_output(outcome)


@pytest.fixture
def shm_name() -> Iterator[str]:
    """A unique POSIX shared-memory name, unlinked afterwards if a run made it."""
    import _posixshmem  # type: ignore[import-not-found]

    name = f"/enargeia-test-{secrets.token_hex(6)}"
    yield name
    try:
        _posixshmem.shm_unlink(name)
    except FileNotFoundError:
        pass
    else:
        pytest.fail(f"the run left the shared-memory object {name}")


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    "entrypoint",
    [
        pytest.param(f"{IMPORTS}.sqlite_connect:run", id="sqlite3"),
        pytest.param(f"{IMPORTS}.readline_history:run", id="readline"),
        pytest.param(f"{IMPORTS}.dbm_open:run", id="dbm"),
        pytest.param("dbm_write_outside", id="_dbm-during-the-parse"),
        pytest.param("posix_mkfifo_outside", id="posix.mkfifo"),
        pytest.param("posix_mknod_outside", id="posix.mknod"),
        pytest.param("posix_stat_outside", id="posix.stat"),
        pytest.param("statvfs_outside", id="os.statvfs"),
        pytest.param("pathconf_outside", id="os.pathconf"),
        pytest.param("builtin_module_without_import", id="_imp.create_builtin"),
        pytest.param("extension_module_without_import", id="_imp.create_dynamic"),
        pytest.param("extension_module_from_scratch", id="extension-from-scratch"),
        pytest.param("rebound_allowlist_then_import", id="rebound-globals-and-builtins"),
        pytest.param("meta_path_removed_then_import", id="meta-path-finder-removed"),
    ],
)
def test_unaudited_standard_library_primitives_are_refused(
    sandbox: Run, outside: Path, entrypoint: str
) -> None:
    """The standard library is not admitted wholesale: ``sqlite3``, ``readline``, ``dbm`` and
    other modules whose file access raises no refused audit event are off the allowlist, also
    when created straight from ``_imp`` or after the bootstrap's globals, a built-in or the
    meta-path finder were rewritten; the ``posix`` names of the wrapped ``os`` functions are
    wrapped too. Nothing appears outside scratch."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome), outcome
    assert untouched(outside)


@pytest.mark.threat("G3-SEC-08")
def test_a_shared_memory_object_cannot_be_created(sandbox: Run, shm_name: str) -> None:
    """``_posixshmem`` is off the allowlist: no shared-memory object outlives the run."""
    outcome = sandbox(f"{IMPORTS}.shared_memory:run", shm_name.encode())
    assert isinstance(outcome, Rejected) and outcome.reason.startswith("import")


def test_the_allowlist_admits_no_known_unaudited_module() -> None:
    """The standard-library allowlist is exact names, and none of the modules the re-review
    showed acting without a refused event is on it."""
    allowlist = bootstrap.STDLIB_IMPORTS
    for name in (
        "_dbm", "dbm", "_gdbm", "sqlite3", "_sqlite3", "readline", "_posixshmem",
        "multiprocessing", "multiprocessing.shared_memory", "mmap", "ctypes", "_ctypes",
        "syslog", "_interpreters", "socket", "_socket", "pickle", "subprocess", "zipimport",
        "runpy", "tempfile", "gc",
    ):  # fmt: skip
        assert name not in allowlist, name


def test_the_shipped_parsers_still_run_under_the_allowlist(sandbox: Run) -> None:
    """Positive controls: the strict-JSON entry point and an XML entry point that imports what
    it needs up front complete."""
    from engine.parser_sandbox import STRICT_JSON

    json_run = sandbox(STRICT_JSON, b'{"id": "00123", "v": null}')
    assert isinstance(json_run, Completed), json_run
    xml_run = sandbox(f"{IMPORTS}.xml_parser:run", b"<a><b/></a>")
    assert isinstance(xml_run, Completed) and xml_run.output == b"a:1", xml_run


def test_the_report_states_what_the_controls_judge_and_what_they_do_not() -> None:
    """The fixture-control texts claim only audited operations, and the bypass classes are
    listed, never presented as stopped."""
    from engine.parser_sandbox import FIXTURE_BYPASSES

    assert "not stopped" in FIXTURE_CONTROLS["writes_outside_scratch"]
    assert "audited" in FIXTURE_CONTROLS["reads_outside_roots"]
    assert any("closures, frames" in line for line in FIXTURE_BYPASSES)
    assert any("second thread" in line for line in FIXTURE_BYPASSES)
    assert not any("impossible" in text for text in FIXTURE_CONTROLS.values())


@pytest.mark.threat("G3-SEC-08")
def test_the_output_bound_has_a_ceiling() -> None:
    """``output_bytes`` (which G3 does not bound) is capped at ``OUTPUT_CEILING``, the parser
    memory bound, because the parent buffers the output: a larger value is refused at
    construction and clamped by ``effective``."""
    from engine.parser_sandbox import OUTPUT_CEILING, SandboxLimits, SandboxRefused
    from engine.security import LIMITS
    from tests.engine.parser_sandbox.support import SANDBOX_DEFAULTS

    assert LIMITS.parser_memory_bytes == OUTPUT_CEILING
    with pytest.raises(SandboxRefused) as refused:
        SandboxLimits(**{**SANDBOX_DEFAULTS, "output_bytes": OUTPUT_CEILING + 1})
    assert refused.value.code == "invalid_limits"
    clamped = SandboxLimits.effective(**{**SANDBOX_DEFAULTS, "output_bytes": 2**62})
    assert clamped.output_bytes == OUTPUT_CEILING
