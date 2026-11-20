from pathlib import Path
import os
d=Path(os.environ['CONTROL'])/'diagnostics/reviewer/mounted'
src=(d/'observations.spec.ts').read_text()
anchor='        const registrations: Request[] = [];'
assert src.count(anchor)==1
observation=r'''        // Observe exactly the stream that the normal client reads. No tee, extra read or cancellation.
        await holder.evaluate(url => {
          const descriptor = Object.getOwnPropertyDescriptor(Response.prototype,"body")!;
          const nativeGet = descriptor.get!;
          const streams = new WeakSet<ReadableStream>();
          const evidence: {bytes:number; ended:boolean; code?:string; error?:string; cancelled:boolean}[] = [];
          window.reviewStreamEvidence = evidence;
          Object.defineProperty(Response.prototype,"body",{ ...descriptor, get(){
            const body = nativeGet.call(this);
            if (this.status === 503 && this.url === url && body) streams.add(body);
            return body;
          }});
          const original = ReadableStream.prototype.getReader;
          ReadableStream.prototype.getReader = function(...args) {
            const reader = original.apply(this,args);
            if (!streams.has(this)) return reader;
            const record = {bytes:0,ended:false,cancelled:false};
            evidence.push(record);
            const decoder = new TextDecoder();
            let body = "";
            const read = reader.read.bind(reader);
            const cancel = reader.cancel.bind(reader);
            reader.read = function(...args) {
              const p = read(...args);
              p.then(result => {
                if (result.done) {
                  record.ended = true;
                  try {record.code = JSON.parse(body + decoder.decode()).code;} catch {record.code = "incomplete";}
                } else {
                  record.bytes += result.value.byteLength;
                  if(record.bytes <= 4096) body += decoder.decode(result.value,{stream:true});
                }
              },err => {record.error = err.name;});
              return p;
            };
            reader.cancel = function(...args) {record.cancelled=true;return cancel(...args);};
            return reader;
          };
        }, registrationURL);
'''
src=src.replace(anchor,observation+anchor)
anchor='        const completion = await Promise.race(['
src=src.replace(anchor,'''        console.info("Network observer failure reason",refusalResponse.request().failure()?.errorText);
        const normalReads = await holder.evaluate(()=>window.reviewStreamEvidence);
        console.info("Reads by mounted production consumer",JSON.stringify(normalReads));
'''+anchor)
(d/'stream.spec.ts').write_text(src)

