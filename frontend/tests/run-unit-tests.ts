// Runs the node:test unit suite over every *.test.ts under tests/unit/ (any
// depth) and fails when that discovery finds no test: node --test passes an
// empty glob, so a moved or renamed directory would otherwise pass silently.
// It also refuses a *.test.ts anywhere else under tests/: such a file would be
// skipped without any other signal.
import { spawnSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const UNIT_TESTS = "tests/unit/**/*.test.ts";

/** Every *.test.ts under `root` (relative, "/"-separated) outside its unit/ directory. */
export function misplacedUnitTests(root: string): string[] {
  return readdirSync(root, { recursive: true, encoding: "utf8" })
    .map((path) => path.split("\\").join("/"))
    .filter((path) => path.endsWith(".test.ts") && !path.startsWith("unit/"))
    .sort();
}

/** The test count in a node:test TAP report, or 0 when it states none. */
export function discoveredTests(tap: string): number {
  return Number(/^# tests (\d+)$/m.exec(tap)?.[1] ?? 0);
}

const misplaced = misplacedUnitTests("tests");
if (misplaced.length) {
  console.error(
    `Unit tests outside tests/unit/ would not run: ${misplaced.map((p) => `tests/${p}`).join(", ")}.`,
  );
  process.exit(1);
}
const patterns = process.argv.length > 2 ? process.argv.slice(2) : [UNIT_TESTS];
const scratch = mkdtempSync(join(tmpdir(), "enargeia-unit-"));
const report = join(scratch, "report.tap");
try {
  const run = spawnSync(
    process.execPath,
    [
      "--test",
      "--test-reporter=spec",
      "--test-reporter-destination=stdout",
      "--test-reporter=tap",
      `--test-reporter-destination=${report}`,
      ...patterns,
    ],
    { stdio: "inherit" },
  );
  if (run.status !== 0) process.exitCode = run.status ?? 1;
  else if (discoveredTests(readFileSync(report, "utf8")) === 0) {
    console.error(`No unit tests found under ${patterns.join(" ")}.`);
    process.exitCode = 1;
  }
} finally {
  rmSync(scratch, { recursive: true, force: true });
}
