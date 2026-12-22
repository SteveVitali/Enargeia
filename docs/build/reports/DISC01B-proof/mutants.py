"""Single-guard mutants of DISC01B on an isolated copy; each must be killed by the tests."""
import os, subprocess, sys
ROOT = sys.argv[1]
D = "engine/admission/desk.py"; O = "engine/workbench/admission/owner.py"
P = "engine/workbench/admission/projection.py"; C = "engine/source_catalog/registry.py"
M = [
 ("M01 triage exact head", D, "            if given.candidate != state.head.ref:\n                raise AdmissionRefusal(\"conflict\", \"target_not_head\")\n            snapshot = self._snapshot()\n            cited", "            snapshot = self._snapshot()\n            cited"),
 ("M02 triage F1 stage guard", D, "                    raise AdmissionRefusal(\"conflict\", \"resource_review_pending\")", "                    pass"),
 ("M03 triage tenant", D, "            state = self._object(realm, candidate_id)\n            _may_admit(state, tenant_id)\n            if state.retired:\n                raise AdmissionRefusal(\"conflict\", \"candidate_retired\")\n            if given.candidate", "            state = self._object(realm, candidate_id)\n            if state.retired:\n                raise AdmissionRefusal(\"conflict\", \"candidate_retired\")\n            if given.candidate"),
 ("M04 bound elsewhere", D, "                    raise AdmissionRefusal(\"conflict\", \"resource_bound_elsewhere\")", "                    pass"),
 ("M29 tenant never binds", D, "                raise AdmissionRefusal(\"forbidden\", \"platform_scope_required\")\n            head = catalog_cited", "                pass\n            head = catalog_cited"),
 ("M30 triage self review", D, "            if any(e.actor_id == actor and e.action in AUTHORING for e in state.events):", "            if False:"),
 ("M31 transition platform scope", D, "            if transition is not None and tenant_id is not None:", "            if False:"),
 ("M32 reject only relied proposal", D, "                and relied.proposal.id == head.artifact_id\n", ""),
 ("M33 other scope resources active", D, "                    raise AdmissionRefusal(\"conflict\", \"scope_resource_not_active\")", "                    pass"),
 ("M34 evaluator not approver", D, "        if review.actor == actor:", "        if False:"),
 ("M35 unknown store re-raised", D, "        if error.unknown:\n            raise", "        if False:\n            raise"),
 ("M36 seal epoch race", D, "            if outcome.epoch != given.expected_epoch:", "            if False:"),
 ("M37 field policy digest", D, "        or body_sha256(policy.raw) != cited.digest\n", ""),
 ("M38 retired version skipped", D, "            live = [v for v in bound if snapshot.lifecycle.get(v) != \"retired\"]", "            live = list(bound)"),
 ("M39 private triage head", O, "        admission = self.desk.state(scope.realm, state.record_id) if own else None", "        admission = self.desk.state(scope.realm, state.record_id)"),
 ("M40 proposal candidate kept", D, "                    raise AdmissionRefusal(\"invalid\", \"proposal_candidate_changed\")", "                    pass"),
 ("M05 resource digest", D, "    if resource is None or body_sha256(resource.raw) != cited.digest:", "    if resource is None:"),
 ("M07 instrument", D, "                raise AdmissionRefusal(\"invalid\", \"instrument_missing\")", "                pass"),
 ("M08 bound tenant", D, "        if record is None or record.tenant_id != tenant_id or version not in record.resources:", "        if record is None or version not in record.resources:"),
 ("M09 self review", D, "            if any(v.author == actor for v in lineage):", "            if False:"),
 ("M10 review owner", D, "                raise AdmissionRefusal(\"forbidden\", \"review_owner_differs\")", "                pass"),
 ("M11 decision current", D, "            or decision.ref in snapshot.superseded\n", ""),
 ("M12 decision scope", D, "            raise AdmissionRefusal(\"invalid\", \"decision_scope_differs\")", "            pass"),
 ("M13 evaluation epoch", D, "            raise AdmissionRefusal(\"conflict\", \"evaluation_stale\")", "            pass"),
 ("M14 admissible reasons", D, "        if evaluation.result != \"permit\" and not reasons <= removable:", "        if False:"),
 ("M15 evaluation scope", D, "            raise AdmissionRefusal(\"invalid\", \"evaluation_scope_differs\")", "            pass"),
 ("M16 reliance reasons", D, "                reasons |= {str(r) for r in outcome.record[\"reason_codes\"]}", "                pass"),
 ("M17 reject suspends", D, "                transition = (\"active\", \"suspended\")", "                transition = None"),
 ("M18 proposal CAS", D, "                    raise AdmissionRefusal(\"conflict\", \"expected_previous_stale\")", "                    pass"),
 ("M19 projection own tenant", P, "    own = blocked is None or blocked == \"record_retired\"", "    own = True"),
 ("M20 other-tenant history", O, "        if not own:\n            return history_page(", "        if False:\n            return history_page("),
 ("M21 stored kind tenant", O, "        if self.desk.tenant_of(realm, artifact_id) != tenant_id:", "        if self.desk.tenant_of(realm, artifact_id) is None:"),
 ("M22 catalog step", C, "            if METADATA_REVIEW_STEPS.get(document[\"readiness\"]) != to:", "            if False:"),
 ("M23 catalog tenant", C, "            self._may_change(state, tenant_id)\n            self._live(state)\n            self._exact_head(state, target)\n            document = state.head.body()\n            if METADATA", "            self._live(state)\n            self._exact_head(state, target)\n            document = state.head.body()\n            if METADATA"),
 ("M24 catalog basis", C, "                raise CatalogRefusal(\"invalid\", \"readiness_basis_missing\")", "                pass"),
 ("M25 sample run stop", D, "            step = METADATA_REVIEW_STEPS.get(readiness)\n", "            step = METADATA_REVIEW_STEPS.get(readiness, \"sampled\")\n"),
 ("M26 owner candidate exact", O, "        raise CommandRefusal(\"invalid_semantics\", 422, \"candidate_ref_differs\")", "        pass"),
 ("M27 rows_not_acquired", P, "    omissions = [ROWS_NOT_ACQUIRED]", "    omissions: list[str] = []"),
 ("M28 lineage count", D, "                raise AdmissionRefusal(\"invalid\", \"lineage_incomplete\")", "                pass"),
]
TESTS = ["tests/engine/admission", "tests/engine/workbench/admission", "tests/engine/source_catalog/test_readiness_steps.py"]
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=ROOT)
for name, path, old, new in M:
    full = os.path.join(ROOT, path); text = open(full).read()
    if text.count(old) != 1:
        print(f"{name}: SKIP pattern count {text.count(old)}"); continue
    open(full, "w").write(text.replace(old, new))
    try:
        r = subprocess.run(["uv", "run", "--offline", "--project", "/Users/stevenvitali/Enargeia-wt/disc01b", "pytest", "-q", "-x", "-p", "no:cacheprovider", *TESTS], cwd=ROOT, env=env, capture_output=True, text=True)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
        print(f"{name}: {'KILLED' if r.returncode else 'SURVIVED'} ({tail})", flush=True)
    finally:
        open(full, "w").write(text)
