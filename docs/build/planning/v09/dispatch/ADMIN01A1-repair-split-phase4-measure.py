from pathlib import Path
import os,sys,json,hashlib,math,io,contextlib,subprocess
root=Path.cwd();ctl=Path(Path('/tmp/enargeia-admin01a1-repair-split-phase4-control.path').read_text().strip());src=root/'docs/build/planning/v09/admin01a1-repair-split/measure.py'
s=os.statvfs('/System/Volumes/Data');assert s.f_bavail*s.f_frsize>=5000000000
text=src.read_text();needle='    counts = [len(enc.encode(body.decode(), disallowed_special=())) for enc in encoders]';assert text.count(needle)==1
text=text.replace('inventory = {}','inventory = {}\nmaterial = {}',1).replace(needle,'    material[label] = body\n'+needle,1)
ns={'__file__':str(src),'__name__':'phase4_receipts'};sys.argv=[str(src)]
with contextlib.redirect_stdout(io.StringIO()) as buf:exec(compile(text,str(src),'exec'),ns)
replayed=json.loads(buf.getvalue());frozen=json.loads((src.parent/'fit.json').read_text());delta=[k for k,v in replayed['inventory'].items() if frozen['inventory'].get(k)!=v];assert all(k.startswith('view: LEDGER CURRENT STATE') for k in delta),delta;assert set(replayed['inventory'])==set(frozen['inventory']);assert all(replayed['roles'][k]['first_reads']==frozen['roles'][k]['first_reads'] for k in replayed['roles']);print('Only current ledger receipt drift: '+str(delta),file=sys.stderr)
role=replayed['roles']['phase4'];inventory=replayed['inventory'];material=ns['material'];encoders=ns['encoders'];refs=role['first_reads'];rows=[]
late=['docs/adr/ADR-035','docs/adr/ADR-036','docs/adr/ADR-037','docs/adr/ADR-038','docs/adr/ADR-039','docs/adr/ADR-040','docs/build/reports/digests/']
for label in refs:
 b=material[label];assert len(b)==inventory[label]['bytes'] and hashlib.sha256(b).hexdigest()==inventory[label]['sha256']
 delayed=any(label.startswith(x) for x in late) or ('ADMIN01A1-r6/' in label and label.rsplit('/',1)[-1] in ['review.md','reconciliation.md','coverage.md','coordinator.md']) or label.startswith('view: LEDGER CURRENT STATE') or label.startswith('view: BUILD_INDEX')
 phase='after_freeze' if delayed else 'before_freeze';out=ctl/'materials'/phase/(hashlib.sha256(label.encode()).hexdigest()[:16]+'.txt');out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(b)
 rows.append(dict(source=label,material=str(out),phase=phase,**inventory[label]))
# Current state/gates supplied without the author-result-bearing phase log.
ledger=(root/'docs/build/LEDGER.md').read_text();head=ledger.split('## CURRENT STATE',1)[1].split('## OPEN FINDINGS',1)[0];gates=ledger.split('## GATE DECISIONS',1)[1].split('## ',1)[0]
neutral='Current state (root neutral extraction):\n'+head+'\nCurrent operator gates:\n'+gates
for label,b,phase in [('root neutral CURRENT STATE and gates',neutral.encode(),'before_freeze'),('actual phase4 dispatch', (ctl/'prompt.md').read_bytes(),'before_freeze')]:
 out=ctl/'materials'/phase/(hashlib.sha256(label.encode()).hexdigest()[:16]+'.txt');out.write_bytes(b);n=[len(e.encode(b.decode(),disallowed_special=())) for e in encoders];rows.append(dict(source=label,material=str(out),phase=phase,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),cl100k=n[0],o200k=n[1],charge=max(n)))
measured=sum(r['charge'] for r in rows);packing=role['delivery_list'];work=role['allowances'];subtotal=measured+packing+sum(work.values());margin=math.ceil(subtotal*.08);total=subtotal+margin;assert total<700000,total
now=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip();admission=dict(at=now,role='independent Phase4 planning review',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),candidate_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(src.parent.iterdir()) if p.is_file()},inputs=rows,measured=measured,delivery_list=packing,allowances=work,margin8=margin,total=total,ceiling=700000,admitted=True,runtime_attestation_pending=True,method='Initial independent replay matched frozen fit exactly; later replay permits only coordinator current-ledger receipt drift and recharges it. Actual captured original material bytes all checked against receipts; extra neutral CURRENT/gates and actual new dispatch charged in addition, retained full work allowances. Prior author ADR and result-bearing report material delayed until findings freeze. Plan review, not blind product audit.')
(ctl/'admission.json').write_text(json.dumps(admission,indent=2)+'\n')
for phase in ['before_freeze','after_freeze']:
 (ctl/(phase+'-inputs.md')).write_text('\n'.join(r['source']+' → '+r['material'] for r in rows if r['phase']==phase)+'\n')
print(json.dumps({k:admission[k] for k in ['at','measured','delivery_list','allowances','margin8','total']}))
