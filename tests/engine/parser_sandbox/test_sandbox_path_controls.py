"""The sandbox's file controls judge every path the way the kernel will: both ends of a rename
or link, a symlink's target from the link's own directory, ``..`` after a symlink, no
``dir_fd`` or directory descriptor, no change of working directory, and no listing or ``stat``
of a directory outside the readable roots (AC6, G3-SEC-08).

Every vector here was a reproduced escape. These remain engineered fixture controls, not an
isolation boundary (ADR-148; the OS sandbox is OPS04's, D-SEC01-1). The directories outside
scratch are synthetic (``tmp_path``), never a real checkout path.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path

import pytest

from engine.parser_sandbox import Rejected, SandboxOutcome
from tests.support.paths import REPO_ROOT

Run = Callable[..., SandboxOutcome]
SECRET = b'{"token": "s3cret"}'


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


@pytest.fixture
def run_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run directories are made under ``tmp_path/t``, with a secret two levels above scratch."""
    parent = tmp_path / "t"
    parent.mkdir()
    (parent / "secret.json").write_bytes(SECRET)
    monkeypatch.setattr(tempfile, "tempdir", str(parent))
    return parent


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused", "left"),
    [
        pytest.param("rename_out_of_scratch", "os.rename", "renamed.bin", id="rename"),
        pytest.param("replace_out_of_scratch", "os.rename", "replaced.bin", id="replace"),
        pytest.param("hard_link_out_of_scratch", "os.link", "linked.bin", id="hard-link"),
        pytest.param("symlink_placed_out_of_scratch", "os.symlink", "sym", id="symlink-placed"),
        pytest.param("mkfifo_outside", "create", "fifo", id="fifo"),
    ],
)  # fmt: skip
def test_every_path_argument_must_stay_in_scratch(
    sandbox: Run, outside: Path, entrypoint: str, refused: str, left: str
) -> None:
    """The destination of a rename, replace or hard link, and where a symlink or FIFO is
    placed, are checked like the source: outside scratch is refused and nothing appears."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(refused)
    assert not (outside / left).exists() and not (outside / left).is_symlink()


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    "entrypoint",
    [
        "hard_link_into_scratch",
        "symlink_to_absolute_target",
        "symlink_relative_to_its_own_directory",
    ],
)
def test_a_link_cannot_lead_out_of_scratch(sandbox: Run, outside: Path, entrypoint: str) -> None:
    """A hard link of an outside file, or a symlink whose target (resolved from the link's own
    directory) is outside scratch, is refused when it is made: the secret is never read."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(("os.link", "os.symlink"))


def test_a_symlink_target_is_resolved_from_the_links_own_directory(sandbox: Run) -> None:
    """Positive control: ``a/b/lnk -> ../c.json`` stays inside scratch from the link's own
    directory (``a/c.json``), so it is allowed and read, though from the working directory the
    same text would leave scratch."""
    from engine.parser_sandbox import Completed

    outcome = sandbox("symlink_inside_from_its_own_directory")
    assert isinstance(outcome, Completed) and outcome.output == b'{"inside": true}'


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    "entrypoint", ["symlink_moved_out_by_a_rename", "symlink_through_a_parent_link"]
)
def test_a_read_is_judged_where_the_kernel_resolves_it(
    sandbox: Run, run_parent: Path, entrypoint: str
) -> None:
    """A link made pointing inside scratch and then moved so it points out, or ``..`` taken
    after a symlink, resolves above scratch: the read is refused, the secret not published."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith("read: ")


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused"),
    [
        pytest.param("directory_descriptor_write", "open_directory", id="package-dir-fd"),
        pytest.param("scratch_directory_descriptor", "open_directory", id="scratch-dir-fd"),
        pytest.param("dir_fd_argument", "os.remove", id="dir-fd-argument"),
        pytest.param("change_directory", "os.chdir", id="chdir"),
        pytest.param("chmod_through_descriptor", "os.chmod", id="change-through-fd"),
    ],
)  # fmt: skip
def test_no_descriptor_or_working_directory_can_move_a_relative_path(
    sandbox: Run, entrypoint: str, refused: str
) -> None:
    """A relative path is judged from the pinned working directory, so nothing may move it:
    opening a directory (the only way to get a ``dir_fd``), a ``dir_fd`` argument, ``chdir``
    and a change made through a descriptor are each refused."""
    outcome = sandbox(entrypoint)
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(refused)
    assert not (REPO_ROOT / "tests" / "support" / "escaped.txt").exists()


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize(
    ("entrypoint", "refused"),
    [
        pytest.param("list_outside", "list", id="listdir"),
        pytest.param("scandir_outside", "list", id="scandir"),
        pytest.param("walk_outside", "list", id="walk"),
        pytest.param("glob_outside", "list", id="glob"),
        pytest.param("stat_outside", "stat", id="stat"),
        pytest.param("exists_outside", "stat", id="exists"),
    ],
)  # fmt: skip
def test_names_outside_the_readable_roots_are_not_visible(
    sandbox: Run, outside: Path, entrypoint: str, refused: str
) -> None:
    """Listing or stat-ing a directory outside scratch, the input, the standard library and
    the allowed packages is refused, so a held file's name is never visible to a parser (a
    ``stat`` refusal names only the path the parser itself guessed)."""
    outcome = sandbox(entrypoint, str(outside).encode())
    assert isinstance(outcome, Rejected) and no_output(outcome)
    assert outcome.reason.startswith(refused)
    if refused == "list":
        assert "held.json" not in outcome.reason
