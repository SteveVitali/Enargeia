"""What a release asks of its owners, for the tests of ``engine.generation_releases``: the sources
that state a scope's views, the compiler and the serve uses, and the gates. The release of D201's
own example is ``example``. Synthetic fixture state only: nobody approved or published it."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import timedelta
from typing import Any

from engine.canonical_projections import Builder
from engine.codec import VersionRef
from engine.execution import register_job
from engine.generation_releases import (
    GenerationFacts,
    ReleaseGates,
    ScopeViews,
    effect_fingerprint,
    manifest_digest,
)

from .canonical_commits import (
    EPOCH,
    TENANT,
    CommitWorld,
    FixtureUse,
    available_witness,
    context,
    d201_example,
    d201_registry,
)
from .canonical_commits import _d201 as d201_fixtures
from .execution import AUTHORITY, limits, plan
from .release_holds import NO_HOLDS

Doc = dict[str, Any]
HOME = "publication"  # the control scope in which the tenant publishes
ROOT = "ledger-release"
PUBLISHER = Builder(HOME, VersionRef("ReleasePublisher", "publisher", "1", "b" * 64), "keep")
COMPILER = VersionRef("QueryCompiler", "engine-query", "1", "8f" * 32)


def example() -> Doc:
    """D201's two-scope release of A:2 and B:2."""
    return copy.deepcopy(d201_example(13)["instance"])


def serve_binding(epoch: int = EPOCH) -> Doc:
    found: Doc = copy.deepcopy(d201_fixtures()["current_use_bindings"]["serve"])
    found["f1_evaluation"]["policy_epoch"] = found["current_policy_epoch_at_gate"] = epoch
    return found


def resealed(manifest: Mapping[str, Any], **changes: Any) -> Doc:
    """The manifest after ``changes``, with the digests that it has then: whoever can change it
    can do that too."""
    body = copy.deepcopy(dict(manifest)) | changes
    body["manifest_digest"] = manifest_digest(body)
    body["fingerprint"] = effect_fingerprint(body)
    return body


def facts(manifest: Mapping[str, Any] | None = None, **changes: Any) -> GenerationFacts:
    """The generation of which ``manifest`` is the release, as it is now."""
    body = example() if manifest is None else dict(manifest)
    components = tuple(body["components"])
    found = GenerationFacts(
        body["generation_id"], body["storage_mode"],
        tuple((s["scope_id"], s["knowledge_sequence"]) for s in body["scope_vector"]),
        components, {c["kind"]: c["digest"] for c in components},
        frozenset(c["kind"] for c in components), d201_registry(10),
    )  # fmt: skip
    return replace(found, **changes)


@dataclass
class FixtureSources:
    """``PublicationSources``; each answer can be replaced, also by something that raises."""

    answers: dict[str, Callable[..., Any]] = field(default_factory=dict)
    epoch: int = EPOCH

    def views(self, conn: Any, tenant_id: str, scope_id: str, sequence: int) -> Any:
        if "views" in self.answers:
            return self.answers["views"]()
        scope = next(s for s in example()["scope_vector"] if s["scope_id"] == scope_id)
        return ScopeViews(
            VersionRef.from_json(scope["resolution_ref"]),
            VersionRef.from_json(scope["coverage_ref"]),
        )

    def compiler(self, name: str) -> Any:
        if "compiler" in self.answers:
            return self.answers["compiler"]()
        given, version = name.split("/")
        return VersionRef("QueryCompiler", given, version, "8f" * 32)

    def serving(self, conn: Any, tenant_id: str) -> Any:
        if "serving" in self.answers:
            return self.answers["serving"]()
        return [serve_binding(self.epoch)]


def release_gates(use: Any = None, holds: Any = NO_HOLDS, witness: Any = None) -> ReleaseGates:
    return ReleaseGates(witness or available_witness, use or FixtureUse(), holds)


def publication_scope(conn: Any) -> None:
    """The control scope of the publications with a budget root of this moment, which pays for
    twelve operations, committed."""
    world = CommitWorld(conn)
    world.scope(HOME)
    approved = limits(attempts=12, child_jobs=12, effect_units=12)
    job = plan(
        "job-release", scope_id=HOME, tenant_id=TENANT, ledger_id=ROOT,
        cancellation="cancel-release", lease_key="lease-release", approved=approved,
    )  # fmt: skip
    now = world.now()
    job = replace(job, created_at=now, not_before=now, deadline_at=now + timedelta(days=30))
    register_job(conn, job, AUTHORITY, context(HOME))
    conn.commit()
