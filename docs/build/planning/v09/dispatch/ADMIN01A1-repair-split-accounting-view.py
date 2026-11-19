from pathlib import Path
import json,hashlib,subprocess
root=Path('/Users/stevenvitali/Enargeia');p=root/'docs/build/reports/repairs/ADMIN01A1-r5-preflight/read-accounting.json';j=json.loads(p.read_bytes());rows=[]
for e in j['coverage']:
 intervals=sorted([tuple(x) for x in e['covered']+e['owed']]);cursor=0
 for a,b in intervals:
  assert a==cursor and 0<=a<b<=e['length'],e['path_or_view'];cursor=b
 assert cursor==e['length'],e['path_or_view']
 assert sum(b-a for a,b in e['covered'])+sum(b-a for a,b in e['owed'])==e['length']
 rows.append(dict(source=e['path_or_view'],bytes=e['length'],covered_bytes=sum(b-a for a,b in e['covered']),owed_bytes=sum(b-a for a,b in e['owed']),owed_tokens=e['owed_tokens']))
assert sum(e['owed_tokens'] for e in rows)==j['owed_existing_tokens']
r=dict(at=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip(),harness='codex-desktop/model-not-exposed/coordinator',input=str(p.relative_to(root)),input_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),all_coverage_rows_checked=len(rows),qualification='Every recorded byte interval checked as a complete non-overlapping covered/owed partition. All file/view identities and owed costs retained; repeated digests and individual interval endpoints remain in exact original input, available for discrepancy checks. This validates bookkeeping, not cognitive reading or semantic source correctness. No original source/review obligation is replaced.',fit={k:v for k,v in j.items() if k not in ['coverage']},coverage=rows)
out=root/'docs/build/planning/v09/dispatch/ADMIN01A1-repair-split-accounting-view.json';out.write_text(json.dumps(r,indent=2)+'\n');print(len(rows),j['forecast'])
