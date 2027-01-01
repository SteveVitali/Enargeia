"""Content-owner support shared by the route tests of the stored content reads and the browser test
server: the purpose's fixture provider and ``MountedContent``, the owner over accepted content kept
in memory. Synthetic fixture state only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from engine.workbench.content_inspection import READS, ContentInspectionOwner, ContentStore
from engine.workbench.path_names import path_name

from .content_inspection import ContentWorld, node_of
from .normalization import AT
from .normalization_routes import MountedReads, NormalizationProvider


@dataclass
class ContentProvider(NormalizationProvider):
    """The same fixture provider with the grant of the content reads."""

    operations: frozenset[str] = frozenset(READS)


@dataclass
class MountedContent(MountedReads):
    world: ContentWorld = field(default_factory=ContentWorld)
    at: datetime = AT
    tenant: str = ""

    def __post_init__(self) -> None:
        store = ContentStore(self.connect, self.world.reader(), lambda conn: self.at)
        self.owner = ContentInspectionOwner(store)

    def accept(self, group: str, manifest: dict[str, Any], *partitions: dict[str, Any]) -> None:
        """Accept content of the mounted tenant."""
        self.world.records.accept(group, manifest, *partitions, tenant=self.tenant)


def commit_path(group: str, **query: str) -> str:
    return _path(f"/v1/engine/commits/{group}/content", query)


def partition_path(body: Mapping[str, Any], **query: str) -> str:
    return _path(f"/v1/engine/content-partitions/{path_name(node_of(body))}", query)


def pages_path(body: Mapping[str, Any], **query: str) -> str:
    kind, name, version = node_of(body)
    named = {"kind": kind, "version": version}
    return _path(f"/v1/engine/artifacts/{name}/content-pages", named | query)


def _path(path: str, query: Mapping[str, str]) -> str:
    return f"{path}?{urlencode(query)}" if query else path


__all__ = ["ContentProvider", "MountedContent", "commit_path", "pages_path", "partition_path"]
