"""Verify every frozen recheck4 inventory row without printing repeated hashes."""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
INVENTORY = ROOT / "docs/build/reports/reviews/ADMIN01A1-r4/product-source-inventory.json"
BASE = "2027ee24bc8181620d106de97370ee98964fe2c6"
REVIEWED = "4fa511c31c504f6ebbecacd1e18a6bc725daf16a"


def main() -> None:
    inventory_bytes = INVENTORY.read_bytes()
    rows = json.loads(inventory_bytes)
    seen = set()
    changed = []
    with subprocess.Popen(
        ["git", "cat-file", "--batch"], cwd=ROOT,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    ) as git:
        assert git.stdin is not None and git.stdout is not None

        def read_blob(revision: str, path: str) -> bytes:
            git.stdin.write(f"{revision}:{path}\n".encode())
            git.stdin.flush()
            header = git.stdout.readline().decode().split()
            assert len(header) == 3 and header[1] == "blob", (revision, path, header)
            body = git.stdout.read(int(header[2]))
            assert git.stdout.read(1) == b"\n"
            return body

        for row in rows:
            assert len(row) == 4
            path, unchanged, size, digest = row
            assert isinstance(path, str) and "\n" not in path
            assert not Path(path).is_absolute() and ".." not in Path(path).parts
            assert "/private/" not in path and path not in seen
            assert type(unchanged) is bool and type(size) is int
            seen.add(path)
            current = read_blob(REVIEWED, path)
            previous = read_blob(BASE, path)
            assert len(current) == size, path
            assert hashlib.sha256(current).hexdigest() == digest, path
            assert (current == previous) is unchanged, path
            if not unchanged:
                changed.append({"path": path, "bytes": size, "sha256": digest})
        git.stdin.close()
        assert git.wait() == 0
    print(json.dumps({
        "at": subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip(),
        "base": BASE, "reviewed": REVIEWED,
        "inventory_sha256": hashlib.sha256(inventory_bytes).hexdigest(),
        "rows_verified": len(rows), "unchanged": len(rows) - len(changed),
        "changed": changed, "mismatches": [],
        "qualification": "All inventory fields checked; no semantic/code assurance inferred.",
    }, indent=2))


if __name__ == "__main__":
    main()
