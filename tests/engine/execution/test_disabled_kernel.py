"""The kernel is disabled: no synthetic or unavailable context admits a positive operation, and
only library and test entry points exist (AC2, AC3, AC-DISABLED)."""

from __future__ import annotations

import ast
import importlib
import pkgutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

import engine.execution as execution
from engine.control import CONTROL_UNAVAILABLE
from engine.execution import CurrentContext, ExecutionRefusal
from tests.support.execution import AvailableWitness, RaisingWitness
from tests.support.imports import reaching
from tests.support.paths import REPO_ROOT

NOW = datetime(2026, 1, 1, tzinfo=UTC)
PACKAGE = Path(execution.__file__).parent


class Truthy:
    """A witness answering a truthy non-boolean: never accepted as ``available``."""

    def available(self, tenant_id: str, now: datetime) -> object:
        return "yes"


@pytest.mark.parametrize(
    "witness",
    [
        pytest.param(CONTROL_UNAVAILABLE, id="shipped-unavailable"),
        pytest.param(RaisingWitness(), id="failing-service"),
        pytest.param(Truthy(), id="truthy-non-boolean"),
    ],
)
def test_an_unavailable_context_refuses_every_positive_operation(witness: object) -> None:
    """Only an answer of exactly ``True`` from the witness passes the context gate."""
    with pytest.raises(ExecutionRefusal, match=r"^control_unavailable"):
        CurrentContext(witness, "s1", 0, "t1").require(NOW)  # type: ignore[arg-type]
    CurrentContext(AvailableWitness(), "s1", 0, "t1").require(NOW)


class AskedFor:
    """A witness recording the tenant it is asked about."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def available(self, tenant_id: str, now: datetime) -> bool:
        self.asked.append(tenant_id)
        return True


def test_the_context_asks_the_witness_for_its_own_tenant() -> None:
    """The witness is asked about the context's tenant, and the context binds exactly one scope
    and tenant (ADR-107)."""
    witness = AskedFor()
    ctx = CurrentContext(witness, "s1", 0, "t7")
    ctx.require(NOW)
    assert witness.asked == ["t7"]
    assert ctx.acts_for("s1", "t7")
    assert not ctx.acts_for("s1", "t2") and not ctx.acts_for("s2", "t7")
    assert not ctx.acts_for("s1", None)
    for bad in ("", "x" * 257, None):
        with pytest.raises(ExecutionRefusal, match=r"^invalid_context"):
            CurrentContext(witness, "s1", 0, bad)  # type: ignore[arg-type]


def _modules() -> list[str]:
    names = [m.name for m in pkgutil.walk_packages([str(PACKAGE)], "engine.execution.")]
    assert names, "no execution module found"
    return names


def test_the_package_has_no_process_entry_point_or_dispatcher_loop() -> None:
    """No ``__main__``, no ``if __name__`` block, no thread, scheduler, sleep or loop forever."""
    assert "engine.execution.__main__" not in _modules()
    banned = {"threading", "asyncio", "sched", "time", "signal", "subprocess", "multiprocessing"}
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import | ast.ImportFrom):
                names = (
                    [a.name for a in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module or ""]
                )
                assert not {n.split(".")[0] for n in names} & banned, f"{path.name} imports {names}"
            if isinstance(node, ast.While):
                assert not (isinstance(node.test, ast.Constant) and node.test.value), path.name
            if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name):
                assert node.left.id != "__name__", f"{path.name} has a script entry point"


def test_the_package_grants_no_privilege_and_installs_no_object() -> None:
    """No GRANT, CREATE, ALTER or policy statement: the kernel uses the installed rows only."""
    for path in sorted(PACKAGE.rglob("*.py")):
        text = path.read_text(encoding="utf-8").upper()
        for word in ("GRANT ", "CREATE ", "ALTER ", "SET ROLE", "SECURITY DEFINER"):
            assert word not in text, f"{path.name} contains {word.strip()}"


def _importers(prefix: str, skip: tuple[Path, ...]) -> list[Path]:
    found = []
    for path in sorted((REPO_ROOT / "engine").rglob("*.py")):
        if any(path == allowed or allowed in path.parents for allowed in skip):
            continue
        if _reaching(path, prefix):
            found.append(path)
    return found


def _reaching(path: Path, prefix: str) -> list[str]:
    """What the module at ``path`` can import of ``prefix``, in whatever form it says so."""
    package = path.name == "__init__.py"
    parts = (path.parent if package else path.with_suffix("")).relative_to(REPO_ROOT).parts
    text = path.read_text(encoding="utf-8")
    return reaching(text, prefix, module=".".join(parts), is_package=package)


def _named(text: str, package: str) -> tuple[set[str], str]:
    """The names ``text`` takes by ``from package import``, and ``text`` without those."""
    tree, taken = ast.parse(text), set[str]()
    for node in list(ast.walk(tree)):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == package:
            taken |= {alias.name for alias in node.names}
            node.module, node.names = "__future__", [ast.alias("annotations")]
    return taken, ast.unparse(tree)


def test_nothing_in_production_mounts_or_imports_the_kernel() -> None:
    """Exactly these production modules import ``engine.execution``: the current-control controller
    (its restrictive budget read and the G5/G4 integration, ADR-110 §4), the one scheduler
    (``engine.scheduling``), the job owner (``engine.workbench.jobs``) that mounts the kernel on
    the shared command protocol (ADR-125), and the four kernel bridges: discovery's
    (``engine/discovery/stepping.py``: iteration attempts admitted as child jobs and their
    ``JobHandler``, ADR-142), acquisition's (``engine/acquisition/stepping.py``: run attempts,
    ADR-152), the canonical transaction's (``engine/canonical_commits/ acceptance.py``: TX-A
    reads each participant job and root ledger and runs the effect guard
    ``require_effect_authority`` inside its own transaction; it registers, claims or schedules
    nothing, ADR-162 §§4-5, ADR-164 §8) and native acceptance's, two modules
    (``engine/native_acceptance/stepping.py``: one deciding job per proposal admitted as a child
    of the run's root, and its ``JobHandler``; ``engine/native_acceptance/acceptance.py``: the
    effect guard inside the acceptance transaction, ADR-170 §5), the content stager
    (``engine/canonical_content/staging.py``: the effect guard ``require_effect_authority`` inside
    the caller's staging transaction; it registers, claims or schedules nothing, ADR-191 §5), the
    semantic task bridge (``engine/semantic_tasks/stepping.py``: each task attempt admitted as a
    child job of the task's root and its ``JobHandler``, ADR-242 §5), the evaluation run bridge
    (``engine/evaluation_runs/stepping.py``: each run admitted as a child job of its charter's
    root, its outcome read back, and its ``JobHandler``, ADR-247), the normalization kernel
    (``engine/normalization``: the effect guard, the job it stands on and the effect lookup inside
    the caller's transaction; it registers, claims or schedules nothing, and
    ``test_the_normalization_kernel_takes_reads_and_the_effect_guard_only`` pins its names,
    ADR-270), the repair writer (``engine/repair_runs``: the effect guard inside the caller's
    transaction and the caller's context, and one module that acts as a command's own job;
    ``test_the_repair_writer_takes_the_effect_guard_and_one_module_acts_as_a_job`` pins its names,
    ADR-301, ADR-353) and the owner of its routes (``engine/workbench/repairs``: kernel values and
    two reads, which ``test_the_repair_owner_takes_kernel_values_and_two_reads`` pins, ADR-355),
    the index operation bridge
    (``engine/canonical_projections/operations.py``: each rebuild or validation admitted as a
    child job of the root that pays for it and its ``JobHandler``, which
    ``test_the_index_operations_take_these_kernel_names`` pins, ADR-319), the owner of its routes
    (``engine/workbench/indexes/owner.py``: kernel values only, which
    ``test_the_index_owner_takes_kernel_values_only`` pins, ADR-321), the release operations and
    their routes (``engine/generation_releases`` and ``engine/workbench/generation_releases``:
    each validation or publication admitted as a child job of the root that pays for it and its
    ``JobHandler``; two tests pin their names, ADR-326, ADR-328), the segment writer
    (``engine/canonical_segments``: the effect guard inside the caller's transaction and the
    caller's context; ``test_the_segment_writer_takes_the_effect_guard_and_the_lease`` pins its
    names, ADR-335, ADR-340), the candidate runs and their owner
    (``engine/resolution_candidates`` and ``engine/workbench/resolution_candidates``: each run
    admitted as a child job of the root that pays for it and its ``JobHandler``; two tests pin
    their names, ADR-346, ADR-348), and one vocabulary reader
    (``engine/task_configuration/budget.py``: a task policy's budget read as the kernel's own
    ``BUDGET_DIMENSIONS``, ``DECISION_CURRENCIES``, ``Usage`` and ``Limits``, so no second
    dimension list exists; it registers, claims, schedules, reserves, adopts and mounts nothing,
    and ``test_the_task_budget_reader_takes_kernel_vocabulary_only`` pins its four names, ADR-183
    §10); no production module imports
    the controller but its one command owner (``engine.workbench.operations``). The shipped
    runtime connects none of these owners (``Runtime.operations``, ``Runtime.jobs``,
    ``Runtime.discovery``, ``Runtime.acquisition``, ``Runtime.commits``,
    ``Runtime.native_acceptance``, ``Runtime.semantic_tasks``, ``Runtime.evaluation_runs``,
    ``Runtime.indexes``, ``Runtime.generation_releases``, ``Runtime.resolution_candidates`` and
    ``Runtime.repairs`` are ``None``) and starts no worker, so no headless scheduler or admission
    exists outside tests.
    Intent kept from ADR-106; the permitted importers are flagged in ADR-110, ADR-112, ADR-125,
    ADR-142, ADR-152, ADR-164, ADR-170, ADR-183, ADR-191, ADR-242, ADR-247, ADR-270, ADR-301,
    ADR-319, ADR-321, ADR-326, ADR-328, ADR-335, ADR-346, ADR-348, ADR-353 and ADR-355
    (the bridges named by file: D-DISC02-8 (e))."""
    controller = REPO_ROOT / "engine" / "current_control"
    operations = REPO_ROOT / "engine" / "workbench" / "operations"
    scheduler = REPO_ROOT / "engine" / "scheduling"
    jobs = REPO_ROOT / "engine" / "workbench" / "jobs"
    discovery = REPO_ROOT / "engine" / "discovery" / "stepping.py"
    acquisition = REPO_ROOT / "engine" / "acquisition" / "stepping.py"
    commits = REPO_ROOT / "engine" / "canonical_commits" / "acceptance.py"
    accepting = REPO_ROOT / "engine" / "native_acceptance" / "stepping.py"
    accepted = REPO_ROOT / "engine" / "native_acceptance" / "acceptance.py"
    staging = REPO_ROOT / "engine" / "canonical_content" / "staging.py"
    semantic_tasks = REPO_ROOT / "engine" / "semantic_tasks" / "stepping.py"
    evaluation_runs = REPO_ROOT / "engine" / "evaluation_runs" / "stepping.py"
    allowed = (PACKAGE, controller, scheduler, jobs, discovery, acquisition, commits, accepting,
               accepted, staging, semantic_tasks, evaluation_runs, NORMALIZATION,
               REPAIR_RUNS, INDEX_OPERATIONS, INDEX_OWNER, RELEASES, RELEASE_ROUTES,
               SEGMENTS, CANDIDATES, CANDIDATE_ROUTES, REPAIR_ROUTES, TASK_BUDGET)  # fmt: skip
    assert _importers("engine.execution", allowed) == []
    assert _importers("engine.current_control", (controller, operations)) == []
    assert _importers("engine.scheduling", (scheduler,)) == []
    from engine.workbench.runtime import Runtime

    assert Runtime.__dataclass_fields__["operations"].default is None
    assert Runtime.__dataclass_fields__["jobs"].default is None
    assert Runtime.__dataclass_fields__["discovery"].default is None
    assert Runtime.__dataclass_fields__["acquisition"].default is None
    assert Runtime.__dataclass_fields__["commits"].default is None
    assert Runtime.__dataclass_fields__["native_acceptance"].default is None
    assert Runtime.__dataclass_fields__["semantic_tasks"].default is None
    assert Runtime.__dataclass_fields__["evaluation_runs"].default is None
    assert Runtime.__dataclass_fields__["normalization"].default is None
    assert Runtime.__dataclass_fields__["reconciliation"].default is None
    assert Runtime.__dataclass_fields__["causal_lineage"].default is None
    assert Runtime.__dataclass_fields__["content_inspection"].default is None
    assert Runtime.__dataclass_fields__["relation_planning"].default is None
    assert Runtime.__dataclass_fields__["indexes"].default is None
    assert Runtime.__dataclass_fields__["generation_releases"].default is None
    assert Runtime.__dataclass_fields__["resolution_candidates"].default is None
    assert Runtime.__dataclass_fields__["repairs"].default is None


def test_nothing_in_production_constructs_the_semantic_acceptance_act() -> None:
    """The act that accepts semantic proposals is a library, and it takes nothing of the kernel
    itself (ADR-285). Outside its package only reconciliation and the causal lineage import it: its
    values and its readers of accepted assertions, never the act (ADR-289, ADR-294). The reader of
    accepted content takes the name of a kind (ADR-308). Relation planning is handed the act by its
    installer and takes its readers and values only (ADR-312). The projections take what an index
    row is and the one function that writes it again, never an accepted version (ADR-316). The
    segments are made of what its readers read, and are judged by its digest (ADR-334). A search for
    candidates reads the index row of an assertion and the one rule that judges it (ADR-344)."""
    engine = REPO_ROOT / "engine"
    package = engine / "semantic_acceptance"
    readers = [engine / name for name in ACCEPTANCE_NAMES]
    assert _importers("engine.semantic_acceptance", (package, *readers)) == []
    for reader in readers:
        taken: set[str] = set()
        for path in sorted(reader.rglob("*.py")):
            names, rest = _named(path.read_text(encoding="utf-8"), "engine.semantic_acceptance")
            taken |= names
            assert reaching(rest, "engine.semantic_acceptance") == [], path.name
        assert taken == ACCEPTANCE_NAMES[reader.name]
    named = [p.name for p in package.glob("*.py") if "engine.execution" in p.read_text("utf-8")]
    assert named == []


@pytest.mark.parametrize(
    "line",
    [
        "import engine.semantic_acceptance", "import engine.semantic_acceptance as a",
        "from engine import semantic_acceptance", "from engine import codec, semantic_acceptance",
        "from engine.semantic_acceptance.act import SemanticAcceptance",
        'importlib.import_module("engine.semantic_acceptance")',
    ],
)  # fmt: skip
def test_the_scan_sees_every_way_to_the_module_that_holds_the_act(line: str) -> None:
    text = f"import importlib\nfrom engine.semantic_acceptance import Proposed\n{line}\n"
    names, rest = _named(text, "engine.semantic_acceptance")
    assert names == {"Proposed"} and reaching(rest, "engine.semantic_acceptance")
    assert not reaching(_named(text.replace(line, ""), "engine.semantic_acceptance")[1],
                        "engine.semantic_acceptance")  # fmt: skip


ACCEPTANCE_NAMES = {
    "reconciliation": {
        "ASSERTION", "AcceptedAssertion", "AssertionIdentity", "Proposed", "read_accepted",
        "read_accepted_assertion", "stated_retention",
    },
    "causal_lineage": {
        "ASSERTION", "REFINES", "ROLES", "AcceptedAssertion", "AssertionIdentity",
        "accepted_lineage", "as_stored", "body_dependencies", "edge_problem", "key_of",
        "read_accepted", "stated_digests", "use_dependencies",
    },
    "content_inspection": {"ASSERTION"},
    "relation_planning": {
        "AcceptedChange", "AssertionIdentity", "OntologySignatures", "Proposed", "change_content",
        "key_of", "read_accepted", "stated_retention", "subject_key",
    },
    "canonical_projections": {
        "HELD", "INDEX_COLUMNS", "INDEX_JOINS", "NOT_PROJECTED", "PREDICATE",
        "PROJECTION_VERSION", "RECORD", "AssertionIdentity", "IndexedAssertion", "RegistryEntry",
        "asked_entry", "found_absent", "index_row_operators", "index_row_state", "project_again",
        "registered", "semantic_digest",
    },
    "canonical_segments": {
        "AssertionIdentity", "has_cycle", "read_accepted", "semantic_digest", "stated_retention",
        "storable_id",
    },
    "resolution_candidates": {
        "ASSERTION", "INDEX_COLUMNS", "INDEX_JOINS", "AssertionIdentity", "index_row_state",
        "semantic_digest",
    },
}  # fmt: skip
NORMALIZATION = REPO_ROOT / "engine" / "normalization"
NORMALIZATION_NAMES = {
    "CurrentContext", "EffectRecord", "ExecutionRefusal", "JobPlan", "Limits", "read_attempts",
    "read_job", "require_effect_authority", "resolve_effect", "scoped_ref",
}  # fmt: skip


def test_the_normalization_kernel_takes_reads_and_the_effect_guard_only() -> None:
    """The normalization package takes exactly these names, all from the kernel's root: it reads
    a job, asks for effect authority, compares effects and states the plan of a job as the kernel's
    own value types (``JobPlan``, ``Limits``, ADR-280 §3); it never registers, claims, renews,
    finishes or schedules a job (ADR-270)."""
    taken: set[tuple[str | None, str]] = set()
    for path in sorted(NORMALIZATION.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "engine.execution"
            ):
                taken |= {(node.module, alias.name) for alias in node.names}
            if isinstance(node, ast.Import):
                assert not [a for a in node.names if a.name.startswith("engine.execution")]
    assert taken == {("engine.execution", name) for name in NORMALIZATION_NAMES}


REPAIR_RUNS = REPO_ROOT / "engine" / "repair_runs"
REPAIR_NAMES = {
    "CurrentContext", "EffectAuthority", "ExecutionRefusal", "require_effect_authority",
    "stored_policy_epoch",
}  # fmt: skip
ACTING_NAMES = {
    "AttemptOutcome", "CurrentContext", "ExecutionRefusal", "JobPlan", "JobView", "LedgerView",
    "RecordAuthority", "RootLedger", "TERMINAL_STATES", "Usage", "claim", "finish",
    "read_attempts", "read_job", "read_ledger", "register_job", "scoped_ref",
}  # fmt: skip


def test_the_repair_writer_takes_the_effect_guard_and_one_module_acts_as_a_job() -> None:
    """The repair writer asks for effect authority and reads a scope's epoch (ADR-301). Only
    ``acting`` registers, claims and finishes a job: the one under which a command takes its one
    step, over before anybody else sees it (ADR-353). Nothing renews, cancels or schedules one."""
    taken = dict[str, set[str]]()
    for path in sorted(REPAIR_RUNS.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken[path.name] = names
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken.pop("acting.py") == ACTING_NAMES
    assert set().union(*taken.values()) == REPAIR_NAMES


REPAIR_ROUTES = REPO_ROOT / "engine" / "workbench" / "repairs"
HELD_RECORDS = REPO_ROOT / "engine" / "workbench" / "held_records.py"
REPAIR_OWNER_NAMES = {"CurrentContext", "is_member", "scoped_ref"}


def test_the_repair_owner_takes_kernel_values_and_one_read() -> None:
    """The mounted owner reads who is a member of a tenant. How a repair's root stands it is told
    by the package of repairs (ADR-358), and its commands act through that alone. Nothing else in
    production imports that, but what the readers of stored records ask of open repairs (ADR-355,
    ADR-356)."""
    taken = set[str]()
    for path in sorted(REPAIR_ROUTES.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken |= names
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == REPAIR_OWNER_NAMES
    assert _importers("engine.repair_runs", (REPAIR_RUNS, REPAIR_ROUTES, HELD_RECORDS)) == []


INDEX_OPERATIONS = REPO_ROOT / "engine" / "canonical_projections" / "operations.py"
INDEX_OPERATION_NAMES = {
    "AttemptOutcome", "Claim", "CurrentContext", "ExecutionRefusal", "JobPlan", "JobView",
    "RecordAuthority", "Usage", "read_job", "read_ledger", "register_job",
    "require_effect_authority", "scoped_ref", "stored_policy_epoch",
}  # fmt: skip


def test_the_index_operations_take_these_kernel_names() -> None:
    """A rebuild or validation is one job of the kernel: registered, and its outcome written under
    the effect guard. It never claims, renews, finishes, cancels or schedules one (ADR-319)."""
    names, rest = _named(INDEX_OPERATIONS.read_text(encoding="utf-8"), "engine.execution")
    assert names == INDEX_OPERATION_NAMES and reaching(rest, "engine.execution") == []


RELEASES = REPO_ROOT / "engine" / "generation_releases"
RELEASE_NAMES = {
    "AttemptOutcome", "Claim", "CurrentContext", "ExecutionRefusal", "JobPlan", "JobView",
    "RecordAuthority", "Usage", "read_job", "read_ledger", "register_job",
    "require_effect_authority", "scoped_ref",
}  # fmt: skip


def test_the_release_operations_take_these_kernel_names() -> None:
    """A validation or publication is one job of the kernel: registered, and its outcome and the
    release written under the effect guard. The package never claims, renews, finishes, cancels or
    schedules one, and only its handler module registers one (ADR-326)."""
    taken = set[str]()
    for path in sorted(RELEASES.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        assert path.name == "operations.py" or names <= {"scoped_ref"}, path.name
        taken |= names
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == RELEASE_NAMES


INDEX_OWNER = REPO_ROOT / "engine" / "workbench" / "indexes" / "owner.py"
INDEX_OWNER_NAMES = {"CurrentContext", "ExecutionRefusal", "JobView", "RecordAuthority", "Usage"}


def test_the_index_owner_takes_kernel_values_only() -> None:
    """The mounted owner passes on the caller's context and the record authority, tells a refusal
    and says what a settled attempt used. It calls no act of the kernel, and the rest of its package
    takes nothing of it (ADR-321 §4)."""
    names, rest = _named(INDEX_OWNER.read_text(encoding="utf-8"), "engine.execution")
    assert names == INDEX_OWNER_NAMES and reaching(rest, "engine.execution") == []


RELEASE_ROUTES = REPO_ROOT / "engine" / "workbench" / "generation_releases"


def test_the_release_owner_takes_kernel_values_only() -> None:
    """As the index owner: it passes on the context and the record authority, tells a refusal and
    says what a settled attempt used (ADR-328)."""
    taken = set[str]()
    for path in sorted(RELEASE_ROUTES.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken |= names
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == INDEX_OWNER_NAMES


SEGMENTS = REPO_ROOT / "engine" / "canonical_segments"


def test_the_segment_writer_takes_the_effect_guard_and_the_lease() -> None:
    """A set is sealed by whoever holds a job already. The package asks for effect authority, and
    reads how long that lease still runs (ADR-340 §6), in one place. It never registers, claims,
    renews, finishes or schedules a job, and nothing in production constructs it (ADR-335)."""
    taken = dict[str, set[str]]()
    for path in sorted(SEGMENTS.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken |= {path.name: names} if names else {}
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == {"current.py": {"CurrentContext", "read_job", "require_effect_authority"}}
    assert _importers("engine.canonical_segments", (SEGMENTS,)) == []


CANDIDATES = REPO_ROOT / "engine" / "resolution_candidates"
CANDIDATE_NAMES = {
    "attempts.py": {
        "AttemptOutcome", "Claim", "CurrentContext", "ExecutionRefusal", "JobView", "Usage",
        "require_effect_authority", "stored_policy_epoch",
    },
    "runs.py": {
        "CurrentContext", "JobPlan", "RecordAuthority", "read_job", "read_ledger", "register_job",
        "scoped_ref",
    },
    "accounting.py": {"scoped_ref"},
    "passes.py": {"scoped_ref"},
    "record_store.py": {"scoped_ref"},
}  # fmt: skip


def test_the_candidate_runs_take_these_kernel_names() -> None:
    """A run is one job of the kernel: registered, and each partition and the run written under the
    effect guard. It never claims, renews, finishes, cancels or schedules one (ADR-346)."""
    taken = dict[str, set[str]]()
    for path in sorted(CANDIDATES.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken |= {path.name: names} if names else {}
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == CANDIDATE_NAMES


CANDIDATE_ROUTES = REPO_ROOT / "engine" / "workbench" / "resolution_candidates"


def test_the_candidate_owner_takes_kernel_values_only() -> None:
    """As the index owner (ADR-348)."""
    taken = set[str]()
    for path in sorted(CANDIDATE_ROUTES.rglob("*.py")):
        names, rest = _named(path.read_text(encoding="utf-8"), "engine.execution")
        taken |= names
        assert reaching(rest, "engine.execution") == [], path.name
    assert taken == INDEX_OWNER_NAMES


TASK_BUDGET = REPO_ROOT / "engine" / "task_configuration" / "budget.py"
TASK_BUDGET_NAMES = {"BUDGET_DIMENSIONS", "DECISION_CURRENCIES", "Limits", "Usage"}


def test_the_task_budget_reader_takes_kernel_vocabulary_only() -> None:
    """The task policy budget reader imports exactly the kernel's dimension and currency
    vocabulary and its two value types from the package root, and calls none of them but the
    ``Usage`` constructor: it registers, claims, schedules, reserves, adopts and mounts nothing
    (ADR-183 §10). Every other module of its package imports nothing from the kernel."""
    tree = ast.parse(TASK_BUDGET.read_text(encoding="utf-8"))
    taken = [
        (node.module, alias.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("engine.execution")
        for alias in node.names
    ]
    assert taken and {m for m, _ in taken} == {"engine.execution"}
    assert {name for _, name in taken} == TASK_BUDGET_NAMES
    called = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert called & TASK_BUDGET_NAMES == {"Usage"}
    assert not any(isinstance(node, ast.Import) for node in ast.walk(tree))
    package = TASK_BUDGET.parent
    others = [p for p in _importers("engine.execution", ()) if p.parent == package]
    assert others == [TASK_BUDGET]


_IMPORT_PROBE = """
import builtins, io, socket, sys
import psycopg

def refuse(*args, **kwargs):
    raise AssertionError("side effect at import")

for module_name in sys.argv[1:]:
    real_open = builtins.open
    builtins.open = io.open = refuse
    socket.socket = refuse
    psycopg.connect = refuse
    try:
        __import__(module_name)
    finally:
        builtins.open = io.open = real_open
print("imported", len(sys.argv) - 1)
"""


def test_every_module_imports_without_side_effects() -> None:
    """In a fresh interpreter, importing every module opens no file, socket or database
    connection and loads no Django (import is cheap and inert)."""
    names = _modules()
    assert {f"engine.execution.{m}" for m in ("budget", "transactions", "vocabulary")} <= set(names)
    # The codec and psycopg are imported first so only the kernel's own import is probed.
    preload = "import engine.codec, engine.control, psycopg\n"
    probe = subprocess.run(
        [sys.executable, "-c", preload + _IMPORT_PROBE + _DJANGO_CHECK, *names],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
        check=False,
    )
    assert probe.returncode == 0, probe.stderr
    assert probe.stdout.splitlines() == [f"imported {len(names)}", "django absent"]
    for name in names:
        assert importlib.import_module(name).__name__ == name


_DJANGO_CHECK = """
print("django absent" if "django" not in sys.modules else "django loaded")
"""
