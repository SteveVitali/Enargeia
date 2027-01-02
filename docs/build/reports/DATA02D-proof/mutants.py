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
ACT, ROW, ROWS, PROJ, ENV, GATE, OWN, WHOLE = (
    f"engine/semantic_acceptance/{n}.py"
    for n in ("act", "activation_row", "accepted_rows", "projection", "envelopes", "use_gate",
              "owners", "accepted_content")
)  # fmt: skip
KERNEL = "engine/canonical_commits/acceptance.py"
OFFLINE = [
    ("gate: exact type", GATE, "if type(found) is not RecordedUse:", "if found is None:"),
    ("gate: sealed", GATE, "if not recorded.sealed or request", "if request"),
    ("gate: tenant", GATE, " or request.tenant_id != tenant_id:", ":"),
    ("gate: exact quote", GATE, "if not _same(quoted, recorded.to_json()):", "if False:"),
    ("gate: an uncodable value", GATE, "    except CodecError:\n        return False", "    except CodecError:\n        return True"),
    ("gate: act", GATE, "if recorded.act != act or recorded", "if recorded"),
    # Not listed: ' or recorded.result != "permit"'. No test can tell it from its removal, since the
    # evaluator gives a refusal an empty window. It stays as a second barrier.
    ("gate: not made yet", GATE, 'not parse_time(quoted["evaluated_at"]) <= now < recorded', "not now < recorded"),
    ("gate: past its end", GATE, "<= now < recorded.valid_until", "<= now"),
    ("gate: unavailable policy", GATE, "        if not isinstance(current, Evaluation):\n            return None\n", ""),
    ("gate: the same answer", GATE, "not _same(_answer(current), _answer(recorded))\n            or current", "current"),
    ("gate: authority", GATE, "            or current.authority_id != recorded.authority_id\n", ""),
    ("gate: binding epoch", GATE, '            or current.epoch != binding["current_policy_epoch_at_gate"]\n', ""),
    ("gate: one epoch", GATE, "if policy is None or policy.epoch != current.epoch:", "if policy is None:"),
    ("gate: policy gone", GATE, "if policy is None or policy.epoch != current.epoch:", "if policy.epoch != current.epoch:"),
    ("gate: retention by the decisions", GATE, 'stated = {policy.decisions[d].decision.raw["retention_policy_ref"] for d in decisions}', "stated = set()"),
    ("gate: retention by the fields", GATE, '            stated.add(policy.field_policies[field_policy].raw["retention_ref"])', "            pass"),
    ("gate: retention named", GATE, "if stated != {named.id} or exact", "if exact"),
    ("gate: retention version", GATE, " or exact not in (None, named):", ":"),
    ("gate: retention unknown", GATE, 'return None if exact is None and binding["gate_act"] == "store" else True', "return True"),
    ("envelope: schema", ENV, 'require(conforms(envelope, D201, ENVELOPE), "envelope_invalid", "unavailable", name)', "pass"),
    ("envelope: store act", ENV, ' if b["gate_act"] == "store"]', "]"),
    ("envelope: one retention", ENV, 'require(len(named) == 1, "retention_not_one", "invalid", scope_id)', "pass"),
    ("read: tenant", ENV, "    if group is None:\n        return None\n", ""),
    ("read: every scope's change", ENV, "require(bool(cuts) and set(kept) == set(cuts),", "require(bool(kept),"),
    ("read: one change", ENV, "require(same and change.group_id == group_id,", "require(change.group_id == group_id,"),
    ("read: this group's change", ENV, "require(same and change.group_id == group_id,", "require(same,"),
    ("read: decoded change", ENV, "    except (CommitRefusal, CodecError):\n        raise refuse(\"accepted_change", "    except ZeroDivisionError:\n        raise refuse(\"accepted_change"),
    ("read: complete", ENV, "    require_complete(found, content, cuts, group_id)\n", ""),
    ("read: retention", ENV, 'require(row["retention_ref"] == retention.id,', "require(True,"),
    ("read: digest", ENV, 'require(row["semantic_digest"] == envelope["semantic_digest"],', "require(True,"),
    ("read: mirrored", ENV, 'require(row["mirrored"] is True and _indexed(row, body),', "require(_indexed(row, body),"),
    ("read: index", ENV, 'require(row["mirrored"] is True and _indexed(row, body),', 'require(row["mirrored"] is True,'),
    ("read: status", ENV, '        status in (most.status, "native_only")\n        and (', "        ("),
    ("read: value state", ENV, '        and row["value_state"] == most.value_state\n', ""),
    ("read: value columns", ENV, "        and all(row[c] == held.get(c) for c in VALUE_COLUMNS)\n", ""),
    ("read: support", ENV, '        and row["support_state"] == support_state(body)\n', ""),
    ("read: conflict group", ENV, '        and row["conflict_group"] == body["conflict_group"]\n', ""),
    ("read: extent named", ENV, '        and row["valid_extent_id"] == extent_id\n', ""),
    ("read: extent", ENV, '        and all(row[f"extent_{c}"] == (extent or {}).get(c) for c in _EXTENT)\n', ""),
    ("read: registered retention", ENV, 'if row is None:\n        raise refuse("retention_unregistered"', 'if False:\n        raise refuse("retention_unregistered"'),
    ("read: retention artifact", ENV, "require(fits_digest(subject, body, digest),", "require(True,"),
    ("read: lossless without its extent", ENV, '        and (status != "lossless" or extent is not None)\n', ""),
    ("read: value beside native_only", ENV, 'held = most.columns if status == "lossless" else {}', "held = most.columns"),
    ("read: extent basis", ENV, '"uncertainty_reason", "timezone_basis",', '"uncertainty_reason",'),
    ("read: extent literal", ENV, ', "native_literal")', ")"),
    ("read: a digest that cannot be made", WHOLE, "    except (CodecError, SubjectError):\n        return False", "    except (CodecError, SubjectError):\n        raise"),
    ("read: another digest profile", WHOLE, "if profile != ARTIFACT_PROFILE or body is None:", "if body is None:"),
    ("whole: content digest", WHOLE, "require(fits_digest(profile, manifest.body, named.digest),", "require(True,"),
    ("whole: allocation", WHOLE, "require(owners.keys() == {i.key for i in union.items},", "require(True,"),
    ("gate: projected fields", GATE, '        answer["included"] = [', '        answer["_"] = [] and ['),
    ("gate: omitted fields", GATE, '        answer["omitted"] = [[r.to_json(), name] for r, name in projection.omitted]\n', ""),
    ("gate: notices", GATE, '"allowed_projection_ref"})', '"allowed_projection_ref", "required_notice_refs"})'),
    ("act: its own limits", ACT, "read_accepted(conn, tenant_id, accepted.group_id, self._limits)", "read_accepted(conn, tenant_id, accepted.group_id)"),
    ("kernel: first aborted", KERNEL, "!= psycopg.pq.TransactionStatus.INTRANS:\n        return ()", "== psycopg.pq.TransactionStatus.IDLE:\n        return ()"),
    ("whole: count", WHOLE, "len(found) == len(proposed) == len({a.effect_id for a in found}) and all(", "all("),
    ("whole: distinct", WHOLE, "len(found) == len(proposed) == len({a.effect_id for a in found})", "len(found) == len(proposed)"),
    ("whole: owner's commit", WHOLE, "        and (a.scope_id, a.sequence) == (one.scope_id, cuts.get(one.scope_id))\n", ""),
    ("whole: body", WHOLE, '        and a.envelope()["semantic_digest"] == semantic_digest(a.identity, one.body)\n', ""),
    ("whole: content kept", WHOLE, "if manifest is None or manifest.body is None or allocation is None:", "if False:"),
    ("digest: inexact", ROWS, "    except CodecError as error:\n        raise refuse(\"assertion_not_exact\"", "    except ZeroDivisionError as error:\n        raise refuse(\"assertion_not_exact\""),
    ("signature: unregistered", OWN, "        if any(p.code == UNREGISTERED for p in checked.problems):\n            return None\n", ""),
    ("signature: problems", OWN, "return not checked.problems", "return True"),
    ("signature: inexact", OWN, "        except CodecError:\n            return False", "        except CodecError:\n            raise"),
    ("evidence: exact identity", OWN, 'if dict(ref) != {"kind": OBSERVATION, "id": ref["id"]}:', 'if ref["kind"] != OBSERVATION:'),
    ("evidence: kind", OWN, 'if dict(ref) != {"kind": OBSERVATION, "id": ref["id"]}:', "if len(ref) != 2:"),
    ("evidence: readable scope", OWN, "found is not None and found[0] in readable", "found is not None"),
    ("evidence: all known", OWN, "if not known or len(known) != len(found):", "if not known:"),
    ("evidence: contrary", OWN, '(*body["support"], *body["contrary"])', 'body["support"]'),
    ("evidence: covers", OWN, "return all(covers(", "return True or all(covers("),
    ("replaced: kind", OWN, 'if ref["kind"] != ASSERTION or "digest" not in ref:', 'if "digest" not in ref:'),
    ("replaced: digest stated", OWN, 'if ref["kind"] != ASSERTION or "digest" not in ref:', "if False:"),
    ("replaced: closed", OWN, "found.scope_id, closed is None)", "found.scope_id, True)"),
    ("handle: kind", OWN, " if ref.kind == SOURCE_RECORD else None", ""),
    ("handle: verified", OWN, "if held and held.verified and", "if held and"),
    ("handle: base", OWN, " and held.created_sequence <= base.get(held.scope_id, 0):", ":"),
    ("handle: scope", OWN, "for scope, cut in base_snapshot if scope in scopes}", "for scope, cut in base_snapshot}"),
    ("act: the check itself", ACT, "if type(handler) is not AssertionEligibility:", "if not isinstance(handler, AssertionEligibility):"),
    ("act: confirmed", ACT, "            for eligible in held:\n                _judged(partial(self._handler.eligibility.confirm, conn, eligible, now))\n", ""),
    ("act: earlier answers dropped", ACT, "            held.clear()  # an answer is good for its own transaction only\n", ""),
    ("act: says it did not look", ACT, 'detail = f"{refusal.detail}; {NOT_LOOKED_UP}"', "detail = refusal.detail"),
    ("act: judged once", ACT, "in {_name(r): r for r in refs}.values():", "in refs:"),
    ("act: identities compared", ACT, "require({a.effect_id: a.identity for a in found} == named,", "require(True,"),
    ("act: every effect named", ACT, "require(set(bodies) == set(named),", "require(True,"),
    ("act: other content", ACT, 'require(not content.others, "content_rows_unowned", "unavailable", ", ".join(content.others))', "pass"),
    ("act: activation set", ACT, "require(cited == stated,", "require(True,"),
    ("act: closures", ACT, 'require(not body["replaces"], "closure_unowned", "unavailable", effect_id)', "pass"),
    ("act: one retention", ACT, 'require(len(stated) == 1, "retention_not_one", "invalid", "owning scopes differ")', "pass"),
    ("kernel: first stays", KERNEL, "if _transaction(conn) != began:", "if not _transaction(conn):"),
    ("kernel: first ends", KERNEL, "if _transaction(conn) != began:", "if False:"),
    ("activation: tenant", ROW, 'require(tenant == tenant_id, "activation_unregistered", "absent", name)', "pass"),
    ("activation: reference", ROW, 'ref["kind"] == KIND and digest == ref["digest"]', "True"),
    ("activation: schema", ROW, "require((schema_uri, schema_version) == (C202.uri, C202.version),", "require(True,"),
    ("activation: body", ROW, "require(_equal(body, plain(binding)),", "require(True,"),
    ("activation: sidecar", ROW, "        require(equal,", "        require(True,"),
    ("activation: head", ROW, 'require(headed, "activation_not_head", "stale", name)', "pass"),
    ("rows: identity in use", ROWS, "require(not _held(conn, identity.assertion_id),", "require(True,"),
    ("rows: endpoint", ROWS, 'require(found is not None, "predicate_endpoint_differs", "invalid", pointer)', "pass"),
    ("rows: entity type", ROWS, 'require(stated == tuple(row), f"{role}_type_differs", "invalid", str(entity["id"]))', "pass"),
    ("rows: no receipt", ROWS, 'f"unissued:{VERSION}"', '"receipt-1"'),
    ("index: value kind", PROJ, 'require(predicate.value_kind == kind,', "require(True,"),
    ("index: object kind", PROJ, 'require(predicate.value_kind == "object",', "require(True,"),
    ("index: long decimal", PROJ, "if len(value) > DECIMAL_DIGITS:", "if False:"),
    ("index: negative zero", PROJ, 'if value.startswith("-") and not value.strip("-0."):', "if False:"),
    ("index: unit rule", PROJ, "if needed[predicate.unit_rule] is None:", "if False:"),
    ("index: unregistered unit", PROJ, '        if row is None:\n            return "the unit is not registered"\n', "        row = row or (None,)\n"),
    ("index: dimension", PROJ, "if predicate.unit_dimension not in (None, row[0]):", "if False:"),
    ("index: unregistered concept", PROJ, " if found is None else None\n", " if False else None\n"),
    ("index: empty text", PROJ, 'if kind == "text" and value == "":', "if False:"),
    ("index: reason of an extent", PROJ, 'if "known" in (extent["lower_state"], extent["upper_state"]):\n        return', "if True:\n        return"),
]  # fmt: skip
# What only PostgreSQL can show: SQL text, constraints, and the kernel's own path.
PG = [
    ("act: judged first", ACT, "first=judge, then=record", "then=record"),
    ("act: confirmed", ACT, "            for eligible in held:\n                _judged(partial(self._handler.eligibility.confirm, conn, eligible, now))\n", ""),
    ("act: earlier answers dropped", ACT, "            held.clear()  # an answer is good for its own transaction only\n", ""),
    ("act: stored activation", ACT, "            require_stored_activation(conn, eligible.binding, proposal.readable_scopes, tenant_id)\n", ""),
    ("act: an activation", ACT, 'require(bool(activations), "activation_missing", "invalid", "/effect/activation_refs")', "pass"),
    ("act: not again on a replay", ACT, "if not accepted.replayed:", "if True:"),
    ("act: storable identity", ACT, 'require(stated, "identities_malformed", "invalid", "not a storable identity")', "pass"),
    ("act: distinct identities", ACT, 'require(len(distinct) == len(named), "identity_repeated", "invalid", "identities")', "pass"),
    ("kernel: first ends", KERNEL, "if _transaction(conn) != began:", "if False:"),
    ("activation: scope", ROW, ' AND b.scope_id = ANY(%s)"', ' AND %s::text[] IS NOT NULL"'),
    ("rows: contrary", ROWS, 'UNRESOLVED if body["contrary"] else SUPPORTED', "SUPPORTED"),
    ("rows: extent said", ROWS, "    if extent is None:\n", "    if False:\n"),
    ("rows: subject registered", ROWS, 'if row is None:\n            raise refuse("subject_unregistered"', 'if False:\n            raise refuse("subject_unregistered"'),
    ("index: unavailable cell", PROJ, '"unavailable" if state == "unavailable" else "native_only"', '"native_only"'),
    ("read: tenant", ENV, "    if group is None:\n        return None\n", ""),
    ("read: complete", ENV, "    require_complete(found, content, cuts, group_id)\n", ""),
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
