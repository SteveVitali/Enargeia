"""Exact-file structural check only; deliberately not a PostgreSQL/JSON Schema parser."""
from pathlib import Path
import re,json,hashlib,datetime,argparse
ap=argparse.ArgumentParser();ap.add_argument('--canonical-root',type=Path,required=True);args=ap.parse_args()
ROOT=args.canonical_root;OUT=Path(__file__).resolve().parent
base=ROOT/'docs/research/J1_artifacts/P01_schema.sql';s=(OUT/'platform_overlay.sql').read_text();b=base.read_text()
checks=[]
def check(label,value): checks.append({'check':label,'passed':bool(value)})
check('frozen J1 baseline hash',hashlib.sha256(base.read_bytes()).hexdigest()=='45f3d52fb513fc7bd0f1f3c7d5fe11a70f6b77d49db6f2d6a77a78445158793f')
check('only additive own namespace mutations',not re.search(r'(?:ALTER|DROP|INSERT INTO|UPDATE|DELETE FROM)\s+(?:g2_contract|j1_contract)\.',s,re.I))
tables=re.findall(r'CREATE TABLE (platform_contract\.\w+)\s*\(',s)
check('no duplicate table declarations',len(tables)==len(set(tables)))
for table in tables:
 check(table+' forced RLS',f'ALTER TABLE {table} FORCE ROW LEVEL SECURITY;' in s)
refs=re.findall(r'REFERENCES\s+([a-z0-9_]+\.[a-z0-9_]+)',s,re.I)
alltables=set(tables+re.findall(r'CREATE TABLE ([a-z0-9_]+\.[a-z0-9_]+)\s*\(',b))
for ref in sorted(set(refs)):check('FK target declaration '+ref,ref in alltables)
for name in ['case_attention_version','case_attention_head','saved_filter_version','saved_filter_head','discovery_member']:
 start=s.index('CREATE TABLE platform_contract.'+name+' (');end=s.index('\n);',start);body=s[start:end]
 check(name+' has no mandatory native-reference join','reference_id' not in body and 'reference_case' not in body)
for f in re.findall(r'EXECUTE FUNCTION ([a-z0-9_]+\.[a-z0-9_]+)\(',s):
 check('trigger function declared '+f,bool(re.search(r'CREATE (?:OR REPLACE )?FUNCTION '+re.escape(f)+r'\(',s+b)))
check('SQL dollar quote pairs',s.count('$$')%2==0)
check('no external SQL calls',not re.search(r'\b(?:COPY\s+.*PROGRAM|dblink|postgres_fdw|CREATE EXTENSION)\b',s,re.I))
check('synthetic profile hard constraint','synthetic_only boolean NOT NULL CHECK(synthetic_only)' in s)
check('cross-profile native-key equality',"NEW.body#>'{native_record_ref,native_key}'=NEW.body#>'{native_payload,key}'" in s)
check('no production role grants',not re.search(r'^GRANT\b',s,re.M))
check('schema catalog exact digest FK','REFERENCES platform_contract.schema_revision(schema_id,schema_version,schema_sha256,validator_contract_sha256)' in s)
check('F5 event family distinct from F3 native identity','CREATE TABLE platform_contract.event_occurrence' in s and 'REFERENCES g2_contract.native_occurrence(source_record_id)' not in s)
check('whole policy vector exists','CREATE TABLE platform_contract.policy_vector_member' in s)
# Lexical parentheses outside strings/comments/dollar bodies. This is not grammar validation.
t=re.sub(r'\$\$.*?\$\$','',s,flags=re.S);t=re.sub(r'--[^\n]*','',t);t=re.sub(r"'(?:''|[^'])*'",'',t)
depth=0;valid=True
for c in t:
 if c=='(':depth+=1
 if c==')':depth-=1;valid=valid and depth>=0
check('balanced outer DDL parentheses',valid and depth==0)
r={'overlay_sha256':hashlib.sha256((OUT/'platform_overlay.sql').read_bytes()).hexdigest(),'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'kind':'bounded static structural inspection, not PostgreSQL grammar or runtime proof','checks':checks,'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),'unperformed':['PostgreSQL grammar parse','DDL installation','constraint/trigger/RLS execution','lock and replay races','complete JSON Schema validation','source/product/runtime evidence'],'tables':tables}
(OUT/'static-checks.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k] for k in ['passed','failed','unperformed']}));raise SystemExit(bool(r['failed']))
