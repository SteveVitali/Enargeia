"""Differential of the workbench client before and after the module split.

Usage (from frontend/, Node from .node-version):
    python3 ../docs/build/reports/CODEORG13A-proof/differential.py <old client.ts> <scratch dir>

Bundles the base commit's src/client.ts and this tree's src/workbench-client.ts with esbuild
(unminified ESM, the two libraries external), splits each bundle into its top-level declarations
and compares them by name after the three deliberate renames: `object` -> `isObject` (esbuild
emits `isObject2`, since wire.generated.ts has a private `isObject`), `isMaturity` -> `isEvidence`
and the `visibilitySequence` read -> `latestRefresh()`. Prints every declaration only one side has
and every differing body; the expected result is one new declaration (`latestRefresh`) and
one differing body (WorkbenchClient: the capabilities() doc comment).
"""

import difflib
import re
import shutil
import subprocess
import sys
from pathlib import Path

old_client, scratch = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
old_src = scratch / "old-src"
old_src.mkdir(parents=True, exist_ok=True)
shutil.copy2(old_client, old_src / "client.ts")
shutil.copy2("src/wire.generated.ts", old_src / "wire.generated.ts")
common = ["--bundle", "--format=esm", "--external:@tanstack/react-query", "--external:jsonc-parser"]
for entry, out in (
    (old_src / "client.ts", scratch / "old.js"),
    ("src/workbench-client.ts", scratch / "new.js"),
):
    subprocess.run(
        [
            "npx",
            "--no-install",
            "esbuild",
            str(entry),
            *common,
            f"--outfile={out}",
            "--log-level=warning",
        ],
        check=True,
    )


def declarations(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    name, body = None, []
    for line in path.read_text().split("\n"):
        if line.startswith("//"):
            continue
        m = re.match(r"^(?:export )?(?:async )?(?:function|class|var|let|const) ([\w$]+)", line)
        if m or line.startswith(("export {", "import ")):
            if name:
                out[name] = "\n".join(body)
            name, body = (m.group(1), [line]) if m else (None, [])
        elif name:
            body.append(line)
    if name:
        out[name] = "\n".join(body)
    return out


RENAMES = {"isObject2": "object", "isEvidence": "isMaturity"}  # latestRefresh is new


def normal(text: str) -> str:
    text = text.replace("latestRefresh()", "visibilitySequence")
    for new, old in RENAMES.items():
        text = re.sub(rf"\b{new}\b", old, text)
    return text.strip()


old, new = declarations(scratch / "old.js"), declarations(scratch / "new.js")
new_by_old = {RENAMES.get(k, k): v for k, v in new.items()}
print(f"old: {len(old)} declarations; new: {len(new)}")
print("only old:", sorted(set(old) - set(new_by_old)))
print("only new:", sorted(set(new_by_old) - set(old)))
for key in sorted(set(old) & set(new_by_old)):
    a, b = normal(old[key]), normal(new_by_old[key])
    if a != b:
        print(f"== {key} differs")
        print("\n".join(difflib.unified_diff(a.split("\n"), b.split("\n"), lineterm="", n=0)))
