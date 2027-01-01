"""Builders of the stored content route tests: ``ContentRouteWorld`` signs in the owner account and
a principal of another tenant and mounts the owner of ``tests.support.content_routes`` for the first
one's tenant."""

from __future__ import annotations

import copy
import json
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import (
    D202,
    SchemaDocument,
    SchemaValidator,
    Selection,
    schema_registry,
)
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.canonical_content import d202_example
from tests.support.content_inspection import INLINE, PARTITIONS, pinning
from tests.support.content_routes import (
    ContentProvider,
    MountedContent,
    commit_path,
    pages_path,
    partition_path,
)

WIRES = ("Wire_e201_commit_content", "Wire_e201_content_partition", "Wire_e201_artifact_content")
MANIFEST, PARTITION, ENTRY = "ContentManifest", "PartitionContent", "ContentPartitionRef"


class ContentRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedContent(tenant=self.tenant)
        self.world, self.records = self.mounted.world, self.mounted.world.records
        self.owner = mount.content_inspection = self.mounted.owner
        self.provider = mount.command_provider = ContentProvider(None)
        self.inline = d202_example(INLINE)["instance"]
        # in the order of their effect keys, which is the order that a manifest pins
        self.parts = [d202_example(index)["instance"] for index in reversed(PARTITIONS)]
        self.pinned = pinning("partitioned", self.parts)
        self.mounted.accept("inline", self.inline)
        self.mounted.accept("parts", self.pinned, *self.parts)

    def paths(self) -> dict[str, str]:
        """The reads of the partitioned content."""
        return {
            "commit": commit_path("parts"),
            "partition": partition_path(self.parts[0]),
            "manifest pages": pages_path(self.pinned),
            "partition pages": pages_path(self.parts[0]),
        }

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def problem(self, path: str, who: str = "author") -> tuple[int, str]:
        response = self.get(path, who)
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with E201's own definitions."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES, "Problem"))
        if f"{E201}#/$defs/{name}" not in registered
    ] + [
        Selection(D202, f"/$defs/{name}")
        for name in (MANIFEST, PARTITION, ENTRY)
        if f"{D202.uri}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("CONTENT-TEST-ORACLE", selections))


def _issues(instance: Any, document: SchemaDocument, definition: str) -> list[str]:
    found = _oracle().validate(
        instance, document.uri, f"/$defs/{definition}", version=document.version,
        digest=document.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid). D202's content names D201 by its file, which
    the validator resolves only from D202's own base: it is validated there, member by member, and
    the rest of the wire without it."""
    if definition == "Problem":
        return _issues(instance, E201_DOCUMENT, definition)
    rest, found = copy.deepcopy(instance), list[str]()
    if definition == WIRES[1]:
        assert set(rest) == {"state", "document"}
        found += _issues(rest["document"], D202, PARTITION)
        return found + _issues(rest["state"], E201_DOCUMENT, "ResourceState")
    if definition == WIRES[0]:
        document = rest["document"]
        assert {"manifest", "available_partition_refs"} <= set(document)
        assert len(document["available_partition_refs"]) <= 200
        if document["manifest"] is not None:
            found += _issues(document["manifest"], D202, MANIFEST)
        for entry in document["available_partition_refs"]:
            found += _issues(entry, D202, ENTRY)
        document |= {"manifest": None, "available_partition_refs": []}
    return found + _issues(rest, E201_DOCUMENT, definition)
