"""The one kernel that admits native records for normalization and executes an admitted semantic
program over them (canonical §12.1-§12.2; D202 ``NormalizeRequest`` -> ``NormalizeResult``).

``Normalization.run`` runs inside the caller's open transaction and returns typed proposals: it
commits nothing, accepts nothing and starts no transaction. TX-A (``engine.canonical_commits``)
judges and accepts each proposal separately. In order:

1. the request: schema, every control identity it states twice, its fingerprint, its clocks;
2. the current activation (``SemanticEligibility.require_current``), the transaction's first lock:
   the job's scope as owned, every other scope of the base vector as read, ascending;
3. the job: the execution kernel's effect authority at this fence, root, cancellation generation;
4. the current ``derive`` use, per scope;
5. the run effect: a changed request under the same key is a conflict, an unknown outcome is
   refused, and a completed one is served, its original clocks and policy unchanged, only after
   steps 6 and 8 judged it again now;
6. the native admission and each observation's place in the approved scope;
7. the program, then the result's own checks and limits;
8. steps 2 to 4 once more at a fresh clock (``confirm``), right before the effect is recorded.

Any refusal raises ``NormalizationRefusal`` and records nothing. The clock is the database's.
``inference_at`` is the actual inference time: not before anything the run rests on, not in the
future and never older than the run's own ``max_elapsed_ms``.

The caller owes: an open transaction whose first locking act is this call; a rollback after any
exception; and, when its COMMIT does not answer, the same effect again (same key and fingerprint)
under its authority, claim and inference clock of then, never a new effect key. A serialization
failure or a deadlock is raised as itself. After ``limits.expires_at`` nothing is run or served.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from fractions import Fraction
from typing import Any, Final

import psycopg

from engine.canonical_commits import UseGate, Witness
from engine.codec import encode
from engine.evaluation_design import instant_of
from engine.execution import CurrentContext, EffectRecord, resolve_effect
from engine.interpreter import PinnedInputs
from engine.semantic_eligibility import (
    Act,
    CompiledHeld,
    EligibilityRefusal,
    Eligible,
    Held,
    SemanticEligibility,
    require_scope,
)
from engine.semantic_rules import freeze, plain, same

from .admission import Admission, admit
from .documents import EXECUTION, check_result, decode_request, instant
from .emission import WITHHELD, Emission, Emitted, emitted, observation_ref
from .ports import UNCONNECTED, ExecutionFacts, ExecutionRules, Jobs, NativeRecords, Runs
from .records import (
    Connection,
    Doc,
    JobHeld,
    NormalizationRefusal,
    NormalizationRun,
    RecordedRun,
    asked,
    known,
    require,
)

DERIVE: Final = "derive"
MAX_STEPS: Final = 1 << 16  # the pure runtime's own bound; D202 states no limit for it


def database_clock(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT pg_catalog.clock_timestamp()").fetchone()
    if row is None or not isinstance(row[0], datetime):
        raise ConnectionError("no database clock")
    return row[0]


@dataclass(frozen=True, slots=True)
class Normalization:
    """The kernel over its owners (module docstring). ``realm`` and ``effect`` are the
    installer's: the realm this runtime serves and the effect a promotion must allow. ``control``
    is the current-control witness of one scope inside a connection."""

    realm: str
    effect: str
    eligibility: SemanticEligibility
    native: NativeRecords
    jobs: Jobs
    rules: Callable[[str, str], ExecutionRules]
    pinned: PinnedInputs
    control: Witness
    use: UseGate | None = None
    runs: Runs = UNCONNECTED
    facts: ExecutionFacts = UNCONNECTED
    clock: Callable[[Connection], datetime] = field(default=database_clock)

    def run(
        self, conn: Connection, request: Any, *, tenant_id: str, scope_id: str
    ) -> NormalizationRun:
        """Normalize exactly ``request`` for ``tenant_id`` under its job in ``scope_id``."""
        document = decode_request(request)
        require(_in_transaction(conn), "invalid", "transaction_required")
        started = time.monotonic()
        now = self._now(conn)
        self._clocks(document, now)
        held = self._eligible(conn, document, tenant_id, scope_id, now)
        self._authorized(conn, document, held, tenant_id, scope_id, now)
        execution = document["execution_request"]
        prior = self._prior(conn, document, tenant_id)
        self._head(conn, document, tenant_id)
        admission = self._placed(asked(
            lambda: admit(conn, self.native, tenant_id, document), "native_admission_unknown",
            EXECUTION,
        ), held, tenant_id)  # fmt: skip
        if prior is not None:
            # what is no longer permitted, or no longer in scope, is not served from a record
            then = {
                ref["id"] for d in prior["diagnostics"] if d["code"] == WITHHELD
                for ref in d["input_refs"]
            }  # fmt: skip
            require(set(admission.withheld) <= then, "forbidden", "recorded_use_withdrawn")
            result = prior
        else:
            limit = document["limits"]["max_elapsed_ms"] / 1000
            rules = asked(lambda: self.rules(self.realm, tenant_id), "rules_unknown")
            out = emitted(
                Emission(
                    conn,
                    self.realm,
                    tenant_id,
                    document,
                    held.program,
                    held.joins,
                    admission,
                    rules,
                    self.facts,
                    self.pinned,
                    lambda ref: self._emission_rule(tenant_id, ref),
                    MAX_STEPS,
                    lambda: time.monotonic() - started > limit,
                )
            )
            result = self._result(conn, document, held, admission, out, tenant_id)
        check_result(document, result)
        now = self._now(conn)
        self._clocks(document, now)
        again = asked(lambda: self.eligibility.confirm(conn, held, now), "eligibility_unjudged")
        self._authorized(conn, document, again, tenant_id, scope_id, now)
        if prior is None:
            run = RecordedRun(
                execution["effect_key"], document["request_fingerprint"], freeze(result), True
            )
            asked(lambda: self.runs.record(conn, tenant_id, run, document), "run_record_unknown")
        require(_in_transaction(conn), "unavailable", "transaction_ended")
        return NormalizationRun(freeze(plain(result)), prior is not None)

    # --- current authority ---------------------------------------------------------------------

    def _now(self, conn: Connection) -> datetime:
        now = known(lambda: self.clock(conn), datetime, "clock_unknown", "/")
        require(now.utcoffset() is not None, "unavailable", "clock_unknown")
        return now

    def _clocks(self, request: Doc, now: datetime) -> None:
        moment, limits = instant_of(now), request["limits"]
        pointer = f"{EXECUTION}/inference_at"
        inferred = instant(request["execution_request"]["inference_at"], pointer)
        require(inferred <= moment, "invalid", "inference_in_future", pointer)
        require(moment < instant(limits["expires_at"], "/limits/expires_at"), "exhausted",
                "limits_expired", "/limits/expires_at")  # fmt: skip
        elapsed = moment - inferred
        require(elapsed <= Fraction(limits["max_elapsed_ms"], 1000), "exhausted", "run_timeout",
                "/limits/max_elapsed_ms")  # fmt: skip
        count = len(request["execution_request"]["observation_ids"])
        require(count <= limits["max_input_records"], "exhausted", "input_records_exhausted",
                "/limits/max_input_records")  # fmt: skip

    def _eligible(
        self, conn: Connection, request: Doc, tenant_id: str, scope_id: str, now: datetime
    ) -> Eligible:
        scopes = [c["scope_id"] for c in request["base_snapshot"]]
        require(scope_id in scopes, "forbidden", "job_scope_not_in_base", "/base_snapshot")
        others = tuple(s for s in scopes if s != scope_id)
        act = Act(self.realm, tenant_id, (scope_id,), self.effect, now, others)
        execution = request["execution_request"]
        held = asked(
            lambda: self.eligibility.require_current(conn, plain(execution["activation_ref"]), act),
            "eligibility_unjudged", f"{EXECUTION}/activation_ref",
        )  # fmt: skip
        program = held.program
        for named, own, member in (
            (execution["program_ref"], program["artifact"], "program_ref"),
            (execution["program_ref"], held.binding["program_ref"], "program_ref"),
            (execution["dependency_manifest_ref"], held.binding["dependency_manifest_ref"],
             "dependency_manifest_ref"),
            (execution["budget_ref"], program["budget_profile_ref"], "budget_ref"),
        ):  # fmt: skip
            require(same(named, own), "conflict", "not_the_activated_record",
                    f"{EXECUTION}/{member}")  # fmt: skip
        inferred = instant(execution["inference_at"], f"{EXECUTION}/inference_at")
        effective = instant(held.binding["effective_at"], f"{EXECUTION}/activation_ref")
        require(effective <= inferred, "invalid", "inference_precedes_activation",
                f"{EXECUTION}/inference_at")  # fmt: skip
        return held

    def _authorized(
        self, conn: Connection, request: Doc, held: Eligible, tenant_id: str, scope_id: str,
        now: datetime,
    ) -> None:  # fmt: skip
        execution, epoch = request["execution_request"], held.binding["policy_epoch"]
        control = asked(lambda: self.control(conn, scope_id), "control_unavailable")
        job = known(
            lambda: self.jobs.held(
                conn, request["job_id"], request["fence"],
                CurrentContext(control, scope_id, epoch, tenant_id),
            ),
            JobHeld, "job_unknown", "/job_id",
        )  # fmt: skip
        for stated, current, code, pointer in (
            (execution["effect_key"], job.effect_key, "job_of_another_effect", "/job_id"),
            (request["root_budget_id"], job.root_ledger_id, "job_of_another_root",
             "/root_budget_id"),
            (request["cancellation_scope_id"], job.cancellation_scope_id,
             "another_cancellation_scope", "/cancellation_scope_id"),
            (request["cancellation_generation"], job.cancellation_generation,
             "cancellation_generation_changed", "/cancellation_generation"),
            (execution["current_control_generation"], held.binding["control_generation"],
             "control_generation_changed", f"{EXECUTION}/current_control_generation"),
        ):  # fmt: skip
            require(stated == current, "stale", code, pointer)
        inferred = instant(execution["inference_at"], f"{EXECUTION}/inference_at")
        claimed = known(lambda: job.claimed_at, datetime, "job_unknown", "/job_id")
        require(instant_of(claimed) <= inferred, "invalid", "inference_precedes_claim",
                f"{EXECUTION}/inference_at")  # fmt: skip
        self._used(request, epoch, tenant_id, inferred, now)

    def _used(self, request: Doc, epoch: int, tenant_id: str, inferred: Any, now: datetime) -> None:
        """The run's own current ``derive`` use: an extraction or acceptance permit is another
        act's and never stands in for it."""
        pointer = f"{EXECUTION}/current_policy_binding"
        binding = request["execution_request"]["current_policy_binding"]
        evaluation = binding["f1_evaluation"]
        scope = evaluation["request_scope"]
        require(binding["gate_act"] == scope["act"] == DERIVE, "forbidden", "use_act_mismatch",
                pointer)  # fmt: skip
        require(evaluation["result"] == "permit", "forbidden", "use_denied", pointer)
        require(binding["current_policy_epoch_at_gate"] == evaluation["policy_epoch"] == epoch,
                "stale", "policy_epoch_changed", pointer)  # fmt: skip
        moment = instant_of(now)
        starts = [instant(t, pointer) for t in (evaluation["evaluated_at"], scope["valid_from"])]
        ends = [
            instant(t, pointer)
            for t in (evaluation["valid_until"], scope["valid_until"])
            if t is not None
        ]
        require(all(t <= inferred for t in starts) and all(moment < t for t in ends), "stale",
                "use_expired", pointer)  # fmt: skip
        gate = self.use
        if gate is None:
            raise NormalizationRefusal("unavailable", "current_use_unknown", pointer)
        for cut in request["base_snapshot"]:
            allowed = asked(
                lambda cut=cut: gate.judge(plain(binding), cut["scope_id"], tenant_id, now),  # type: ignore[misc]
                "current_use_unknown", pointer,
            )  # fmt: skip
            require(type(allowed) is bool, "unavailable", "current_use_unknown", pointer)
            require(allowed is True, "forbidden", "use_denied", pointer)

    # --- the effect and its inputs -------------------------------------------------------------

    def _prior(self, conn: Connection, request: Doc, tenant_id: str) -> Doc | None:
        """The recorded result of exactly this effect, or ``None`` when it never ran."""
        key, fingerprint = (
            request["execution_request"]["effect_key"],
            request["request_fingerprint"],
        )
        pointer = f"{EXECUTION}/effect_key"
        found = asked(
            lambda: self.runs.recorded(conn, tenant_id, key), "run_effect_unknown", pointer
        )
        if found is None:
            return None
        require(type(found) is RecordedRun, "unavailable", "run_effect_unknown", pointer)
        state = "accepted" if found.completed is True else "staged"
        existing = EffectRecord(found.effect_key, found.fingerprint, state)  # type: ignore[arg-type]
        resolved = asked(lambda: resolve_effect(existing, key, fingerprint), "run_effect_unknown",
                         pointer)  # fmt: skip
        # an effect whose outcome nobody knows is reconciled by its owner, never run again here
        require(resolved == "prior_result", "unavailable", "run_outcome_unknown", pointer)
        result: Doc = plain(found.result)
        check_result(request, result)
        return result

    def _head(self, conn: Connection, request: Doc, tenant_id: str) -> None:
        pointer = f"{EXECUTION}/expected_knowledge_head"
        name = request["execution_request"]["expected_knowledge_head"]
        vector = known(
            lambda: self.facts.knowledge_head(conn, tenant_id, name), (tuple, list),
            "knowledge_head_unknown", pointer,
        )  # fmt: skip
        base = [(c["scope_id"], c["sequence"]) for c in request["base_snapshot"]]
        require([tuple(cut) for cut in vector] == base, "stale", "knowledge_head_differs", pointer)

    def _placed(self, admission: Admission, held: Eligible, tenant_id: str) -> Admission:
        """Each observation judged against the approved scope by itself: one beyond it is
        withheld, one nobody can place refuses the run."""
        approved = held.binding["scope"]
        inside, outside = [], []
        for item in admission.admitted:
            pointer = f"{EXECUTION}/observation_ids/{item.observation_id}"
            placed = known(
                lambda item=item: self.facts.placed(self.realm, tenant_id, plain(item.body)),  # type: ignore[misc]
                Mapping, "observation_scope_unknown", pointer,
            )  # fmt: skip
            require(set(placed) == set(approved), "unavailable", "observation_scope_unknown",
                    pointer)  # fmt: skip
            try:
                require_scope(placed, approved, pointer)
                inside.append(item)
            except EligibilityRefusal:
                outside.append(item.observation_id)
        return replace(admission, admitted=tuple(inside), withheld=(*admission.withheld, *outside))

    def _emission_rule(self, tenant_id: str, ref: Doc) -> Doc:
        held = known(
            lambda: self.eligibility.owners.emission_rule(self.realm, tenant_id, plain(ref)), Held,
            "emission_rule_unknown", "/emission_rule_ref",
        )  # fmt: skip
        exact = held.digest == ref["digest"] and same(held.body["artifact"], ref)
        require(exact, "stale", "emission_rule_not_exact", "/emission_rule_ref")
        return held.body

    def _unmapped(self, tenant_id: str, program: Doc) -> list[str]:
        """What the activated mapping itself says it does not map."""
        pointer = "/program_ref/mapping_proposal_ref"
        named = plain(program["artifact"])
        compiled = known(
            lambda: self.eligibility.owners.compiled(self.realm, tenant_id, named),
            CompiledHeld, "mapping_unknown", pointer,
        )  # fmt: skip
        ref, held = program["mapping_proposal_ref"], compiled.proposal
        exact = held.digest == ref["digest"] and same(held.body["artifact"], ref)
        require(exact, "stale", "mapping_not_exact", pointer)
        return [str(s) for s in held.body["unmapped_selectors"]]

    # --- the result ----------------------------------------------------------------------------

    def _result(
        self, conn: Connection, request: Doc, held: Eligible, admission: Admission, out: Emitted,
        tenant_id: str,
    ) -> dict[str, Any]:  # fmt: skip
        execution, limits = request["execution_request"], request["limits"]
        unmapped = self._unmapped(tenant_id, held.program)
        inputs = [i.observation_id for i in admission.admitted]
        edges = {
            "inputs": [observation_ref(i) for i in sorted(inputs, key=lambda n: n.encode("utf-8"))],
            "derived": [
                {"effect_id": p["effect_id"], "rule": p["emission_rule_ref"],
                 "program": p["program_ref"], "join": p["approved_join_ref"],
                 "from": [[e["observation_ref"]["id"], e["selector"]]
                          for e in (*p["support"], *p["contrary"])]}
                for p in out.proposals
            ],
        }  # fmt: skip
        nodes = len(inputs) + len(out.proposals)
        links = sum(len(d["from"]) for d in edges["derived"])
        require(nodes <= limits["max_dependency_nodes"] and links <= limits["max_dependency_edges"],
                "exhausted", "dependencies_exhausted", "/limits/max_dependency_edges")  # fmt: skip
        lineage = known(
            lambda: self.facts.lineage(conn, tenant_id, request["run_id"], edges), Mapping,
            "lineage_manifest_unknown", "/lineage_manifest_ref",
        )  # fmt: skip
        whole = not (unmapped or out.abstentions or admission.withheld)
        status = "blocked" if not inputs else "success" if whole else "partial"
        result = {
            "contract_type": "NormalizeResult",
            "run_id": request["run_id"],
            "request_fingerprint": request["request_fingerprint"],
            "emission_batch": {
                "request_id": execution["request_id"],
                "program_ref": plain(execution["program_ref"]),
                "activation_ref": plain(execution["activation_ref"]),
                "status": status,
                "proposals": out.proposals,
                "unmapped_selectors": unmapped,
                "abstentions": out.abstentions,
                "processed_observations": len(inputs),
                "withheld_observations": len(admission.withheld),
                "complete_in_declared_frame": admission.complete,
                "semantic_change_cause": "first_mapping",
                "current_policy_binding": plain(execution["current_policy_binding"]),
            },
            "values": out.values,
            "input_count": len(execution["observation_ids"]),
            "support_attachments": [],
            "lineage_manifest_ref": plain(lineage),
            "diagnostics": out.diagnostics,
        }
        size = len(asked(lambda: encode(result), "result_malformed", "/result"))
        require(size <= limits["max_bytes"], "exhausted", "result_bytes_exhausted",
                "/limits/max_bytes")  # fmt: skip
        return result


def _in_transaction(conn: Connection) -> bool:
    try:
        status = conn.info.transaction_status
        return not conn.closed and status == psycopg.pq.TransactionStatus.INTRANS
    except Exception:
        return False
