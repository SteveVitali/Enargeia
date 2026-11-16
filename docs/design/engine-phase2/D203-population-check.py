"""Offline saved-query composition oracle; no server, storage or source implementation.
Public API: run_checks(contract, fixtures, validate) -> list[str]. validate(ref,obj)
uses exact owner schemas. compose(contract,case) derives result from returned rows.
"""
import copy, datetime, hashlib, json

def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
def digest(x): return hashlib.sha256(canon(x)).hexdigest()
def sid(x):
    if x['kind'] != 'source_record': raise ValueError('physical_subject_not_source_handle')
    return x['id']
def cell(row, name):
    cells = [x['value'] for x in row['cells'] if x['column_id'] == name]
    if len(cells) != 1: raise ValueError('missing_or_duplicate_projection')
    return cells[0]
def text_value(v):
    if v['state'] != 'present': return None
    p = v['value']
    if p['kind'] != 'literal' or p['literal']['kind'] != 'text': raise ValueError('wrong_projection_type')
    return p['literal']['value']
def membership(v, window):
    if v['state'] != 'present': return 'unknown'
    p=v['value']
    if p['kind']!='literal' or p['literal']['kind']!='temporal': raise ValueError('wrong_issued_projection')
    e=p['literal']['value']
    if e['shape']=='unknown' or e['lower_state']!='known' or e['upper_state']!='known': return 'unknown'
    lo,hi=e['lower'],e['upper']
    if any(x['domain']!='date' or x['precision']!='day' or x['timezone_basis'] is not None for x in [lo,hi]): return 'incomparable'
    lower=datetime.date.fromisoformat(lo['literal']);upper=datetime.date.fromisoformat(hi['literal'])
    a=datetime.date.fromisoformat(window['lower']['literal']);b=datetime.date.fromisoformat(window['upper']['literal'])
    if lower>upper: raise ValueError('invalid_issuance_extent')
    if e['shape']=='point': return 'certain' if a<=lower<b else 'excluded'
    if e['bounds'] not in ['[]','[)']: return 'incomparable'
    if upper<a or (upper==a and e['bounds']=='[)') or lower>=b:return 'excluded'
    if lower>=a and (upper<b or (upper==b and e['bounds']=='[)')):return 'certain'
    return 'possible'

def compose(contract,case):
    def fail(state, reason): return {'state':state,'reason':reason,'count':None,'zero_matched_contexts':None,'absence_claim':'unknown'}
    # Policy refusals dominate and suppress every payload/count, including old-known cuts.
    for component in case['components'].values():
        for fetch in component['fetches']:
            outcome=fetch['page']['outcome']
            if outcome.get('state') in ['restricted','unavailable'] or 'failure' in outcome:
                return fail('restricted' if outcome.get('state')=='restricted' else 'unavailable','current_policy_or_availability')
    expected=case['expected_bindings']; rows={}
    if {x['id'] for x in case['negative_dependency_refs']} != set(contract['negative_dependencies']):return fail('incompatible','missing_negative_dependency')
    try:
        if set(case['components']) != set(contract['component_requests']):return fail('partial','missing_component')
        for name,c in case['components'].items():
            request=copy.deepcopy(contract['component_requests'][name]);request['temporal']['knowledge_cut']=expected['knowledge_vector']
            if c['request']!=request:return fail('incompatible','request_or_projection_mismatch')
            if c['dependency_bindings']!=expected['dependency_bindings']:return fail('incompatible','profile_module_schema_vector_mismatch')
            m=c['manifest']; coverage=expected['coverage_refs'][name]
            if m['knowledge_vector']!=expected['knowledge_vector']:return fail('incompatible','knowledge_vector_mismatch')
            if m['query_fingerprint']!=digest(c['request']):return fail('incompatible','request_manifest_mismatch')
            if m['coverage_ref']!=coverage or m['release_id']!=expected['release_id'] or m['purpose']!=c['request']['purpose']:return fail('incompatible','manifest_scope_mismatch')
            if m['completeness'] not in ['complete_in_frame','qualified_empty']:return fail('partial','manifest_incomplete')
            seen=set();allrows=[];next_cursor=None
            if not c['fetches']:return fail('partial','missing_initial_page')
            for ix,fetch in enumerate(c['fetches']):
                if fetch['request_cursor']!=next_cursor or (ix and next_cursor is None) or fetch['request_cursor'] in seen:return fail('partial','missing_duplicate_or_out_of_order_cursor')
                seen.add(fetch['request_cursor']);p=fetch['page'];o=p['outcome'];policy=o['current_policy_binding'];evaluation=policy['f1_evaluation'];scope=evaluation['request_scope']
                if policy!=expected['current_policy_binding'] or p['policy_epoch']!=str(expected['policy_epoch']):return fail('restricted','policy_binding_mismatch')
                if evaluation['result']!='permit' or policy['current_policy_epoch_at_gate']!=expected['policy_epoch'] or evaluation['policy_epoch']!=expected['policy_epoch']:return fail('restricted','policy_not_current_permit')
                if policy['gate_act']!='serve' or scope['act']!='serve' or scope['purpose']!=request['purpose']:return fail('restricted','policy_act_or_purpose')
                now=datetime.datetime.fromisoformat(case['evaluation_time'].replace('Z','+00:00'))
                if not datetime.datetime.fromisoformat(scope['valid_from'].replace('Z','+00:00'))<=now<datetime.datetime.fromisoformat(evaluation['valid_until'].replace('Z','+00:00')):return fail('restricted','policy_expired')
                if p['query_id']!=m['query_id'] or o['query_id']!=m['query_id'] or p['result_manifest_ref']!=m['artifact'] or o['result_manifest']!=m['artifact']:return fail('incompatible','result_identity_mismatch')
                if o['knowledge_vector']!=m['knowledge_vector'] or o['release_id']!=m['release_id'] or o['coverage_ref']!=coverage or p['coverage_ref']!=dict(coverage,schema_uri=contract['owner_uris']['D201']):return fail('incompatible','page_vector_or_coverage_mismatch')
                if o['state']!=m['completeness'] or not p['complete_in_frame']:return fail('partial','page_incomplete')
                if p['next_cursor']!=o['next_cursor']:return fail('partial','outcome_cursor_mismatch')
                if [x['column_id'] for x in p['columns']]!=contract['columns'][name]:return fail('incompatible','column_projection_mismatch')
                allrows.extend(p['rows']);next_cursor=p['next_cursor']
            if next_cursor is not None:return fail('partial','unconsumed_cursor')
            if len({r['row_id'] for r in allrows})!=len(allrows):return fail('partial','duplicate_row_id')
            # Exact retained synthetic bytes are rows, not UI page metadata, avoiding self-reference.
            payload=canon(allrows);parts=m['parts']
            if len(parts)!=1 or parts[0]['ordinal']!=0 or parts[0]['row_count']!=len(allrows) or parts[0]['byte_length']!=len(payload) or parts[0]['byte_sha256']!=hashlib.sha256(payload).hexdigest():return fail('incompatible','result_part_mismatch')
            if m['completeness']=='qualified_empty' and allrows:return fail('incompatible','qualified_empty_with_rows')
            manifest_payload=copy.deepcopy(m);manifest_digest=manifest_payload['artifact'].pop('digest')
            if digest(manifest_payload)!=manifest_digest:return fail('incompatible','manifest_content_hash_mismatch')
            rows[name]=allrows
        def domain(name):
            result={}
            for r in rows[name]:
                if r['grain']!='native_occurrence' or len(r['subjects'])!=1 or r['paths']:raise ValueError('domain_grain_mismatch')
                key=sid(r['subjects'][0])
                if key in result:raise ValueError('duplicate_native_occurrence')
                result[key]=r
            return result
        contexts=domain('contexts');permits=domain('permits')
        buckets={k:[] for k in ['selected','recognized_outside_filter','unrecognized','unknown']};kinds={}
        for key,r in contexts.items():
            code=text_value(cell(r,'nyc:land_use_native'));kind=text_value(cell(r,'nyc:context_kind'));kinds[key]=kind
            if code is None:bucket='unknown'
            elif code not in contract['recognized_land_use_codes']:bucket='unrecognized'
            elif code not in contract['selected_land_use_codes']:bucket='recognized_outside_filter'
            else:bucket='selected'
            buckets[bucket].append(key)
        if set(domain('selected_contexts'))!=set(buckets['selected']):return fail('incompatible','filter_result_disagrees_with_domain')
        times={k:[] for k in ['certain','possible','unknown','incomparable','excluded']}
        for key,r in permits.items():times[membership(cell(r,'nyc:permit_issued_date'),contract['issuance_window'])].append(key)
        if set(domain('certain_permits'))!=set(times['certain']):return fail('incompatible','certain_query_disagrees_with_domain')
        if set(domain('uncertain_permits'))!=set(times['possible']+times['unknown']+times['incomparable']):return fail('incompatible','uncertain_query_disagrees_with_domain')
        pairs=set();paths=set();non_supported=[];business=set()
        for name in ['supported_paths','diagnostic_paths','diagnostic_context_paths','permission_paths']:
            for r in rows[name]:
                edges=r['paths']
                if r['grain']!='path' or len(edges)!=2 or edges[0]['to']!=edges[1]['from']:raise ValueError('path_shape_mismatch')
                start,mid,end=sid(edges[0]['from']),sid(edges[0]['to']),sid(edges[1]['to'])
                expected_first='nyc:permission_references_footprint' if name=='permission_paths' else 'nyc:permit_references_footprint'
                if edges[0]['predicate']['id']!=expected_first or edges[1]['predicate']['id']!='nyc:footprint_represented_by_context':raise ValueError('path_predicate_mismatch')
                if any(e['relation_scope']!='snapshot_reference_only' for e in edges):raise ValueError('path_scope_mismatch')
                if end not in contexts:raise ValueError('path_endpoint_outside_context_domain')
                if [x for x in r['cells']]!=contexts[end]['cells']:raise ValueError('endpoint_projection_mismatch')
                if name in ['diagnostic_paths','diagnostic_context_paths']:
                    if all(e['support_state']=='supported' for e in edges):raise ValueError('diagnostic_path_supported')
                    non_supported.append(r['row_id']);continue
                if any(e['support_state']!='supported' for e in edges):raise ValueError('unsupported_path_in_supported_result')
                if name=='permission_paths':business.add((end,start));continue
                if start not in times['certain']:raise ValueError('supported_path_not_certain_permit')
                pairs.add((end,start));paths.add(tuple(e['assertion_ref']['id'] for e in edges))
        matched={p for c,p in pairs};selected=set(buckets['selected']);selected_pairs={(c,p) for c,p in pairs if c in selected}
        zero=sorted(set(contexts)-{c for c,p in pairs})
        return {'state':'complete_in_declared_frame','category_buckets':{k:sorted(v) for k,v in buckets.items()},'context_kinds':kinds,'time_buckets':{k:sorted(v) for k,v in times.items()},'distinct_contexts':len(contexts),'distinct_certain_window_permits':len(times['certain']),'distinct_paths':len(paths),'context_permit_pairs':[list(x) for x in sorted(pairs)],'selected_context_permit_pairs':[list(x) for x in sorted(selected_pairs)],'unassigned_permits':sorted(set(times['certain'])-matched),'matched_outside_selected_contexts':sorted(matched-{p for c,p in selected_pairs}),'zero_matched_contexts':zero,'selected_zero_matched_contexts':sorted(selected&set(zero)),'permission_context_pairs':[list(x) for x in sorted(business)],'diagnostic_paths':sorted(non_supported),'identity_merges':0,'physical_membership_claims':0,'historical_land_use_claims':0,'absence_claim':'none_found_in_declared_frame','negative_dependency_refs':case['negative_dependency_refs']}
    except (KeyError,ValueError,TypeError) as exc:return fail('incompatible',str(exc))

def expand_cases(fixtures):
    for specification in fixtures['cases']:
        case=copy.deepcopy(fixtures['baseline'])
        for patch in specification['patches']:
            target=case
            for key in patch['path'][:-1]:target=target[key]
            target[patch['path'][-1]]=copy.deepcopy(patch['value'])
        yield case

def run_checks(contract,fixtures,validate):
    checks=[]
    for name,request in contract['component_requests'].items():validate('D201-contracts.json#/$defs/QueryRequest',request);checks.append('r2-query-'+name)
    for case in expand_cases(fixtures):
        for c in case['components'].values():
            validate('D201-contracts.json#/$defs/QueryRequest',c['request'])
            validate('D201-contracts.json#/$defs/EngineResultManifest',c['manifest'])
            for fetch in c['fetches']:validate('E201-contracts.json#/$defs/QueryResultPage',fetch['page'])
        actual=compose(contract,case)
        assert actual==case['expected'], (case['id'],actual,case['expected'])
        checks.append('r2-'+case['id'])
    return checks

