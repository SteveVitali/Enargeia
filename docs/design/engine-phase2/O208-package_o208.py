"""Root-only assembly of a frozen author handoff into the isolated candidate."""
from pathlib import Path
import json, hashlib, shutil, subprocess, copy

S=Path(__file__).parent; C=S/'candidate'; A=S/'author'; D='docs/design/engine-phase2/'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
now=subprocess.check_output(['date','-u','+%Y-%m-%dT%H:%M:%SZ'],text=True).strip()
handoff_path=A/'O208-author-handoff.json'
handoff=read(handoff_path)
installed=[]
for row in handoff['deliverables']:
    n=row['path']; source=A/n
    assert source.resolve().is_relative_to(A.resolve()) and n.startswith('docs/'),n
    assert sha(source)==row['sha256'],('author pin',n)
    target=C/n;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    installed.append(n)
shutil.copyfile(handoff_path,C/(D+'O208-author-handoff.json'))
installed.append(D+'O208-author-handoff.json')

def entry(n,role=None):
    e={'path':n,'sha256':sha(C/n),'bytes':(C/n).stat().st_size}
    if role:e['role']=role
    return e

requirements=read(C/(D+'O208-requirements.json'))['requirements']
ops=read(C/(D+'O208-canonical-amendment.json'))
if isinstance(ops,dict):ops=ops.get('changes',ops.get('operations'))
assert isinstance(ops,list)
base='docs/2_canonical_design_spec_v0.8_draft.md'
new='docs/2_canonical_design_spec_v0.9_draft.md'
t=(C/base).read_text(); changes=[]
def replace(old,value,section):
    global t
    assert t.count(old)==1,(section,t.count(old))
    t=t.replace(old,value)
    changes.append({'section':section,'old':old,'new':value})

replace('specification v0.8','specification v0.9','title')
replace(t.splitlines()[2],'- **Status:** Draft for operator review · '+now[:10]+' UTC · v0.9. The reviewed v0.8 packet remains intact. This successor incorporates the confirmed adoption-walkthrough business/POI milestone and empirical-method refinements. O208 records the independent affected review and qualified verification separately. Exact O204/O205 adoption/handoff remain pending.','status')
replace('- **v0.7 → v0.8 delta:**','- **v0.8 → v0.9 delta:** Add useful independently supported actual business/POI relationship proof to the first complete milestone, with its full population/query/correction/admin/cost duties and a mandatory trusted owner guard. Preserve distinct identity/draft/J01 proofs. Make continuing bounded research, empirical iteration and generality-versus-specialization/lifecycle-cost evaluation explicit. Retain the existing independent human-evaluation protocol; possible later model substitution is not adopted.\n\n- **v0.7 → v0.8 delta:**','delta')
for op in ops:
    replace(op['old'],op['new'],op.get('section','author amendment'))
# Root owns active index/count metadata; historical source references stay intact.
oldlink='[packet index](design/engine-phase2/packet-index-v0.8.json), installed at `docs/design/engine-phase2/packet-index-v0.8.json`'
if oldlink in t:
    replace(oldlink,'[packet index](design/engine-phase2/packet-index-v0.9.json), installed at `docs/design/engine-phase2/packet-index-v0.9.json`','active packet')
last='The final successor packet uses `docs/design/engine-phase2/packet-index-v0.8.json`'
if last in t:replace(last,'The final successor packet uses `docs/design/engine-phase2/packet-index-v0.9.json`','appendix current packet')
count_old='giving223 literal IDs in the successor registry.'
if count_old in t:
    replace(count_old,'giving223 literal IDs in the reviewed v0.8 registry. Appendix A.5 adds '+str(len(requirements))+' complete O208 duties; the current successor union contains '+str(223+len(requirements))+' literal IDs.','current requirement count')
family='P2 is part of each exact new ID.'
if family in t:
    replace(family,'REFINE belongs to the bounded O208 post-walkthrough milestone and empirical-method amendment. '+family,'new requirement family ownership')

rows=[]
for j,row in enumerate(requirements):
    assert row['id'].startswith('REQ-P2-REFINE-')
    assert '|' not in row['proposal']
    rows.append('|'+row['id']+'|'+row['proposal']+'|Complete O208-requirements.json /requirements/'+str(j)+' and the registered adoption-refinement protocol, owner overlay and fixtures; '+row['evidence_acceptance_dependencies'].replace('|',' / ')+'|')
app='### A.5 Post-walkthrough milestone and empirical-method refinement\n\nAll223 prior literal compound definitions above remain unchanged. These additive successor duties preserve their evidence layers and explicitly advance only the confirmed business/POI milestone timing.\n\n| ID | Complete obligation | Landing and acceptance |\n|---|---|---|\n'+'\n'.join(rows)+'\n\n'
replace('## Appendix B. Decision register and precedence',app+'## Appendix B. Decision register and precedence','appendix A.5')
(C/new).write_text(t)
installed.append(new)

regold='docs/planning/engine-phase2/proposed-requirements-v0.8.json'
regnew='docs/planning/engine-phase2/proposed-requirements-v0.9.json'
registry=read(C/regold)
assert not ({r['id'] for r in registry['requirements']} & {r['id'] for r in requirements})
registry['requirements']+=requirements;registry['updated_at']=now
registry['meaning']+=' O208 appends '+str(len(requirements))+' complete post-walkthrough duties; all prior111 proposal rows are unchanged. Exact v0.9 adoption pending.'
(C/regnew).write_text(json.dumps(registry,indent=2)+'\n');installed.append(regnew)

syn=D+'O208-synthesis-map.json'
synthesis={'schema':'enargeia.phase2.O208.amendment/1','assembled_at':now,'base':entry(base),'canonical':entry(new),'changed_sections':changes,
 'new_requirement_bindings':[{'id':r['id'],'path':D+'O208-requirements.json','selector':'/requirements/'+str(j)} for j,r in enumerate(requirements)],
 'conservation':{'prior_literal_definitions':223,'prior_registry_rows':111,'prior_normative_bytes':'unchanged','full_tail':'unchanged canonical §21','full_run_context':'unchanged canonical §20','human_truth_protocol':'unchanged canonical §18.2; later model substitution unresolved'},
 'review_reference':D+'O208-verification-handoff.md','assurance':'One independent affected substantive review recorded separately; no source/runtime/human/current authority or founder-adoption pass.'}
(C/syn).write_text(json.dumps(synthesis,indent=2)+'\n');installed.append(syn)

packet=read(C/(D+'packet-index-v0.8.json'))
packet['version']='0.9';packet['created_at']=packet['updated_at']=packet['assembled_at']=now
packet['status']='Successor design candidate for exact founder review; O208 affected independent review and qualified verification recorded separately'
packet['canonical_target']=new;packet['canonical']=entry(new)
packet['previous_phase2_packets']=packet.get('previous_phase2_packets',[])+[packet['previous_phase2_packet']]
packet['previous_phase2_packet']=entry(D+'packet-index-v0.8.json','Frozen v0.8 meanings and scoped assurance retained except exact additive O208 successor rulings')
packet['synthesis'].append(entry(syn))
packet['requirement_registry']={**entry(regnew),'original_requirements':112,'phase2_proposals':len(registry['requirements']),'expected_literal_union':112+len(registry['requirements']),'pattern':'REQ-([A-Z]+|P2-[A-Z]+)-[0-9]+','status':'All prior111 rows retained; O208 additions complete; exact founder adoption pending'}
for row in handoff['deliverables']:
    n=row['path'];role=row.get('role','O208 exact authored artifact at its declared scope')
    e=entry(n,role)
    if row.get('normative'):
        e.update(owner='O208 narrow successor; existing E201/C201/C202/D201/D202/D203/F201 ownership retained',selectors=['entire document at its declared normative scope'],normative_qualification='Contract, owner invariants, fixture expected behavior and acceptance duties are normative. Invented observations/claims are synthetic design fixtures only.')
        if n==D+'O208-requirements.json':
            e['selectors']=['/requirements','/preservation']
            e['excluded']=['/reserved_range and /unused_reserved are audit allocation metadata, not emitted requirements or runtime duties.']
        packet['phase2_companions'].append(e)
    else:packet['amendment_evidence'].append(e)
packet['amendment_evidence'].append(entry(D+'O208-author-handoff.json','Exact authored deliverables and qualified checks; not substantive acceptance or actual proof'))
packet['precedence_and_applicability']['authority']['adoption_refinement']=syn
packet['precedence'].append({'id':'O208-PREC-01','source':D+'17_adoption_refinement.md','owner_overlay':D+'O208-owner-overlay.json','canonical_authority':'Explicit O208 changed sections and Appendix B','superseded_scope':'Only the named first-complete-milestone business/POI timing and exact effective owner selectors; prior obligations remain cumulative','effective_rule':'Current first-complete claims require bounded useful actual business/POI relation proof as well as all existing J01/draft/identity/runtime/human/currentness duties. Apply the O208 overlay after the complete O207 and documentary import composition. Methodology refinement mandates scoped evidence and full lifecycle tradeoffs, not speculative techniques or automatic source/model authority.','packaging_rule':'Materialize complete bounded effective schemas/protocol/imports/guards/owner evidence and fixtures, including every inherited invariant and exact provenance; no optional client omission or bare baseline-schema bypass.'})
successor={'overlay':entry(D+'O208-owner-overlay.json'),'contracts':entry(D+'O208-contracts.json'),'protocol':entry(D+'17_adoption_refinement.md'),'composition':'Exact O203 documentary resolution, complete mandatory O207 effective owner composition, then exact O208 selector changes and guards. One effective schema revision per URI; inherited base bytes remain immutable.','assurance_reference':D+'O208-verification-handoff.md'}
packet['owner_overlay_closure']['mandatory_successor']=successor
packet['method_protocol_closure']['adoption_refinement_successor']=copy.deepcopy(successor)
packet['prior_amendment_verification_references']=packet.get('prior_amendment_verification_references',[])+[packet['amendment_verification_reference']]
packet['amendment_verification_reference']=D+'O208-verification-handoff.md (audit/readout; no new normative meaning)'
packet['remaining']=['Exact ER05/O204 v0.9 adoption and O205 successor handoff remain pending','All applicable actual source/runtime/independent-truth/human/currentness/longitudinal/generalization/operating/commercial gates remain; no such pass from design diagnostics','Actual source/task/quality/useful-yield/loss/work/cash policies and staffing require their prospective decisions before dependent execution','Current human protocol is retained; possible later frontier-model assistance/substitution remains a separate evidence-policy question','Unchanged prior assurance reused at exact scope; O208 substantive delta review and current checks are separately recorded']
packetpath=D+'packet-index-v0.9.json'
(C/packetpath).write_text(json.dumps(packet,indent=2)+'\n');installed.append(packetpath)
assert len(installed)==len(set(installed))
index={'schema':'enargeia.O208.candidate/1','frozen_at':now,'baseline':'O208-baseline-reconciliation.json','files':[entry(n) for n in installed],
 'review_scope':'One independent integrated delta review; prior frozen owners/definitions preserved; no empirical or founder adoption proof'}
(S/'O208-candidate-index.json').write_text(json.dumps(index,indent=2)+'\n')
print(json.dumps({'files':len(installed),'canonical_sha256':sha(C/new),'packet_sha256':sha(C/packetpath),'candidate_index_sha256':sha(S/'O208-candidate-index.json')}))
