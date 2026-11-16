"""Exact-file static reconciliation of the O208 candidate; no repository traversal."""
from pathlib import Path
import hashlib, json, re, subprocess, sys

S = Path(__file__).parent
C = S / 'candidate'
D = 'docs/design/engine-phase2/'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
read = lambda p: json.loads(p.read_text())
baseline = read(S / 'O208-baseline-reconciliation.json')
for row in baseline['files']:
    assert sha(C / row['path']) == row['sha256'], ('baseline changed', row['path'])

old = C / 'docs/2_canonical_design_spec_v0.8_draft.md'
new = C / 'docs/2_canonical_design_spec_v0.9_draft.md'
packet_file = C / (D + 'packet-index-v0.9.json')
packet = read(packet_file)
registry_file = C / 'docs/planning/engine-phase2/proposed-requirements-v0.9.json'
original = read(C / (D + 'F201-conservation.json'))['original_requirements']
oldreg = read(C / 'docs/planning/engine-phase2/proposed-requirements-v0.8.json')['requirements']
newreg = read(registry_file)['requirements']
assert newreg[:len(oldreg)] == oldreg
assert len({x['id'] for x in newreg}) == len(newreg)
assert all(re.fullmatch(r'REQ-P2-REFINE-000[1-4]',x['id']) for x in newreg[len(oldreg):])

checker = Path('/Users/stevenvitali/agent-skills/skills/build-memory/scripts/check-build-memory.sh')
source = checker.read_text()
start = source.index('spec_req_ids() {')
end = source.index('\n}', start) + 2
function = source[start:end]
parser = S / 'O208-spec-req-ids.sh'
parser.write_text(function + '\nspec_req_ids "$1" "$2"\n')
run = subprocess.run(['bash', str(parser), str(new), 'REQ-([A-Z]+|P2-[A-Z]+)-[0-9]+'],capture_output=True,text=True)
assert run.returncode == 0,run.stderr
parsed = set(run.stdout.split())
expected = {x['id'] for x in original + newreg}
assert parsed == expected,('parser mismatch',sorted(parsed-expected),sorted(expected-parsed))

def section(text, start, end):
    i = text.index(start)
    return text[i:text.index(end,i+len(start))].strip()

a,b = old.read_text(),new.read_text()
assert section(a,'### A.1','## Appendix B') == section(b,'### A.1','### A.5'), 'prior223 literal bodies changed'
for start,end in [('## 20.','## 21.'),('## 21.','## 22.')]:
    assert section(a,start,end) == section(b,start,end),('inherited packaging/tail changed',start)
assert section(a,'### 18.2 Independent labels','### 18.2.1') == section(b,'### 18.2 Independent labels','### 18.2.1'),'human truth protocol changed'
assert packet['implementation_packaging']==read(C/(D+'packet-index-v0.8.json'))['implementation_packaging']

files={}
def visit(obj):
    if isinstance(obj,dict):
        if isinstance(obj.get('path'),str) and isinstance(obj.get('sha256'),str) and obj['path'].startswith('docs/'):
            n=obj['path'];p=C/n
            assert p.resolve().is_relative_to(C.resolve()),n
            assert sha(p)==obj['sha256'],('packet identity',n)
            assert n not in files or files[n]==obj['sha256'],('conflicting identity',n)
            files[n]=obj['sha256']
        for v in obj.values():visit(v)
    elif isinstance(obj,list):
        for v in obj:visit(v)
visit(packet)
idx=read(S/'O208-candidate-index.json')
links=[]
for row in idx['files']:
    f=C/row['path']; assert sha(f)==row['sha256'],('candidate pin',row['path'])
    if f.suffix=='.json':read(f)
    if f.suffix!='.md':continue
    for m in re.finditer(r'(?<!!)\[[^\]\n]*\]\(([^)\n]+)\)',f.read_text()):
        target=m[1].split('#')[0].strip('<>')
        if not target or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:',target):continue
        dest=(f.parent/target).resolve()
        assert dest.is_relative_to(C.resolve()),('outside candidate',target)
        assert dest.is_file(),('missing local link',row['path'],target)
        links.append([row['path'],target])
result={
 'status':'PASS',
 'scope':'Exact identities, actual skill requirement parser, preserved definitions/registry/full-tail/context/human protocol, JSON and local navigation only. Independent substantive review and changed owner-composition probes are separate. No runtime/source/human/performance/adoption proof.',
 'canonical_sha256':sha(new),'packet_sha256':sha(packet_file),'registry_sha256':sha(registry_file),
 'actual_parser_ids':len(parsed),'original_requirements':len(original),'phase2_requirements':len(newreg),
 'prior_literal_definitions_preserved':223,'prior_registry_rows_preserved':len(oldreg),
 'full_tail_and_full_run_packaging_byte_equal':True,'human_truth_protocol_byte_equal':True,
 'unchanged_projected_baseline_files':len(baseline['files']),
 'registered_unique_packet_files':len(files),'candidate_files':len(idx['files']),'local_links':len(links),
 'checker_source_sha256':sha(checker),'parser_function_sha256':hashlib.sha256(function.encode()).hexdigest(),
 'parser_wrapper_sha256':sha(parser)
}
(S/'O208-final-static-checks.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
