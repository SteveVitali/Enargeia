"""The one migration lock, the one runner, the one statement executor and the one error base.

The lock key is a frozen identifier: its preimage bytes and value never change, so an old and a
new installer exclude each other (ADR-069 §6). Every setup step that changes the database runs
through ``run_migration`` (idle non-autocommit connection, one transaction, the lock, commit
only on success), and no other module takes the lock, sets the isolation level or derives a key
(ADR-080). Every error the database package raises derives from ``MigrationError`` and keeps its
original built-in base.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import inspect
import pkgutil
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import psycopg
import pytest
from psycopg.pq import TransactionStatus

import engine.database as database
import engine.database.core_contract.installer as core_contract_installer
import engine.database.isolation as isolation
import engine.database.row_security.installer as row_security_installer
import engine.database.storage.installer as storage_installer
from engine.database import migration
from engine.database.migration import (
    MIGRATION_LOCK_KEY,
    READ_COMMITTED,
    CatalogReadError,
    MigrationError,
    SqlStep,
    execute_statements,
    numbered_steps,
    one_row,
    run_migration,
)
from engine.database.sql_script import split_statements

# Deliberate independent copies of the frozen identifier, pinned here once (ADR-069 §6).
PREIMAGE = b"enargeia:fund01.2:j1-integrated-installation"
VALUE = -3357862077551910764
LOCK_SQL = "SELECT pg_advisory_xact_lock(%s)"

PACKAGE = Path(database.__file__).parent
RUNNER = Path(migration.__file__)
# The setup steps that change the database, named by module object (a move updates the import).
STEP_MODULES = (core_contract_installer, storage_installer, isolation, row_security_installer)


def test_the_lock_key_is_the_pinned_value_of_the_pinned_preimage() -> None:
    """The key is the signed big-endian first eight bytes of SHA-256 of the frozen preimage, and
    equals the value recorded before the database package moved."""
    derived = int.from_bytes(hashlib.sha256(PREIMAGE).digest()[:8], "big", signed=True)
    assert derived == VALUE
    assert MIGRATION_LOCK_KEY == VALUE


# --- one runner: static ---------------------------------------------------------------------


def _package_sources() -> dict[Path, str]:
    files = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
    assert len(files) > 10  # the scan is not vacuous
    return {path: path.read_text(encoding="utf-8") for path in files}


def _string_constants(text: str) -> list[str]:
    return [
        node.value
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]


def runner_problems(sources: dict[Path, str], steps: dict[Path, str]) -> list[str]:
    """Where the lock, the isolation level or the lock key is handled outside the runner, or a
    step does not call ``run_migration``."""
    problems = []
    for path, text in sources.items():
        if path == RUNNER:
            continue
        for value in _string_constants(text):
            if "advisory" in value.lower():
                problems.append(f"{path.name} takes an advisory lock itself")
            if "SET TRANSACTION" in value.upper() or "transaction_isolation" in value.lower():
                problems.append(f"{path.name} sets the transaction isolation level itself")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign | ast.AnnAssign):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(t, ast.Name) and t.id == "MIGRATION_LOCK_KEY" for t in targets):
                    problems.append(f"{path.name} defines its own MIGRATION_LOCK_KEY")
    for path, text in steps.items():
        calls = [
            node
            for node in ast.walk(ast.parse(text))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "run_migration"
        ]
        if not calls:
            problems.append(f"{path.name} does not run through run_migration")
    return problems


def test_every_step_runs_through_the_one_runner_and_only_it_takes_the_lock() -> None:
    """The lock statement, the isolation level and the lock key live only in ``migration``;
    each setup step that changes the database calls ``run_migration``."""
    sources = _package_sources()
    steps = {Path(m.__file__ or ""): sources[Path(m.__file__ or "")] for m in STEP_MODULES}
    assert runner_problems(sources, steps) == []
    assert _string_constants(sources[RUNNER]).count(LOCK_SQL) == 1
    assert _string_constants(sources[RUNNER]).count(READ_COMMITTED) == 1


@pytest.mark.parametrize(
    ("seed", "reported"),
    [
        pytest.param(
            'conn.execute("SELECT pg_advisory_xact_lock(%s)", (1,))\n',
            "takes an advisory lock itself",
            id="own-lock",
        ),
        pytest.param(
            'conn.execute("SELECT pg_try_advisory_xact_lock(%s)", (1,))\n',
            "takes an advisory lock itself",
            id="own-try-lock",
        ),
        pytest.param(
            'conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")\n',
            "sets the transaction isolation level itself",
            id="own-isolation-level",
        ),
        pytest.param(
            "conn.execute(\"SELECT set_config('transaction_isolation', 'serializable', true)\")\n",
            "sets the transaction isolation level itself",
            id="own-isolation-setting",
        ),
        pytest.param(
            "MIGRATION_LOCK_KEY = 1\n", "defines its own MIGRATION_LOCK_KEY", id="own-key"
        ),
    ],
)
def test_the_runner_check_reports_a_seeded_second_lock(seed: str, reported: str) -> None:
    """Removal-sensitive control: a step that takes the lock, sets the isolation level or
    defines a key of its own is reported."""
    sources = _package_sources()
    step = Path(storage_installer.__file__ or "")
    seeded = {**sources, step: sources[step] + seed}
    problems = runner_problems(seeded, {step: seeded[step]})
    assert any(reported in p for p in problems), problems


def test_the_runner_check_reports_a_step_that_bypasses_the_runner() -> None:
    """Removal-sensitive control: a step module with no ``run_migration`` call is reported."""
    step = Path(isolation.__file__ or "")
    text = _package_sources()[step].replace("run_migration(", "run_elsewhere(")
    assert runner_problems({}, {step: text}) == [f"{step.name} does not run through run_migration"]


# --- one runner: behaviour on a recording connection ----------------------------------------


@dataclass
class _Info:
    transaction_status: TransactionStatus = TransactionStatus.IDLE


@dataclass
class RecordingConnection:
    """Records the SQL and transaction calls the runner makes; sends nothing anywhere."""

    autocommit: bool = False
    info: _Info = field(default_factory=_Info)
    calls: list[str] = field(default_factory=list)

    def execute(self, query: str, params: Any = None) -> None:
        self.calls.append(query if params is None else f"{query} {params}")

    def commit(self) -> None:
        self.calls.append("COMMIT")

    def rollback(self) -> None:
        self.calls.append("ROLLBACK")


class Refused(MigrationError, RuntimeError):
    pass


def _run(conn: RecordingConnection, step: Any = None, **options: Any) -> Any:
    def body(prepared: str) -> str:
        conn.calls.append(f"step({prepared})")
        return "result" if step is None else step()

    def prepare() -> str:
        conn.calls.append("prepare")
        return "prepared"

    kwargs: dict[str, Any] = {"commit": True, "refused": Refused, **options}
    return run_migration(conn, prepare, body, **kwargs)  # type: ignore[arg-type]


def test_the_runner_prepares_then_runs_one_locked_read_committed_transaction() -> None:
    """Order: prepare before any SQL, READ COMMITTED, the lock, the step, COMMIT."""
    conn = RecordingConnection()
    assert _run(conn) == "result"
    lock = f"{LOCK_SQL} ({MIGRATION_LOCK_KEY},)"
    assert conn.calls == ["prepare", READ_COMMITTED, lock, "step(prepared)", "COMMIT"]


def test_a_rehearsal_rolls_back_and_a_step_may_keep_the_connection_isolation_level() -> None:
    conn = RecordingConnection()
    _run(conn, commit=False, read_committed=False)
    lock = f"{LOCK_SQL} ({MIGRATION_LOCK_KEY},)"
    assert conn.calls == ["prepare", lock, "step(prepared)", "ROLLBACK"]


def test_any_exception_in_the_step_rolls_back_and_propagates() -> None:
    conn = RecordingConnection()

    def fail() -> str:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _run(conn, fail)
    assert conn.calls[-1] == "ROLLBACK" and "COMMIT" not in conn.calls


@pytest.mark.parametrize(
    ("autocommit", "status", "message"),
    [
        (True, TransactionStatus.IDLE, "refusing autocommit: the installation is one transaction"),
        (False, TransactionStatus.INTRANS, "must be idle so the installation is its own"),
        (False, TransactionStatus.INERROR, "(status INERROR)"),
    ],
)
def test_an_unusable_connection_is_refused_before_anything_runs(
    autocommit: bool, status: TransactionStatus, message: str
) -> None:
    conn = RecordingConnection(autocommit=autocommit, info=_Info(status))
    with pytest.raises(Refused, match=message.replace("(", r"\(").replace(")", r"\)")):
        _run(conn)
    assert conn.calls == []


@pytest.mark.parametrize(
    ("autocommit", "status"),
    [(True, TransactionStatus.IDLE), (False, TransactionStatus.INTRANS)],
)
def test_a_step_may_give_one_message_for_both_unusable_connections(
    autocommit: bool, status: TransactionStatus
) -> None:
    conn = RecordingConnection(autocommit=autocommit, info=_Info(status))
    with pytest.raises(Refused, match=r"^needs an idle connection$"):
        _run(conn, connection_refusal="needs an idle connection")
    assert conn.calls == []


# --- one statement executor and its seam ----------------------------------------------------


class _Failing(psycopg.Error):
    pass


@dataclass
class RecordingCursor:
    fail_on: str | None = None
    executed: list[bytes] = field(default_factory=list)

    def __enter__(self) -> RecordingCursor:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, query: bytes) -> None:
        if self.fail_on is not None and query == self.fail_on.encode():
            raise _Failing("boom")
        self.executed.append(query)


@dataclass
class CursorConnection:
    cur: RecordingCursor

    def cursor(self) -> RecordingCursor:
        return self.cur


def test_the_executor_runs_steps_in_order_and_names_the_failing_label() -> None:
    """A server error becomes the step's error naming the label, chained to the server error;
    later statements are not sent."""
    cur = RecordingCursor(fail_on="SELECT 2;")
    steps = [SqlStep("first", "SELECT 1;"), SqlStep("second", "SELECT 2;"), SqlStep("x", "S;")]
    with pytest.raises(Refused, match=r"^second failed; rolled back: boom$") as raised:
        execute_statements(CursorConnection(cur), steps, Refused)  # type: ignore[arg-type]
    assert isinstance(raised.value.__cause__, _Failing)
    assert cur.executed == [b"SELECT 1;"]


def test_numbered_steps_label_each_statement_by_ordinal_and_line() -> None:
    statements = split_statements("SELECT 1;\n\nSELECT 2;\n", first_line=10)
    assert [(s.label, s.sql) for s in numbered_steps(statements, "art ")] == [
        ("art statement 1 (line 10)", "SELECT 1;"),
        ("art statement 2 (line 12)", "SELECT 2;"),
    ]


def test_one_row_refuses_an_empty_result() -> None:
    """The explicit check that replaced ``assert row is not None`` on catalog rows."""

    class Empty:
        def execute(self, query: str, params: Any = None) -> Empty:
            return self

        def fetchone(self) -> None:
            return None

    with pytest.raises(CatalogReadError, match="returned no row"):
        one_row(Empty(), "SELECT current_database()")  # type: ignore[arg-type]


# --- one error base, no assert --------------------------------------------------------------

# The built-in base each database error had before the shared base existed (ADR-080): callers
# that catch ``ValueError`` or ``RuntimeError`` still catch exactly the same errors.
ORIGINAL_BUILTIN_BASE = {
    "SqlSplitError": ValueError,
    "BaseIntegrityError": ValueError,
    "ManifestIntegrityError": ValueError,
    "StorageArtifactIntegrityError": ValueError,
    "RoleBindingError": ValueError,
    "InstallationEvidenceError": ValueError,
    "CatalogReadError": RuntimeError,
    "IncompleteInstallationError": RuntimeError,
    "InstallationRefusedError": RuntimeError,
    "InstallationFailedError": RuntimeError,
    "InstallationVerificationError": RuntimeError,
    "StorageInstallationRefusedError": RuntimeError,
    "StorageInstallationFailedError": RuntimeError,
    "StorageVerificationError": RuntimeError,
    "IsolationRefusedError": RuntimeError,
    "IsolationVerificationError": RuntimeError,
    "TenantContextError": RuntimeError,
    "RowSecurityRefusedError": RuntimeError,
    "RowSecurityFailedError": RuntimeError,
    "RowSecurityVerificationError": RuntimeError,
    # The policy-registry journal installer (OPS04, B71, ADR-219; table extended ADR-222).
    "PolicyRegistryRefusedError": RuntimeError,
    "PolicyRegistryFailedError": RuntimeError,
    "PolicyRegistryVerificationError": RuntimeError,
    "_PreStateUnavailableError": RuntimeError,
    # The durable identity records (ADR-215, ADR-216 §R2).
    "_Refused": RuntimeError,
    "IdentityRecordsConfigurationError": ValueError,
    "IdentityChangeTypeError": TypeError,
}


def _package_modules() -> list[ModuleType]:
    names = [m.name for m in pkgutil.walk_packages(database.__path__, f"{database.__name__}.")]
    modules = [importlib.import_module(name) for name in names]
    assert len(modules) > 10
    return modules


def _defined_errors(modules: list[ModuleType]) -> dict[str, type[BaseException]]:
    return {
        cls.__name__: cls
        for module in modules
        for _, cls in inspect.getmembers(module, inspect.isclass)
        if issubclass(cls, BaseException) and cls.__module__ == module.__name__
    }


def error_base_problems(errors: dict[str, type[BaseException]]) -> list[str]:
    problems = [
        f"{name} does not derive from MigrationError"
        for name, cls in sorted(errors.items())
        if cls is not MigrationError and not issubclass(cls, MigrationError)
    ]
    problems += [
        f"{name} lost its built-in base {base.__name__}"
        for name, cls in sorted(errors.items())
        if (base := ORIGINAL_BUILTIN_BASE.get(name)) is not None and not issubclass(cls, base)
    ]
    return problems


def test_every_database_error_derives_from_the_one_base_and_keeps_its_builtin_base() -> None:
    errors = _defined_errors(_package_modules())
    assert set(errors) == {"MigrationError", *ORIGINAL_BUILTIN_BASE}
    assert error_base_problems(errors) == []


def test_the_error_base_check_reports_a_seeded_error() -> None:
    """Removal-sensitive control: an error outside the base, or one that lost its built-in
    base, is reported."""

    class Stray(RuntimeError):
        pass

    class BaseIntegrityError(MigrationError):  # lost ValueError
        pass

    problems = error_base_problems({"Stray": Stray, "BaseIntegrityError": BaseIntegrityError})
    assert problems == [
        "Stray does not derive from MigrationError",
        "BaseIntegrityError lost its built-in base ValueError",
    ]


_BUILTIN_ERRORS = {"Exception", "ValueError", "RuntimeError", "TypeError", "KeyError"}


def bare_raise_problems(sources: dict[Path, str]) -> list[str]:
    """Every ``raise`` of a built-in error class instead of a database error."""
    found = []
    for path, text in sources.items():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Raise) and node.exc is not None:
                exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                if isinstance(exc, ast.Name) and exc.id in _BUILTIN_ERRORS:
                    found.append(f"{path.name}:{node.lineno} raises {exc.id}")
    return found


def test_the_database_package_raises_only_its_own_errors() -> None:
    """No bare built-in error: each refusal is a specific ``MigrationError`` subclass (which
    still is the built-in error callers catch)."""
    assert bare_raise_problems(_package_sources()) == []
    seeded = {Path("seeded.py"): 'def f():\n    raise ValueError("x")\n'}
    assert bare_raise_problems(seeded) == ["seeded.py:2 raises ValueError"]  # control


def assert_problems(sources: dict[Path, str]) -> list[str]:
    return [
        f"{path.name}:{node.lineno}"
        for path, text in sources.items()
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Assert)
    ]


def test_no_runtime_check_in_the_database_package_is_an_assert() -> None:
    """``assert`` disappears under ``python -O``; every check on a database row is explicit."""
    assert assert_problems(_package_sources()) == []
    seeded = {Path("seeded.py"): "row = None\nassert row is not None\n"}
    assert assert_problems(seeded) == ["seeded.py:2"]  # removal-sensitive control
