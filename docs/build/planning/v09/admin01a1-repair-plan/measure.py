"""Price and emit one documentary role/phase. No engine import or product execution."""

import argparse
import difflib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import tiktoken
import materials as m

enc = [tiktoken.get_encoding(n) for n in ("cl100k_base", "o200k_base")]


@lru_cache(None)
def counts(b):
    return tuple(len(e.encode(b.decode(), disallowed_special=())) for e in enc)


def cost(b):
    return max(counts(b))


def groups(*names):
    return set().union(*(m.groups[n] for n in names))


def one(keys, needle):
    found = [k for k in keys if needle in k]
    if len(found) != 1:
        raise ValueError((needle, found))
    return found[0]


# Frozen source-level partitions for mixed records. Preserve both halves without re-showing
# adjudication with the prospective requirements or charging it twice at reconciliation.
screen = json.loads((m.HERE / "screening.json").read_text())
split = {}
for path, (digest, early, late) in screen.items():
    raw = Path(path).read_bytes()
    if m.sha(raw) != digest:
        raise ValueError(
            f"Current governing source changed; reclassify mixed text before delivery: {path}"
        )
    logical = {m.MANIFEST: m.MAN, m.LEDGER: m.LED}.get(path, path)
    split[logical] = [
        m.select("screen", path, phase, ranges)
        for phase, ranges in (("governing clauses", early), ("deferred record", late))
    ]

# Each role has all interpreted originals. Helpers producing only historical partitions, old
# implementation briefs and bulk success/custody are not code-worker decision inputs.
core = groups(
    "recovery",
    "debt",
    "current",
    "source",
    "account",
    "projector",
    "readrules",
    "adr",
    "postadr",
    "harness",
    "ports",
    "identity",
    "mount-code",
    "reader",
    "mount-tests",
    "D-tests",
    "client",
    "rules",
    "status",
    "timing",
    "tools",
)
core |= groups("consumer-routes")
core.discard("docs/adr/README.md")  # generated index is verified by its own generator
core.discard(str(m.SKILLS / "build-memory/templates/ticket.md"))
# Supplied normative outputs already include the generic projection and complete check interface.
# Keep all source identities, including aliases for byte-contained documentary inputs.
evidence = groups("r6", "diags-D", "diags-E", "oracle")
index = one(m.groups["livedoc"], "BUILD_INDEX")
core.add(index)
contracts = {m.CONTRACT, m.VERIFY, m.ADOPT}
upstream_coverage = str(m.SPLIT / "coverage.md")
# Entire original instrument is preserved in custody. Its adopted requirements, including
# seven successor routes, are already present in 115/115a, current AGENTS and the manifest.
# Drop only the superseded PR placement paragraph and standalone former author's handback.
coverage = Path(upstream_coverage).read_bytes().splitlines(True)
covered = m.select(
    "semantic",
    upstream_coverage,
    "ownership, verification and successor contributions",
    [b"".join(coverage[4:29]), b"".join(coverage[31:34]), b"".join(coverage[37:])],
)
core.remove(upstream_coverage)
core.add(covered)
for p in sorted(m.groups["routing"]):
    if "115c_" in p:
        routing = m.select(
            "semantic",
            p,
            "successor gate, dependencies, scope and final closure",
            [
                line
                for line in Path(p).read_text().splitlines(True)
                if line.startswith(("- **Depends on:**", "- **Gate status:**", "Sequence115c"))
            ],
        )
    else:
        routing = m.select(
            "semantic",
            p,
            "B45 effective predecessor",
            [
                line
                for line in Path(p).read_text().splitlines(True)
                if line.startswith("> Amended 2026-11-19")
            ],
        )
    core.add(routing)


# Actual second-pass matters. Include complete likely changed final files and adjacent callers.
# The independent review's first visit already reads every final changed file and entire delta.
def add_files(*keys):
    return {m.file("extra", p) for p in keys}


acct = add_files(
    m.A,
    m.B + "accounts.py",
    m.B + "urls.py",
    m.U + "test_account_effects.py",
    m.U + "test_generation_transitions.py",
    m.U + "test_mailbox_evidence.py",
    m.SPLIT / "account-flow.md",
)
acct.update(
    k
    for k in m.groups["account"]
    if "G3_" in k or "MailboxVerification" in k or "smaller_inputs.account_shapes" in k
)
orig15 = one(m.groups["account"], "lines 1357-1434")
p = orig15.split(" sha256 ")[0].removeprefix("view: ")
acct.add(m.select("repeat", p, "15.2", [m.body[orig15].split(b"### 15.2", 1)[1]]))
identity_tests = m.U + "test_identity.py"
acct.add(
    m.symbols(
        "repeat",
        identity_tests,
        " ".join(
            n.name
            for n in m.ast.parse(Path(identity_tests).read_bytes()).body
            if isinstance(n, m.ast.FunctionDef)
            and any(
                s in n.name
                for s in (
                    "signup",
                    "verif",
                    "reset",
                    "password_change",
                    "replay",
                    "email_change",
                    "rotation",
                    "reauthentication",
                    "garbage",
                    "account_action",
                )
            )
        ),
    )
)
acct.add(
    m.symbols(
        "repeat",
        m.T + "test_mount.py",
        "Fields post form active test_bindings_match_original_forms_and_wire test_session_rotation_and_revoke_reach_real_guards test_reset_is_bound_to_current_mailbox_and_revokes test_reset_checks_live_membership_before_commit_and_again_at_replay test_restricted_and_public_reset_share_a_single_effect test_closed_otp_and_public_error_preserve_only_safe_fields test_account_error_has_safe_request_id_and_actionable_target",
    )
)
acct.add(
    m.symbols(
        "repeat",
        m.T + "test_owner_eligibility.py",
        "owner forbid guard_credential_use test_issued_session_and_minted_context_require_current_eligible_owner test_historical_account_effect_needs_a_current_owner test_missing_mailbox_evidence_field_suppresses_delivery test_replay_needs_the_matching_consumed_challenge test_reset_prepares_before_first_effect test_exact_proof_row_is_independent_of_redemption test_fresh_and_historical_entrypoints_use_the_exact_proof_lookup test_missing_redemption_principal_has_a_closed_account_error",
    )
)
web = (
    add_files(
        m.B + "reader.py",
        m.F + "client.ts",
        m.F + "index.tsx",
        m.T + "test_reader.py",
        m.T + "browser_fixture.py",
        m.FT + "client.test.ts",
        m.FT + "shell.spec.ts",
    )
    | m.groups["status"]
)
web.update(
    k
    for k in m.groups["readrules"]
    if "E201-corrections" in k or "10_admin_api" in k or "[bootstrap]" in k
)
ops = (
    "arch_c01_4",
    "e201_ops_2",
    "e201_precondition_read",
    "e201_authoring_create",
    "e201_authoring_read",
    "sem_c07_6",
)
rules = []
for stage in m.r.stages("E201-openapi"):
    by_id = m.r.operation_rows(stage)
    rules.append(
        {
            key: {
                a: v
                for a, v in by_id[key]["operation"].items()
                if a
                in (
                    "x-current-permission",
                    "x-effect-contract",
                    "x-kind-permissions",
                    "x-mandatory-handler-guards",
                    "x-browser-transport-contract",
                )
            }
            for key in ops
        }
    )
wire = m.add(
    "repeat",
    "E201-openapi three-stage permissions, effects and secondary guards for six deciding operations",
    rules,
)
neg = m.add(
    "repeat",
    "A1 normative Problem and three authorization negatives",
    [json.loads((m.ns["i"].PACKET / "normative.json").read_bytes())["roots"][i] for i in (1, 4)],
)
web.update((wire, neg))
generated = m.F + "wire.generated.ts"
web.add(
    m.select(
        "repeat",
        generated,
        "Problem and declared read binding",
        [Path(generated).read_text().split("export type Problem", 1)[1]],
    )
)
review = (
    add_files(
        m.A,
        m.B + "reader.py",
        m.F + "client.ts",
        m.F + "index.tsx",
        m.T + "test_reader.py",
        m.U + "test_account_effects.py",
        m.U + "test_mailbox_evidence.py",
        m.SPLIT / "account-flow.md",
    )
    | m.groups["status"]
    | {wire, neg, one(m.groups["readrules"], "[bootstrap]")}
)
review.add(str(m.R6 / "original-findings.md"))
ROLES = (
    "author",
    "independent",
    "correction-account",
    "correction-registration",
    "recheck",
    "whole-repair",
    "blind-A1",
    "integration",
    "planning-recheck",
)
AUTHOR_WORK = {
    "startup, tools and paging": 105000,
    "ports, contract, dispatch and diff": 16000,
    "full suites, default teardown, interactive and source checks": 22000,
    "focused controls, debug and fixes": 20000,
    "implementation or independent analysis": 20000,
    "new tests and source rereads": 18000,
    "ADR, run, handback and reconciliation": 12000,
    "PR, both heads, validators and close": 10000,
}
BLIND_WORK = {
    "startup, tools and paging": 105000,
    "new product and test delta": 34000,
    "original-first audit and controls": 32000,
    "full verification, browser, sources and teardown": 24000,
    "reconciliation, AC matrix and handback": 19000,
}
INTEGRATION_WORK = {
    "startup, tools and paging": 105000,
    "new evidence, actual patch and decisions": 45000,
    "integrated verification": 30000,
    "parent matrix, CI and handback": 17000,
}


def unique(keys):
    """Only remove exact contained bytes in the SAME pass. Record retrieval coordinates."""
    kept = []
    aliases = {}
    for k in sorted(keys, key=lambda k: (-len(m.body[k]), k)):
        b = m.body[k]
        owner = next((other for other in kept if b and b in m.body[other]), None)
        if owner is None:
            kept.append(k)
        else:
            aliases[k] = [owner, m.body[owner].index(b), len(b)]
    return sorted(kept), aliases


# Both canonical §15 and the browser successor have a mandatory first read.
# Preserve the entire browser body, and give the reader the canonical-only runs in
# document order. Each marker resolves to an exact byte span of the complete donor.
def factor_browser():
    donor = one(m.groups["account"], "browser-security.md sha256")
    raw = m.body[orig15]
    reference = m.body[donor]
    left = raw.splitlines(True)
    right = reference.splitlines(True)
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    cursor = 0
    pieces = []
    assembly = []
    for a, b, n in matcher.get_matching_blocks():
        shared = b"".join(left[a : a + n])
        if len(shared) < 300:
            continue
        start = sum(map(len, left[:a]))
        at = sum(map(len, right[:b]))
        pieces.append(raw[cursor:start])
        pieces.append(
            f"\n[Identical browser-security.md bytes {at}..{at + len(shared)} apply here.]\n".encode()
        )
        assembly.append([cursor, start, at, len(shared)])
        cursor = start + len(shared)
    pieces.append(raw[cursor:])
    title = m.add(
        "factored",
        orig15 + " (unique text; shared spans in complete browser-security.md)",
        b"".join(pieces),
    )
    m.provenance[title] = dict(
        source=orig15,
        sha256=m.sha(raw),
        donor=donor,
        segments=assembly,
        tail_from=cursor,
        donor_sha256=m.sha(reference),
    )
    restored = b"".join(raw[a:z] + reference[d : d + n] for a, z, d, n in assembly) + raw[cursor:]
    if restored != raw or not assembly:
        raise ValueError("canonical/browser span equality")
    core.remove(orig15)
    core.add(title)
    return donor, title


BROWSER_SOURCE, CANONICAL_SOURCE = factor_browser()


OBSERVED = "aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e"
ORIGINAL = m.git("rev-parse", m.ORIGIN).decode().strip()
A1_ADRS = m.groups["postadr"]


@lru_cache(None)
def changed_entries(base, head):
    # No rename heuristics: both sides of a move remain visible, including the deletion.
    raw = m.git("diff", "--raw", "-z", "--no-abbrev", "--no-renames", base, head)
    fields = raw.split(b"\0")
    assert fields.pop() == b""
    out = {}
    for header, name in zip(fields[::2], fields[1::2], strict=True):
        old_mode, mode, old_blob, blob, status = header.decode().removeprefix(":").split()
        path = name.decode()
        if "/private/" in path or not re.fullmatch(r"[A-Za-z0-9._/+@ -]+", path):
            raise ValueError("unsupported or held Git path")
        allowed = {"000000", "100644", "100755"}
        if status not in ("A", "M", "D") or {old_mode, mode} - allowed:
            raise ValueError("unsupported Git change")
        out[path] = dict(status=status, old_mode=old_mode, mode=mode, old_blob=old_blob, blob=blob)
    return out


@lru_cache(None)
def git_patch(base, head, path):
    return m.git(
        "diff",
        "--no-renames",
        "--no-color",
        "--full-index",
        "--no-ext-diff",
        "--no-textconv",
        base,
        head,
        "--",
        path,
    )


def addition_header(patch, final):
    # Only LF delimits a Git line. CR and every other byte in a line are data.
    if b"\0" in final:
        raise ValueError("unsupported binary addition")
    if final:
        hunk = re.search(rb"^@@ -0,0 \+1(?:,\d+)? @@\n", patch, re.M)
        if hunk is None:
            raise ValueError("unsupported addition hunk")
        header = patch[: hunk.end()]
    else:
        header = patch
        if b"@@" in header or b"new file mode " not in header:
            raise ValueError("unsupported empty addition")
    lines = final.split(b"\n")
    restored = header + b"".join(b"+" + line + b"\n" for line in lines[:-1])
    if lines[-1]:
        restored += b"+" + lines[-1] + b"\n\\ No newline at end of file\n"
    if restored != patch:
        raise ValueError("addition patch reconstruction")
    return header


def range_delta(base, head, path, entry):
    patch = git_patch(base, head, path)
    status = entry["status"]
    final = None
    if status != "D":
        final = Path(path).read_bytes()
        if final != m.git("cat-file", "blob", entry["blob"]):
            raise ValueError("uncommitted input in final review: " + path)
        final.decode()  # text delivery only
        if not documentary(path):
            m.add("actual", path, final)
    if b"Binary files " in patch.split(b"@@", 1)[0] or b"\0" in patch:
        raise ValueError("unsupported binary patch")
    label = f"diff {base}..{head} {path}"
    receipt = dict(base=base, head=head, path=path, **entry, patch_sha256=m.sha(patch))
    if status == "A":
        header = addition_header(patch, final)
        # Receipt and listing point to the complete plain file. No second copy of the plus lines.
        delivered = (
            header
            + f"Added lines from complete file {path}; original Git patch SHA-256 {m.sha(patch)}.\n".encode()
        )
        receipt["header_bytes"] = len(header)
    else:
        # Includes deletions, mode-only changes and both sides of edits.
        delivered = patch
    key = m.add("delta", label, delivered)
    m.provenance[key] = receipt
    return key


def documentary(path):
    return path.startswith("docs/") or path == "AGENTS.md"


def observed_record(path):
    # Only used for the exact historical original..OBSERVED range. Authority comes
    # from the existing per-role source selections; archive bytes are Git-addressable.
    if path == "AGENTS.md":
        return "current startup and routing; historical patch after freeze"
    if path in A1_ADRS:
        return "A1 decisions and accounts; role-specific original source and reconciliation"
    if path.startswith(("docs/tickets/", "docs/build/planning/v09/admin01a-split/")) or path in (
        m.LEDGER,
        "docs/build/BUILD_INDEX.md",
        str(m.V09 / "worker-context.md"),
    ):
        return (
            "current role selections, byte-screened obligations and evidence; archived range in Git"
        )
    if path.startswith(
        (
            "docs/build/reports/",
            "docs/build/runs/",
            "docs/build/pr/",
            "docs/build/planning/v09/dispatch/",
            str(m.OLD) + "/",
            "docs/build/planning/v09/code-organization/",
        )
    ) or path in (
        "docs/adr/README.md",
        str(m.V09 / "ADMIN01A-preflight-20261118.json"),
    ):
        return "archived history; selected original observations, probes and current duties in role packet"
    raise ValueError("unclassified historical document: " + path)


@lru_cache(None)
def observed_docs():
    # The complete documentary range is pinned by these commits; partition once, verify
    # every original patch, retain every path/mode/blob and patch hash in coordinator custody.
    out = {}
    for p, entry in changed_entries(ORIGINAL, OBSERVED).items():
        if documentary(p):
            out[p] = dict(
                **entry,
                patch_sha256=m.sha(git_patch(ORIGINAL, OBSERVED, p)),
                disposition=observed_record(p),
            )
    return out


def plan(role, changed=(), base=None, extra=(), record_ranges=None, scope=None, release=None):
    head = m.git("rev-parse", "HEAD").decode().strip()
    base = (
        m.git(
            "rev-parse",
            "--verify",
            (base or (ORIGINAL if role == "blind-A1" else head)) + "^{commit}",
        )
        .decode()
        .strip()
    )
    early = core.copy()
    late = set()
    repeats = set()
    work = AUTHOR_WORK.copy()
    # The root's 503 ruling survives rotation out of the latest three events.
    ruling = screen[m.LEDGER][1][-1]
    early.add(m.select("current", m.LEDGER, "registration ruling", [ruling]))
    if role in (
        "author",
        "correction-account",
        "correction-registration",
        "integration",
    ):
        early |= contracts | evidence
    else:
        for raw, (obligation, history) in split.items():
            if raw in early:
                early.remove(raw)
                if role == "blind-A1" and raw in A1_ADRS:
                    late.add(raw)
                else:
                    early.add(obligation)
                    late.add(history)
        early.discard(index)
        late.add(index)
        late |= evidence
        if role != "blind-A1":
            early |= contracts
    if role == "blind-A1":
        early |= groups("whole-tests")
        if base != ORIGINAL:
            raise ValueError("the blind audit starts at the original A1 base")
        # 115a deliverable 5 delegates the pinned browser. The exact revision is
        # not in the npm lock. Only this compatibility fact precedes the audit.
        browser_adr = one(A1_ADRS, "ADR-036")
        early.add(
            m.select(
                "audit",
                browser_adr,
                "115a deliverable 5: pinned browser",
                [
                    b"Their browser manifest pins Chromium headless shell revision 1248, Chrome for Testing 156.0.8078.4."
                ],
            )
        )
        neutral = m.c.select(Path(m.VERIFY), ("Original-to-final audit assignment",))
        early.add(m.select("audit", m.VERIFY, "original audit assignment", [neutral]))
        late |= contracts
        work = BLIND_WORK.copy()
    elif role == "integration":
        work = INTEGRATION_WORK.copy()
    elif role == "planning-recheck":
        early |= groups("plan-tools", "phase4", "routing", "whole-tests")
        early |= evidence
        late -= evidence
        old_findings = str(m.R6 / "original-findings.md")
        for source, heading in (
            (old_findings, "## Six assigned repairs"),
            (str(m.REVIEW / "review.md"), "## Reconciliation after freeze"),
        ):
            raw = Path(source).read_bytes()
            cut = raw.index(heading.encode())
            early.remove(source)
            early.add(m.select("plan", source, "original assessment", [(0, cut)]))
            late.add(m.select("plan", source, "reconciliation", [(cut, len(raw))]))
        early |= add_files(
            m.OLD / "candidate-115d.md",
            m.OLD / "candidate-115e.md",
            m.HERE / "materials.py",
            m.HERE / "measure.py",
            m.HERE / "check_plan.py",
            m.HERE / "residual_checks.py",
        )
        late |= add_files(m.HERE / "HANDOFF.md", m.OLD / "adoption.md", m.OLD / "verification.md")
        early |= add_files(m.SKILLS / "build-memory/templates/ticket.md", m.HERE / "screening.json")
        r2 = m.REVIEW.with_name("ADMIN01A1-plan-r2")
        early |= add_files(
            *(
                r2 / name
                for name in (
                    "original-findings.md",
                    "coverage.md",
                    "challenge.py",
                    "range-check.py",
                )
            )
        )
        late |= add_files(r2 / "review.md")
        work = {
            "startup, tools and paging": 105000,
            "actual new inputs and handbacks": 18000,
            "independent plan challenge and remeasurement": 25000,
            "checks and custody": 12000,
        }
    elif role == "author" or role.startswith("correction-"):
        repeats |= {m.CONTRACT, m.VERIFY}
        repeats |= (
            acct
            if role == "correction-account"
            else web
            if role == "correction-registration"
            else acct | web
        )
    else:
        repeats |= review | {m.CONTRACT, m.VERIFY}
    if role in (
        "independent",
        "recheck",
        "whole-repair",
        "correction-account",
        "correction-registration",
    ):
        work["authored patch, findings, corrections and drift"] = 22000
    if role not in ("blind-A1", "planning-recheck"):
        work["unique historical obligations and custody handback"] = 3000

    # Use a verified checkout at the intended head. Classify all record/nonrecord changes,
    # including new sources outside conventional roots, before projecting their content.
    if scope is not None:
        if not role.startswith("correction-"):
            raise ValueError("actual finding scope belongs to a correction")
        # A cross-area correction is priced from the actual finding(s), not a second
        # full implementation of every initial defect. Keep both specs and all changed files.
        repeats = {m.CONTRACT, m.VERIFY} | set(scope)
        if not set(scope) <= set(m.body):
            raise ValueError("unresolved original source in finding scope")
    records = {} if record_ranges is None else dict(record_ranges)
    history = {}
    for p, entry in changed_entries(base, head).items():
        status = entry["status"]
        if documentary(p) and base == ORIGINAL and p not in records:
            previous = observed_docs().get(p)
            if previous and entry == {k: previous[k] for k in entry}:
                # Original path and both trees' entries equal the screened range.
                if m.sha(git_patch(base, head, p)) != previous["patch_sha256"]:
                    raise ValueError("archived Git patch differs")
                history[p] = previous
                if p == "AGENTS.md":
                    late.add(
                        m.add(
                            "delta",
                            f"diff {base}..{head} {p}",
                            git_patch(base, head, p),
                        )
                    )
                continue
        if documentary(p) and p not in records:
            raise ValueError("classify current mixed/record delta first: " + p)
        patch = range_delta(base, head, p, entry)
        if p in records:
            if not documentary(p):
                raise ValueError("product changes always require the full file and patch")
            if not (
                p.startswith(("docs/build/", "docs/tickets/", "docs/adr/")) or p == "AGENTS.md"
            ):
                raise ValueError("changed normative source needs fresh classification")
            policy = records.pop(p)
            digest = m.provenance[patch]["patch_sha256"]
            history[p] = dict(**m.provenance[patch], classification=policy)
            if role == "blind-A1":
                if policy["patch_phase"] == "before":
                    raise ValueError("blind documentary patch requires reconciliation")
                if policy["before"] and (
                    not policy.get("authority")
                    or not set(policy["authority"]) <= early
                    or p in A1_ADRS
                ):
                    raise ValueError(
                        "identify independent authority for each early documentary clause"
                    )
                if not policy.get("obligation_disposition"):
                    raise ValueError("classify operative duties and prior outcomes")
            if policy["patch_phase"] == "custody":
                if policy.get("patch_sha256") != digest or not policy.get("reason"):
                    raise ValueError("documentary custody requires exact patch identity and reason")
            elif policy["patch_phase"] not in ("before", "after"):
                raise ValueError("classify the patch")
            else:
                (early if policy["patch_phase"] == "before" else late).add(patch)
            if status == "D":
                if policy["before"] or policy["after"] or policy.get("custody"):
                    raise ValueError("deleted record has no final body")
                continue
            raw = Path(p).read_bytes()
            if m.sha(raw) != policy["sha256"] or raw != m.git("show", "HEAD:" + p):
                raise ValueError("record differs from screened head")
            cursor = 0
            custody = policy.get("custody", [])
            if custody:
                if not policy.get("reason"):
                    raise ValueError("custody requires a disposition")
                if not p.startswith(
                    (
                        "docs/build/reports/",
                        "docs/build/runs/",
                        "docs/build/pr/",
                        "docs/build/planning/",
                    )
                ):
                    # Unrelated history in a growing mixed record can remain in custody
                    # only when unchanged in the previously screened Git object. A new
                    # operative clause must get a semantic phase and an authority trace.
                    if p not in (m.LEDGER, m.MANIFEST) or not policy.get("obligation_disposition"):
                        raise ValueError("only classified documentary history may stay in custody")
                    prior = m.git("show", OBSERVED + ":" + p)
                    if not all(raw[lo:hi] in prior for lo, hi in custody):
                        raise ValueError("new mixed record bytes require semantic classification")
            for lo, hi in sorted(policy["before"] + policy["after"] + custody):
                if lo != cursor or not lo < hi <= len(raw):
                    raise ValueError("incomplete classification")
                cursor = hi
            if cursor != len(raw):
                raise ValueError("unclassified bytes")
            for key, stage in (("before", early), ("after", late)):
                if policy[key]:
                    stage.add(m.select("extra", p, "reviewed " + key, policy[key]))
            if role == "author" or role.startswith("correction-"):
                if policy.get("changed_at_self_review", True):
                    repeats.add(m.file("actual", p))
            continue
        early.add(patch)
        if status != "D":
            changed = set(changed) | {p}
    if records:
        raise ValueError("record classification outside the specified range")
    for p in changed:
        if documentary(p):
            raise ValueError("classify documentary inputs by phase")
        if "/private/" in p:
            raise ValueError("held path")
        k = m.file("actual", p)
        early.add(k)
        if role == "author" or role.startswith("correction-"):
            repeats = {s for s in repeats if m.provenance.get(s, {}).get("path") != k}
            repeats.add(k)
    # In a changed range, refer to any contained final product body by its exact
    # coordinates in the actual listing, even when the alias is an empty/small file.
    for stage, p in extra:
        if role == "blind-A1" and stage == "repeat":
            raise ValueError("classify blind extras before judgment or after freeze")
        if "/private/" in p and any(v in Path(p).parts for v in ("C11_artifacts", "D2_artifacts")):
            raise ValueError("held path")
        {"before": early, "after": late, "repeat": repeats}[stage].add(m.file("actual", p))
    stages = {}
    aliases = {}
    for name, keys in (("before", early), ("after", late), ("repeat", repeats)):
        stages[name], aliases[name] = unique(keys)
    spec = dict(
        role=role,
        base=base,
        head=head,
        release=release,
        changed=sorted(changed),
        extra=[list(item) for item in extra],
        finding_scope=None if scope is None else sorted(scope),
    )
    binding = m.sha(json.dumps(spec, sort_keys=True).encode())
    layouts = {s: listing(keys, role, s, binding, aliases[s]) for s, keys in stages.items()}
    measured = {s: sum(cost(m.body[k]) for k in keys) for s, keys in stages.items()}
    packing = 1000 + sum(cost(v.encode()) for v in layouts.values())
    subtotal = sum(measured.values()) + packing + sum(work.values())
    margin = (subtotal * 8 + 99) // 100
    return dict(
        **spec,
        binding=binding,
        records=history,
        stages=stages,
        aliases=aliases,
        measured=measured,
        packing=packing,
        work=work,
        listing_sha256={s: m.sha(t.encode()) for s, t in layouts.items()},
        margin8=margin,
        total=subtotal + margin,
        dispatch_admitted=False,
    )


def listing(keys, role, phase, binding, aliases):
    def origin(k):
        item = m.provenance.get(k, {})
        if " [governing clauses]" in k:
            return " bytes " + ",".join(f"{a}-{z}" for a, z in item["byte_ranges"])
        return ""

    text = f"{role} {phase} {binding}\n" + "".join(
        f"{n:03d}.txt  {k}{origin(k)}\n" for n, k in enumerate(keys, 1)
    )

    for key in keys:
        info = m.provenance.get(key, {})
        if "patch_sha256" in info and info["path"] in aliases:
            owner, start, size = aliases[info["path"]]
            text += f"Complete {info['path']}: {keys.index(owner) + 1:03d}.txt bytes [{start},{start + size}).\n"
    return text


def release_plan(role, release=None, changed=(), base=None):
    if release is None:
        return plan(role, changed, base)
    if changed or base:
        raise ValueError("actual release must specify all inputs in one manifest")
    manifest = release.read_bytes()
    cfg = json.loads(manifest)
    if (
        role != cfg["role"]
        or cfg["head"] != m.git("rev-parse", "HEAD").decode().strip()
        or not re.fullmatch(r"[0-9a-f]{40}", cfg["base"])
    ):
        raise ValueError("release role, base or head")
    overlays = cfg.get("working_records", {})
    dirty = (
        m.git("diff", "--name-only", "-z", "HEAD", "--", "docs", "AGENTS.md").decode().split("\0")
    )
    if {p for p in dirty if p} != set(overlays):
        raise ValueError("identify current working record overlay")
    for p, digest in overlays.items():
        if "/private/" in p or p not in screen or m.sha(Path(p).read_bytes()) != digest:
            raise ValueError("unscreened current working record")
    extras = []
    for item in cfg["extra"]:
        p = Path(item["path"]).resolve()
        if "private" in p.parts and {"C11_artifacts", "D2_artifacts"}.intersection(p.parts):
            raise ValueError("held path")
        raw = p.read_bytes()
        if m.sha(raw) != item["sha256"]:
            raise ValueError("extra body changed")
        m.add("actual", str(p), raw)
        extras.append((item["phase"], str(p)))
    window = cfg["effective_window"]
    if type(window) is not int or window <= 0:
        raise ValueError("invalid effective window")
    row = plan(
        role,
        cfg.get("changed", ()),
        cfg["base"],
        extras,
        cfg["records"],
        cfg.get("finding_scope"),
        m.sha(manifest),
    )
    row["working_records"] = overlays
    row["ceiling"] = min(700000, window)
    return row


def receipts(roles):
    keys = sorted(
        {
            k
            for row in roles.values()
            for s in row["stages"]
            for k in row["stages"][s] + list(row["aliases"][s])
        }
    )
    refs = {k: i for i, k in enumerate(keys)}
    inventory = [
        [k, len(m.body[k]), m.sha(m.body[k]), *counts(m.body[k]), m.provenance.get(k)] for k in keys
    ]
    rows = {}
    for role, row in roles.items():
        rows[role] = dict(
            row,
            stages={s: [refs[k] for k in v] for s, v in row["stages"].items()},
            aliases={
                s: {str(refs[k]): [refs[t], a, z] for k, (t, a, z) in v.items()}
                for s, v in row["aliases"].items()
            },
        )
    return dict(
        head=m.git("rev-parse", "HEAD").decode().strip(),
        inventory=inventory,
        roles=rows,
    )


def approved_phase(role, phase, row, approved):
    # Validate the whole priced release, including every phase, alias, scope and Git
    # representation. Inventory numbers may differ in a multi-role forecast.
    frozen = json.loads(approved.read_bytes())
    actual = receipts({role: row})

    def expand(doc):
        item = dict(doc["roles"][role])
        inv = doc["inventory"]
        item["stages"] = {s: [inv[i] for i in inds] for s, inds in item["stages"].items()}
        item["aliases"] = {
            s: sorted(
                [[inv[int(i)], inv[t], a, z] for i, (t, a, z) in v.items()],
                key=lambda r: r[0][0],
            )
            for s, v in item["aliases"].items()
        }
        return doc["head"], item

    if expand(frozen) != expand(actual):
        raise ValueError("approved release differs")
    if row["total"] >= row.get("ceiling", 700000):
        raise ValueError("complete release exceeds ceiling")
    from check_plan import phase_check

    phase_check(role, row, m.body)
    keys = row["stages"][phase]
    return keys, listing(keys, role, phase, row["binding"], row["aliases"][phase]).encode()


def emit(role, phase, directory, row, approved):
    if not row["release"]:
        raise ValueError("emission requires a priced actual release")
    keys, names = approved_phase(role, phase, row, approved)
    directory.mkdir(exist_ok=False)
    for n, k in enumerate(keys, 1):
        (directory / f"{n:03d}.txt").write_bytes(m.body[k])
    (directory / "inputs.txt").write_bytes(names)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--role", choices=ROLES)
    ap.add_argument("--phase", choices=("before", "after", "repeat"))
    ap.add_argument("--emit", type=Path)
    ap.add_argument("--approved-receipts", type=Path, default=m.HERE / "fit.json")
    ap.add_argument("--receipts", action="store_true")
    ap.add_argument("--changed", action="append", default=[])
    ap.add_argument("--base")
    ap.add_argument("--release", type=Path)
    args = ap.parse_args()
    if (
        args.release
        and not args.role
        or (args.emit or args.phase)
        and not (args.phase and args.role)
    ):
        ap.error("select the intended role and phase")
    roles = {
        n: release_plan(n, args.release, args.changed, args.base)
        for n in ([args.role] if args.role else ROLES)
    }
    if args.emit:
        emit(args.role, args.phase, args.emit, roles[args.role], args.approved_receipts)
    elif args.phase:
        r = roles[args.role]
        print(
            listing(
                r["stages"][args.phase],
                args.role,
                args.phase,
                r["binding"],
                r["aliases"][args.phase],
            ),
            end="",
        )
    elif args.receipts:
        print(json.dumps(receipts(roles), separators=(",", ":")))
    else:
        for n, v in roles.items():
            print(
                n,
                v["measured"],
                v["packing"],
                sum(v["work"].values()),
                v["margin8"],
                v["total"],
            )


if __name__ == "__main__":
    sys.modules.setdefault("measure", sys.modules[__name__])
    main()
