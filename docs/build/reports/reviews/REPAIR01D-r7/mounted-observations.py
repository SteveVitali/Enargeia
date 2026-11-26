from pathlib import Path
import os
c=Path(os.environ["CONTROL"])
front=c/"diagnostics/environment/tree/frontend"
dst=c/"diagnostics/reviewer/mounted"
dst.mkdir()
(dst/"node_modules").symlink_to(front/"node_modules",target_is_directory=True)
(dst/"package.json").write_text('{"type":"module"}\n')
config=(front/"playwright.config.ts").read_text()
assert config.count('testDir: "tests"')==1
(dst/"playwright.config.ts").write_text(config.replace('testDir: "tests"','testDir: "."'))
src=(front/"tests/shell.spec.ts").read_text()
def insert(before, addition):
    global src
    assert src.count(before)==1
    src=src.replace(before,addition+before)
insert("        let requests = 0;", "        const resumedBody = Promise.withResolvers<void>();\n")
insert("            await request.fulfill({\n              json: { ...permitted, policy_epoch: \"resumed\" },", "            await resumedBody.promise;\n")
insert("          await expect.poll(() => requests).toBeGreaterThanOrEqual(2);", "")
anchor="          await expect.poll(() => requests).toBeGreaterThanOrEqual(2);\n"
src=src.replace(anchor,anchor+'''          try {
            expect(await search.inputValue()).toBe("selection before visibility refresh");
            expect(await holder.getByRole("status").innerText()).toBe("Current registration checked.");
            console.info("Held resumed GET: old success banner coexists with old selection");
          } finally { resumedBody.resolve(); }
''')
insert("        registrations.length = 0;",'''        expect(await (await refused).finished()).toBeNull();
        console.info("Refusal transport finished before settled visibility checks");
''')
insert('        await fixture.command("enable", { mailbox, password: chosen });\n        await holder.reload();\n        await expect(holder.getByRole("status")).toHaveText(\n          "Current registration checked.",\n        );\n      }','''        console.info("Fixture witnessed peer closure during pagehide, before re-enable/teardown");
''')
(dst/"shell.spec.ts").write_text(src)

