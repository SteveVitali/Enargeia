"""Actual planning checker plus finite successor-schema checks on named inputs."""
from pathlib import Path
import json,re,hashlib,subprocess,tempfile,shutil,argparse
ap=argparse.ArgumentParser();ap.add_argument('--final',action='store_true');args=ap.parse_args()
R=Path('/Users/stevenvitali/Enargeia');S=Path(__file__).parent;P='docs/planning/engine-phase2/'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
now=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip()
ledger=(R/(P+'research-ledger.md')).read_text()
state=dict(re.findall(r'^(projectStatus|nextUnit|lastCompleted|blockedOn|specOut|updatedAt): (.*)$',ledger,re.M))
units=read(R/(P+'units.json'))['units'];byid={x['id']:x for x in units}
assert len(units)==len(byid),'duplicate units'
visiting=set();seen=set()
def visit(n):
    assert n in byid,('unknown unit',n)
    assert n not in visiting,('cycle',n)
    if n in seen:return
    visiting.add(n)
    for d in byid[n]['depends_on']:visit(d)
    visiting.remove(n);seen.add(n)
for n in byid:visit(n)
rows={m[1]:m[2] for m in re.finditer(r'^\| ([A-Z][0-9]{3}) \|[^\n]*?\| (open|in-progress|done|blocked-on-operator|dropped[^|]*) \|',ledger,re.M)}
assert len(rows)==len(byid),('row coverage',set(byid)-set(rows),set(rows)-set(byid))
assert all(rows[n]=='done' for n in byid['O208']['depends_on'])
assert 'O208' in byid['O204']['depends_on']
assert rows['O204']=='blocked-on-operator' and rows['O205']=='open'
e=read(R/(P+'execution.json'));w=next(x for x in e['work'] if x['unit']=='O208')
if args.final:
    assert state['nextUnit']=='O204' and state['lastCompleted']=='O208'
    assert rows['O208']=='done' and w['state']=='done'
    i=e['interactive_review'];c=i['current_candidate']
    assert state['specOut']==c['canonical']
    assert sha(R/c['canonical'])==c['canonical_sha256']
    assert sha(R/c['packet'])==c['packet_sha256']
else:
    assert state['nextUnit']=='O208' and state['lastCompleted']=='O207'
    assert rows['O208']=='in-progress' and w['state']=='in-progress'
projection=Path(tempfile.mkdtemp(prefix='Enargeia-O208-planning-'+('final-' if args.final else 'active-')))
n=P+'research-ledger.md';p=projection/n;p.parent.mkdir(parents=True);shutil.copyfile(R/n,p)
checker=Path('/Users/stevenvitali/agent-skills/skills/build-memory/scripts/check-build-memory.sh')
out=S/'O208-planning-validation.json';cmd=['bash',str(checker),str(projection),'--planning',n,'--json',str(out)]
run=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
names=[P+'research-ledger.md',P+'units.json',P+'execution.json',P+'META_PLAN.md',P+'ADOPTION_WALKTHROUGH.md']
report={'checked_at':now,'status':'PASS' if run.returncode==0 else 'FAIL','command':cmd,'exit_code':run.returncode,
 'checker_sha256':sha(checker),'projection':str(projection),'only_checker_input':{'path':n,'sha256':sha(p)},
 'named_inputs':[{'path':n,'sha256':sha(R/n)} for n in names],
 'checks':{'units_unique':len(byid),'acyclic_nodes':len(seen),'ledger_rows':len(rows),'O208_dependencies_done':byid['O208']['depends_on'],'current_state':state,'final':args.final},
 'stdout':run.stdout,'stderr':run.stderr,'report_sha256':sha(out),
 'scope':'Actual unmodified build-memory planning checker on ledger-only isolated projection, plus finite exact named phase2 unit/dependency/state/identity checks. No canonical metadata traversal, historical runner substitution or source/runtime proof.'}
(S/'O208-validation-inputs.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'checks':report['checks'],'actual_checker_summary':read(out).get('summary')}))
raise SystemExit(run.returncode)
