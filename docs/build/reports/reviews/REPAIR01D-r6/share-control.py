from pathlib import Path
import json,hashlib,subprocess,sys,os
c=Path(__file__).resolve().parent
w=Path.cwd().resolve()
source=w/'frontend/src/client.ts'
base='6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58'
head='7f826f47ce23c4b9a084702bfe2928aadf963846'
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==head
original=source.read_text()
before='if (fresh && !invocation?.refreshed?.has(this)) {'
after='if (fresh) {'
assert original.count(before)==1
out={}
for mode in ('base','removal','intact'):
    product=source
    if mode!='intact':
        target=w.parent/('pinned-visibility-'+mode)
        target.mkdir()
        (target/'node_modules').symlink_to(w/'frontend/node_modules')
        (target/'wire.generated.ts').symlink_to(source.with_name('wire.generated.ts'))
        product=target/'client.ts'
        product.write_text(original.replace(before,after) if mode=='removal' else original)
        if mode=='base':
            diff=subprocess.check_output(['git','diff','--no-ext-diff',head,base,'--','frontend/src/client.ts'])
            subprocess.run(['patch','-s',str(product)],input=diff,check=True)
            assert subprocess.check_output(['git','hash-object',product])==subprocess.check_output(['git','rev-parse',base+':frontend/src/client.ts'])
    command=['node','--test','--test-name-pattern=visible subscribers share the same read with early subscriber terminal=false',str(c/'lifecycle-probe.mjs')]
    result=subprocess.run(command,env={**os.environ,'REVIEW_CLIENT':str(product)},text=True,stderr=subprocess.STDOUT,stdout=subprocess.PIPE)
    (c/('share-'+mode+'.log')).write_text(result.stdout)
    print(mode,result.returncode,result.stdout[:1250])
    out[mode]=dict(exit=result.returncode,module=str(product),sha256=hashlib.sha256(product.read_bytes()).hexdigest(),command=command)
    if mode=='intact':
        assert result.returncode==0 and 'pass 1' in result.stdout
    else:
        assert result.returncode==1 and 'ERR_ASSERTION' in result.stdout
out['single_decision']={'replaced':before,'with':after}
(c/'share-control-results.json').write_text(json.dumps(out,indent=2)+'\n')
