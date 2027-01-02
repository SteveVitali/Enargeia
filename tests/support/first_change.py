"""What the journey's first change left (one group, A:2 and B:2), as far as the kernel's own checks
ask before they write, so that a later change can go through them without a database. Its frontiers
are computed by the kernel. Synthetic only."""

from __future__ import annotations

import contextlib
import copy
from collections.abc import Iterator, Mapping, Sequence
from types import SimpleNamespace
from typing import Any, Final

from engine.canonical_commits import ChangeProposal, SubtypeValidators, frontier
from engine.canonical_commits import acceptance as kernel
from engine.canonical_content import ContentLimits, assemble
from engine.codec import owner_digest

from .canonical_commits import EPOCH, TENANT, _staged, gates
from .change_cases import Staging
from .semantic_eligibility import FakeConnection

Cut = tuple[str, int]
HEAD: Final = ("the-first-change", 2)


class Reached(Exception):
    """Every check before the kernel's first write let the change through."""


class FirstChange(FakeConnection):
    """The rows of that state. ``staged``: the artifacts somebody staged in A. ``answers``: rows by
    a part of the statement that asks for them; a statement that nobody foresaw is an error."""

    def __init__(self, staged: Sequence[Any], answers: dict[str, list[Any]]) -> None:
        super().__init__()
        bodies = [*(body for body, _ in _staged().values()), *staged]
        self.artifacts = {(b["artifact"]["kind"], b["artifact"]["id"]): b for b in bodies}
        self.answers = answers
        self.high = {"A": 1, "B": 1}
        self.frontiers: dict[Cut, dict[str, int]] = {(s, 1): {s: 1} for s in "AB"}
        self.accept("AB", (("A", 1), ("B", 1)))

    def accept(self, owning: Sequence[str], vector: Sequence[Cut]) -> None:
        """Another commit of each scope of ``owning``, computed at ``vector``."""
        members = [(scope, self.high[scope] + 1) for scope in owning]
        parents = [self.frontiers[cut] for cut in vector]
        made = {
            cut: frontier.member_frontier(cut, self.frontiers[cut[0], cut[1] - 1], parents, members)
            for cut in members
        }
        self.frontiers |= made
        self.high |= dict(members)

    def _rows(self, query: str, params: Sequence[Any]) -> list[Any]:
        for part, rows in self.answers.items():
            if part in query:
                return rows
        if query.startswith("SELECT digest_subject"):
            return [("logical-artifact/1",)]
        if "FROM engine_p2.artifact_version WHERE kind" in query:
            body = self.artifacts.get((params[0], params[1]))
            digest = body and body["artifact"]["digest"]
            return [("A", "urn", "1", body, None, digest)] if body else []
        if "FROM engine_p2.canonical_head" in query:
            return [HEAD]
        if "FROM engine_p2.accepted_artifact" in query:
            return []
        if "SELECT knowledge_high_water" in query:
            return [(self.high[params[0]],)]
        if "SELECT scope_id, knowledge_high_water" in query:
            return [(scope, self.high[scope]) for scope in params[0]]
        if "FROM g2_contract.commit_point" in query:
            return [c for c in zip(*params, strict=True) if c in self.frontiers]
        if "FROM engine_p2.commit_requirement r" in query:
            asked = [c for c in zip(*params, strict=True) if c in self.frontiers]
            return [(*cut, *required) for cut in asked for required in self.frontiers[cut].items()]
        if "FROM engine_p2.commit_requirement" in query:
            return list(self.frontiers.get((params[0], params[1]), {}).items())
        if "FROM g2_contract.control_scope" in query:
            return [self.rows[params[0]]]
        raise AssertionError(f"nobody foresaw: {query}")

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Any:
        if b"pg_current_xact_id" in query:
            return super().execute(query, params)
        rows = self._rows(query.decode(), params)
        return SimpleNamespace(fetchall=lambda: rows, fetchone=lambda: rows[0] if rows else None)


class Later(Staging):
    """The staging of a change on what the first one left."""

    def value(self, query: str, *_: Any) -> Any:
        return super().value() if "'ContentManifest'" in query else None

    def stage_sealed(self, kind: str, name: str, body: Mapping[str, Any], *_: Any) -> Any:
        record = copy.deepcopy(dict(body))
        record["artifact"] = {"kind": kind, "id": name, "version": "1", "digest": "0" * 64}
        record["artifact"]["digest"] = owner_digest("logical-artifact/1", record).hex
        self.stage(record)
        return dict(record["artifact"])

    def head(self, scope: str) -> tuple[str, int]:
        return HEAD

    def content(self) -> Any:
        (body,) = [s for s in self.staged if s["artifact"]["kind"] == "ContentManifest"]
        return assemble(body, lambda _: None, ContentLimits())

    def allocated(self) -> set[str]:
        (last,) = [s for s in self.staged if s["artifact"]["id"].startswith("allocation-")
                   and s["artifact"]["id"] != "allocation-A"]  # fmt: skip
        return {a["effect_key"] for a in last["allocations"]}


class _Guard:
    """The phase guard counts rows that a transaction wrote: there are none here."""

    @contextlib.contextmanager
    def phase(self, conn: Any) -> Iterator[None]:
        yield

    def require_unwritten(self, conn: Any) -> None: ...


def go_through(
    monkeypatch: Any, conn: FirstChange, proposal: ChangeProposal, validators: SubtypeValidators,
    now: Any,
) -> None:  # fmt: skip
    """Run the kernel's own checks of ``proposal`` from its read bindings to its first write, the
    dispatched validator with its handlers included. Raises ``Reached`` or the kernel's refusal. Not
    run: the locks, the jobs and leases, the effect lookup, and everything that writes."""

    def reached(*_: Any) -> None:
        raise Reached

    monkeypatch.setattr(kernel, "_write", reached)
    kernel._check_read_bindings(proposal, gates(), dict.fromkeys("AB", EPOCH), TENANT, now)
    for participant in proposal.participants:
        assert all(b["current_policy_epoch_at_gate"] == EPOCH for b in participant.bindings)
    dispatched = validators.dispatch(proposal)
    rows: Any = conn
    guard: Any = _Guard()
    kernel._accept(
        rows,
        proposal,
        TENANT,
        dispatched,
        "scenario-retention",
        "A",
        now,
        guard,
    )
