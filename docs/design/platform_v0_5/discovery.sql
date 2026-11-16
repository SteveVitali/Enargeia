-- Discovery 0.2 additive design. Install AFTER exact J1 + platform_v0_4 overlay.
-- No execution/DDL install or runtime proof is claimed. Old wire/session contracts retained.
CREATE SCHEMA discovery_v02;
CREATE FUNCTION discovery_v02.canonical_json(j jsonb) RETURNS text LANGUAGE plpgsql IMMUTABLE STRICT AS $$
DECLARE out_text text;
BEGIN
 CASE jsonb_typeof(j)
 WHEN 'object' THEN SELECT '{'||COALESCE(string_agg(to_jsonb(key)::text||':'||discovery_v02.canonical_json(value),',' ORDER BY key COLLATE "C"),'')||'}' INTO out_text FROM jsonb_each(j);
 WHEN 'array' THEN SELECT '['||COALESCE(string_agg(discovery_v02.canonical_json(value),',' ORDER BY ord),'')||']' INTO out_text FROM jsonb_array_elements(j) WITH ORDINALITY a(value,ord);
 WHEN 'string' THEN out_text:=j::text;
 WHEN 'boolean' THEN out_text:=j::text;
 WHEN 'null' THEN out_text:='null';
 ELSE RAISE EXCEPTION 'query fingerprint root accepts no numeric scalar';
 END CASE;
 RETURN out_text;
END $$;
CREATE TABLE discovery_v02.query_contract (
 tenant_id g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 query_version text NOT NULL CHECK(query_version='discovery-current-set-v2'),
 wire_schema_id text NOT NULL CHECK(wire_schema_id='urn:enargeia:discovery:0.2'),
 wire_schema_version text NOT NULL CHECK(wire_schema_version='0.2'),
 codec text NOT NULL CHECK(codec='enargeia-json-scalar-v1'),
 fingerprint_root jsonb NOT NULL CHECK(jsonb_typeof(fingerprint_root)='object'),
 canonical_bytes bytea NOT NULL CHECK(octet_length(canonical_bytes)<=65536),
 PRIMARY KEY(tenant_id,query_fingerprint),
 FOREIGN KEY(tenant_id,query_fingerprint) REFERENCES platform_contract.query_version,
 CHECK(convert_from(canonical_bytes,'UTF8')::jsonb=fingerprint_root),
 CHECK(canonical_bytes=convert_to(discovery_v02.canonical_json(fingerprint_root),'UTF8')),
 CHECK(encode(sha256(canonical_bytes),'hex')=query_fingerprint),
 CHECK(fingerprint_root->>'codec'=codec AND fingerprint_root->>'query_version'=query_version),
 CHECK(fingerprint_root#>>'{wire_schema,id}'=wire_schema_id AND fingerprint_root#>>'{wire_schema,version}'=wire_schema_version)
);
-- canonical-byte encoder and SHA256 are trusted writer preconditions; never jsonb::text.
-- Native profile FK columns in platform tables retain the native/core0.1 binding.
CREATE TABLE discovery_v02.session_contract (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 query_fingerprint g2_contract.sha256 NOT NULL,
 root_session_id g2_contract.nonempty NOT NULL,
 retention_deadline timestamptz NOT NULL,
 member_limit integer NOT NULL CHECK(member_limit BETWEEN 1 AND 10000),
 candidate_limit integer NOT NULL CHECK(candidate_limit BETWEEN 1 AND 10000),
 PRIMARY KEY(tenant_id,session_id),
 FOREIGN KEY(tenant_id,session_id) REFERENCES platform_contract.discovery_session,
 FOREIGN KEY(tenant_id,query_fingerprint) REFERENCES discovery_v02.query_contract,
 FOREIGN KEY(tenant_id,root_session_id) REFERENCES platform_contract.discovery_session
);
CREATE TABLE discovery_v02.scope_selection (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 profile_id g2_contract.nonempty NOT NULL,
 profile_version g2_contract.nonempty NOT NULL,
 included boolean NOT NULL,
 exclusion_reason text CHECK(exclusion_reason IN ('unsupported_filter','withheld','unavailable')),
 PRIMARY KEY(tenant_id,session_id,scope_id,profile_id,profile_version),
 FOREIGN KEY(tenant_id,session_id) REFERENCES discovery_v02.session_contract,
 FOREIGN KEY(tenant_id,session_id,scope_id,profile_id,profile_version) REFERENCES platform_contract.session_scope,
 CHECK(included=(exclusion_reason IS NULL))
);
CREATE TABLE discovery_v02.current_member (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 scope_id g2_contract.nonempty NOT NULL,
 case_public_id g2_contract.nonempty NOT NULL,
 case_storage_id g2_contract.nonempty NOT NULL,
 publication_id g2_contract.nonempty NOT NULL,
 publication_version g2_contract.nonempty NOT NULL,
 PRIMARY KEY(tenant_id,session_id,scope_id,case_public_id),
 UNIQUE(tenant_id,session_id,case_storage_id),
 FOREIGN KEY(tenant_id,session_id) REFERENCES discovery_v02.session_contract,
 FOREIGN KEY(publication_id,publication_version,case_storage_id)
 REFERENCES platform_contract.publication_member(publication_id,publication_version,case_storage_id),
 FOREIGN KEY(case_storage_id) REFERENCES platform_contract.case_version(storage_id)
);
CREATE TABLE discovery_v02.membership_seal (
 tenant_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 member_count integer NOT NULL CHECK(member_count BETWEEN 0 AND 10000),
 possible_count integer NOT NULL CHECK(possible_count BETWEEN 0 AND 10000),
 membership_sha256 g2_contract.sha256 NOT NULL,
 coverage_complete boolean NOT NULL,
 has_excluded_profile boolean NOT NULL,
 sealed_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,session_id),
 FOREIGN KEY(tenant_id,session_id) REFERENCES discovery_v02.session_contract
);
CREATE TABLE discovery_v02.export_binding (
 tenant_id g2_contract.nonempty NOT NULL,
 export_id g2_contract.nonempty NOT NULL,
 session_id g2_contract.nonempty NOT NULL,
 terminal_token_digest g2_contract.sha256 NOT NULL,
 PRIMARY KEY(tenant_id,export_id),
 FOREIGN KEY(tenant_id,export_id) REFERENCES platform_contract.export_manifest DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(tenant_id,session_id,terminal_token_digest)
 REFERENCES platform_contract.window_completion(tenant_id,session_id,terminal_token_digest),
 FOREIGN KEY(tenant_id,session_id) REFERENCES discovery_v02.membership_seal
);
CREATE FUNCTION discovery_v02.check_query() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE q platform_contract.query_version%ROWTYPE;
BEGIN
 SELECT * INTO q FROM platform_contract.query_version WHERE tenant_id=NEW.tenant_id AND query_fingerprint=NEW.query_fingerprint;
 IF (q.normalized_query=NEW.fingerprint_root->'query') IS NOT TRUE
 OR (NEW.fingerprint_root#>>'{semantic_schema,id}'=q.schema_id AND NEW.fingerprint_root#>>'{semantic_schema,version}'=q.schema_version) IS NOT TRUE
 OR jsonb_typeof(NEW.fingerprint_root->'profiles') IS DISTINCT FROM 'array'
 THEN RAISE EXCEPTION 'discovery query/root/native-schema mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER query_guard BEFORE INSERT ON discovery_v02.query_contract FOR EACH ROW EXECUTE FUNCTION discovery_v02.check_query();
CREATE FUNCTION discovery_v02.check_session() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.discovery_session%ROWTYPE; p discovery_v02.session_contract%ROWTYPE; r platform_contract.discovery_session%ROWTYPE;
BEGIN
 SELECT * INTO s FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 SELECT * INTO r FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.root_session_id;
 IF (s.query_fingerprint=NEW.query_fingerprint AND r.window_kind='baseline' AND r.query_fingerprint=s.query_fingerprint
 AND NEW.retention_deadline<=s.expires_at AND NEW.retention_deadline<=r.expires_at AND NEW.retention_deadline>clock_timestamp()) IS NOT TRUE
 THEN RAISE EXCEPTION 'invalid discovery wire/membership lifetime binding'; END IF;
 IF s.window_kind='baseline' THEN
  IF NEW.root_session_id<>NEW.session_id THEN RAISE EXCEPTION 'baseline must be its root'; END IF;
 ELSE
  SELECT * INTO p FROM discovery_v02.session_contract WHERE tenant_id=NEW.tenant_id AND session_id=s.predecessor_session_id;
  IF (p.root_session_id=NEW.root_session_id AND p.query_fingerprint=NEW.query_fingerprint AND p.retention_deadline>=NEW.retention_deadline) IS NOT TRUE
  OR NOT EXISTS(SELECT 1 FROM discovery_v02.membership_seal WHERE tenant_id=NEW.tenant_id AND session_id=s.predecessor_session_id)
  THEN RAISE EXCEPTION 'membership_unavailable'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER session_guard BEFORE INSERT ON discovery_v02.session_contract FOR EACH ROW EXECUTE FUNCTION discovery_v02.check_session();
-- Three-valued observation predicate. Query bounds have already passed strict v0.2 parsing.
-- 1 definite match, 0 definite no-match, -1 possible/unknown; [since,until).
CREATE FUNCTION discovery_v02.clock_match(c jsonb, q jsonb) RETURNS integer LANGUAGE plpgsql STABLE AS $$
DECLARE lo timestamptz; hi timestamptz; a timestamptz; b timestamptz; v text; point boolean:=false; d date;
 instant_pattern constant text := '[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]{1,6})?Z';
BEGIN
 IF q->>'observed_since' IS NULL AND q->>'observed_until' IS NULL THEN RETURN 1; END IF;
 lo:=COALESCE((q->>'observed_since')::timestamptz,'-infinity'); hi:=COALESCE((q->>'observed_until')::timestamptz,'infinity');
 IF c->>'state' IS DISTINCT FROM 'known' OR c->>'basis' IS DISTINCT FROM 'observation' THEN RETURN -1; END IF;
 v:=c->>'value'; IF v IS NULL OR left(v,4)='0000' THEN RETURN -1; END IF;
 IF c->>'precision'='instant' THEN
  IF v !~ ('^'||instant_pattern||'$') THEN RETURN -1; END IF;
  a:=v::timestamptz; b:=a; point:=true;
 ELSIF c->>'precision'='date' THEN
  IF c->>'timezone' NOT IN ('UTC','Z') OR c->>'timezone' IS NULL OR v !~ '^\d{4}-\d{2}-\d{2}$' THEN RETURN -1; END IF;
  d:=v::date; a:=d::timestamp AT TIME ZONE 'UTC'; b:=(d+1)::timestamp AT TIME ZONE 'UTC';
 ELSIF c->>'precision'='interval' THEN
  IF v !~ ('^'||instant_pattern||'/'||instant_pattern||'$') OR left(split_part(v,'/',2),4)='0000' THEN RETURN -1; END IF;
  a:=split_part(v,'/',1)::timestamptz;b:=split_part(v,'/',2)::timestamptz;IF b<=a THEN RETURN -1;END IF;
 ELSE RETURN -1; END IF;
 IF point THEN RETURN CASE WHEN a>=lo AND a<hi THEN 1 ELSE 0 END; END IF;
 IF a>=lo AND b<=hi THEN RETURN 1; END IF;
 IF b<=lo OR a>=hi THEN RETURN 0; END IF;
 RETURN -1;
EXCEPTION WHEN invalid_datetime_format OR datetime_field_overflow THEN RETURN -1;
END $$;
-- Latest published candidate is chosen BEFORE filtering publication state: restriction
-- never falls back to an older allowed-looking version. Actual F1/G5 authority is checked
-- before this routine and all releases, while sorted source scope locks remain held.
CREATE FUNCTION discovery_v02.candidates(t text,sid text)
RETURNS TABLE(scope_id text,case_public_id text,case_storage_id text,publication_id text,publication_version text,body jsonb,profile_query jsonb)
LANGUAGE sql STABLE AS $$
 WITH ranked AS (
 SELECT cv.scope_id,cv.case_public_id,cv.storage_id,p.publication_id,p.publication_version,p.state,r.body,
 row_number() OVER(PARTITION BY cv.scope_id,cv.case_public_id ORDER BY p.publication_sequence DESC,r.knowledge_sequence DESC,cv.storage_id COLLATE "C") AS n,
 count(*) OVER(PARTITION BY cv.scope_id,cv.case_public_id,p.publication_sequence,r.knowledge_sequence) AS tie_count,
 pq.value AS profile_query
 FROM platform_contract.session_scope ss
 JOIN discovery_v02.scope_selection qs ON qs.tenant_id=ss.tenant_id AND qs.session_id=ss.session_id AND qs.scope_id=ss.scope_id AND qs.profile_id=ss.profile_id AND qs.profile_version=ss.profile_version AND qs.included
 JOIN platform_contract.publication p ON p.scope_id=ss.scope_id AND p.publication_sequence<=ss.publication_high_water
 JOIN platform_contract.publication_member pm ON pm.publication_id=p.publication_id AND pm.publication_version=p.publication_version AND pm.profile_id=ss.profile_id AND pm.profile_version=ss.profile_version
 JOIN platform_contract.case_version cv ON cv.storage_id=pm.case_storage_id
 JOIN platform_contract.record_version r ON r.storage_id=cv.storage_id
 JOIN discovery_v02.query_contract qc ON qc.tenant_id=ss.tenant_id
 JOIN platform_contract.discovery_session ds ON ds.tenant_id=ss.tenant_id AND ds.session_id=ss.session_id AND ds.query_fingerprint=qc.query_fingerprint
 CROSS JOIN LATERAL jsonb_array_elements(qc.fingerprint_root#>'{query,profile_queries}') pq
 WHERE ss.tenant_id=t AND ss.session_id=sid AND pq.value#>>'{profile_ref,id}'=ss.profile_id AND pq.value#>>'{profile_ref,version}'=ss.profile_version
 ) SELECT scope_id::text,case_public_id::text,storage_id::text,publication_id::text,publication_version::text,
 CASE WHEN state='published' AND tie_count=1 THEN body ELSE jsonb_build_object('_unavailable_head',true) END,profile_query
 FROM ranked WHERE n=1
$$;
CREATE FUNCTION discovery_v02.classify(t text,sid text,cid text,c jsonb,pq jsonb,q jsonb) RETURNS integer LANGUAGE plpgsql STABLE AS $$
DECLARE g jsonb; geo integer:=1; found_match boolean:=false; possible boolean:=false; e record; v integer; family text; classes text[]; labels text[];
BEGIN
 IF c ? '_unavailable_head' THEN RAISE EXCEPTION 'current head unavailable or ambiguous: no prior fallback'; END IF;
 IF c->>'semantic_state'='withdrawn' OR c->>'identity_state' IN ('withdrawn','restricted') THEN RETURN 0; END IF;
 family:=CASE c->>'domain_kind' WHEN 'permit_activity' THEN 'permit_activity_observed' WHEN 'licence_activity' THEN 'licence_activity_observed' END;
 SELECT array_agg(x) INTO classes FROM jsonb_array_elements_text(pq->'activity_classes') x;
 g:=pq->'geography';
 IF g->>'kind'='record_area' THEN
  IF c#>>'{geography,state}'<>'supported' OR c#>>'{geography,state}' IS NULL THEN geo:=-1;
  ELSIF c#>>'{geography,kind}'<>'record_area' OR c#>>'{geography,role}'<>g->>'required_role' OR c#>>'{geography,precision}'<>'declared_area' THEN geo:=-1;
  ELSIF c#>>'{geography,area_id}'<>g->>'area_id' THEN RETURN 0; END IF;
 END IF;
 -- coverage_authority predicate is exact admitted Coverage.authority_area, checked
 -- against every requested coverage ref during compile, never Case.geography.
 FOR e IN
  WITH ev AS (
   SELECT er.body,eo.original_rule_storage_id,p.state,ec.case_id,ec.scope_id,
    row_number() OVER(PARTITION BY eo.occurrence_id ORDER BY p.publication_sequence DESC,er.knowledge_sequence DESC,er.storage_id COLLATE "C") n,
    count(*) OVER(PARTITION BY eo.occurrence_id,p.publication_sequence,er.knowledge_sequence) tie_count
   FROM platform_contract.session_scope ss
   JOIN platform_contract.publication p ON p.scope_id=ss.scope_id AND p.publication_sequence<=ss.publication_high_water
   JOIN platform_contract.publication_event_member pe ON pe.publication_id=p.publication_id AND pe.publication_version=p.publication_version
   JOIN platform_contract.event_version ev ON ev.storage_id=pe.event_storage_id
   JOIN platform_contract.event_occurrence eo ON eo.occurrence_id=ev.occurrence_id
   JOIN platform_contract.case_version ec ON ec.storage_id=ev.case_storage_id
   JOIN platform_contract.record_version er ON er.storage_id=ev.storage_id
   WHERE ss.tenant_id=t AND ss.session_id=sid AND ss.profile_id=ev.profile_id AND ss.profile_version=ev.profile_version
  ) SELECT ev.body,ev.state,ev.case_id,ev.scope_id,ev.tie_count,rule.body->'allowed_labels' allowed_labels FROM ev LEFT JOIN g2_contract.validated_record rule ON rule.storage_id=ev.original_rule_storage_id WHERE n=1
 LOOP
  IF NOT EXISTS(SELECT 1 FROM platform_contract.case_version WHERE storage_id=cid AND case_id=e.case_id AND scope_id=e.scope_id) THEN CONTINUE; END IF;
  IF e.state<>'published' OR e.tie_count<>1 OR jsonb_typeof(e.allowed_labels) IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'current event/family projection unavailable'; END IF;
  IF e.body->>'operation' IN ('retract','baseline') THEN CONTINUE; END IF;
  SELECT array_agg(x) INTO labels FROM jsonb_array_elements_text(e.allowed_labels) x;
  IF NOT (labels && classes OR (family=ANY(classes) AND labels && CASE family WHEN 'permit_activity_observed' THEN ARRAY['permit_activity_observed','permit_administrative_change'] ELSE ARRAY['licence_activity_observed','licence_term_update'] END)) THEN CONTINUE; END IF;
  v:=discovery_v02.clock_match(e.body->'first_observed_at',q);
  found_match:=found_match OR v=1;possible:=possible OR v=-1;
 END LOOP;
 IF (q->>'include_baseline')::boolean AND family=ANY(classes) THEN
  v:=discovery_v02.clock_match(c->'first_observed_at',q);found_match:=found_match OR v=1;possible:=possible OR v=-1;
 END IF;
 IF found_match AND geo=1 THEN RETURN 1; END IF;
 IF (found_match OR possible) AND geo<>0 THEN RETURN -1; END IF;
 RETURN 0;
END $$;
CREATE FUNCTION discovery_v02.check_seal() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.discovery_session%ROWTYPE; sc discovery_v02.session_contract%ROWTYPE; q jsonb; n integer:=0; yes integer:=0; maybe integer:=0; v integer; c record;
BEGIN
 SELECT * INTO s FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id FOR UPDATE;
 SELECT * INTO sc FROM discovery_v02.session_contract WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 SELECT fingerprint_root->'query' INTO q FROM discovery_v02.query_contract WHERE tenant_id=NEW.tenant_id AND query_fingerprint=s.query_fingerprint;
 IF (SELECT count(*) FROM discovery_v02.scope_selection WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id)<>(SELECT count(*) FROM platform_contract.session_scope WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) THEN RAISE EXCEPTION 'missing included/excluded scope decision'; END IF;
 IF s.status<>'active' OR sc.retention_deadline<=clock_timestamp() THEN RAISE EXCEPTION 'membership_unavailable'; END IF;
 FOR c IN SELECT * FROM discovery_v02.candidates(NEW.tenant_id,NEW.session_id) LOOP
  n:=n+1;IF n>sc.candidate_limit THEN RAISE EXCEPTION 'bounded candidate population exceeded'; END IF;
  v:=discovery_v02.classify(NEW.tenant_id,NEW.session_id,c.case_storage_id,c.body,c.profile_query,q);
  IF v=1 THEN
   yes:=yes+1;
   IF NOT EXISTS(SELECT 1 FROM discovery_v02.current_member m WHERE m.tenant_id=NEW.tenant_id AND m.session_id=NEW.session_id AND m.scope_id=c.scope_id AND m.case_public_id=c.case_public_id AND m.case_storage_id=c.case_storage_id AND m.publication_id=c.publication_id AND m.publication_version=c.publication_version) THEN RAISE EXCEPTION 'omitted definite current member'; END IF;
  ELSE
   IF v=-1 THEN maybe:=maybe+1; END IF;
   IF EXISTS(SELECT 1 FROM discovery_v02.current_member m WHERE m.tenant_id=NEW.tenant_id AND m.session_id=NEW.session_id AND m.scope_id=c.scope_id AND m.case_public_id=c.case_public_id) THEN RAISE EXCEPTION 'possible/nonmatching case asserted definite'; END IF;
  END IF;
 END LOOP;
 IF yes>sc.member_limit OR yes<>NEW.member_count OR maybe<>NEW.possible_count OR yes<>(SELECT count(*) FROM discovery_v02.current_member WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) THEN RAISE EXCEPTION 'membership seal/count mismatch'; END IF;
 IF NEW.has_excluded_profile IS DISTINCT FROM EXISTS(SELECT 1 FROM discovery_v02.scope_selection WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id AND NOT included) THEN RAISE EXCEPTION 'exclusion qualification mismatch'; END IF;
 IF NEW.coverage_complete IS DISTINCT FROM (NOT NEW.has_excluded_profile AND NOT EXISTS(
 SELECT 1 FROM jsonb_array_elements(q->'profile_queries') pq CROSS JOIN LATERAL jsonb_array_elements(pq->'coverage_refs') cr
 WHERE NOT EXISTS(SELECT 1 FROM platform_contract.record_version r WHERE r.record_kind='Coverage' AND r.object_id=cr->>'id' AND r.version=cr->>'version' AND r.profile_id=pq#>>'{profile_ref,id}' AND r.profile_version=pq#>>'{profile_ref,version}' AND r.body->>'collection_state'='complete_declared_frame' AND r.body->'missing_partitions'='[]'::jsonb)
 )) THEN RAISE EXCEPTION 'coverage qualification mismatch'; END IF;
 IF s.window_kind='changes' THEN
  IF EXISTS(SELECT 1 FROM discovery_v02.current_member prior WHERE prior.tenant_id=NEW.tenant_id AND prior.session_id=s.predecessor_session_id AND NOT EXISTS(SELECT 1 FROM discovery_v02.current_member cur WHERE cur.tenant_id=NEW.tenant_id AND cur.session_id=NEW.session_id AND cur.scope_id=prior.scope_id AND cur.case_public_id=prior.case_public_id)) THEN RAISE EXCEPTION 'query_membership_changed'; END IF;
 ELSE
  IF s.selected_count<>yes OR EXISTS((SELECT case_storage_id FROM discovery_v02.current_member WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id EXCEPT SELECT case_storage_id FROM platform_contract.discovery_member WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) UNION ALL (SELECT case_storage_id FROM platform_contract.discovery_member WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id EXCEPT SELECT case_storage_id FROM discovery_v02.current_member WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id)) THEN RAISE EXCEPTION 'baseline projection is not the whole definite member set'; END IF;
 END IF;
 IF NEW.membership_sha256<>encode(sha256(convert_to(discovery_v02.canonical_json(jsonb_build_object(
 'query_fingerprint',s.query_fingerprint,'session_id',s.session_id,
 'member_count',NEW.member_count::text,'possible_count',NEW.possible_count::text,
 'coverage_complete',NEW.coverage_complete,'has_excluded_profile',NEW.has_excluded_profile,
 'members',COALESCE((SELECT jsonb_agg(jsonb_build_object('scope_id',m.scope_id,'public_id',m.case_public_id,'storage_id',m.case_storage_id,'publication_id',m.publication_id,'publication_version',m.publication_version) ORDER BY m.scope_id COLLATE "C",m.case_public_id COLLATE "C") FROM discovery_v02.current_member m WHERE m.tenant_id=NEW.tenant_id AND m.session_id=NEW.session_id),'[]'::jsonb)
 )),'UTF8')),'hex') THEN RAISE EXCEPTION 'membership digest mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER seal_guard BEFORE INSERT ON discovery_v02.membership_seal FOR EACH ROW EXECUTE FUNCTION discovery_v02.check_seal();
CREATE FUNCTION discovery_v02.guard_member() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' THEN RAISE EXCEPTION 'immutable member'; END IF;
 IF TG_OP='INSERT' THEN
  IF EXISTS(SELECT 1 FROM discovery_v02.membership_seal WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) THEN RAISE EXCEPTION 'sealed membership'; END IF;
  IF NOT EXISTS(SELECT 1 FROM platform_contract.case_version WHERE storage_id=NEW.case_storage_id AND scope_id=NEW.scope_id AND case_public_id=NEW.case_public_id) THEN RAISE EXCEPTION 'member case/scope mismatch'; END IF;
  RETURN NEW;
 END IF;
 IF EXISTS(SELECT 1 FROM platform_contract.discovery_session WHERE tenant_id=OLD.tenant_id AND session_id=OLD.session_id AND status='active') THEN RAISE EXCEPTION 'invalidate session before authorized membership cleanup'; END IF;
 RETURN OLD;
END $$;
CREATE TRIGGER member_guard BEFORE INSERT OR UPDATE OR DELETE ON discovery_v02.current_member FOR EACH ROW EXECUTE FUNCTION discovery_v02.guard_member();
CREATE FUNCTION discovery_v02.guard_serving() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM discovery_v02.session_contract WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id)
 AND NOT EXISTS(SELECT 1 FROM discovery_v02.membership_seal m JOIN discovery_v02.session_contract c USING(tenant_id,session_id) WHERE m.tenant_id=NEW.tenant_id AND m.session_id=NEW.session_id AND c.retention_deadline>clock_timestamp())
 THEN RAISE EXCEPTION 'unsealed/expired discovery membership'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER discovery_v02_page_guard BEFORE INSERT ON platform_contract.page_result FOR EACH ROW EXECUTE FUNCTION discovery_v02.guard_serving();
CREATE FUNCTION discovery_v02.guard_export() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE s platform_contract.discovery_session%ROWTYPE; m discovery_v02.membership_seal%ROWTYPE;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM discovery_v02.session_contract WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) THEN RETURN NEW; END IF;
 SELECT * INTO s FROM platform_contract.discovery_session WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 SELECT * INTO m FROM discovery_v02.membership_seal WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id;
 IF s.window_kind<>'baseline' THEN RAISE EXCEPTION 'baseline_required'; END IF;
 IF s.status<>'active' OR s.expires_at<=clock_timestamp() OR m.session_id IS NULL OR NOT EXISTS(SELECT 1 FROM platform_contract.window_completion WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) THEN RAISE EXCEPTION 'baseline incomplete or unavailable'; END IF;
 IF NEW.state='ready' AND NEW.record_count<>m.member_count THEN RAISE EXCEPTION 'ready snapshot case count differs from baseline membership'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER discovery_v02_export_guard BEFORE INSERT OR UPDATE ON platform_contract.export_manifest FOR EACH ROW EXECUTE FUNCTION discovery_v02.guard_export();
CREATE FUNCTION discovery_v02.guard_export_binding() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM platform_contract.export_manifest e JOIN platform_contract.discovery_session s USING(tenant_id,session_id) WHERE e.tenant_id=NEW.tenant_id AND e.export_id=NEW.export_id AND e.session_id=NEW.session_id AND s.window_kind='baseline') THEN RAISE EXCEPTION 'export terminal baseline mismatch'; END IF;
 RETURN NEW;
END $$;
CREATE CONSTRAINT TRIGGER export_binding_guard AFTER INSERT ON discovery_v02.export_binding DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION discovery_v02.guard_export_binding();
CREATE FUNCTION discovery_v02.require_export_binding() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM discovery_v02.session_contract WHERE tenant_id=NEW.tenant_id AND session_id=NEW.session_id) AND NOT EXISTS(SELECT 1 FROM discovery_v02.export_binding WHERE tenant_id=NEW.tenant_id AND export_id=NEW.export_id AND session_id=NEW.session_id) THEN RAISE EXCEPTION 'export lacks exact terminal checkpoint binding'; END IF;
 RETURN NEW;
END $$;
CREATE CONSTRAINT TRIGGER discovery_v02_export_binding AFTER INSERT OR UPDATE ON platform_contract.export_manifest DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION discovery_v02.require_export_binding();
-- Query/scope/session/seal and export bindings cannot be edited in place. Authorized
-- retention cleanup first invalidates the dependent active sessions/exports; no trigger
-- or retained digest itself supplies a retention permission.
CREATE TRIGGER immutable_query BEFORE UPDATE ON discovery_v02.query_contract FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_session BEFORE UPDATE ON discovery_v02.session_contract FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_scope_selection BEFORE UPDATE ON discovery_v02.scope_selection FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_seal BEFORE UPDATE ON discovery_v02.membership_seal FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_export_binding BEFORE UPDATE ON discovery_v02.export_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE discovery_v02.query_contract ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.query_contract FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.query_contract USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE discovery_v02.session_contract ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.session_contract FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.session_contract USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE discovery_v02.scope_selection ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.scope_selection FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.scope_selection USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE discovery_v02.current_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.current_member FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.current_member USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE discovery_v02.membership_seal ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.membership_seal FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.membership_seal USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
ALTER TABLE discovery_v02.export_binding ENABLE ROW LEVEL SECURITY;
ALTER TABLE discovery_v02.export_binding FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON discovery_v02.export_binding USING(tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK(tenant_id=nullif(current_setting('app.tenant_id',true),''));
REVOKE ALL ON SCHEMA discovery_v02 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA discovery_v02 FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA discovery_v02 FROM PUBLIC;
-- Trusted dispatch maps v0.2 only to sealed discovery_v02 sidecars. No SQL role grant,
-- source authority, model/provider budget or permission widening is made by this DDL.

-- Mandatory trusted page-writer assertion AFTER complete closed Page validation and
-- current authority/whole-group construction, BEFORE canonical page hashing,
-- request-effect/page_result/token persistence. It is not an authorization function.
-- All complete groups remain intact; query membership is a distinct exact projection.
CREATE FUNCTION discovery_v02.assert_page_members(t text,sid text,p jsonb)
RETURNS void LANGUAGE plpgsql STABLE AS $$
DECLARE expected jsonb; actual jsonb; total integer; unique_total integer;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM discovery_v02.membership_seal WHERE tenant_id=t AND session_id=sid)
 THEN RAISE EXCEPTION 'page requires sealed membership'; END IF;
 IF jsonb_typeof(p->'query_members') IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'missing page query members'; END IF;
 WITH carried AS (
  SELECT c.value AS body FROM jsonb_array_elements(p->'groups') g(value)
  CROSS JOIN LATERAL jsonb_array_elements(g.value->'case_versions') c(value)
 ), projected AS (
  SELECT DISTINCT jsonb_build_object('public_id',c.body->'public_id','profile_ref',c.body->'profile_ref',
   'case_ref',c.body->'case_ref','binding_version',c.body->'binding_version','publication_ref',c.body->'publication_ref') AS q
  FROM carried c
  JOIN platform_contract.record_version r ON r.record_kind='Case' AND r.body=c.body
  JOIN discovery_v02.current_member m ON m.tenant_id=t AND m.session_id=sid AND m.case_storage_id=r.storage_id
   AND m.publication_id=c.body#>>'{publication_ref,id}' AND m.publication_version=c.body#>>'{publication_ref,version}'
 ) SELECT COALESCE(jsonb_agg(q ORDER BY q::text),'[]'::jsonb) INTO expected FROM projected;
 SELECT COALESCE(jsonb_agg(value ORDER BY value::text),'[]'::jsonb),count(*),count(DISTINCT value)
 INTO actual,total,unique_total FROM jsonb_array_elements(p->'query_members');
 IF total<>unique_total OR actual IS DISTINCT FROM expected THEN RAISE EXCEPTION 'page query member projection mismatch'; END IF;
END $$;
