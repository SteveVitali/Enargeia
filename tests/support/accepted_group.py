"""D201's accepted two-scope group (schema examples 10 and 11) as the rows PostgreSQL would answer
with, on a scripted connection. It shows what a reading does with given rows. That PostgreSQL gives
such rows is shown only by the database tests."""

from __future__ import annotations

import copy
from collections.abc import Sequence
from dataclasses import astuple, dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest

from engine.semantic_acceptance import AssertionIdentity, envelopes, stated_dependencies

from .canonical_commits import TENANT, _staged, accepted_proposal, d201_example

Doc = dict[str, Any]
EXTENT = ("shape", "lower_state", "upper_state", "bounds", "uncertainty_reason")


class Answer(list[Any]):
    def fetchall(self) -> list[Any]:
        return list(self)

    def fetchone(self) -> Any:
        return self[0] if self else None


def stored_row(envelope: Doc) -> Doc:
    """The assertion's row, its index row and its extent, as the first projection version wrote a
    native value. Such rows are read as they are until a rebuild writes them again."""
    body, digest = envelope["proposal"], envelope["semantic_digest"]
    row: Doc = dict.fromkeys(envelopes._COLUMNS)
    cut, extent = envelope["knowledge_commit"], body["valid_extent"]
    row |= {
        "assertion_id": envelope["assertion_id"], "version": envelope["version"],
        "scope_id": cut["scope_id"], "known_from": cut["sequence"],
        "proposal_effect_id": body["effect_id"], "proposal_body": body, "semantic_digest": digest,
        "retention_ref": envelope["retention_ref"]["id"], "projection_status": "native_only",
        "value_state": "present", "support_state": "supported", "mirrored": True,
        "valid_extent_id": f"valid-extent:{digest}", "extent_domain": "unknown",
        "extent_precision": "unknown", "value_kind": "native",
        "projection_version": "assertion-index/1",
        "projection_receipt_ref": "unissued:assertion-index/1",
    }  # fmt: skip
    return row | {f"extent_{m}": extent[m] for m in EXTENT}


def written_row(inserted: dict[str, Doc], body: Doc) -> Doc:
    """What PostgreSQL would answer for the rows the writer inserted for ``body``."""
    link = inserted.get("source_link_index", {})
    plain = {**link, **inserted["assertion_index"], **inserted["assertion_version"]}
    parts = {"extent_": inserted.get("temporal_extent", {}),
             "temporal_": inserted.get("temporal_value", {}),
             "identifier_": inserted.get("identifier_value", {})}  # fmt: skip
    own = {"temporal_value", "identifier_id"}  # columns of assertion_index itself
    row = {}
    for c in envelopes._COLUMNS:
        prefix = next((p for p in parts if c.startswith(p) and c not in own), None)
        row[c] = plain.get(c) if prefix is None else parts[prefix].get(c.removeprefix(prefix))
    return row | {"proposal_body": body, "mirrored": True, "linked": True if link else None}


@dataclass
class AcceptedGroup:
    """Change any answer, then read ``self.conn``."""

    envelopes: list[Doc] = field(
        default_factory=lambda: [d201_example(i)["instance"] for i in (10, 11)]
    )
    proposal: Doc = field(default_factory=accepted_proposal)

    def __post_init__(self) -> None:
        one = self.envelopes[0]
        self.group_id = one["acceptance_group_id"]
        self.rows = [stored_row(e) for e in self.envelopes]
        self.members = tuple(sorted((r["scope_id"], r["known_from"]) for r in self.rows))
        self.kept = {scope: copy.deepcopy(self.proposal) for scope, _ in self.members}
        self.artifacts = {
            tuple(body["artifact"][m] for m in ("kind", "id", "version")): ("A", uri, body)
            for body, uri in _staged().values()
        }
        self.retention: Any = (one["retention_ref"]["digest"], "fixture", None)
        self.content_profile = "logical-artifact/1"
        self.dependencies: list[tuple[str, ...]] | None = None
        self.executed: list[str] = []

    @property
    def conn(self) -> Any:
        return SimpleNamespace(execute=self.execute)

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Answer:
        text = query.decode()
        self.executed.append(text)
        if "engine_p2.assertion_dependency" in text:
            return Answer(self.dependency_rows(params[1])[: params[3]])
        if "engine_p2.change_set" in text:
            return Answer(self.kept.items())
        if "engine_p2.assertion_version" in text and "LEFT JOIN" in text:
            wanted = [r for r in self.rows if params[1] in (None, r["assertion_id"])]
            return Answer(tuple(r.values()) for r in wanted)
        if text.startswith("SELECT m.group_id"):
            named = [r for r in self.rows if (r["assertion_id"], r["version"]) == tuple(params)]
            return Answer((self.group_id,) for _ in named)
        if text.startswith("SELECT digest, digest_subject"):
            return Answer([] if self.retention is None else [self.retention])
        if text.startswith("SELECT digest_subject"):
            return Answer([(self.content_profile,)])
        if "engine_p2.artifact_version" in text:
            held = self.artifacts.get(tuple(params[:3]))
            if held is None or held[0] not in params[3]:
                return Answer()
            scope, uri, body = held
            return Answer([(scope, uri, "1", body, None, body["artifact"]["digest"])])
        raise AssertionError(text)

    def dependency_rows(self, assertion_id: str | None) -> list[tuple[str, ...]]:
        """The rows the act writes for the present bodies, unless ``dependencies`` gives others."""
        if self.dependencies is not None:
            return self.dependencies
        lineage = next(b for (kind, *_), (*_, b) in self.artifacts.items()
                       if kind == "DependencyManifest")  # fmt: skip
        found = []
        for row in self.rows:
            identity = AssertionIdentity(row["assertion_id"], row["version"])
            stated = stated_dependencies(
                identity, row["proposal_body"], lineage["edges"], row["scope_id"]
            )
            if assertion_id in (None, identity.assertion_id):
                found += [(*astuple(identity), *astuple(d)) for d in stated]
        return found

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def group(_: Any, tenant: str, group_id: str) -> Any:
            mine = (tenant, group_id) == (TENANT, self.group_id)
            return SimpleNamespace(members=self.members) if mine else None

        monkeypatch.setattr(envelopes, "read_group", group)


__all__ = ["AcceptedGroup", "stored_row", "written_row"]
