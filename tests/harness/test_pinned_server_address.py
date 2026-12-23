"""The external test server DSN is resolved once and pinned (F-050).

CI reaches PostgreSQL through ``ENARGEIA_TEST_PG_DSN`` naming ``localhost``. psycopg resolves a
non-numeric host with Python's ``socket.getaddrinfo`` at every connect unless ``hostaddr`` is
set, and the offline suites' autouse network guard refuses that lookup. The harness resolves the
name once, at session scope (``_resolve``, its seam here), and yields a DSN with ``hostaddr``, so
a guarded test's connection performs no lookup while the guard stays on for the code under test.
"""

from __future__ import annotations

import pytest
from psycopg.conninfo import conninfo_attempts, conninfo_to_dict

from tests.support import postgres as harness
from tests.support.network_guard import forbid_network

LOCAL = "postgresql://postgres:postgres@localhost:5432/postgres"


def _pinned(monkeypatch: pytest.MonkeyPatch, dsn: str) -> tuple[str, list[tuple[str, int]]]:
    """The DSN ``session_server`` yields for the external ``dsn`` (no server: the readiness
    seam is a no-op) and the lookups it made."""
    lookups: list[tuple[str, int]] = []

    def resolve(host: str, port: int) -> list[str]:
        lookups.append((host, port))
        return ["127.0.0.1", "::1"]

    monkeypatch.setenv(harness.DSN_ENV, dsn)
    monkeypatch.setattr(harness, "_resolve", resolve)
    monkeypatch.setattr(harness, "_wait_ready", lambda _dsn: None)
    server = harness.session_server()
    yielded = next(server)
    server.close()
    return yielded, lookups


def test_a_named_external_host_is_resolved_once_and_pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    dsn, lookups = _pinned(monkeypatch, LOCAL)
    params = conninfo_to_dict(dsn)
    assert lookups == [("localhost", 5432)]
    assert (params["host"], params["hostaddr"], params["port"]) == (
        "localhost",
        "127.0.0.1",
        "5432",
    )
    # A guarded test connecting with the yielded DSN resolves nothing in Python.
    forbid_network(monkeypatch)
    assert [a["hostaddr"] for a in conninfo_attempts(conninfo_to_dict(dsn))] == ["127.0.0.1"]


def test_the_unpinned_named_dsn_is_what_the_guard_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    """The control: without the pin, the same DSN trips the guard (the F-050 failure)."""
    forbid_network(monkeypatch)
    with pytest.raises(pytest.fail.Exception, match="getaddrinfo\\('localhost'\\)"):
        conninfo_attempts(conninfo_to_dict(LOCAL))


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://postgres:postgres@127.0.0.1:5432/postgres",
        "host=localhost hostaddr=127.0.0.1 port=5432 dbname=postgres",
        "host=/var/run/postgresql dbname=postgres",
    ],
    ids=["numeric", "hostaddr", "socket-directory"],
)
def test_a_dsn_needing_no_lookup_is_unchanged(monkeypatch: pytest.MonkeyPatch, dsn: str) -> None:
    yielded, lookups = _pinned(monkeypatch, dsn)
    assert (yielded, lookups) == (dsn, [])


def test_the_guard_still_refuses_any_other_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pinning the server address allows nothing else: the guard refuses every name."""
    _pinned(monkeypatch, LOCAL)
    forbid_network(monkeypatch)
    import socket

    with pytest.raises(pytest.fail.Exception, match="getaddrinfo"):
        socket.getaddrinfo("localhost", 5432)
