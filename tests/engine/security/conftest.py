"""Security test fixtures: the pinned packet, the security tests' Django layer and identities.

Django is configured once for the whole test process by ``tests.support.django`` (the package's
exact security settings, an in-memory session cache, a fast MD5 hasher). Every test here runs
inside one ``override_settings`` layer that adds a test-only route table, its URLconf module
``security_test_urls`` and the test origin and host. This file declares fixtures only; the
helpers are in ``support.py`` and ``identity/support.py``.
"""

from __future__ import annotations

import sys
import types
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from django.test import override_settings

from engine.database.identity_records import IdentityRecordStore
from engine.security import IdentityAuthority
from tests.engine.security.identity.support import Owner, make_owner
from tests.engine.security.support import (
    ORIGIN,
    ROUTES,
    URLCONF,
    AlwaysAvailable,
    build_views,
    packet_contracts,
)
from tests.support.identity_store import (
    IdentityStoreDb,
    build_identity_store_database,
    durable_authorities,
    mirror_problems,
    new_authority,
    store_in,
)
from tests.support.postgres import PgCluster, RowSecurityFactory


@pytest.fixture(scope="session")
def security_test_urls() -> types.ModuleType:
    """The test URLconf module, built once (its views record into ``support.EFFECTS``)."""
    return build_views()


@pytest.fixture(autouse=True)
def security_test_settings(
    monkeypatch: pytest.MonkeyPatch, security_test_urls: types.ModuleType
) -> Iterator[None]:
    """The security tests' layer over the one test configuration: route table, URLconf, origin."""
    monkeypatch.setitem(sys.modules, URLCONF, security_test_urls)
    with override_settings(
        ALLOWED_HOSTS=["app.example.test"],
        ROOT_URLCONF=URLCONF,
        ENARGEIA_ROUTE_TABLE=ROUTES,
        ENARGEIA_TRUSTED_ORIGIN=ORIGIN,
    ):
        yield


@pytest.fixture(scope="session")
def packet_roots() -> list[Any]:
    """The decoded security packet's roots, loaded once per session (not at import)."""
    return packet_contracts()


@pytest.fixture(scope="session")
def packet_root(packet_roots: list[Any]) -> Callable[[str], Any]:
    """Look up the one packet root value at an exact selector."""

    def lookup(selector: str) -> Any:
        (value,) = [r["value"] for r in packet_roots if r["source"]["selector"] == selector]
        return value

    return lookup


@pytest.fixture(scope="session")
def identity_store_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> IdentityStoreDb:
    """A row-security database whose validated writer holds the identity store's test-only
    grants (``tests.support.identity_store``)."""
    return build_identity_store_database(pg_cluster, row_security_factory)


@pytest.fixture(params=["in_process", pytest.param("postgres", marks=pytest.mark.pg)])
def identity_backend(request: pytest.FixtureRequest) -> Iterator[str]:
    """The identity store backend of this run of the test (``new_authority`` uses it): in
    process, or the durable ``IdentityRecordStore`` acting as the validated writer, rolled back
    at the end. At teardown every durable store must hold exactly its authority's records."""
    if request.param == "in_process":
        yield "in_process"
        return
    cluster: PgCluster = request.getfixturevalue("pg_cluster")
    database: IdentityStoreDb = request.getfixturevalue("identity_store_db")
    with cluster.role_conn(database.name, database.writer) as conn:
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")  # check deferred keys at each act
        with durable_authorities(lambda: store_in(conn)) as made:
            yield "postgres"
            for made_authority, store in made:
                assert isinstance(store, IdentityRecordStore)
                assert mirror_problems(made_authority, store) == []


@pytest.fixture
def authority() -> IdentityAuthority:
    return new_authority(ORIGIN, control=AlwaysAvailable())


@pytest.fixture
def owner(authority: IdentityAuthority) -> Owner:
    return make_owner(authority)
