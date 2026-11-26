"""Insert additive observations into a disposable copy of the normal mounted journey."""
import difflib
from pathlib import Path
import sys
w,c=map(Path,sys.argv[1:])
p=w/'frontend/tests/shell.spec.ts'
s=p.read_text()
anchor='        expect((await fixture.command("peer_closed")).closed).toBe(false);'
extra='''
        // Independent observer after the real refusal has completed.
        let lateGets = 0;
        const countLate = (r: Request) => {
          if (r.url() === registrationURL && r.method() === "GET") lateGets++;
        };
        holder.on("request", countLate);
        try {
          const outcome = await holder.evaluate(async () => {
            if (document.hidden) throw Error("Expected a visible mounted shell");
            const before = document.querySelector('[role="status"]')?.textContent;
            document.dispatchEvent(new Event("visibilitychange"));
            const immediate = document.querySelector('[role="status"]')?.textContent;
            // Cross both the event-handler microtask boundary and the normal 2s interval.
            await new Promise<void>(resolve => setTimeout(resolve, 2150));
            const after = document.querySelector('[role="status"]')?.textContent;
            return { before, immediate, after, times: document.querySelectorAll("time").length };
          });
          const expected = "Current control unavailable · OPS01";
          expect(outcome).toEqual({before:expected,immediate:expected,after:expected,times:0});
          expect(lateGets).toBe(0);
          console.info("Independent settled refresh", JSON.stringify({outcome,lateGets}));
        } finally {
          holder.off("request",countLate);
        }
'''
assert s.count(anchor)==1
result=s.replace(anchor,anchor+'\n'+extra)
dest=w/'frontend/tests/r5-independent.spec.ts'
assert not dest.exists()
dest.write_text(result)
(c/'extra-browser-check.patch').write_text(''.join(difflib.unified_diff(s.splitlines(True),result.splitlines(True),fromfile='frontend/tests/shell.spec.ts',tofile='frontend/tests/r5-independent.spec.ts')))
