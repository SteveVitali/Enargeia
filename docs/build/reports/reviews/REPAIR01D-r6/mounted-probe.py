from pathlib import Path
import difflib
c=Path(__file__).resolve().parent
w=Path.cwd()
target=w.parent/'mounted-check'
target.mkdir()
(target/'node_modules').symlink_to(w/'frontend/node_modules')
(target/'package.json').write_text('{"type":"module"}')
baseline=(w/'frontend/tests/shell.spec.ts').read_text()
revised=baseline
def insert(marker, addition):
    global revised
    assert revised.count(marker)==1
    revised=revised.replace(marker,addition+marker)
insert('          await pollNow();\n          await firstStarted;', '''          // A cleared search witnesses the resumed epoch actually reaching the mounted client.
          await search.fill("independent pending selection");
''')
insert('        } finally {\n          release();', '''          await expect(search).toHaveValue("");
          console.info("Resumed epoch reached mounted selection invalidation");
''')
insert('        await fixture.command("enable", { mailbox, password: chosen });\n        await holder.reload();\n        await expect(holder.getByRole("status")).toHaveText(\n          "Current registration checked.",\n        );\n\n        // Run the real Shell', '''        const settledRequests: Request[] = [];
        const trackSettled = (req: Request) => {
          if (req.url() === registrationURL) settledRequests.push(req);
        };
        holder.on("request", trackSettled);
        try {
          await refresh();
          await refresh();
          // Complete a real, unrelated same-origin fetch after the two dispatches.
          const css = await holder.evaluate(async () =>
            (await (await fetch("/workbench/assets/workbench.css", {cache:"no-store"})).text()).length
          );
          expect(css).toBeGreaterThan(0);
          await expect(holder.getByRole("status")).toHaveText("Current control unavailable · OPS01");
          expect(settledRequests).toHaveLength(0);
          console.info("Two visible events after settled 503; unchanged terminal DOM and zero registration GETs");
        } finally {
          holder.off("request", trackSettled);
        }
''')
(target/'shell.spec.ts').write_text(revised)
(c/'mounted-probe.patch').write_text(''.join(difflib.unified_diff(baseline.splitlines(True),revised.splitlines(True),fromfile='frontend/tests/shell.spec.ts',tofile='independent/shell.spec.ts')))
config=(w/'frontend/playwright.config.ts').read_text()
assert config.count('testDir: "tests"')==1
(target/'playwright.config.ts').write_text(config.replace('testDir: "tests"','testDir: "."'))
