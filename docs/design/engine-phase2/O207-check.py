#!/usr/bin/env python3
"""Bounded offline design validator. This is not an engine handler or release certifier."""
import ssl # preload before denying socket construction; retained jsonschema imports require ssl types
import socket
class DeniedSocket:
    def __init__(self,*a,**k): raise RuntimeError('O207 offline socket denied')
socket.socket=DeniedSocket
socket.create_connection=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('O207 offline network denied'))
import argparse,sys,json,hashlib,copy,datetime,importlib.metadata
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--design-dir',required=True);ap.add_argument('--owner-dir',required=True);ap.add_argument('--packages',default='/tmp/enargeia-g2-validation-20261111/packages');ap.add_argument('--output',required=True);args=ap.parse_args()
sys.path.insert(0,args.packages)
import jsonschema
from jsonschema import Draft202012Validator,RefResolver
S=Path(args.design_dir);B=Path(args.owner_dir);P='docs/design/engine-phase2/'
def read(p):return json.loads(p.read_text())
def dig(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def filehash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def at(obj,ptr):
    for x in ptr.strip('/').split('/') if ptr else []:
        x=x.replace('~1','/').replace('~0','~');obj=obj[int(x)] if isinstance(obj,list) else obj[x]
    return obj
checks=[]
def check(name,ok,detail=''):
    checks.append({'id':name,'pass':bool(ok),'detail':detail})
store={};owner={};effective={};overlay=read(S/'O207-owner-overlay.json')
# Resolve O203 documentary imports against immutable originals BEFORE applying owner overlay.
aliasfile=B/P/'O203-documentary-relocations.json';aliases=read(aliasfile);aliased={}
for item in aliases['entries']:
    if item['source_artifact']['path']!=P+'E201-contracts.json':continue
    src=B/item['source_artifact']['path'];target=B/item['canonical_target']['path'];
    check('alias-source-'+item['selector'],filehash(src)==item['source_artifact']['sha256'] and at(read(src),item['selector'])==item['old_value'])
    check('alias-target-'+item['selector'],filehash(target)==item['canonical_target']['sha256'])
    aliased[item['selector']]=item['canonical_target']
for ch in overlay['changes']:
    path=ch['file'];base=B/path
    if path not in effective:
        check('overlay-base-'+path,filehash(base)==ch['baseline_sha256']);effective[path]=read(base)
    x=effective[path];parts=ch['selector'].strip('/').split('/');parent=at(x,'/'+'/'.join(parts[:-1])) if len(parts)>1 else x;k=parts[-1].replace('~1','/').replace('~0','~')
    exists=int(k)<len(parent) if isinstance(parent,list) else k in parent
    old=parent[int(k)] if isinstance(parent,list) else parent.get(k)
    check('overlay-old-'+ch['selector'],exists==ch['old_exists'] and (not exists or old==ch['old_value']))
    if isinstance(parent,list):parent[int(k)]=copy.deepcopy(ch['new_value'])
    else:parent[k]=copy.deepcopy(ch['new_value'])
for x in read(S/'O207-schema-inputs.json')['inputs']:
    path=B/x['path'];check('schema-input-'+x['owner'],filehash(path)==x['sha256']);schema=at(read(path),x['selector']);
    if x['path'] in effective:schema=effective[x['path']]
    schema.setdefault('$id',x['base']);owner[x['owner']]=schema
    for alias in x['aliases']+[schema['$id']]:store[alias]=schema
extension=read(S/'O207-contracts.json');store[extension['$id']]=extension;owner['O207']=extension
# Normalize registered local references to absolute owner URIs in validation copies only.
normalized={}
for key,sch in owner.items():
    body=copy.deepcopy(sch);base=sch['$id']
    def absolute(x):
        if isinstance(x,dict):
            if '$ref'in x:
                ref=x['$ref']
                if ref.startswith('#'):x['$ref']=base+ref
                elif not ref.startswith('urn:') and '#'in ref:
                    head,tail=ref.split('#',1)
                    if head in store:x['$ref']=store[head].get('$id',head)+'#'+tail
            for v in x.values():absolute(v)
        elif isinstance(x,list):
            for v in x:absolute(v)
    absolute(body);normalized[key]=body
owner=normalized
for alias,sch in list(store.items()):
    for body in owner.values():
        if sch.get('$id')==body['$id']:store[alias]=body;break
# Relative owner refs use only explicit exact accepted aliases. No network or filesystem fallback.
def denied(uri):raise RuntimeError('unregistered schema URI '+uri)
resolver=RefResolver('',{},store=store,handlers={'http':denied,'https':denied,'file':denied,'urn':denied})
def valid(own,kind,body):
    sch=owner[own];v=Draft202012Validator({'$ref':sch['$id']+'#/$defs/'+kind},resolver=resolver)
    return list(v.iter_errors(body))
def shape(name,own,kind,body,expect=True):
    errs=valid(own,kind,body);check(name,(not errs)==expect,'; '.join(str(e.message)[:260]+' @ '+str(list(e.path)) for e in errs[:3]));return not errs
for own in ['O207']:
    try:Draft202012Validator.check_schema(owner[own]);check('metaschema-'+own,True)
    except Exception as ex:check('metaschema-'+own,False,str(ex))
f=read(S/'O207-fixtures.json');steps={x['id']:x for x in f['wire_journey']}
for x in f['wire_journey']:shape('wire-'+x['id'],'E201',x['schema'],x['body'])
for record in f['records']:
    check('record-hash-'+record['ref']['id'],record['ref']['digest']==dig(record['body']))
    kind=record['ref']['kind'];own='O207' if kind in extension['$defs'] else 'E201' if kind=='LabelDecision' else None
    if own:shape('record-shape-'+record['ref']['id'],own,kind,record['body'])
o=f['owner_records']
for key,own,kind in [('resolution_task','D202','ResolutionTask'),('candidate_run','D202','CandidateRun'),('membership_plan','D202','MembershipPlan'),('manual_policy','C202','TaskPolicyVersion'),('compile','C202','CompileRecord'),('program','C202','SemanticProgram'),('execution_request','C202','ExecutionRequest'),('emission_batch','C202','EmissionBatch')]:shape('owner-'+key,own,kind,o[key])
for i,x in enumerate(o['assessments']):shape('pair-'+str(i),'D202','PairAssessment',x)
shape('D201-reused-association-receipt','D201','CommitGroupReceipt',o['d201_accepted_effect_trace']['baseline_receipt'])
# Actual owner operation registry closure, including exact advertised request/response refs.
api=effective[P+'E201-openapi.json'];caps=effective[P+'E201-capabilities.json'];routes={v['operationId']:v for methods in api['paths'].values() for v in methods.values() if isinstance(v,dict) and 'operationId'in v};capops={x['operation_id']:x for c in caps['capabilities'] for x in c['operations']}
for guard in overlay['handler_guards']:
    for op in guard['operations']:
        check('guard-route-'+guard['id']+'-'+op,op in routes and guard['id']in routes[op].get('x-mandatory-handler-guards',[]))
        check('guard-capability-'+guard['id']+'-'+op,op in capops and guard['id']in capops[op].get('milestone_guards',[]))
check('route-count-preserved',len(routes)==478)
check('closed-readout-writer',all(x['properties']['kind']['const']not in ['DraftProductionV1','MilestoneReadoutV1'] for x in owner['E201']['$defs']['AuthoringArtifactInput']['oneOf']))
proto=steps['inspect']['body']['document']['body'];pr=steps['inspect']['body']['document']['artifact_ref'];readout=steps['readout']['body']['milestone_readout'];production=steps['task_read']['body']['draft_production'];records={r['ref']['id']:r for r in f['records']}
check('author-inspect-byte-equality',steps['author']['body']['input']['body']==proto and dig(proto)==pr['digest'])
check('next-commands-bind-protocol',all(steps[k]['body']['input']['milestone_protocol_ref']==pr for k in ['charter','run','lock']))
check('readout-whole-protocol',readout['protocol']==proto and readout['protocol_ref']==pr)
check('lock-trusted-readout-identity',steps['lock']['body']['input']['milestone_readout_ref']==records['O207-readout']['ref'])
check('task-input-output-identity',steps['task']['body']['input']==production['task_invocation'] and production['result']['task_id']==production['task_invocation']['task_id'])
check('packet-consumer-fingerprint',production['consumer_receipt']['packet_fingerprint']==production['packet']['fingerprint'] and production['consumer_receipt']['packet_id']==production['packet']['envelope']['id'])
check('packet-profile-task-binding',all(x['packet_ref']==production['task_invocation']['packet_ref'] for x in production['profile_outputs']))
check('task-policy-binding',production['task_invocation']['task_policy_ref']==production['task_policy']['artifact'])
check('mapping-produced-by-task',all(x['author_task_id']==production['task_invocation']['task_id'] and x['profile_ref']in [p['artifact']for p in production['profile_outputs']] for x in production['mapping_outputs']))
check('output-manifest-closure',all(x['artifact']in production['result']['output_refs'] for x in production['profile_outputs']+production['mapping_outputs']+production['join_outputs']))
raw=records['O207-document']['body'];expected={'grain':raw['grain'],'key':'+'.join(raw['native_key']),'time_role':raw['time_role'],'codebook':raw['codebook']['P'],'source_population':raw['coverage']};actual={x['dimension']:x['statement']for x in production['profile_outputs'][0]['claims']}
check('bounded-draft-content-derived-from-native-document',all(actual.get(k)==v for k,v in expected.items()))
# Independent expected labels remain independent of candidate retrieval and matching outputs.
def summarize(ff):
    ss={x['id']:x for x in ff['wire_journey']}; rr=ss['readout']['body']['milestone_readout'];pp=ss['task_read']['body']['draft_production']; prot=rr['protocol']; own=ff['owner_records']; recs={x['ref']['id']:x['body']for x in ff['records']}; reasons=[]
    ds=rr['draft_observations'];ers=rr['resolution_observations'];frame=['dev','cal','u1','u2','challenge']
    if sorted(x['opportunity_id']for x in ds)!=sorted(frame):reasons.append('denominator_mismatch')
    if sorted(x['opportunity_id']for x in ers)!=sorted(frame):reasons.append('retrieval_denominator_mismatch')
    if any(x['role']=='completed_target_answer'for x in pp['inputs']):reasons.append('target_answer_in_input')
    if pp['task_policy']['method']=='human_authored':reasons.append('manual_is_baseline_only')
    useful=sum(x['disposition']in ['accepted_as_drafted','minor_repair']for x in ds)
    if useful==0:reasons.append('no_useful_draft')
    # Frozen original edit assessment of u1 is a major rewrite; changing summary cannot relabel label/adjudication evidence.
    if any(x['opportunity_id']=='u1' and x['disposition']in ['accepted_as_drafted','minor_repair']for x in ds):reasons.append('rewrite_not_first_draft_yield')
    pops=[x for x in prot['source_populations']if x['role']=='contributing'];origins={x['origin_group']for x in pops}
    if len(pops)<2 or len(origins)<2 or any(x['relationship_to_other_populations']in ['mirror','unknown']for x in pops):reasons.append('false_independence')
    positives=[x for x in ers if recs[x['label_ref']['id']]['original_truth_verdict']=='supported'];retrieved=sum(x['retrieval']=='retrieved'for x in positives)
    if any(recs[x['label_ref']['id']]['truth_basis']=='model_proxy'for x in ers):reasons.append('not_independent_identity_truth')
    plan=own['membership_plan'];assessment_by_id={x['artifact']['id']:x for x in own['assessments']};candidate_by_id={x['id']:x for x in own['candidate_run']['pairs']};supported=set()
    for ref in plan['proof'].get('assessments',[]):
        aa=assessment_by_id.get(ref['id']);candidate=candidate_by_id.get(aa['candidate_ref']['id'])if aa else None
        if aa and candidate and aa['verdict']=='supported' and all(ch['verdict']in ['pass','not_applicable']for ch in aa['checks']):supported.add(frozenset([candidate['left']['id'],candidate['right']['id']]))
    required=set()
    for group in plan['after']:
        members=[m['id']for m in group['members']]
        for i,x in enumerate(members):
            for y in members[i+1:]:required.add(frozenset([x,y]))
    if plan['proof']['mode']=='pair_complete' and (required-supported or plan['proof']['required_cross_pair_count']!=len(required)):reasons.append('whole_group_proof_incomplete')
    if rr['current_dependency_refs']!=prot['current_dependency_refs']:reasons.append('current_dependency_mismatch')
    if 'milestone_protocol_ref'not in ss['run']['body']['input']:reasons.append('mandatory_protocol_missing')
    if ss['lock']['body']['input']['milestone_protocol_ref']!=rr['protocol_ref']:reasons.append('protocol_mismatch')
    if rr['current_validity']=='authority_unknown':reasons.append('current_authority_unknown')
    # fixture environment can NEVER become source/human/runtime evidence via a supplied state.
    reasons.append('synthetic_not_actual')
    if any(x['value']is None for x in prot['thresholds']):reasons.append('unadopted_thresholds')
    if any(x['state']!='satisfied_scoped'for x in rr['duties']):reasons.append('unpassed_cumulative_duties')
    return {'draft_all_opportunities':len(ds),'draft_potentially_useful':useful,'major_rewrite':sum(x['disposition']=='major_rewrite'for x in ds),'failed':sum(x['disposition']=='failed'for x in ds),'abstained':sum(x['disposition']=='abstained'for x in ds),'known_positive_opportunities':len(positives),'retrieved_known_positives':retrieved,'candidate_recall':retrieved/len(positives)if positives else None,'unknown_truth':sum(recs[x['label_ref']['id']]['original_truth_verdict']in ['uncertain','undecidable','unavailable']for x in ers),'actual_milestone_eligible':False},reasons
summary,reasons=summarize(f);check('derived-fixed-denominators-recall-edit-accounting',summary==f['expected_accounting'],str(summary));check('positive-plan-whole-group-proof','whole_group_proof_incomplete'not in reasons)
for case in f['adverse_cases']:
    ff=copy.deepcopy(f);ss={x['id']:x for x in ff['wire_journey']};rr=ss['readout']['body']['milestone_readout'];pp=ss['task_read']['body']['draft_production'];mut=case['mutation'];expected=case['expected_reason'];special=None
    if mut=='completed_target_answer':pp['inputs'][0]['role']=mut
    elif mut=='human_authored':pp['task_policy']['method']=mut
    elif mut=='all_abstained':
        for x in rr['draft_observations']:x['disposition']='abstained'
    elif mut=='drop_failed_opportunity':rr['draft_observations']=[x for x in rr['draft_observations']if x['disposition']!='failed']
    elif mut=='rewrite_as_useful':rr['draft_observations'][2]['disposition']='accepted_as_drafted'
    elif mut=='mirror_origin':rr['protocol']['source_populations'][1]['origin_group']=rr['protocol']['source_populations'][0]['origin_group'];rr['protocol']['source_populations'][1]['relationship_to_other_populations']='mirror'
    elif mut=='drop_missed_positive':rr['resolution_observations']=[x for x in rr['resolution_observations']if x['retrieval']!='missed']
    elif mut=='source_key_labels':
        for x in ff['records']:
            if x['ref']['kind']=='LabelDecision':x['body']['truth_basis']='model_proxy'
    elif mut=='unsupported_member_C':ff['owner_records']['membership_plan']['after'][0]['members'].append(ff['owner_records']['candidate_run']['pairs'][1]['right'])
    elif mut=='change_current_dependencies':rr['current_dependency_refs'][0]['version']='2'
    elif mut=='omit_run_protocol':del ss['run']['body']['input']['milestone_protocol_ref']
    elif mut=='swap_lock_protocol':ss['lock']['body']['input']['milestone_protocol_ref']['version']='2'
    elif mut=='claim_actual_from_fixture':
        for x in rr['duties']:x['state']='satisfied_scoped'
        rr['current_validity']='eligible_scoped'
    elif mut=='author_readout_kind':special=bool(valid('E201','AuthoringArtifactInput',{'kind':'MilestoneReadoutV1','body':rr}))
    elif mut=='add_er_pass':pp['er_pass']=True;special=bool(valid('O207','DraftProductionV1',pp))
    elif mut=='unknown_current_controls':rr['current_validity']='authority_unknown'
    else:raise AssertionError(mut)
    got=summarize(ff)[1];check('adverse-'+case['id'],special if special is not None else expected in got,expected)
# Cross-owner next-command/result identity: changed charter cannot retain an old successful binding.
charter_body=steps['charter']['body']['input'];run_body=steps['run']['body']['input'];wire=steps['readout']['body'];study_ro=wire['study_readout']
check('charter-run-content-identity',run_body['charter_ref']['digest']==dig(charter_body))
check('run-readout-content-identity',study_ro['run_ref']['digest']==dig(run_body) and study_ro['charter_ref']==run_body['charter_ref'])
check('binding-study-milestone-identity',wire['document']['artifact']==readout['evaluation_binding_ref'] and study_ro['c202_evaluation_binding_ref']['id']==wire['document']['artifact']['id'])
check('study-lock-readout-content-identity',steps['lock']['body']['input']['study_lock']['study_readout_ref']['digest']==dig(study_ro) and readout['draft_study_readout_ref']==steps['lock']['body']['input']['study_lock']['study_readout_ref'])
shape('identity-content-manifest','D202','InlineContentManifest',o['identity_content_manifest'])
accepted=readout['accepted_memberships'][0]
shape('identity-accepted-evidence','O207','AcceptedMembership',accepted)
def accepted_join(x):
    return x['effect']['requested_operation']=='resolution' and x['effect']['effect_key']==x['receipt']['effect_key'] and x['effect']['group_id']==x['receipt']['group_id'] and x['effect']['root_budget_id']==x['receipt']['root_budget_id'] and x['effect']['input_vector']==x['receipt']['input_vector'] and x['effect']['proposed_content_manifest']==o['identity_content_manifest']['artifact'] and x['plan']==o['identity_content_manifest']['membership_plans'][0]
check('D202-content-D201-effect-receipt-join',accepted_join(accepted))
wrong=copy.deepcopy(accepted);wrong['receipt']['effect_key']='unrelated-effect';check('adverse-unrelated-valid-receipt',not accepted_join(wrong))
wrong=copy.deepcopy(accepted);wrong['effect']['requested_operation']='initial_accept';check('adverse-association-is-not-identity-acceptance',not accepted_join(wrong))
projection=o['identity_assignment_projection'];check('accepted-member-set-and-history-projection',projection['after']==[[m['id']for m in g['members']]for g in accepted['plan']['after']]+[['C']] and projection['historical_partition']==projection['before'] and projection['commit_receipt_ref']==accepted['receipt']['artifact'])
# Controlled expected correction derives a partition from surviving full-pair support; no production write.
def partition(members,pairs):
    support={frozenset(p)for p in pairs};groups=[]
    for member in sorted(members):
        placed=False
        for group in groups:
            if all(frozenset([member,x])in support for x in group):group.append(member);placed=True;break
        if not placed:groups.append([member])
    return groups
for case in f['controlled_correction_cases']:
    members={x for group in case['starting_partition']for x in group};actual=partition(members,case['surviving_supported_pairs'])
    check('controlled-'+case['id']+'-surviving-partition',actual==case['expected_current_partition'])
    check('controlled-'+case['id']+'-historical-retention',case['known_history']==case['starting_partition'] and case['expected_current_handle']=='ambiguous')
check('transitive-chain-does-not-merge-whole-group',partition(['A','B','C'],[['A','B'],['B','C']])!=[['A','B','C']])
for case in f['purpose_cases']:
    applies=case['stored_purpose']=='first_complete_readiness'
    outcome='reject_complete_claim'if applies else 'existing_guarded_activation'if case['existing_gates']=='eligible_scoped'else 'reject_existing_gate'
    check('purpose-'+case['id'],outcome==case['expected_next'] and ('required'if applies else 'not_applicable')==case['expected_milestone_guard'])
# R1/R2 affected composed-owner checks. Exact registered digest subjects, not adjacent field agreement.
import decimal
def cjson(value):
    if value is None:return 'null'
    if value is True:return 'true'
    if value is False:return 'false'
    if isinstance(value,str):return '"'+''.join('\\"' if ch=='"' else '\\\\' if ch=='\\' else '\\u%04x'%ord(ch) if ord(ch)<32 else ch for ch in value)+'"'
    if isinstance(value,(int,decimal.Decimal)):
        v=decimal.Decimal(value)
        if not v:return '0'
        sign,digits,exponent=v.as_tuple();digits=''.join(map(str,digits));exponent=len(digits)+exponent-1;digits=digits.rstrip('0')
        return ('-' if sign else '')+digits[0]+('.'+digits[1:] if len(digits)>1 else '')+'e'+str(exponent)
    if isinstance(value,list):return '['+','.join(cjson(x)for x in value)+']'
    if isinstance(value,dict):return '{'+','.join(cjson(k)+':'+cjson(value[k])for k in sorted(value))+'}'
    raise TypeError(type(value))
def domain_digest(profile,body):return hashlib.sha256(('enargeia/'+profile+'\n'+cjson(body)).encode()).hexdigest()
def logical_digest(body):
    b=copy.deepcopy(body)
    if 'artifact'in b:b['artifact'].pop('digest',None)
    return domain_digest('logical-artifact/1',b)
# Two exact accepted owner vectors qualify this bounded codec use; not a broad codec/runtime audit.
basevectors=read(B/P/'D201-fixtures.json')['digest_vectors']
for v in basevectors[:2]:check('R2-owner-digest-vector-'+v['id'],domain_digest(v['profile'],v['payload'])==v['expected_sha256'])
graph=o['identity_graph'];registry=graph['records']
def resolve(ref,records,profile_check=True):
    matches=[x for x in records if all(x['ref'].get(k)==ref.get(k)for k in ['kind','id','version','digest'])]
    if len(matches)!=1:raise ValueError('unresolved exact '+ref['kind']+'/'+ref['id'])
    row=matches[0]
    if profile_check:
        profile=row.get('digest_profile','E201-fixture-whole-body');expected=logical_digest(row['body'])if profile=='logical-artifact/1'else dig(row['body'])
        if ref['digest']!=expected:raise ValueError('digest mismatch '+ref['id'])
    return row['body']
for row in registry:
    check('R2-identity-digest-'+row['ref']['id'],row['ref']['digest']==(logical_digest(row['body'])if row['digest_profile']=='logical-artifact/1'else dig(row['body'])))
    if row.get('owner_schema'):
        own,kind=row['owner_schema'].split('.',1);shape('R2-identity-shape-'+row['ref']['id'],own,kind,row['body'])
shape('R2-whole-canonical-change-proposal','D201','CanonicalChangeProposal',graph['proposal'])
def identity_errors(gg,aa):
    errors=[]
    try:
        reg=gg['records'];effect=aa['effect'];receipt=aa['receipt'];proposal=gg['proposal']
        if resolve(receipt['effect_ref'],reg)!=effect:errors.append('effect_body')
        allocation=resolve(effect['allocation_manifest_ref'],reg);content=resolve(effect['proposed_content_manifest'],reg);attempt=resolve(receipt['attempt_ref'],reg);assign=resolve(aa['assignment_manifest_ref'],reg)
        if proposal['effect']!=effect or proposal['attempt']!=attempt:errors.append('proposal_context')
        wanted=sorted(cjson(['membership_plans',[p['artifact'][k]for k in ['kind','id','version']]])for p in content['membership_plans'])
        allocated=[x['effect_key']for x in allocation['allocations']]
        if allocated!=wanted or len(set(allocated))!=len(allocated) or content['assertion_effects']or content['relation_plans']:errors.append('allocation_complete_set')
        owners=effect['owning_scope_ids'];participants=attempt['participants'];commits=receipt['members']
        if sorted({x['owning_scope_id']for x in allocation['allocations']})!=owners or [x['scope_id']for x in participants]!=owners or [x['commit']['scope_id']for x in commits]!=owners:errors.append('owner_participant_closure')
        if effect['expected_heads']!=aa['plan']['expected_heads']or effect['expected_heads']!=gg['expected_heads_at_base']or any(x['scope_id']not in owners for x in effect['expected_heads']):errors.append('expected_heads')
        if content['base_snapshot']!=effect['input_vector']or receipt['input_vector']!=effect['input_vector']:errors.append('base_vector')
        if effect['group_id']!=receipt['group_id']or effect['effect_key']!=receipt['effect_key']or effect['root_budget_id']!=receipt['root_budget_id']:errors.append('receipt_identity')
        if receipt['effect_fingerprint']!=domain_digest('canonical-change/2',effect)or proposal['fingerprint']!=receipt['effect_fingerprint']:errors.append('fingerprint_domain')
        if content['membership_plans']!=[aa['plan']]or resolve(aa['plan']['artifact'],reg)!=aa['plan']:errors.append('plan_content')
        if assign['plan_ref']!=aa['plan']['artifact']or assign['receipt_ref']!=receipt['artifact']or resolve(assign['receipt_ref'],reg)!=receipt:errors.append('assignment_receipt')
        expected_members=sorted(m['id']for g in aa['plan']['after']for m in g['members'])
        if sorted(x['entity_id']for x in assign['after'])!=expected_members or assign['accepted_cut']!=receipt['dependency_frontier']:errors.append('assignment_projection')
        job=gg['job_context']
        for p,m in zip(participants,commits):
            if p['job_id']!=m['job_id']or p['fence']!=m['fence']or any(p[k]!=job[k]for k in ['scope_id','job_id','fence','cancellation_scope_id','cancellation_generation'])or job['root_budget_id']!=effect['root_budget_id']:errors.append('participant_job_context')
        for name,q in gg['queries'].items():
            out=resolve(q['outcome_ref'],reg);manifest=resolve(out['result_manifest'],reg);part=manifest['parts'][0];raw=q['bytes_utf8'].encode();cut=assign['accepted_cut']if name=='after'else assign['before_cut']
            if out!=q['outcome']or manifest!=q['manifest']or manifest['knowledge_vector']!=cut or out['knowledge_vector']!=cut or q['requested_vector']!=cut:errors.append('query_cut')
            if part['byte_sha256']!=hashlib.sha256(raw).hexdigest()or part['byte_length']!=len(raw)or part['row_count']!=len(q['rows'])or [json.loads(x)for x in q['bytes_utf8'].splitlines()]!=q['rows']:errors.append('query_bytes')
            if out['current_policy_binding']['gate_act']!='serve'or out['current_policy_binding']['f1_evaluation']['request_scope']['purpose']!=manifest['purpose']:errors.append('query_current_use')
    except (ValueError,KeyError,TypeError)as ex:errors.append(str(ex))
    return errors
check('R2-resolved-identity-complete-owner-graph',not identity_errors(graph,accepted),str(identity_errors(graph,accepted)))
for name,mutation in [('old_association_allocation','allocation'),('wrong_fingerprint_prefix','fingerprint'),('unrelated_receipt','receipt'),('wrong_expected_owner','head'),('wrong_participant_fence','fence'),('wrong_historical_cut','query')]:
    gg=copy.deepcopy(graph);aa=copy.deepcopy(accepted)
    if mutation=='allocation':aa['effect']['allocation_manifest_ref']=next(x['instance']['effect']['allocation_manifest_ref']for x in read(B/P/'D201-fixtures.json')['schema_examples']if x['id']=='two-scope-proposal')
    elif mutation=='fingerprint':aa['receipt']['effect_fingerprint']=dig(aa['effect'])
    elif mutation=='receipt':aa['receipt']=o['d201_accepted_effect_trace']['baseline_receipt']
    elif mutation=='head':aa['effect']['expected_heads'][0]['scope_id']='fixture-scope'
    elif mutation=='fence':gg['job_context']['fence']=2
    elif mutation=='query':gg['queries']['historical']['requested_vector']=aa['receipt']['dependency_frontier']
    check('R2-adverse-'+name,bool(identity_errors(gg,aa)))
role_records=f['role_records'];role_map=owner['E201']['x-milestone-study-roles']['roles']
for row in role_records:
    profile=row.get('digest_profile');expected=logical_digest(row['body'])if profile=='logical-artifact/1'else dig(row['body'])
    check('R2-role-digest-'+row['ref']['id'],row['ref']['digest']==expected)
    if row.get('owner_schema'):
        own,kind=row['owner_schema'].split('.',1);shape('R2-role-shape-'+row['ref']['id'],own,kind,row['body'])
def cref(ref):return {**{k:v for k,v in ref.items()if k!='schema_uri'},'schema_version':'1'}
def role_errors(ff,role,lock_override=None,verify_hashes=True):
    errors=[];ch=ff['role_chains'][role];meta=role_map[role];records=ff['role_records'];agg=next(x for x in ff['wire_journey']if x['id']=='readout')['body']['milestone_readout'];p=agg['protocol'];pref=agg['protocol_ref']
    def rget(ref):return resolve(ref,records,verify_hashes)
    try:
        study=rget(ch['protocol_ref']);charter=rget(ch['charter_ref']);run=rget(ch['run_ref']);binding=rget(ch['binding_ref']);sr=rget(ch['readout_ref']);frame=rget(ch['frame_ref']);split=rget(ch['split_ref']);rubric=rget(ch['rubric_ref']);metric=rget(ch['metric_ref']);taskpolicy=rget(ch['task_policy_ref'])
        for key,body in [('protocol',study),('charter',charter),('run',run),('binding',binding),('readout',sr),('frame',frame),('split',split),('rubric',rubric),('metric_policy',metric),('task_policy',taskpolicy)]:
            if ch[key]!=body:errors.append('declared_body_'+key)
        if any(x.get('milestone_role')!=role or x.get('milestone_protocol_ref')!=pref for x in [charter,run])or charter['task_kind']!=meta['task_kind']or taskpolicy['task_kind']!=meta['task_kind']or binding['eligible_scope']['task_kind']!=meta['task_kind']:errors.append('role_scope')
        if pref['digest']!=dig(p):errors.append('protocol_body_digest')
        if p[meta['protocol_study_field']]!=ch['protocol_ref']or charter['study_protocol_ref']!=ch['protocol_ref']or run['study_protocol_ref']!=ch['protocol_ref']or sr['study_protocol_ref']!=ch['protocol_ref']or sr['protocol']!=study:errors.append('study_binding')
        if any(x['frame_ref']!=p[meta['protocol_frame_field']]for x in [study,charter,run,sr])or ch['frame_ref']!=p[meta['protocol_frame_field']]:errors.append('frame_binding')
        if any(x['split_manifest_ref']!=ch['split_ref']for x in [study,charter,run,sr])or frame['split_policy_ref']!=ch['split_ref']:errors.append('split_binding')
        if study['truth_rubric_ref']!=p[meta['protocol_rubric_field']]or ch['rubric_ref']!=study['truth_rubric_ref']or rubric['task_kind']!=meta['task_kind']:errors.append('rubric_binding')
        if charter['metric_policy_ref']!=p[meta['protocol_metric_field']]or ch['metric_ref']!=charter['metric_policy_ref']:errors.append('metric_binding')
        for th in p['thresholds']:
            if th['duty']==role:
                mm=metric['metrics'][th['metric_policy_index']]
                if th['metric_policy_ref']!=ch['metric_ref']or any(th[k]!=mm[{'value':'threshold'}.get(k,k)]for k in ['unit','direction','value']):errors.append('threshold_index_binding')
        if run['charter_ref']!=ch['charter_ref']or binding['charter_ref']!=cref(ch['charter_ref'])or sr['run_ref']!=ch['run_ref']or sr['charter_ref']!=ch['charter_ref']or sr['c202_evaluation_binding_ref']!=ch['binding_ref']or binding['task_policy_ref']!=cref(ch['task_policy_ref']):errors.append('charter_run_binding')
        if run['arm_refs']!=study['candidate_artifact_refs']or charter['candidate_refs']!=study['candidate_artifact_refs']or run['oracle_ref']!=charter['oracle_ref']:errors.append('arm_oracle_binding')
        if agg[meta['readout_study_field']]!=ch['readout_ref']or agg[meta['readout_evaluation_field']]!=binding['artifact']:errors.append('aggregate_binding')
        # R1: actual composed guard projection, not just the outer wire union.
        lock=ch['lock']if lock_override is None else lock_override
        if valid('O207','MilestoneLockRequest',lock):errors.append('milestone_lock_shape');return errors
        projected=at(lock,owner['E201']['x-study-enforcement'][2]['input_projection']['milestone_branch']['pointer'])
        if valid('E201','EvaluationProtocolLockRequest',projected):errors.append('study_lock_shape')
        if lock['study_role']!=role or lock['milestone_protocol_ref']!=pref:errors.append('lock_role_protocol')
        if lock['milestone_readout_ref']['digest']!=dig(agg):errors.append('lock_aggregate_digest')
        if projected['study_protocol_ref']!=ch['protocol_ref']or projected['study_readout_ref']!=ch['readout_ref']or rget(projected['study_readout_ref'])!=sr:errors.append('lock_study_binding')
        if projected['review']['candidate_ref']!=ch['binding_ref']or projected['review']['rubric_ref']!=ch['rubric_ref']or projected['review']['readout_refs']!=[ch['readout_ref']]:errors.append('lock_review_binding')
    except (ValueError,KeyError,TypeError,IndexError,AssertionError)as ex:errors.append(str(ex))
    return errors
# Every inherited SP-LOCK requirement remains byte-equal; only its input projection is extended.
original_sp=read(B/P/'E201-contracts.json')['x-study-enforcement'][2];effective_sp=owner['E201']['x-study-enforcement'][2]
check('R1-preserved-SP-LOCK-all-original-clauses',all(effective_sp[k]==v for k,v in original_sp.items()))
for role in ['draft','resolution']:
    check('R1-R2-composed-role-chain-'+role,not role_errors(f,role),str(role_errors(f,role)))
    ch=f['role_chains'][role]
    for name in ['missing_nested','wrong_nested_shape','wrong_nested_ref','wrong_nested_body','legacy_bypass','wrong_role','missing_run_role','wrong_policy','wrong_frame','wrong_split','wrong_rubric']:
        ff=copy.deepcopy(f);lock=copy.deepcopy(ch['lock'])
        if name=='missing_nested':del lock['study_lock']
        elif name=='wrong_nested_shape':lock['study_lock']={'study_protocol_ref':ch['protocol_ref']}
        elif name=='wrong_nested_ref':lock['study_lock']['study_readout_ref']['version']='wrong'
        elif name=='legacy_bypass':lock=copy.deepcopy(ch['study_lock'])
        elif name=='wrong_role':lock['study_role']='resolution'if role=='draft'else'draft'
        else:
            if name=='wrong_nested_body':target=ch['readout_ref'];field='actual_stop';value='cancelled'
            elif name=='missing_run_role':target=ch['run_ref'];field='milestone_role';value=None
            elif name=='wrong_policy':target=ch['charter_ref'];field='metric_policy_ref';value=ff['role_chains']['resolution'if role=='draft'else'draft']['metric_ref']
            elif name=='wrong_frame':target=ch['run_ref'];field='frame_ref';value=ff['role_chains']['resolution'if role=='draft'else'draft']['frame_ref']
            elif name=='wrong_split':target=ch['run_ref'];field='split_manifest_ref';value=ff['role_chains']['resolution'if role=='draft'else'draft']['split_ref']
            elif name=='wrong_rubric':target=ch['protocol_ref'];field='truth_rubric_ref';value=ff['role_chains']['resolution'if role=='draft'else'draft']['rubric_ref']
            for rec in ff['role_records']:
                if rec['ref']==target:
                    if value is None:rec['body'].pop(field,None)
                    else:rec['body'][field]=value
        check('R1-R2-adverse-'+role+'-'+name,bool(role_errors(ff,role,lock)))
        semantic_expected={'missing_run_role':'role_scope','wrong_policy':'metric_binding','wrong_frame':'frame_binding','wrong_split':'split_binding','wrong_rubric':'rubric_binding'}.get(name)
        if semantic_expected:check('R2-semantic-guard-'+role+'-'+name,semantic_expected in role_errors(ff,role,lock,verify_hashes=False),semantic_expected)

legacy_lock=read(B/P/'E201-study-fixtures.json')['studies'][0]['lock']
legacy_pointer=effective_sp['input_projection']['legacy_protocol_branch']['pointer']
check('R1-legacy-study-lock-projection-preserved',legacy_pointer=='' and not valid('E201','EvaluationProtocolLockRequest',at(legacy_lock,legacy_pointer)))
for role in ['draft','resolution']:
    swapped=copy.deepcopy(f['role_chains'][role]['lock']);swapped['study_lock']=f['role_chains']['resolution'if role=='draft'else'draft']['study_lock']
    check('R1-adverse-cross-role-nested-lock-'+role,'lock_study_binding'in role_errors(f,role,swapped))
# R2 final residual: owning allocation identity, C202 activation eligibility, and complete typed lineage.
def refkey(r):return tuple(r.get(k)for k in ['kind','id','version','digest'])
import importlib.util
spec=importlib.util.spec_from_file_location('O207_lineage_oracle',S/'O207-lineage-oracle.py');lineage_oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(lineage_oracle)
base_c202=read(B/P/'C202-contracts.json');imports=base_c202['x_review_journey'];import_art={refkey(x['instance']['artifact']):x for x in imports['artifacts']};import_reg={refkey(x):x for x in imports['scenario_registry']}
def upstream(r):
    key=refkey(r)
    if key in import_art:
        row=import_art[key];body=row['instance'];b=copy.deepcopy(body);b['artifact'].pop('digest',None)
        if dig(b)!=r['digest']:raise ValueError('imported C202 owning digest '+r['id'])
        return body
    if key in import_reg:
        row=import_reg[key]
        if dig(row['body'])!=r['digest']:raise ValueError('imported registry owning digest '+r['id'])
        return row['body']
    raise ValueError('unresolved imported root '+r['kind']+'/'+r['id'])
def typed_refs(body):
    refs=[]
    def visit(x,path):
        if isinstance(x,dict):
            if set(['kind','id','version','digest'])<=set(x)and isinstance(x['digest'],str):refs.append(({k:x[k]for k in ['kind','id','version','digest']},path));return
            for k,v in x.items():
                if k!='artifact':visit(v,path+'/'+k)
        elif isinstance(x,list):
            for i,v in enumerate(x):visit(v,path+'/'+str(i))
    visit(body,'');return refs

def residual_errors(gg,aa):
    errors=[];reg=gg['records'];context=gg['acceptance_context'];rows={refkey(r['ref']):r for r in reg}
    def get(r):
        if refkey(r)in rows:
            row=rows[refkey(r)];body=resolve(r,reg);own,kind=row['owner_schema'].split('.',1)
            if valid(own,kind,body):raise ValueError('owner shape '+r['id'])
            return body
        return upstream(r)
    try:
        for row in reg:
            if not row.get('owner_schema'):raise ValueError('missing owner schema '+row['ref']['id'])
            get(row['ref'])
        effect=aa['effect'];plan=aa['plan'];policy=get(plan['policy_ref']);attempt=get(aa['receipt']['attempt_ref']);job=gg['job_context']
        allocation=get(effect['allocation_manifest_ref']);content=get(effect['proposed_content_manifest'])
        wanted=sorted(cjson(['membership_plans',[p['artifact'][k]for k in ['kind','id','version']]])for p in content['membership_plans'])
        if [r['effect_key']for r in allocation['allocations']]!=wanted:errors.append('allocation_full_owner_identity')
        if len(effect['activation_refs'])!=1 or policy['activation_ref']not in effect['activation_refs']:errors.append('required_resolution_activation');return errors
        activation=get(effect['activation_refs'][0]);program=get(activation['program_ref']);dep=get(activation['dependency_manifest_ref']);comp=get(activation['compile_record_ref']);review=get(activation['profile_review_ref']);task=get(activation['task_policy_ref']);promo=get(activation['promotion_decision_ref']);replay=get(activation['replay_impact_ref']);evals=[get(r)for r in activation['evaluation_refs']]
        if activation['state']!='active'or policy['state']not in ['active','bounded_canary','shadow']:errors.append('activation_state')
        if not activation['effective_at']<=context['checked_at']<activation['expires_at']or context['checked_at']>=task['expiry']or context['checked_at']>=promo['expires_at']:errors.append('activation_expired')
        if any(x['scope']!=context['scope']for x in [activation,task,promo])or any(x['eligible_scope']!=context['scope']for x in evals):errors.append('activation_scope')
        if context['scope']['relation_class']!='same_entity'or context['scope']['consequence_class']!='synthetic_membership_only'or policy['relation']!=readout['protocol']['identity_scope']['relation']or policy['entity_types']!=[context['entity_scope']['entity_type']]:errors.append('identity_scope')
        if not activation['environment']==context['environment']==job['environment']=='synthetic_contract_fixture':errors.append('activation_environment')
        if activation['artifact']!=context['activation_ref']or activation['artifact']!=job['activation_ref']or activation['program_ref']!=context['program_ref']or activation['program_ref']!=policy['feature_program_ref']or activation['task_policy_ref']!=context['task_policy_ref']or policy['artifact']['version']!=context['policy_version']or job['policy_version']!=context['policy_version']:errors.append('activation_binding')
        if effect['owning_scope_ids']!=[context['owning_scope_id']]or any(p['scope_id']!=context['owning_scope_id']for p in attempt['participants']):errors.append('activation_owner_scope')
        if activation['policy_epoch']!=context['policy_epoch']or activation['control_generation']!=context['control_generation']or job['control_generation']!=context['control_generation']or promo['current_control_generation']!=context['control_generation']:errors.append('activation_current_control')
        if activation['authority_ref']!=context['current_authority_ref']or promo['authority_ref']!=activation['authority_ref']or get(activation['authority_ref'])['runtime_authority']is not False:errors.append('synthetic_authority')
        if activation['writer']!='trusted_canonical_writer'or not activation['outbox_ref']:errors.append('activation_writer')
        for item in [comp,replay,promo]+evals:
            if item['program_ref']!=activation['program_ref']or item['dependency_manifest_ref']!=activation['dependency_manifest_ref']:errors.append('tested_applied_program')
        if program['dependency_manifest_ref']!=activation['dependency_manifest_ref']or comp['proposal_ref']!=program['mapping_proposal_ref']or promo['proposal_ref']!=program['mapping_proposal_ref']or comp['compiler_ref']!=program['compiler_ref']:errors.append('compile_program')
        if comp['status']!='passed'or set(comp['checks'])!={'closed_types','total_rule_resolution','bounded_ops','no_hidden_code','preserve_native','no_unsupported_narrowing','join_grain_scope'}:errors.append('compile_checks')
        if review['subject_ref']!=program['source_profile_ref']or review['decision']!='reviewed'or not review['independent_of_author']or review['required_unresolveds']:errors.append('independent_profile_review')
        if promo['decision']!='allow'or promo['readout_refs']!=activation['evaluation_refs']or promo['replay_ref']!=activation['replay_impact_ref']or promo['policy_ref']!=activation['task_policy_ref']or activation['profile_review_ref']not in promo['required_approval_refs']:errors.append('promotion_closure')
        if any(e['task_policy_ref']!=activation['task_policy_ref']or e['truth_basis']!='synthetic_expected'or e['evidence_class']!='design_expected_unexecuted'or e['result']!='unexecuted'for e in evals)or replay['replay_status']!='design_expected_unexecuted':errors.append('synthetic_evidence_class')
        # Environment admits this expected fixture context only, never a claimed evaluation/production execution.
        if program['approved_join_refs']or len(program['emission_rule_refs'])!=1 or get(program['emission_rule_refs'][0])['action']['op']!='emit_assertion':errors.append('association_not_identity_license')
        entries={refkey(e['ref']):e for e in dep['entries']}
        for entry in dep['entries']:
            get(entry['ref'])
            for r in entry['requires']:
                if isinstance(r.get('digest'),str):get(r)
                else:
                    # Exact imported tagged C201 dependency remains in its unchanged baseline entry.
                    olddep=next(x['instance']for x in imports['artifacts']if x['id']=='dependency-closure-1')
                    if not any(r in e['requires']for e in olddep['entries']):errors.append('unowned_C201_dependency')
        for r,path in typed_refs(program):
            if r['id']==dep['artifact']['id']:continue
            if refkey(r)not in entries:errors.append('program_dependency_omission')
        budget=get(policy['limits']['binding_ref']);limits=policy['limits']
        if task['budget_ref']!=program['budget_profile_ref']or refkey(task['budget_ref'])!=refkey(policy['limits']['binding_ref'])or limits['max_bytes']>budget['evidence_bytes']or limits['max_candidate_pairs']>budget['candidate_pairs']or limits['max_elapsed_ms']>budget['wall_seconds']*1000:errors.append('fixture_budget_binding')
        if limits['max_review_tasks']>budget['review_queue_limit']or limits['max_review_seconds']>budget['human_seconds']:errors.append('fixture_review_budget')
        # Exact original derive and store evaluations remain current at the fixed fixture instant.
        for participant in attempt['participants']:
            bindings=participant['current_policy_bindings']
            if {b['gate_act']for b in bindings}!={'derive','store'}:errors.append('current_policy_acts')
            for binding in bindings:
                ev=binding['f1_evaluation'];sc=ev['request_scope']
                if ev['result']!='permit'or binding['current_policy_epoch_at_gate']!=context['policy_epoch']or ev['policy_epoch']!=context['policy_epoch']or sc['act']!=binding['gate_act']or not sc['valid_from']<=context['checked_at']<ev['valid_until']or sc['purpose']!='D201 finite correction fixture':errors.append('current_policy_scope')
        line=get(effect['lineage_manifest']);idx=get(line['reverse_index_generation_ref']);errors.extend(lineage_oracle.classification_errors(line['edges']))
        if content['dependency_manifest_ref']!=line['artifact']or plan['lineage_manifest_ref']!=line['artifact']:errors.append('lineage_consumer')
        if line['covered_snapshot']!=effect['input_vector']or idx['covered_snapshot']!=effect['input_vector']:errors.append('lineage_snapshot')
        roots=[plan['policy_ref'],plan['impact_manifest_ref']]+plan['support_refs']+plan['proof']['assessments']+[policy['action_threshold_policy_ref'],activation['artifact']]
        seen={};wanted_edges=[]
        while roots:
            r=roots.pop();key=refkey(r)
            if key in seen:continue
            seen[key]={k:r[k]for k in ['kind','id','version','digest']};body=get(r)
            if key not in rows:continue # exact immutable accepted upstream assurance root
            for parent,path in typed_refs(body):
                if refkey(parent)==key:continue
                lineage_oracle.assert_body_binding(rows[key],parent,path,get)
                wanted_edges.extend({'child':seen[key],'parent':parent,'parent_scope':'A','role':role,'field_selectors':[path],'dependency_kind':kind}for kind,role in lineage_oracle.classify(rows[key]['ref'],parent,path));roots.append(parent)
        if len(seen)>limits['max_dependency_nodes']or len(wanted_edges)>limits['max_dependency_edges']or len(cjson(line).encode())>limits['max_bytes']:errors.append('lineage_budget')
        if {refkey(r)for r in line['roots']}!=set(seen):errors.append('lineage_required_roots')
        if sorted(map(cjson,line['edges']))!=sorted(map(cjson,wanted_edges)):errors.append('lineage_required_parents')
        if idx['edges']!=line['edges']or {refkey(x['ref'])for x in idx['admitted_roots']}!=set(seen):errors.append('lineage_reverse_index')
        for admission in idx['admitted_roots']:
            get(admission['ref'])
            if admission['scope_id']!='A'or admission['admitted_at']!={'scope_id':'A','sequence':1}or set(admission['allowed_acts'])!={'read','derive','store'}:errors.append('lineage_root_admission')
        if not line['complete']or line['unknown_influence_reason']is not None:errors.append('lineage_unknown')
        adjacency={}
        for e in line['edges']:adjacency.setdefault(refkey(e['child']),[]).append(refkey(e['parent']))
        def cycle(node,path):
            if node in path:return True
            return any(cycle(p,path|{node})for p in adjacency.get(node,[]))
        if any(cycle(n,set())for n in adjacency):errors.append('lineage_cycle')
    except (ValueError,KeyError,TypeError,IndexError,AssertionError)as ex:errors.append(str(ex))
    return errors
check('R2-residual-all-records-have-owning-schema',all(r.get('owner_schema')for r in graph['records']))
check('R2-residual-inventory-exact',[(r['ref'],r['owner_schema'])for r in graph['records']]==[(r['ref'],r['owner_schema'])for r in graph['record_inventory']])
check('R2-residual-complete-activation-lineage-allocation',not residual_errors(graph,accepted),str(residual_errors(graph,accepted)))
# Mutations are rehashed and all dependent exact identities/fingerprints updated before semantic rejection.
def resign(gg,aa):
    rows=gg['records']
    def rw(x,m):
        if isinstance(x,dict):
            if set(['kind','id','version','digest'])<=set(x)and isinstance(x['digest'],str)and refkey(x)in m:x.update({k:m[refkey(x)][k]for k in ['kind','id','version','digest']})
            for v in x.values():rw(v,m)
        elif isinstance(x,list):
            for v in x:rw(v,m)
    for _ in range(40):
        m={}
        for r in rows:
            digest=logical_digest(r['body'])if r['digest_profile']=='logical-artifact/1'else dig(r['body'])
            if digest!=r['ref']['digest']:
                old=copy.deepcopy(r['ref']);r['ref']['digest']=digest;m[refkey(old)]=copy.deepcopy(r['ref'])
                if 'artifact'in r['body']:r['body']['artifact']['digest']=digest
        if m:rw(gg,m);rw(aa,m)
        br={r['ref']['id']:r for r in rows};effect=br['O207-identity-effect']['body'];finger=domain_digest('canonical-change/2',effect);br['O207-identity-receipt']['body']['effect_fingerprint']=finger;gg['proposal']['fingerprint']=finger
        if not m:break
    br={r['ref']['id']:r for r in rows}
    for key,id in [('plan','O207-merge'),('effect','O207-identity-effect'),('receipt','O207-identity-receipt')]:aa[key]=copy.deepcopy(br[id]['body'])
    gg['proposal']['effect']=aa['effect'];gg['proposal']['attempt']=copy.deepcopy(br['O207-identity-attempt']['body'])
    return gg,aa
for case,expected in [('id_only_allocation','allocation_full_owner_identity'),('missing_activation','required_resolution_activation'),('wrong_scope','activation_scope'),('expired_activation','activation_expired'),('suspended_activation','activation_state'),('wrong_program','activation_binding'),('production_environment','activation_environment'),('evaluation_environment','activation_environment'),('wrong_current_epoch','current_policy_scope'),('malformed_lineage','owner shape'),('omitted_parent','lineage_required_parents'),('omitted_root','lineage_required_roots'),('incompatible_snapshot','lineage_snapshot'),('wrong_reverse_index','lineage_reverse_index')]:
    gg=copy.deepcopy(graph);aa=copy.deepcopy(accepted);br={r['ref']['id']:r['body']for r in gg['records']}
    if case=='id_only_allocation':br['O207-identity-allocation']['allocations'][0]['effect_key']=cjson(['membership_plans','O207-merge'])
    elif case=='missing_activation':br['O207-identity-effect']['activation_refs']=[]
    elif case=='wrong_scope':br['O207-identity-activation']['scope']['relation_class']='source_declared_shared_site'
    elif case=='expired_activation':br['O207-identity-activation']['expires_at']='2026-11-12T12:17:00Z'
    elif case=='suspended_activation':br['O207-identity-activation']['state']='suspended'
    elif case=='wrong_program':br['O207-identity-activation']['program_ref']=imports['execution_request']['program_ref']
    elif case.endswith('_environment'):br['O207-identity-activation']['environment']=case.split('_')[0]
    elif case=='wrong_current_epoch':br['O207-identity-attempt']['participants'][0]['current_policy_bindings'][0]['current_policy_epoch_at_gate']=99
    elif case=='malformed_lineage':br['O207-lineage'].pop('roots')
    elif case=='omitted_parent':br['O207-lineage']['edges'].pop()
    elif case=='omitted_root':br['O207-lineage']['roots'].pop()
    elif case=='incompatible_snapshot':br['O207-lineage']['covered_snapshot']=[{'scope_id':'A','sequence':2}]
    elif case=='wrong_reverse_index':br['O207-reverse-index']['edges'].pop()
    gg,aa=resign(gg,aa);errs=residual_errors(gg,aa)
    check('R2-residual-rehashed-adverse-'+case,any(expected in e for e in errs),str(errs))

# Final semantic oracle checks are independent of exact root/index/hash equality.
line=resolve(accepted['effect']['lineage_manifest'],graph['records'])
check('R2-lineage-independent-owner-compatibility-and-selector-oracle',not lineage_oracle.classification_errors(line['edges']),str(lineage_oracle.classification_errors(line['edges'])))
check('R2-lineage-finite-coverage',len(line['edges'])==398 and len(line['roots'])==142 and len(graph['records'])==58)
lineage_mutations=[
 ('program_forbidden','O207-identity-activation','/program_ref','identity','value'),
 ('program_legal_wrong','O207-identity-activation','/program_ref','identity','inference'),
 ('authority_legal_wrong','O207-identity-activation','/authority_ref','mapping','inference'),
 ('evaluation_qualification_legal_wrong','O207-identity-activation','/evaluation_refs/0','evidence','label'),
 ('positive_population_legal_wrong','O207-identity-activation','/scope/population_ref','negative_coverage','selection'),
 ('compiler_legal_wrong','O207-identity-feature-program','/compiler_ref','policy','control'),
 ('oracle_legal_wrong','O207-identity-activation-evaluation','/oracle_ref','calibration','label'),
 ('feature_legal_wrong','assessment-pos','/feature_vector_ref','identity','inference'),
 ('drop_projection_control','O207-identity-program-dependencies','/entries/61/ref',None,None)]
for name,child,path,kind,role in lineage_mutations:
    gg=copy.deepcopy(graph);aa=copy.deepcopy(accepted);br={r['ref']['id']:r['body']for r in gg['records']};edges=br['O207-lineage']['edges']
    target=next(e for e in edges if e['child']['id']==child and e['field_selectors']==[path]and (kind is not None or e['role']=='control'))
    if kind is None:edges.remove(target)
    else:target.update(dependency_kind=kind,role=role)
    br['O207-reverse-index']['edges']=copy.deepcopy(edges)
    gg,aa=resign(gg,aa);errs=residual_errors(gg,aa)
    expected='lineage_forbidden_kind_role'if name=='program_forbidden'else'lineage_semantic_classification_or_coverage'
    check('R2-lineage-rehashed-semantic-'+name,expected in errs and 'lineage_reverse_index'not in errs,str(errs))

report={'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'PASS'if all(x['pass']for x in checks)else'FAIL','scope':'Affected offline JSON Schema and declared synthetic wire/evidence composition only; no OpenAPI certification, engine handler/runtime, database transaction, provider/source/human or milestone pass.','jsonschema_version':importlib.metadata.version('jsonschema'),'network':'ssl preloaded, socket denied; local exact registry only; no FormatChecker','checks':checks,'summary':{'total':len(checks),'passed':sum(x['pass']for x in checks),'failed':sum(not x['pass']for x in checks)},'derived_fixture_accounting':summary,'milestone_claim_rejection_reasons':reasons,'effective_owner_digests':{p:dig(v)for p,v in effective.items()},'effective_digest_codec':'sha256 of sorted compact ASCII JSON in-memory effective object; not original file SHA256','unchanged_assurance':'Prior baseline assurance reused at its original scope; no broad audit','unperformed':['actual useful automated drafts','independent real-source same-entity truth','actual D201 accepted identity effects','actual controlled runtime reversal','mounted API/admin/human proof','current policy and source authority','complete milestone release']}
Path(args.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in ['status','summary']}));
for x in checks:
    if not x['pass']:print(x['id'],x['detail'])
sys.exit(0 if report['status']=='PASS'else 1)
