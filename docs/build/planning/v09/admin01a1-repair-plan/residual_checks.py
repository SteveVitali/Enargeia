"""Affected documentary controls for the immutable plan-r2 challenge and range-check."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import check_plan as ck
import measure as x
from measure import m


def audit_range(row):
    """Reconstruct from the recipient's bytes, independently of the calculator's encoder."""
    keys = row["stages"]["before"]
    aliases = row["aliases"]["before"]

    def received(key):
        if key in keys:
            return m.body[key]
        owner, start, size = aliases[key]
        assert owner in keys
        return m.body[owner][start : start + size]

    base, head = row["base"], row["head"]
    paths = m.git("diff", "--name-status", "--no-renames", base, head).decode().splitlines()
    totals = {"A": 0, "M": 0}
    for line in paths:
        status, p = line.split("\t")
        if x.documentary(p):
            assert p in row["records"]
            continue
        totals[status] += 1
        key = f"diff {base}..{head} {p}"
        meta = m.provenance[key]
        blob = received(p)
        assert blob == m.git("show", head + ":" + p)
        original = x.git_patch(base, head, p)
        assert meta["patch_sha256"] == m.sha(original)
        if status == "A":
            header = received(key)[: meta["header_bytes"]]
            complete, _, tail = blob.rpartition(b"\n")
            lines = [b"+" + t + b"\n" for t in complete.split(b"\n")] if b"\n" in blob else []
            if tail:
                lines.append(b"+" + tail + b"\n\\ No newline at end of file\n")
            assert header + b"".join(lines) == original
            assert received(key)[len(header) :].startswith(b"Added lines from complete file ")
        else:
            assert received(key) == original
    assert totals == {"A": 40, "M": 7}
    assert len(paths) == sum(totals.values()) + len(row["records"])
    assert not any(m.PRODUCT in k and k.startswith("diff ") for k in keys)
    # A real deletion back to the original tree has no final file to deliver.
    p = ".node-version"
    deleted = x.changed_entries(head, base)[p]
    key = x.range_delta(head, base, p, deleted)
    assert deleted["status"] == "D" and deleted["mode"] == "000000"
    assert m.body[key] == x.git_patch(head, base, p)
    print(
        "Original Git bytes verified for 40 additions, seven edits and one reverse-range deletion.",
        len(row["records"]),
        "historical documentary paths classified.",
    )


def git_edges(tmp):
    # Real unindexed Git bytes; mode and LF semantics without a repository mutation.
    a, b = tmp / "plain", tmp / "executable"
    raw = b"one\r\ntwo"
    a.write_bytes(raw)
    b.write_bytes(raw)
    a.chmod(0o644)
    b.chmod(0o755)

    def diff(left, right):
        result = subprocess.run(
            ["git", "diff", "--no-index", "--full-index", "--", left, right],
            check=False,
            stdout=subprocess.PIPE,
        )
        assert result.returncode == 1
        return result.stdout

    patch = diff("/dev/null", b)
    header = x.addition_header(patch, raw)
    assert b"new file mode 100755" in header
    assert patch == header + b"+one\r\n+two\n\\ No newline at end of file\n"
    ck.reject("addition patch reconstruction", lambda: x.addition_header(patch, raw + b"\n"))
    ck.reject("unsupported binary addition", lambda: x.addition_header(patch, b"\x00"))
    modes = diff(a, b)
    assert b"old mode 100644\nnew mode 100755" in modes
    # The same raw-patch branch used for all seven historical edits carries mode-only
    # metadata. The final blob is identical on both sides of this control.
    from unittest.mock import patch as substitute

    entry = dict(
        status="M",
        old_mode="100644",
        mode="100755",
        old_blob="same-control-blob",
        blob="same-control-blob",
    )
    with (
        substitute.object(x, "git_patch", return_value=modes),
        substitute.object(m, "git", return_value=raw),
    ):
        key = x.range_delta("mode-control-base", "mode-control-head", str(b), entry)
        assert m.body[key] == modes
        assert m.provenance[key]["patch_sha256"] == m.sha(modes)


def content(row):
    # Corresponds to challenge.py's small ADR-040 passage and independent §16.4 mutation.
    passage = b"A replacement during a stalled diagnostic cancels its reader."
    key = next(k for k in row["stages"]["before"] if "16.4" in k)
    copied = m.body.copy()
    copied[key] += b"\n" + passage
    ck.reject(
        "A1 author account before freeze",
        lambda: ck.phase_check("blind-A1", row, copied),
    )
    copied[key] = copied[key].removesuffix(b"\n" + passage)
    ck.phase_check("blind-A1", row, copied)
    changed = copied[key].replace(b"503", b"502", 1)
    assert changed != copied[key] and len(changed) == len(copied[key])
    copied[key] = changed
    ck.reject(
        "complete canonical and E201 status bodies",
        lambda: ck.phase_check("blind-A1", row, copied),
    )


def release_controls(tmp, wrapper):
    head = m.git("rev-parse", "HEAD").decode().strip()
    assert head == x.OBSERVED, "reclassify and measure a different historical observation"
    adr = next(p for p in x.A1_ADRS if "ADR-040-" in p)
    raw = Path(adr).read_bytes()
    policy = dict(
        before=[],
        after=[[0, len(raw)]],
        sha256=m.sha(raw),
        patch_phase="after",
        obligation_disposition="115a deliverables 1–4, G3, canonical §16.4 and E201 §§3–4; full author account at reconciliation",
    )
    config = tmp / "release.json"
    approved = tmp / "approved.json"
    delivery = tmp / "before"
    report = {}
    for role in x.ROLES:
        cfg = dict(
            role=role,
            head=head,
            base=x.ORIGINAL if role == "blind-A1" else head,
            working_records={m.LEDGER: m.sha(Path(m.LEDGER).read_bytes())},
            effective_window=828400,
            records={adr: policy} if role == "blind-A1" else {},
            extra=[
                dict(
                    path=str(wrapper),
                    sha256=m.sha(wrapper.read_bytes()),
                    phase="before",
                )
            ],
        )
        config.write_text(json.dumps(cfg, sort_keys=True))
        row = x.release_plan(role, config)
        ck.phase_check(role, row, m.body)
        report[role] = {
            k: row[k]
            for k in (
                "base",
                "head",
                "release",
                "binding",
                "measured",
                "packing",
                "work",
                "margin8",
                "total",
            )
        }
        print(role, "release-control", row["total"], "margin", row["margin8"])
        assert not row["dispatch_admitted"] and row["total"] < row["ceiling"]
        if role != "blind-A1":
            continue
        audit_range(row)
        content(row)
        approved.write_text(json.dumps(x.receipts({role: row}), separators=(",", ":")))
        report[role]["receipt_sha256"] = m.sha(approved.read_bytes())
        (wrapper.parent / "blind-control-release.json").write_bytes(config.read_bytes())
        (wrapper.parent / "blind-control-receipt.json").write_bytes(approved.read_bytes())
        x.emit(role, "before", delivery, row, approved)

        def verify(phase="before", role=role):
            ck.verify_directory(role, phase, delivery, config, approved)

        verify()
        assert len(row["stages"]["before"]) != len(row["stages"]["after"])
        ck.reject("unexpected delivery file", lambda: verify("after"))
        # Mutate only the newly created test directory. Restore the valid original between controls.
        extra = delivery / "extra.txt"
        extra.write_bytes(b"x")
        ck.reject("unexpected delivery file", verify)
        extra.unlink()
        body = delivery / "001.txt"
        saved = body.read_bytes()
        body.unlink()
        ck.reject("unexpected delivery file", verify)
        body.write_bytes(saved + b"x")
        ck.reject("delivered body differs", verify)
        body.write_bytes(saved)
        names = delivery / "inputs.txt"
        good_list = names.read_bytes()
        names.write_bytes(good_list + b"x")
        ck.reject("phase listing", verify)
        names.write_bytes(good_list)
        for delta, refusal in [
            ({"head": x.ORIGINAL}, "release role, base or head"),
            ({"base": head}, "the blind audit starts at the original A1 base"),
            ({"role": "author"}, "release role, base or head"),
            ({"extra": []}, "approved release differs"),
            ({"records": {}}, "approved release differs"),
            ({"extra": [dict(cfg["extra"][0], sha256="0" * 64)]}, "extra body changed"),
        ]:
            config.write_text(json.dumps(dict(cfg, **delta), sort_keys=True))
            ck.reject(refusal, verify)
        config.write_text(json.dumps(cfg, sort_keys=True))
        verify()
    (wrapper.parent / "release-control-totals.json").write_text(json.dumps(report, indent=2) + "\n")
    tests = [
        m.T + "test_mount.py",
        m.T + "test_owner_eligibility.py",
        m.U + "test_identity.py",
    ]
    for names in (tests[:2], tests):
        row = x.plan("author", names)
        assert set(names) <= set(row["stages"]["repeat"])
        print("author with", len(names), "full conditional rereads", row["total"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "control", type=Path, help="private scratch directory outside the repository"
    )
    control = parser.parse_args().control.resolve()
    assert control.is_dir() and not control.is_relative_to(Path.cwd())
    wrapper = control / "documentary-wrapper.txt"
    body = b"Inspect the original assignment and report observations on the exact assigned tree.\n"
    if not wrapper.exists():
        with wrapper.open("xb") as out:
            out.write(body)
    assert wrapper.read_bytes() == body
    with tempfile.TemporaryDirectory(dir=control) as scratch:
        git_edges(Path(scratch))
        release_controls(Path(scratch), wrapper)
    print(
        "Verified actual wrapper and receipt, withholding/injection, original status corruption and directory/ref/phase controls."
    )
