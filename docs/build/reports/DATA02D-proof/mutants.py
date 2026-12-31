# ruff: noqa: E501
"""Removal mutants of ``engine.semantic_acceptance``: each takes one guard away, and a test must fail.

    python mutants.py <copy of the repository> offline|pg[:first] <runner command...>

Works on a throwaway copy only (``git archive``), never on a checkout. The runner is the shared
test runner's command line up to the test paths. A refused run (75, 76, 99) stops the script: it
is no result. The unchanged code must pass first.
``:first`` starts at the mutant of that number, to go on after a refusal."""

import pathlib
import subprocess
import sys

T = "tests/engine/semantic_acceptance"
ACT, ROW, ROWS, PROJ, ENV, GATE, OWN = (
    f"engine/semantic_acceptance/{n}.py"
    for n in ("act", "activation_row", "accepted_rows", "projection", "envelopes", "use_gate",
              "owners")
)  # fmt: skip
OFFLINE = [
    ("gate: exact type", GATE, "if type(found) is not RecordedUse:", "if found is None:"),
    ("gate: sealed", GATE, "if not recorded.sealed or request", "if request"),
    ("gate: tenant", GATE, " or request.tenant_id != tenant_id:", ":"),
    ("gate: exact quote", GATE, "if not _same(quoted, stated) or not", "if not"),
    ("gate: exact request", GATE, ' or not _same(request.scope.raw, stated["request_scope"]):', ":"),
    ("gate: act", GATE, "if recorded.act != act or recorded", "if recorded"),
    ("gate: recorded permit", GATE, ' or recorded.result != "permit"', ""),
    ("gate: unavailable policy", GATE, "        if not isinstance(current, Evaluation):\n            return None\n", ""),
    ("gate: permit now", GATE, 'current.result == "permit"', "True"),
    ("gate: authority", GATE, "current.authority_id == recorded.authority_id", "True"),
    ("gate: epoch", GATE, "current.epoch == recorded.epoch ==", "recorded.epoch =="),
    ("gate: binding epoch", GATE, ' == binding["current_policy_epoch_at_gate"]', ""),
    ("envelope: schema", ENV, 'require(conforms(envelope, D201, ENVELOPE), "envelope_invalid", "unavailable", name)', "pass"),
    ("envelope: store act", ENV, ' if b["gate_act"] == "store"]', "]"),
    ("envelope: one retention", ENV, 'require(len(named) == 1, "retention_not_one", "invalid", scope_id)', "pass"),
    ("digest: inexact", ROWS, "    except CodecError as error:\n        raise refuse(\"assertion_not_exact\"", "    except ZeroDivisionError as error:\n        raise refuse(\"assertion_not_exact\""),
    ("signature: unregistered", OWN, "        if any(p.code == UNREGISTERED for p in checked.problems):\n            return None\n", ""),
    ("signature: problems", OWN, "return not checked.problems", "return True"),
    ("signature: inexact", OWN, "        except CodecError:\n            return False", "        except CodecError:\n            raise"),
    ("evidence: kind", OWN, '    if ref["kind"] != OBSERVATION:\n        return None\n', ""),
    ("evidence: readable scope", OWN, "found is not None and found[0] in readable", "found is not None"),
    ("evidence: all known", OWN, "if not known or len(known) != len(found):", "if not known:"),
    ("evidence: contrary", OWN, '(*body["support"], *body["contrary"])', 'body["support"]'),
    ("evidence: covers", OWN, "return all(covers(", "return True or all(covers("),
    ("replaced: kind", OWN, 'if ref["kind"] != ASSERTION or "digest" not in ref:', 'if "digest" not in ref:'),
    ("replaced: digest stated", OWN, 'if ref["kind"] != ASSERTION or "digest" not in ref:', "if False:"),
]  # fmt: skip
PG = [
    ("act: judged first", ACT, "retention_ref=_retention_id(proposal), first=judge, then=record", "retention_ref=_retention_id(proposal), then=record"),
    ("act: confirmed", ACT, "            for eligible in held:\n                _judged(partial(self._handler.eligibility.confirm, conn, eligible, now))\n", ""),
    ("act: earlier answers dropped", ACT, "            held.clear()  # an answer is good for its own transaction only\n", ""),
    ("act: stored activation", ACT, "            require_stored_activation(conn, eligible.binding, proposal.readable_scopes, tenant_id)\n", ""),
    ("act: an activation", ACT, 'require(bool(activations), "activation_missing", "invalid", "/effect/activation_refs")', "pass"),
    ("act: not again on a replay", ACT, "if not accepted.replayed:", "if True:"),
    ("act: rows compared", ACT, "require(stored == expected and len(found) == len(expected),", "require(True,"),
    ("act: storable identity", ACT, 'require(stated, "identities_malformed", "invalid", "not a storable identity")', "pass"),
    ("act: distinct identities", ACT, 'require(len(distinct) == len(named), "identity_repeated", "invalid", "identities")', "pass"),
    ("act: every effect named", ACT, "require(set(bodies) == set(named),", "require(True,"),
    ("act: closures", ACT, 'require(not body["replaces"], "closure_unowned", "unavailable", effect_id)', "pass"),
    ("act: one retention", ACT, 'require(len(stated) == 1, "retention_not_one", "invalid", "owning scopes differ")', "pass"),
    ("activation: tenant", ROW, "if row is None or row[17] != tenant_id:", "if row is None:"),
    ("activation: scope", ROW, ' AND b.scope_id = ANY(%s)"', ' AND %s::text[] IS NOT NULL"'),
    ("activation: reference", ROW, 'ref["kind"] == KIND and digest == ref["digest"]', "True"),
    ("activation: body", ROW, "require(_equal(body, plain(binding)),", "require(True,"),
    ("activation: sidecar", ROW, "        require(equal,", "        require(True,"),
    ("activation: head", ROW, 'require(headed, "activation_not_head", "stale", name)', "pass"),
    ("rows: identity in use", ROWS, "require(not _held(conn, identity.assertion_id),", "require(True,"),
    ("rows: endpoint", ROWS, 'require(found is not None, "predicate_endpoint_differs", "invalid", pointer)', "pass"),
    ("rows: contrary", ROWS, 'UNRESOLVED if body["contrary"] else SUPPORTED', "SUPPORTED"),
    ("rows: extent said", ROWS, "    if extent is None:\n", "    if False:\n"),
    ("rows: subject type", ROWS, 'if row is None:\n            raise refuse("subject_unregistered"', 'if False:\n            raise refuse("subject_unregistered"'),
    ("index: value kind", PROJ, 'require(literal["kind"] == predicate.value_kind,', "require(True,"),
    ("index: long decimal", PROJ, 'if len(literal["value"]) > DECIMAL_DIGITS:', "if False:"),
    ("index: unit rule", PROJ, "if stated[predicate.unit_rule] is None:", "if False:"),
    ("index: unregistered unit", PROJ, '        if row is None:\n            return "the unit is not registered"\n', ""),
    ("index: dimension", PROJ, "if predicate.unit_dimension not in (None, row[0]):", "if False:"),
    ("index: unregistered concept", PROJ, "        if found is None:\n", "        if False:\n"),
    ("index: empty text", PROJ, 'if kind == "text" and literal["value"] == "":', "if False:"),
    ("index: unavailable cell", PROJ, '"unavailable" if state == "unavailable" else "native_only"', '"native_only"'),
    ("envelope: tenant", ENV, "    if read_group(conn, tenant_id, group_id) is None:\n        return None\n", ""),
    ("envelope: registered retention", ENV, 'if row is None:\n        raise refuse("retention_unregistered"', 'if False:\n        raise refuse("retention_unregistered"'),
    ("replaced: digest", OWN, 'envelope["record_digest"] != ref["digest"] or found', "found"),
    ("replaced: base", OWN, "found.sequence > base.get(\n            found.scope_id, 0\n        )", "False"),
]  # fmt: skip


def main(copy: pathlib.Path, group: str, runner: list[str]) -> int:
    if (copy / ".git").exists():
        raise SystemExit("a checkout, not a copy")
    survived = []
    if (
        first := subprocess.run([*runner, T], capture_output=True, text=True, check=False)
    ).returncode:
        raise SystemExit(f"the unchanged code does not pass: {first.returncode}")
    chosen, _, first_number = group.partition(":")
    mutants = {"offline": OFFLINE, "pg": PG}[chosen]
    for number, (name, path, old, new) in enumerate(
        mutants[int(first_number or 0) :], int(first_number or 0)
    ):
        file = copy / path
        whole = file.read_text("utf-8")
        if whole.count(old) != 1:
            raise SystemExit(f"{name}: found {whole.count(old)} times")
        file.write_text(whole.replace(old, new), "utf-8")
        try:
            run = subprocess.run([*runner, T], capture_output=True, text=True, check=False)
        finally:
            file.write_text(whole, "utf-8")
        if run.returncode in (75, 76, 99):
            raise SystemExit(f"{number} {name}: refused {run.returncode}: no result")
        print("killed  " if run.returncode == 1 else "SURVIVED", name, run.stdout.split("\n")[-2])
        survived += [name] if run.returncode != 1 else []
    print(f"{len(survived)} survived: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]))
