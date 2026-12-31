"""Shared isolated PostgreSQL 18 test harness: the server, its throwaway objects and the layered
test databases. ``tests/conftest.py`` declares the fixtures; everything they use lives here.

One server per pytest session (``session_server``):

* ``ENARGEIA_TEST_PG_DSN`` set (CI service container): use that superuser DSN, its host name
  resolved once here, at session scope, and pinned as ``hostaddr`` (``pin_host_address``), so no
  later connection resolves a name in Python (a test's network guard refuses every lookup).
* otherwise: start a throwaway ``PG_IMAGE`` container on a random loopback port and
  remove it at session end (``docker rm --force --volumes``; the container also runs with ``--rm``).

Without Docker or a DSN every ``pg`` test fails loudly; it never skips. To run only the
offline tests, deselect explicitly: ``uv run pytest -m "not pg"``.

Tests never share state through committed data: ``PgCluster.database()`` and
``PgCluster.role()`` create uniquely named throwaway objects that are dropped at session
end (roles created another way are registered with ``PgCluster.adopt_roles``), and per-test
connections come from ``PgCluster.role_conn``, which always rolls back. Role connections are
checked to be non-superuser. The shared session ``storage_db`` is guarded: a test that commits
to it fails (``CommittedStateGuard``, wired in ``tests/conftest.py``). Superuser statements on the
cluster go through ``PgCluster.admin_execute``.

The layered databases follow the setup order of ``engine.database``: ``CoreContractDb`` holds the
complete integrated J1 installation (``core_contract.install``); ``StorageDb`` additionally holds
PostGIS (created by the superuser, the administrator prerequisite) and the platform + engine
storage objects (``build_storage_database``); ``RowSecurityDb`` adds the runtime roles,
``isolation.apply_isolation`` and the AM-02 row-security policies (``build_row_security_database``;
``with_policies=False`` stops at the isolated state before row security).

``_docker``, ``_wait_ready`` and ``_resolve`` are the harness's declared fault-injection seams:
the harness tests in ``tests/harness/`` replace them on this module to observe the teardown
decision and the pinned server address.

A killed run can leave a container behind; remove it with
``docker rm -f $(docker ps -q --filter label=enargeia-test=1)``.
"""

from __future__ import annotations

import functools
import hashlib
import ipaddress
import os
import secrets
import shutil
import socket
import subprocess
import time
import warnings
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

if TYPE_CHECKING:
    from engine.database.core_contract import InstallationEvidence
    from engine.database.isolation import RoleBinding
    from engine.database.storage import StorageEvidence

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

    def admin_execute(
        self, query: str | sql.SQL | sql.Composed, params: Sequence[Any] | None = None
    ) -> None:
        """Run one statement as the superuser on the cluster's autocommit admin connection (it
        takes effect at once and is never rolled back; cluster-wide role changes are the use)."""
        self._admin.execute(query.encode() if isinstance(query, str) else query, params)

    def adopt_roles(self, names: Iterable[str]) -> None:
        """Drop ``names`` with the session's other throwaway roles (roles created outside
        ``role()``, for example by ``administrator_statements``)."""
        self._roles.extend(names)

    def role(self, prefix: str, *, attributes: str = "NOLOGIN NOSUPERUSER NOBYPASSRLS") -> str:
        name = f"{prefix}_{secrets.token_hex(4)}"
        self.admin_execute(sql.SQL("CREATE ROLE {} " + attributes).format(sql.Identifier(name)))
        self.adopt_roles([name])
        return name

    def database(
        self,
        prefix: str,
        *,
        owner: str | None = None,
        encoding: str | None = None,
        copy_of: str | None = None,
    ) -> str:
        """A throwaway database; ``encoding`` other than the default uses ``template0``/C.
        ``copy_of``: a copy of another throwaway database, which nobody may be connected to."""
        name = f"{prefix}_{secrets.token_hex(4)}"
        stmt = sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name))
        if owner is not None:
            stmt = sql.SQL("{} OWNER {}").format(stmt, sql.Identifier(owner))
        if encoding is not None:
            stmt = sql.SQL("{} ENCODING {} TEMPLATE template0 LOCALE 'C'").format(
                stmt, sql.Literal(encoding)
            )
        if copy_of is not None:
            stmt = sql.SQL("{} TEMPLATE {}").format(stmt, sql.Identifier(copy_of))
        self.admin_execute(stmt)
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

    @contextmanager
    def role_conn(self, dbname: str, role: str | None) -> Iterator[Connection]:
        """A ``connect(dbname, role=role)`` connection (``role=None``: the superuser login) that
        is rolled back and closed when the block ends, however it ends: nothing it did is
        committed unless the block itself commits. A block may close the connection."""
        conn = self.connect(dbname, role=role)
        try:
            yield conn
        finally:
            if not conn.closed:
                try:
                    conn.rollback()
                finally:
                    conn.close()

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


# The committed state of a database outside the system schemas: objects, their privileges and
# row-security flags, settings, and every ordinary table's rows (count and an order-independent
# sum of row hashes). Sequences are left out: ``nextval`` is not transactional.
_USER_NAMESPACE = "nspname !~ '^pg_' AND nspname <> 'information_schema'"
_CATALOG_STATE = f"""
SELECT 'namespace', nspname, nspowner::regrole::text, coalesce(nspacl::text, '')
  FROM pg_namespace WHERE {_USER_NAMESPACE}
UNION ALL SELECT 'relation', c.oid::regclass::text,
  concat_ws(':', c.relkind, c.relowner::regrole, c.relrowsecurity, c.relforcerowsecurity,
            c.relnatts), coalesce(c.relacl::text, '')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE {_USER_NAMESPACE}
UNION ALL SELECT 'column', a.attrelid::regclass::text || '.' || a.attname,
  concat_ws(':', a.atttypid::regtype, a.attnotnull, a.attisdropped), coalesce(a.attacl::text, '')
  FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace WHERE {_USER_NAMESPACE} AND a.attnum > 0
UNION ALL SELECT 'function', p.oid::regprocedure::text,
  concat_ws(':', p.proowner::regrole, md5(p.prosrc)), coalesce(p.proacl::text, '')
  FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE {_USER_NAMESPACE}
UNION ALL SELECT 'type', t.oid::regtype::text, t.typowner::regrole::text,
  coalesce(t.typacl::text, '')
  FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE {_USER_NAMESPACE}
UNION ALL SELECT 'constraint', c.conrelid::regclass::text || '.' || c.conname,
  c.convalidated::text, md5(pg_get_constraintdef(c.oid))
  FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE {_USER_NAMESPACE}
UNION ALL SELECT 'policy', p.polrelid::regclass::text || '.' || p.polname,
  concat_ws(':', p.polcmd, p.polpermissive, p.polroles::text),
  md5(concat_ws(':', pg_get_expr(p.polqual, p.polrelid), pg_get_expr(p.polwithcheck, p.polrelid)))
  FROM pg_policy p
UNION ALL SELECT 'trigger', t.tgrelid::regclass::text || '.' || t.tgname, t.tgenabled::text, ''
  FROM pg_trigger t WHERE NOT t.tgisinternal
UNION ALL SELECT 'extension', extname, extversion, '' FROM pg_extension
UNION ALL SELECT 'default acl', d.defaclrole::regrole::text, d.defaclobjtype::text,
  coalesce(d.defaclacl::text, '') FROM pg_default_acl d
UNION ALL SELECT 'database', datname, coalesce(datacl::text, ''), ''
  FROM pg_database WHERE datname = current_database()
UNION ALL SELECT 'setting', s.setrole::text, s.setdatabase::text, s.setconfig::text
  FROM pg_db_role_setting s
  WHERE s.setdatabase = (SELECT oid FROM pg_database WHERE datname = current_database())
"""
_TABLES = f"""
SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE c.relkind = 'r' AND {_USER_NAMESPACE} ORDER BY 1, 2
"""


def committed_state(cluster: PgCluster, dbname: str) -> str:
    """SHA-256 over the committed state of ``dbname`` (objects, privileges, settings and rows
    outside the system schemas), read by the superuser in a fresh read-only transaction, so
    nothing another session has not committed is seen."""
    with psycopg.connect(cluster.dsn(dbname), autocommit=False) as conn:
        conn.read_only = True
        catalog = sorted(conn.execute(_CATALOG_STATE).fetchall())
        tables = conn.execute(_TABLES).fetchall()
        rows: list[tuple[Any, ...]] = []
        if tables:
            counts = sql.SQL(" UNION ALL ").join(
                sql.SQL(
                    "SELECT {name}, count(*), coalesce(sum(hashtextextended(t::text, 0)), 0)"
                    " FROM ONLY {table} t"
                ).format(name=sql.Literal(f"{schema}.{table}"), table=sql.Identifier(schema, table))
                for schema, table in tables
            )
            rows = sorted(conn.execute(counts).fetchall())
        conn.rollback()
    return hashlib.sha256(repr((catalog, rows)).encode()).hexdigest()


@dataclass
class CommittedStateGuard:
    """The committed state of a shared session database, to show that no test committed to it.

    ``capture`` takes the baseline (``read()``, the database's ``committed_state``). ``changed()``
    compares the current state with the baseline. ``changed_since_last_check()``, called after each
    test that uses the database, does the same and then takes the current state as the new
    baseline, so a test that committed is reported once and every later test is judged only on
    its own commits (ADR-083)."""

    read: Callable[[], str]
    baseline: str

    @classmethod
    def capture(cls, cluster: PgCluster, dbname: str) -> CommittedStateGuard:
        read = functools.partial(committed_state, cluster, dbname)
        return cls(read, read())

    def changed(self) -> bool:
        return self.read() != self.baseline

    def changed_since_last_check(self) -> bool:
        current = self.read()
        changed = current != self.baseline
        self.baseline = current
        return changed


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


def _resolve(host: str, port: int) -> list[str]:
    """The addresses of ``host`` (the harness's one name lookup; a seam for its tests)."""
    found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ipv4 = [str(a[4][0]) for a in found if a[0] == socket.AF_INET]
    return ipv4 + [str(a[4][0]) for a in found if a[0] != socket.AF_INET]


def pin_host_address(dsn: str) -> str:
    """``dsn`` with its host name resolved once and pinned as ``hostaddr`` (an IPv4 address
    first). psycopg resolves a non-numeric ``host`` with Python's ``socket.getaddrinfo`` at every
    connect unless ``hostaddr`` is set, and the offline tests' network guard refuses that lookup
    (F-050), so the harness resolves the test server's name before any test-level guard is
    installed and every later connection reaches the same address without a lookup. A numeric
    host, a UNIX socket directory, an explicit ``hostaddr``, a multi-host DSN and a string that is
    no conninfo are unchanged (the guard never sees a lookup for the first three; the fourth is
    the operator's; psycopg refuses the fifth at its first connect)."""
    try:
        params = conninfo_to_dict(dsn)
    except psycopg.ProgrammingError:
        return dsn  # not a conninfo: psycopg refuses it itself at the first connect
    host = str(params.get("host") or "")
    if not host or params.get("hostaddr") or host.startswith("/") or "," in host:
        return dsn
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return dsn
    addresses = _resolve(host, int(str(params.get("port") or 5432)))
    if not addresses:
        raise psycopg.OperationalError(f"the test server host {host!r} resolves to no address")
    return make_conninfo(dsn, hostaddr=addresses[0])


def session_server() -> Iterator[str]:
    """Yield the superuser DSN of the session's isolated PostgreSQL 18 server, then clean up.

    The body of the session fixture ``pg_dsn``: the external DSN when ``DSN_ENV`` is set,
    otherwise a container this generator starts and, in its ``finally``, removes with its
    anonymous volumes.
    """
    external = os.environ.get(DSN_ENV)
    if external:
        external = pin_host_address(external)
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
            "--shm-size", "1g",  # as CI (ADR-169): the default 64 MB fills late in a full run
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
class EmptyDb:
    """A fresh empty database and its NOSUPERUSER NOBYPASSRLS owner."""

    name: str
    owner: str


@dataclass(frozen=True)
class CoreContractDb:
    """A committed complete integrated J1 core-contract installation in a throwaway database.

    ``migrator`` owns every installed object (NOSUPERUSER NOBYPASSRLS, so FORCE RLS binds it);
    ``probe`` is an unrelated role with no privileges. Connect with
    ``pg_cluster.connect(core_contract_db.name, role=core_contract_db.migrator)`` and roll back.
    """

    name: str
    migrator: str
    probe: str
    evidence: InstallationEvidence


def build_core_contract_database(cluster: PgCluster) -> CoreContractDb:
    """A fresh database holding the complete integrated J1 core-contract installation."""
    from engine.database.core_contract import install

    migrator = cluster.role("j1_migrator")
    probe = cluster.role("j1_probe")
    name = cluster.database("j1_integrated", owner=migrator)
    with cluster.connect(name, role=migrator) as conn:
        evidence = install(conn)
    return CoreContractDb(name=name, migrator=migrator, probe=probe, evidence=evidence)


@dataclass(frozen=True)
class StorageDb:
    """A committed J1 + PostGIS + platform/engine storage installation in a throwaway database.

    Same roles as ``CoreContractDb``: ``migrator`` owns every installed object (NOSUPERUSER
    NOBYPASSRLS), ``probe`` has no privileges. PostGIS is created by the superuser (it is not a
    trusted extension), after the core contract and before storage, as the deployment
    prerequisite (ADR-005).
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
    """J1 installed and PostGIS created; the storage objects too unless ``storage`` is false
    (then ``evidence`` is ``None`` and the database is ready for an installer test)."""
    from engine.database.core_contract import install as install_j1
    from engine.database.storage import install as install_storage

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
class RowSecurityDb:
    """``StorageDb`` + the runtime roles (``binding``) + ``isolation.apply_isolation`` +
    ``row_security.apply_row_security`` (AM-02 policies), all committed; no runtime role holds
    any grant.

    Consumers verify it with ``engine.database.row_security.require_row_security``.
    """

    name: str
    migrator: str
    probe: str
    binding: RoleBinding


def runtime_binding(prefix: str) -> RoleBinding:
    """A binding of every runtime function to a unique, not yet created role name."""
    from engine.database.isolation import RUNTIME_FUNCTIONS, RoleBinding

    tag = secrets.token_hex(3)
    return RoleBinding({f: f"{prefix}{tag}_{f}" for f in RUNTIME_FUNCTIONS})


def create_runtime_roles(cluster: PgCluster, dbname: str, binding: RoleBinding) -> RoleBinding:
    """The administrator step (``administrator_statements``) for ``binding``; its roles are
    dropped with the session's other throwaway roles."""
    from engine.database.isolation import administrator_statements

    with psycopg.connect(cluster.dsn(dbname), autocommit=True) as admin:
        for stmt in administrator_statements(binding, dbname):
            admin.execute(stmt)
    cluster.adopt_roles(binding.names.values())  # dropped at session end
    return binding


def build_row_security_database(
    cluster: PgCluster, prefix: str = "row_security", *, with_policies: bool = True
) -> RowSecurityDb:
    """Storage + roles + ``apply_isolation`` (+ ``apply_row_security`` unless ``with_policies``
    is false)."""
    from engine.database.isolation import apply_isolation
    from engine.database.row_security import apply_row_security

    db = build_storage_database(cluster, prefix)
    binding = create_runtime_roles(cluster, db.name, runtime_binding(prefix))
    with cluster.connect(db.name, role=db.migrator) as conn:
        apply_isolation(conn, binding)
        if with_policies:
            apply_row_security(conn, binding)
    return RowSecurityDb(name=db.name, migrator=db.migrator, probe=db.probe, binding=binding)


class RowSecurityFactory(Protocol):
    """``factory(prefix, with_policies=True) -> RowSecurityDb``: a fresh database of its own."""

    def __call__(self, prefix: str = ..., *, with_policies: bool = ...) -> RowSecurityDb: ...
