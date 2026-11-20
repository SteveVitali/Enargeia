from pathlib import Path
import os
root=Path(os.environ['CONTROL'])/'diagnostics/reviewer/mounted'
src=(root/'shell.spec.ts').read_text()
target="        expect(await (await refused).finished()).toBeNull();"
assert src.count(target)==1
# Install passive Playwright lifecycle observers before starting the refusal, and report them as data.
# response.finished() is an extra CDP-side observation; give it a finite diagnostic window.
src=src.replace("        const refused = holder.waitForResponse(", """        const transportEvents = new Map<Request,string>();
        holder.on("requestfinished", r => { if (r.url() === registrationURL) transportEvents.set(r,"finished"); });
        holder.on("requestfailed", r => { if (r.url() === registrationURL) transportEvents.set(r,"failed"); });
        const refused = holder.waitForResponse(""")
src=src.replace(target,'''        const refusalResponse = await refused;
        console.info("After server release, mounted terminal status and direct 503",refusalMessage,transportEvents.get(refusalResponse.request()) ?? "no event yet");
        const completion = await Promise.race([
          refusalResponse.finished().then(e => e ? "reported error" : "finished"),
          new Promise<string>(ok => setTimeout(() => ok("not observed in 1500ms"),1500)),
        ]);
        console.info("Extra Playwright finished observation",completion);''').replace('        console.info("Refusal transport finished before settled visibility checks");','')
for anchor,label in [('        await fixture.command("stall_refusal");','Arming real refusal'),('        const witnessed = await holder.evaluateHandle','Mounted read in pending state'),('        holder.off("request", countRegistration);','Request counter sampling'),('        await holder.goto(fixture.origin + "/signin");','Navigating to sign-in'),('      if (other !== first) await other.close();','Finishing scenario')]:
    src=src.replace(anchor,'        console.info("'+label+'");\n'+anchor)
(root/'observations.spec.ts').write_text(src)

