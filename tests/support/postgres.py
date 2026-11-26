"""Shared isolated PostgreSQL 18 test harness: the server, its throwaway objects and the layered
test databases. ``tests/conftest.py`` declares the fixtures; everything they use lives here.

One server per pytest session (``session_server``):

* ``ENARGEIA_TEST_PG_DSN`` set (CI service container): use that superuser DSN as is.
* otherwise: start a throwaway ``PG_IMAGE`` container on a random loopback port and
  remove it at session end (``docker rm --force --volumes``; the container also runs with ``--rm``).

Without Docker or a DSN every ``pg`` test fails loudly; it never skips. To run only the
offline tests, deselect explicitly: ``uv run pytest -m "not pg"``.

Tests never share state through committed data: ``PgCluster.database()`` and
``PgCluster.role()`` create uniquely named throwaway objects that are dropped at session
end, and per-test connections roll back. Role connections are checked to be non-superuser.

The layered databases, in setup order: ``J1Db`` holds the complete integrated J1 installation
(FUND01.2 ``install``); ``StorageDb`` additionally holds PostGIS (created by the superuser, a
prerequisite) and the FUND02.1 platform + engine storage schema (``build_storage_database``);
``AmendedDb`` adds the FUND03 runtime roles, ``apply_isolation`` and the AMEND01 AM-02 policies
(``build_amended_database``; ``amend=False`` stops at the isolated pre-amendment state).

``_docker`` and ``_wait_ready`` are the harness's declared fault-injection seams: the harness
tests in ``tests/harness/`` replace them on this module to observe the teardown decision.

A killed run can leave a container behind; remove it with
``docker rm -f $(docker ps -q --filter label=enargeia-test=1)``.
"""

from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import time
import warnings
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

if TYPE_CHECKING:
    from engine.foundation.fund01_2 import InstallationEvidence
    from engine.foundation.fund02_1 import StorageEvidence
    from engine.foundation.fund03.isolation import RoleBinding

# Keep in sync with .github/workflows/ci.yml (tests/harness/test_harness_config.py enforces it).
# Index digest of postgis/postgis:18-3.6 (PostgreSQL 18.6); the image is linux/amd64 only.
PG_IMAGE = (
    "postgis/postgis:18-3.6@sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4"
)
DSN_ENV = "ENARGEIA_TEST_PG_DSN"
_READY_TIMEOUT_S = 120

Connection = psycopg.Connection[Any]

# Fixtures that reach the PostgreSQL server; a test using any of them must carry ``pg``.
SERVER_FIXTURES = frozenset({"pg_dsn", "pg_cluster"})


def unmarked_server_tests(items: Iterable[pytest.Item]) -> list[str]:
    """Node ids of collected tests that reach the server (directly or through any fixture, as
    pytest's fixture closure says) without the ``pg`` marker."""
    return [
        item.nodeid
        for item in items
        if SERVER_FIXTURES & set(getattr(item, "fixturenames", ()))
        and item.get_closest_marker("pg") is None
    ]


def unmarked_server_use(request: pytest.FixtureRequest) -> str | None:
    """The node id of a finished test that reached the server at run time without the ``pg``
    marker: ``request.getfixturevalue("pg_dsn")`` (or a fixture doing so) is not in the
    collected fixture closure, but it is in the request's active fixtures afterwards."""
    if (
        SERVER_FIXTURES & set(request.fixturenames)
        and request.node.get_closest_marker("pg") is None
    ):
        return str(request.node.nodeid)
    return None


@dataclass
class PgCluster:
    """A superuser handle on the test server that creates and later drops throwaway objects."""

    admin_dsn: str
    _admin: Connection
    _databases: list[str] = field(default_factory=list)
    _roles: list[str] = field(default_factory=list)

    def dsn(self, dbname: str) -> str:
        return make_conninfo(self.admin_dsn, dbname=dbname)

    def role(self, prefix: str, *, attributes: str = "NOLOGIN NOSUPERUSER NOBYPASSRLS") -> str:
        name = f"{prefix}_{secrets.token_hex(4)}"
        self._admin.execute(sql.SQL("CREATE ROLE {} " + attributes).format(sql.Identifier(name)))
        self._roles.append(name)
        return name

    def database(
        self, prefix: str, *, owner: str | None = None, encoding: str | None = None
    ) -> str:
        """A throwaway database; ``encoding`` other than the default uses ``template0``/C."""
        name = f"{prefix}_{secrets.token_hex(4)}"
        stmt = sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name))
        if owner is not None:
            stmt = sql.SQL("{} OWNER {}").format(stmt, sql.Identifier(owner))
        if encoding is not None:
            stmt = sql.SQL("{} ENCODING {} TEMPLATE template0 LOCALE 'C'").format(
                stmt, sql.Literal(encoding)
            )
        self._admin.execute(stmt)
        self._databases.append(name)
        return name

    def connect(self, dbname: str, *, role: str | None = None) -> Connection:
        """A non-autocommit connection acting as ``role`` for its whole session.

        The role is set at connection start (``-c role=...``), so ``rollback()`` cannot drop
        the connection back to the superuser login (a ``SET ROLE`` inside the transaction
        would be rolled back too, silently bypassing RLS and privileges). The superuser
        check runs on every role connection; tests may re-check with ``assert_not_superuser``.
        """
        options = {} if role is None else {"options": f"-c role={role}"}
        conn = psycopg.connect(make_conninfo(self.dsn(dbname), **options), autocommit=False)
        if role is not None:
            assert_not_superuser(conn)
            conn.rollback()
        return conn

    def drop_all(self) -> None:
        """Drop every throwaway database, then every role; one failure does not stop the rest."""
        drops = [sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(n))
                 for n in reversed(self._databases)]  # fmt: skip
        drops += [sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(n))
                  for n in reversed(self._roles)]  # fmt: skip
        for drop in drops:
            try:
                self._admin.execute(drop)
            except psycopg.Error as exc:
                warnings.warn(f"test cleanup failed: {exc}", stacklevel=1)


def assert_not_superuser(conn: Connection) -> None:
    """Fail if ``conn`` acts with superuser rights (which bypass RLS and every privilege)."""
    row = conn.execute("SELECT current_user, current_setting('is_superuser')").fetchone()
    assert row is not None and row[1] == "off", f"connection acts as superuser {row}"


def _docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _wait_ready(dsn: str) -> None:
    deadline = time.monotonic() + _READY_TIMEOUT_S
    while True:
        try:
            with psycopg.connect(dsn, connect_timeout=3) as conn:
                conn.execute("SELECT 1")
                return
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.5)


def session_server() -> Iterator[str]:
    """Yield the superuser DSN of the session's isolated PostgreSQL 18 server, then clean up.

    The body of the session fixture ``pg_dsn``: the external DSN when ``DSN_ENV`` is set,
    otherwise a container this generator starts and, in its ``finally``, removes with its
    anonymous volumes.
    """
    external = os.environ.get(DSN_ENV)
    if external:
        _wait_ready(external)
        yield external
        return
    if shutil.which("docker") is None:
        pytest.fail(
            f"PostgreSQL tests need Docker (or {DSN_ENV}). "
            'Install/start Docker, or run the offline subset: uv run pytest -m "not pg"',
            pytrace=False,
        )
    password = secrets.token_hex(16)
    try:
        container = _docker(
            "run", "--detach", "--rm", "--platform", "linux/amd64",
            "--label", "enargeia-test=1",
            "--env", f"POSTGRES_PASSWORD={password}",
            "--publish", "127.0.0.1::5432",
            PG_IMAGE,
        )  # fmt: skip
    except RuntimeError as exc:
        pytest.fail(f"cannot start {PG_IMAGE}: {exc}", pytrace=False)
    try:
        host, port = _docker("port", container, "5432/tcp").splitlines()[0].rsplit(":", 1)
        dsn = make_conninfo(
            host=host, port=port, user="postgres", password=password, dbname="postgres"
        )
        try:
            _wait_ready(dsn)
        except psycopg.OperationalError as exc:
            logs = subprocess.run(["docker", "logs", "--tail", "30", container],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                  check=False)  # fmt: skip
            pytest.fail(f"{PG_IMAGE} never accepted connections: {exc}\n{logs.stdout}", False)
        yield dsn
    finally:
        subprocess.run(
            ["docker", "rm", "--force", "--volumes", container], capture_output=True, check=False
        )


def open_cluster(dsn: str) -> Iterator[PgCluster]:
    """Yield a ``PgCluster`` on the superuser ``dsn``; drop its throwaway objects afterwards."""
    with psycopg.connect(dsn, autocommit=True) as admin:
        cluster = PgCluster(admin_dsn=dsn, _admin=admin)
        try:
            yield cluster
        finally:
            cluster.drop_all()


@dataclass(frozen=True)
class J1Db:
    """A committed complete integrated J1 installation in a throwaway database.

    ``migrator`` owns every installed object (NOSUPERUSER NOBYPASSRLS, so FORCE RLS binds it);
    ``probe`` is an unrelated role with no privileges. Connect with
    ``pg_cluster.connect(j1_db.name, role=j1_db.migrator)`` and roll back.
    """

    name: str
    migrator: str
    probe: str
    evidence: InstallationEvidence


def build_j1_database(cluster: PgCluster) -> J1Db:
    """A fresh database holding the complete integrated J1 installation."""
    from engine.foundation.fund01_2 import install

    migrator = cluster.role("j1_migrator")
    probe = cluster.role("j1_probe")
    name = cluster.database("j1_integrated", owner=migrator)
    with cluster.connect(name, role=migrator) as conn:
        evidence = install(conn)
    return J1Db(name=name, migrator=migrator, probe=probe, evidence=evidence)


@dataclass(frozen=True)
class StorageDb:
    """A committed J1 + PostGIS + FUND02.1 storage-schema installation in a throwaway database.

    Same roles as ``J1Db``: ``migrator`` owns every installed object (NOSUPERUSER NOBYPASSRLS),
    ``probe`` has no privileges. PostGIS is created by the superuser (it is not a trusted
    extension), after J1 and before FUND02.1, as the deployment prerequisite (ADR-005).
    ``evidence`` is ``None`` only when the storage schema was not installed.
    """

    name: str
    migrator: str
    probe: str
    j1_evidence: InstallationEvidence
    evidence: StorageEvidence | None


def create_postgis(cluster: PgCluster, dbname: str) -> None:
    """The administrator prerequisite: ``CREATE EXTENSION postgis`` (schema ``public``)."""
    with psycopg.connect(cluster.dsn(dbname), autocommit=True) as admin:
        admin.execute("CREATE EXTENSION postgis SCHEMA public")


def build_storage_database(
    cluster: PgCluster, prefix: str = "storage", *, storage: bool = True
) -> StorageDb:
    """J1 installed and PostGIS created; the FUND02.1 storage schema too unless ``storage``
    is false (then ``evidence`` is ``None`` and the database is ready for an installer test)."""
    from engine.foundation.fund01_2 import install as install_j1
    from engine.foundation.fund02_1 import install as install_storage

    migrator = cluster.role(f"{prefix}_migrator")
    probe = cluster.role(f"{prefix}_probe")
    name = cluster.database(prefix, owner=migrator)
    with cluster.connect(name, role=migrator) as conn:
        j1_evidence = install_j1(conn)
    create_postgis(cluster, name)
    evidence = None
    if storage:
        with cluster.connect(name, role=migrator) as conn:
            evidence = install_storage(conn)
    return StorageDb(
        name=name, migrator=migrator, probe=probe, j1_evidence=j1_evidence, evidence=evidence
    )


class StorageFactory(Protocol):
    """``factory(prefix, storage=True) -> StorageDb``: a fresh database of its own."""

    def __call__(self, prefix: str = ..., *, storage: bool = ...) -> StorageDb: ...


@dataclass(frozen=True)
class AmendedDb:
    """``StorageDb`` + the FUND03 runtime roles (``binding``) + ``apply_isolation`` +
    AMEND01 ``apply_amendment`` (AM-02 policies), all committed; no runtime role holds any grant.

    Consumers verify it with ``engine.foundation.amend01.require_amended_installation``.
    """

    name: str
    migrator: str
    probe: str
    binding: RoleBinding


def create_runtime_roles(cluster: PgCluster, dbname: str, prefix: str) -> RoleBinding:
    """The administrator step (``administrator_statements``) for a fresh, unique binding."""
    from engine.foundation.fund03.isolation import (
        RUNTIME_FUNCTIONS,
        RoleBinding,
        administrator_statements,
    )

    tag = secrets.token_hex(3)
    binding = RoleBinding({f: f"{prefix}{tag}_{f}" for f in RUNTIME_FUNCTIONS})
    with psycopg.connect(cluster.dsn(dbname), autocommit=True) as admin:
        for stmt in administrator_statements(binding, dbname):
            admin.execute(stmt)
    cluster._roles.extend(binding.names.values())  # dropped at session end
    return binding


def build_amended_database(
    cluster: PgCluster, prefix: str = "amended", *, amend: bool = True
) -> AmendedDb:
    """Storage + roles + ``apply_isolation`` (+ ``apply_amendment`` unless ``amend`` is false)."""
    from engine.foundation.amend01 import apply_amendment
    from engine.foundation.fund03.isolation import apply_isolation

    db = build_storage_database(cluster, prefix)
    binding = create_runtime_roles(cluster, db.name, prefix)
    with cluster.connect(db.name, role=db.migrator) as conn:
        apply_isolation(conn, binding)
        if amend:
            apply_amendment(conn, binding)
    return AmendedDb(name=db.name, migrator=db.migrator, probe=db.probe, binding=binding)


class AmendedFactory(Protocol):
    """``factory(prefix, amend=True) -> AmendedDb``: a fresh database of its own."""

    def __call__(self, prefix: str = ..., *, amend: bool = ...) -> AmendedDb: ...
