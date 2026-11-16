"""Finite O207 synthetic-fixture oracle, subordinate to D201/D202.
Install beside O207-check.py with O207-lineage-repair.json; no scratch path.
This is not a runtime registry and cannot authorize another fixture/version.
"""
import json,hashlib
from pathlib import Path
from collections import Counter
MAP=json.loads(Path(__file__).with_name('O207-lineage-repair.json').read_text())
ROWS={tuple(r['signature'][:7]):r for r in MAP['edges']}
assert len(ROWS)==397
COMPAT={'negative_coverage':{'selection'},'mapping':{'inference'},'ontology':{'inference'},'calibration':{'model','label'},'policy':{'control'},'publication':{'membership','control'},'projection':{'membership','control'},'identity':{'membership','inference'}}
assert COMPAT=={k:set(v)for k,v in MAP['kind_role_compatibility'].items()},'D201 rule 18 cannot be changed by the fixture map'
ALL_ROLES={'value','selection','join','membership','inference','feature','label','model','contrary_evidence','control'}
def key(r):return tuple(r[k]for k in ('kind','id','version'))
def pointer(body,path):
    for p in path.split('/')[1:]:body=body[int(p)]if isinstance(body,list)else body[p.replace('~1','/').replace('~0','~')]
    return body
def meaning(x):
    if isinstance(x,dict):return {k:meaning(v)for k,v in x.items()if k!='digest'}
    if isinstance(x,list):return [meaning(v)for v in x]
    return x
def meaning_hash(x):return hashlib.sha256(json.dumps(meaning(x),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def compatible(kind,role):
    # D201 rule 18; evidence has no narrower kind-level restriction. Its exact
    # role remains constrained by the finite body/field oracle below.
    if role not in ALL_ROLES:return False
    if kind=='evidence':return True
    return kind in COMPAT and role in COMPAT[kind]
def classify(child_ref,parent_ref,path):
    """Return exact finite replacement pairs; unknown versions/fields fail closed."""
    r=ROWS[(*key(child_ref),*key(parent_ref),path)]
    return [(p['dependency_kind'],p['role'])for p in r['new_pairs']]
def assert_body_binding(row,parent,path,resolve_body):
    """Run after existing owner/digest checks. No digest codec is replaced here."""
    r=ROWS[(*key(row['ref']),*key(parent),path)]
    assert row['owner_schema']==r['child_owner_schema'],'lineage_child_owner'
    actual=pointer(row['body'],path)
    assert key(actual)==key(parent) and actual['digest']==parent['digest'],'lineage_selector_parent'
    assert meaning_hash(row['body'])==r['child_semantic_body_sha256'],'lineage_child_meaning'
    assert meaning_hash(resolve_body(parent))==r['parent_semantic_body_sha256'],'lineage_parent_meaning'
def classification_errors(edges):
    """Independently reject forbidden pairs and legal-but-wrong field meaning.
    Completeness, full ref digests, root admission, index and DAG checks remain
    in the existing checker; they must not be removed or replaced by this.
    """
    errors=[];got=Counter();want=Counter()
    for r in MAP['edges']:
        for p in r['new_pairs']:want[(*r['signature'][:7],p['dependency_kind'],p['role'])]+=1
    for e in edges:
        if not compatible(e['dependency_kind'],e['role']):errors.append('lineage_forbidden_kind_role')
        if len(e['field_selectors'])!=1:errors.append('lineage_finite_selector_shape');continue
        if e['parent_scope']!='A':errors.append('lineage_parent_scope')
        s=(*key(e['child']),*key(e['parent']),e['field_selectors'][0])
        if s not in ROWS:errors.append('lineage_unmapped_signature')
        got[(*s,e['dependency_kind'],e['role'])]+=1
    if got!=want:errors.append('lineage_semantic_classification_or_coverage')
    return sorted(set(errors))
