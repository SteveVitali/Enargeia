"""Exact REPAIR01D AC1-5 runs for harness.py: predecessor, one-decision mutation, intact neighbor."""

I = "engine/foundation/fund03/identity.py"
R = "engine/admin/admin01a1/reader.py"
F3 = "tests/engine/foundation/fund03/"
CT = F3 + "test_challenge_transitions.py::"
NT = F3 + "test_repair01d_decisions.py::"
GT = F3 + "test_generation_transitions.py::"
RD = "tests/engine/admin/admin01a1/test_reader.py::"
AR = "tests/engine/admin/admin01a1/test_acknowledgement_representation.py"
BOTH = ("False", "True")
P3 = ("verify_email", "change_email", "reset_password")
P2 = ("verify_email", "reset_password")
FIELDS = ("principal_id", "tenant_id", "principal_scope_ref", "realm", "purpose", "operations",
          "permissions", "policy_epoch", "expires_at", "policy_permits", "lineage_complete",
          "retention_permits")
BINDING = FIELDS[:5]
EVIDENCE = ("capability_id", "stage", "version", "designed", "implemented", "bound",
            "fixture_tested", "runtime_verified", "quality_demonstrated")


def act(fields, pubs=BOTH):
    return [CT + f"test_activation_requires_pending_owner_at_commit[{f}-{p}]"
            for f in fields for p in pubs]


def pre(fields):
    return [NT + f"test_restricted_verify_refuses_inconsistent_owner_before_hashing[{f}]"
            for f in fields]


def ri(cases, purposes=P3):
    return [CT + f"test_redemption_interval_and_boundaries[{c}-{p}]"
            for c in cases for p in purposes]


def ev(faults, purposes=("verify_email", "change_email")):
    return [CT + f"test_mailbox_evidence_uses_original_event_time[{f}-{p}]"
            for f in faults for p in purposes]


def fi(cases, purposes=P2, pubs=BOTH):
    return [NT + f"test_fresh_interval_decides_each_entry_form[{c}-{p}-{b}]"
            for c in cases for p in purposes for b in pubs]


def hr(faults, pubs=BOTH):
    return [NT + f"test_historical_reset_copy_requires_its_exact_recorded_proof[{f}-{b}]"
            for f in faults for b in pubs]


def pc(params=("_prepare_credential", "_metadata")):
    return [GT + f"test_password_change_prepares_replacement_before_any_account_effect[{p}]"
            for p in params]


def md(fields, pubs=BOTH):
    return [CT + f"test_missing_deciding_proof_field_is_a_safe_refusal[{f}-{p}]"
            for f in fields for p in pubs]


def fg(pairs):
    return [CT + f"test_fresh_generation_requires_an_exact_nonnegative_integer[{w}-{p}]"
            for w, p in pairs]


def rp(gens):
    return [CT + f"test_replay_requires_a_recorded_integer_commit[{g}]" for g in gens]


def ab(fields):
    return [RD + f"test_absent_grant_member_fails_before_metadata_or_bytes[{f}]" for f in fields]


MX = {
    "operations": "operations-realm-different-503",
    "permissions": "permissions-realm-different-503",
    "expires_at": "expires_at-realm-different-503",
    "tenant_id": "tenant_id-realm-different-404",
    "purpose": "purpose-expires_at-value4-404",
    "principal_scope_ref": "principal_scope_ref-policy_epoch-None-503",
    "policy_permits": "policy_permits-realm-different-404",
}


def mx(keys):
    return [RD + f"test_mixed_grant_evidence_preserves_classification_order[{MX[k]}]" for k in keys]


def ig(releases=("buffer", "first", "next"), fields=FIELDS, sides=("prepared", "live")):
    return [RD + f"test_incomplete_grant_stops_prepared_read_at_its_release_boundary[{r}-{f}-{s}]"
            for r in releases for f in fields for s in sides]


CO = {401: RD + "test_installation_continuity_precedes_expired_identity[False-401]",
      503: RD + "test_installation_continuity_precedes_expired_identity[True-503]"}
OR = [RD + f"test_only_required_stored_subject_members_decide[{x}]" for x in (
    "sem_c07_6-actor", "e201_ops_2-selected_operation", "e201_precondition_read-selected_scope",
    "e201_authoring_read-kind", "e201_authoring_create-kind")]
SM = [RD + f"test_supplied_incomplete_maturity_refuses_whole_result[{f}]" for f in EVIDENCE]
POLICY = [RD + f"test_missing_policy_fact_refuses_before_lookup_or_release[{b}-{f}]"
          for b in ("initial", "buffered", "first_chunk", "later_chunk")
          for f in ("policy_permits", "lineage_complete", "retention_permits")] + [
    RD + "test_missing_policy_epoch_is_unavailable_after_exact_binding"]
BOOTSTRAP = [RD + "test_refusal_precedes_even_metadata_lookup[operations-value5-403]",
             RD + "test_refusal_precedes_even_metadata_lookup[permissions-value6-403]"]
TYPED_POLICY = [RD + f"test_refusal_precedes_even_metadata_lookup[{x}]" for x in (
    "policy_permits-False-503", "lineage_complete-False-503", "retention_permits-False-503",
    "policy_epoch--503")]
BOOTSTRAP_NEIGHBORS = [RD + f"test_refusal_precedes_even_metadata_lookup[{x}]" for x in (
    "realm-other-404", "tenant_id-other-404", "principal_id-other-404",
    "principal_scope_ref-other-404", "purpose-other-404", "policy_epoch--503",
    "policy_permits-False-503", "retention_permits-False-503", "lineage_complete-False-503",
    "expires_at-value11-404")]
FILTER = [RD + f"test_dependency_failure_uses_the_unavailable_problem[{e}-subject]"
          for e in ("TimeoutError", "ConnectionError")]
INITIAL = [RD + "test_malformed_current_proof_is_unavailable_before_protected_serialization"
                "[late_visibility]"]
PROVIDER = [RD + "test_no_provider_no_control_and_release_recheck"]
PASSWORD_PATH = """            principal.password_hash = password_hash
            for session in sessions:"""
EXPIRY_BLOCK = """    expiry = getattr(scope, "expires_at", None)
    if type(expiry) is not datetime:
        raise ReadFailure("current_authority_unknown", 503, "scope")
    try:
        if expiry.utcoffset() is None:
            raise ValueError("missing timezone")
        elapsed = now >= expiry
    except (TypeError, ValueError, OverflowError):
        raise ReadFailure("current_authority_unknown", 503, "scope") from None
"""
CHECK_EACH_CHUNK = """            try:
                self._recheck()
            except ReadFailure:
                return
            yield"""


def chunk_gate(condition):
    return CHECK_EACH_CHUNK.replace("            try:", f"            if {condition}:\n                try:", 1).replace(
        "                self._recheck()\n            except ReadFailure:\n                return",
        "                    self._recheck()\n                except ReadFailure:\n                    return")


def S(id, ac, decision, role, base, nodes, expect, summary="", edits=()):
    return dict(id=id, ac=ac, decision=decision, role=role, base=base, nodes=list(nodes),
                expect=expect, summary=summary, edits=list(edits))


SPECS = [
    # ---------------- AC1 / R6-01: pending activation ownership ----------------
    S("AC1-pre", "AC1", "pending owner at activation (all new ownership decisions)", "predecessor",
      "pre", act(("index_missing", "index_other", "principal_id"))
      + [CT + "test_restricted_verify_rechecks_the_index_after_hashing"]
      + pre(("index_missing", "index_other", "pending_mailbox")), "fail"),
    S("AC1-pre-existing", "AC1", "pending mailbox at commit (pre-existing guard)", "predecessor",
      "pre", act(("pending_mailbox",)), "pass"),
    S("AC1-m-index", "AC1", "reverse mailbox owner index", "mutation", "head",
      act(("index_missing", "index_other"))
      + [CT + "test_restricted_verify_rechecks_the_index_after_hashing"]
      + pre(("index_missing", "index_other")), "fail",
      "_pending_owner: drop the _by_mailbox reverse-owner comparison",
      [(I, "\n            or self._by_mailbox.get(challenge.mailbox_ref) != challenge.principal_id", "")]),
    S("AC1-m-pid", "AC1", "authoritative principal ID in _pending_owner", "mutation", "head",
      act(("principal_id",)), "fail", "_pending_owner: drop the principal_id equality",
      [(I, '            or vars(principal).get("principal_id") != challenge.principal_id\n'
           '            or vars(principal).get("state") != "pending_verification"',
        '            or vars(principal).get("state") != "pending_verification"')]),
    S("AC1-m-pid-redeemable", "AC1", "principal ID binding in _redeemable (second layer)",
      "mutation", "head", act(("principal_id",)), "fail",
      "_redeemable: drop the principal_id equality (layer shared by both entries)",
      [(I, '            or vars(principal).get("principal_id") != ch.principal_id\n', "")]),
    S("AC1-m-pid-both", "AC1", "principal ID binding at the restricted commit (both layers)",
      "mutation", "head", act(("principal_id",), ("False",)), "fail",
      "_pending_owner and _redeemable: drop both principal_id equalities",
      [(I, '            or vars(principal).get("principal_id") != challenge.principal_id\n'
           '            or vars(principal).get("state") != "pending_verification"',
        '            or vars(principal).get("state") != "pending_verification"'),
       (I, '            or vars(principal).get("principal_id") != ch.principal_id\n', "")]),
    S("AC1-m-pending", "AC1", "pending mailbox equals the proof mailbox", "mutation", "head",
      act(("pending_mailbox",)) + pre(("pending_mailbox",)), "fail",
      "_pending_owner: drop the pending_mailbox_ref type and equality lines",
      [(I, '            or type(vars(principal).get("pending_mailbox_ref")) is not str\n'
           "            or principal.pending_mailbox_ref != challenge.mailbox_ref\n", "")]),
    S("AC1-m-commit", "AC1", "owner recheck under the commit lock after hashing", "mutation", "head",
      [CT + "test_restricted_verify_rechecks_the_index_after_hashing"], "fail",
      "_verify_mailbox commit lock: use the raw principal row instead of _pending_owner",
      [(I, '            challenge = self._redeemable(code, "verify_email", now)\n'
           "            principal = self._pending_owner(challenge)",
        '            challenge = self._redeemable(code, "verify_email", now)\n'
        "            principal = self._principals[challenge.principal_id]")]),
    S("AC1-m-precheck", "AC1", "owner precheck before out-of-lock password hashing", "mutation",
      "head", pre(("index_missing", "index_other", "pending_mailbox")), "fail",
      "_verify_mailbox first lock: call _redeemable without _pending_owner",
      [(I, '            self._pending_owner(self._redeemable(code, "verify_email", now))',
        '            self._redeemable(code, "verify_email", now)')]),
    S("AC1-intact", "AC1", "intact owner checks and valid activation neighbors", "intact", "intact",
      act(("index_missing", "index_other", "principal_id", "pending_mailbox"))
      + [CT + "test_restricted_verify_rechecks_the_index_after_hashing"]
      + pre(("None", "index_missing", "index_other", "pending_mailbox"))
      + [F3 + "test_account_effects.py::" + t for t in (
          "test_token_only_signup_and_separate_password",
          "test_restricted_and_token_redemption_share_one_atomic_commit",
          "test_token_only_win_cannot_be_upgraded_and_stale_ack_is_withheld")], "pass"),
    # ---------------- AC2 / R6-02: evidence time at commit and reliance ----------------
    S("AC2-pre", "AC2", "validity interval at fresh transitions and retained reliance",
      "predecessor", "pre",
      ri(("no_issue", "no_expiry", "naive", "wrong_type", "inverted", "long", "preissue"))
      + ri(("zero",), ("change_email",))
      + ev(("before", "expiry", "after", "naive", "missing", "long", "zero"))
      + fi(("preissue", "long", "inverted"))
      + hr(("before", "expiry", "naive")), "fail"),
    S("AC2-m-clock", "AC2", "comparable UTC clocks (issue, expiry, event)", "mutation", "head",
      ri(("no_issue", "no_expiry", "naive", "wrong_type")) + ev(("naive", "missing")), "fail",
      "_proof_event: never classify absent/incomparable clocks as invalid",
      [(I, "    if not (_utc_clock(issued) and _utc_clock(expiry) and _utc_clock(event)):",
        "    if False:")]),
    S("AC2-m-positive", "AC2", "positive issue-to-expiry interval", "mutation", "head",
      ri(("zero",), ("change_email",)) + fi(("inverted",)), "fail",
      "_proof_event: drop the 0 < expiry - issued lower bound",
      [(I, "    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling) or event < issued:",
        "    if not expiry - issued <= timedelta(seconds=ceiling) or event < issued:")]),
    S("AC2-m-ceiling", "AC2", "interval no longer than the purpose ceiling", "mutation", "head",
      ri(("long",)) + ev(("long",)) + fi(("long",)), "fail",
      "_proof_event: drop the <= ceiling upper bound",
      [(I, "    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling) or event < issued:",
        "    if not timedelta(0) < expiry - issued or event < issued:")]),
    S("AC2-m-purpose", "AC2", "ordinary reset uses its own 900 s ceiling", "mutation", "head",
      ri(("long",), ("reset_password",)) + fi(("long",), ("reset_password",)), "fail",
      "_proof_event: use the 86,400 s verification ceiling for every purpose",
      [(I, "    ceiling = (\n        LIMITS.reset_token_seconds\n"
           '        if challenge.purpose == "reset_password"\n'
           "        else LIMITS.verification_token_seconds\n    )",
        "    ceiling = LIMITS.verification_token_seconds")]),
    S("AC2-m-preissue", "AC2", "issuance <= event (lower inclusive edge)", "mutation", "head",
      ri(("preissue",)) + ev(("before",)) + fi(("preissue",)) + hr(("before",)), "fail",
      "_proof_event: drop the event < issued refusal",
      [(I, "    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling) or event < issued:",
        "    if not timedelta(0) < expiry - issued <= timedelta(seconds=ceiling):")]),
    S("AC2-m-expiry", "AC2", "event < expiry (upper exclusive edge)", "mutation", "head",
      ri(("expiry",)) + ev(("expiry",)) + fi(("expiry",)) + hr(("expiry",)), "fail",
      "_proof_event: treat the exact expiry instant as valid (>= becomes >)",
      [(I, '    return "elapsed" if event >= expiry else "valid"',
        '    return "elapsed" if event > expiry else "valid"')]),
    S("AC2-m-use-restricted", "AC2", "interval applied at the restricted fresh transition (_redeemable)",
      "mutation", "head",
      ri(("preissue", "long", "inverted"), ("change_email",))
      + fi(("preissue", "long", "inverted"), pubs=("False",)), "fail",
      "_redeemable: restore the predecessor pending/now>=expires_at test instead of _proof_event",
      [(I, '        if timing == "elapsed":\n            ch.state = "expired"',
        '        if ch.state == "pending" and now >= ch.expires_at:\n            ch.state = "expired"'),
       (I, '            timing != "valid"\n            or type(principal) is not _Principal',
        '            ch.state != "pending"\n            or type(principal) is not _Principal')]),
    S("AC2-m-use-public", "AC2", "interval applied at the public fresh transition (_wire_challenge)",
      "mutation", "head", fi(("preissue", "long", "inverted"), pubs=("True",)), "fail",
      "_wire_challenge: restore the predecessor now>=expires_at test; ignore an invalid interval",
      [(I, '            if challenge.state == "expired" or timing == "elapsed":',
        '            if challenge.state == "expired" or (\n'
        '                challenge.state == "pending" and now >= challenge.expires_at\n            ):'),
       (I, '                timing == "invalid"\n                or not _generation(vars(principal)',
        "                False\n                or not _generation(vars(principal)")]),
    S("AC2-m-use-replay", "AC2", "recorded consumption event checked before a historical copy",
      "mutation", "head", hr(("before", "expiry", "naive")), "fail",
      "_wire_challenge consumed branch: drop the _proof_event(consumed_at) check",
      [(I, '                _proof_event(challenge, vars(challenge).get("consumed_at")) != "valid"\n'
           '                or vars(challenge).get("proof_ref")',
        '                vars(challenge).get("proof_ref")')]),
    S("AC2-m-use-resolver", "AC2", "retained mailbox evidence uses the recorded event interval",
      "mutation", "head", ev(("before", "expiry", "after", "naive", "missing", "long", "zero")),
      "fail", "verified_mailbox: restore the predecessor isinstance(consumed_at, datetime) test",
      [(I, '                or _proof_event(proof, facts.get("consumed_at")) != "valid"',
        '                or not isinstance(facts.get("consumed_at"), datetime)')]),
    S("AC2-intact", "AC2", "intact interval checks, valid edges and surviving historical proof",
      "intact", "intact",
      ri(("no_issue", "no_expiry", "naive", "wrong_type", "inverted", "zero", "long", "preissue",
          "expiry", "later", "issued", "last_instant"))
      + ev(("before", "expiry", "after", "naive", "missing", "long", "zero"))
      + fi(("issued", "last_instant", "preissue", "long", "inverted", "expiry"))
      + hr(("None", "before", "expiry", "naive"))
      + [F3 + "test_mailbox_evidence.py"], "pass"),
    # ---------------- AC3 / R6-05: restricted password replacement ----------------
    S("AC3-pre", "AC3", "replacement prepared before the first shared write", "predecessor", "pre",
      pc(), "fail"),
    S("AC3-m-write-first", "AC3", "password write after replacement session preparation",
      "mutation", "head", pc(), "fail",
      "_mutate change_password: move principal.password_hash write before _prepare_session",
      [(I, PASSWORD_PATH, "            for session in sessions:"),
       (I, "            advance = self._prepare_advance(principal, tenant)\n"
           "            secret, replacement = self._prepare_session(",
        "            advance = self._prepare_advance(principal, tenant)\n"
        "            principal.password_hash = password_hash\n"
        "            secret, replacement = self._prepare_session(")]),
    S("AC3-m-metadata", "AC3", "safe return metadata built before the first shared write",
      "mutation", "head", pc(("_metadata",)), "fail",
      "_mutate change_password: build Grant/_metadata after the credential index write",
      [(I, "            grant = Grant(secret, self._metadata(replacement))\n", ""),
       (I, "            self._by_verifier[replacement.verifier] = replacement.credential_id\n"
           "            return grant",
        "            self._by_verifier[replacement.verifier] = replacement.credential_id\n"
        "            grant = Grant(secret, self._metadata(replacement))\n"
        "            return grant")]),
    S("AC3-m-binding", "AC3", "replacement bound to the committed generations", "mutation", "head",
      pc(), "fail", "_mutate change_password: drop the replacement's final generation bindings",
      [(I, "            replacement.principal_generation = advance.principal_generation\n"
           "            replacement.tenant_generation = tenant.auth_generation + 1\n", "")]),
    S("AC3-m-record", "AC3", "action record and replay prepared before _mutate", "mutation", "head",
      pc() + [GT + "test_valid_advancing_transition_commits_its_intended_effect",
              F3 + "test_identity.py::test_account_actions_commit_once_conflict_on_stale_generation",
              F3 + "test_identity.py::test_password_change_revokes_other_sessions_and_rotates_the_actor"],
      "pass", "apply_account_action: predecessor order (mutate, then record live generations)",
      [(I, """            record.update(
                state="committed",
                committed_at=now,
                result_auth_generation=tenant.auth_generation + 1,
                result_principal_generation=principal.security_generation + 1,
            )
            replay = {**record, "_actor": context.credential_id}
            rotated = self._mutate(action, principal, membership, cred, now,
                                   target_credential_id, new_password)  # fmt: skip
""", """            rotated = self._mutate(action, principal, membership, cred, now,
                                   target_credential_id, new_password)  # fmt: skip
            record.update(
                state="committed",
                committed_at=now,
                result_auth_generation=tenant.auth_generation,
                result_principal_generation=principal.security_generation,
            )
            replay = {**record, "_actor": context.credential_id}
""")]),
    S("AC3-intact", "AC3", "intact ordering, retry, replay and neighboring transitions", "intact",
      "intact", pc() + [GT + t for t in (
          "test_valid_advancing_transition_commits_its_intended_effect",
          "test_valid_reset_rebinds_key_and_neighbor_to_their_own_generations",
          "test_generation_preflight_precedes_first_write")]
      + [F3 + "test_identity.py::" + t for t in (
          "test_password_change_revokes_other_sessions_and_rotates_the_actor",
          "test_password_reset_is_single_use_concurrent_safe_and_never_logs_in",
          "test_reauthentication_rotates_the_session_and_logout_revokes")], "pass"),
    # ---------------- AC4 / R6-06: purpose-specific exact proof ----------------
    S("AC4-pre", "AC4", "typed proof record, generations, public ack facts, historical copy",
      "predecessor", "pre",
      md(("record", "request_id", "purpose", "verifier", "principal_id", "mailbox_ref", "state",
          "expected_principal_generation"))
      + rp(("True", "-1", "1.0"))
      + [CT + "test_public_reset_rechecks_ack_identity_after_hash_before_commit"]
      + fg((("-1", "True"), ("True", "True"), ("0.0", "True"), ("0.0", "False"), ("0", "True")))
      + hr(("proof_ref", "proof_kind")), "fail"),
    S("AC4-m-fields", "AC4", "deciding string fields present before dereference", "mutation",
      "head", md(("request_id", "purpose", "principal_id", "mailbox_ref", "state")), "fail",
      "_proof_row: drop the presence/type loop over request_id/purpose/principal_id/mailbox_ref/state",
      [(I, '        for name in ("request_id", "purpose", "principal_id", "mailbox_ref", "state"):\n'
           "            if type(facts.get(name)) is not str or not facts[name]:\n"
           "                return None\n", "")]),
    S("AC4-m-record", "AC4", "exact _Challenge record type", "mutation", "head", md(("record",)),
      "fail", "_proof_row: accept any non-None row",
      [(I, "        if type(challenge) is not _Challenge:\n            return None\n"
           "        facts = vars(challenge)",
        "        if challenge is None:\n            return None\n        facts = vars(challenge)")]),
    S("AC4-m-verifier", "AC4", "verifier presence before the keyed comparison", "mutation", "head",
      md(("verifier",)), "fail", "_proof_row: dereference challenge.verifier directly",
      [(I, '                return None\n        verifier = facts.get("verifier")',
        "                return None\n        verifier = challenge.verifier")]),
    S("AC4-m-gen-restricted", "AC4", "exact nonnegative integer generations (restricted entry)",
      "mutation", "head", fg((("0.0", "False"),)) + md(("expected_principal_generation",), ("False",)),
      "fail", "_redeemable: drop the _generation() type checks",
      [(I, '            or not _generation(vars(principal).get("security_generation"))\n'
           '            or not _generation(vars(ch).get("expected_principal_generation"))\n', "")]),
    S("AC4-m-gen-public", "AC4", "exact nonnegative integer generations (public entry)", "mutation",
      "head", fg((("0.0", "True"),)) + md(("expected_principal_generation",), ("True",)), "fail",
      "_wire_challenge: drop the _generation() type checks",
      [(I, '                or not _generation(vars(principal).get("security_generation"))\n'
           '                or not _generation(vars(challenge).get("expected_principal_generation"))\n',
        "")]),
    S("AC4-m-commitgen", "AC4", "historical copy needs an exact committed generation", "mutation",
      "head", rp(("True", "-1", "1.0")), "fail",
      "_committed_challenge: predecessor 'committed_generation is None' test",
      [(I, '        if challenge.state != "consumed" or not _generation(\n'
           '            vars(challenge).get("committed_generation")\n        ):',
        '        if challenge.state != "consumed" or challenge.committed_generation is None:')]),
    S("AC4-m-ack-recheck", "AC4", "public reset re-establishes ack facts after hashing, before effect",
      "mutation", "head", [CT + "test_public_reset_rechecks_ack_identity_after_hash_before_commit"],
      "fail", "_complete_password_reset commit lock: drop the public _wire_challenge recheck",
      [(I, '            replay_key = self._effect_key(code, "reset_password", request_key)\n'
           "            if public:\n"
           '                self._wire_challenge(code, "reset_password", request_key, now)\n',
        '            replay_key = self._effect_key(code, "reset_password", request_key)\n')]),
    S("AC4-m-ack-facts", "AC4", "public reply needs the original public_request_id and generation",
      "mutation", "head",
      [CT + "test_public_reset_rechecks_ack_identity_after_hash_before_commit", AR], "fail",
      "_wire_challenge: skip _public_result_supported",
      [(I, '            if not _public_result_supported(vars(challenge).get("public_request_id"), generation):',
        "            if False:")]),
    S("AC4-m-proof-record", "AC4", "historical copy needs the exact consumed proof ref and kind",
      "mutation", "head", hr(("proof_ref", "proof_kind")), "fail",
      "_wire_challenge consumed branch: drop the proof_ref and proof_kind checks",
      [(I, '                or vars(challenge).get("proof_ref") != challenge.request_id\n'
           '                or vars(challenge).get("proof_kind") != "existing_mailbox"\n', "")]),
    S("AC4-intact", "AC4", "intact typed lookup, both entries, replay and change-email optionals",
      "intact", "intact",
      [CT + t for t in (
          "test_missing_deciding_proof_field_is_a_safe_refusal",
          "test_fresh_generation_requires_an_exact_nonnegative_integer",
          "test_replay_requires_a_recorded_integer_commit",
          "test_public_reset_rechecks_ack_identity_after_hash_before_commit",
          "test_optional_fields_remain_specific_to_the_redemption")]
      + [AR] + hr(("None", "proof_ref", "proof_kind"))
      + ["tests/engine/admin/admin01a1/test_owner_eligibility.py::" + t for t in (
          "test_exact_proof_row_is_independent_of_redemption",
          "test_fresh_and_historical_entrypoints_use_the_exact_proof_lookup",
          "test_historical_account_effect_needs_a_current_owner")]
      + [F3 + "test_account_effects.py"], "pass"),
    # ---------------- AC5 / R6-03: registration decision and release ----------------
    S("AC5-pre", "AC5", "grant member classification and release-point rechecks", "predecessor",
      "pre", ab(FIELDS) + mx(MX) + ig() + list(CO.values()) + OR + SM, "fail"),
    S("AC5-pre-rows", "AC5", "rows 2/5/6, row-8 filter and pre-serialization nodes", "predecessor",
      "pre", PROVIDER + POLICY + BOOTSTRAP + FILTER + INITIAL, "mixed"),
    S("AC5-m-identity", "AC5", "row 1: expired identity refuses 401", "mutation", "head", [CO[401]],
      "fail", "_current: do not raise unauthenticated for an invalid session",
      [(R, '        raise ReadFailure("unauthenticated", 401, "identity") from cause',
        "        pass")]),
    S("AC5-m-provider", "AC5", "row 2: absent provider is unknown authority", "mutation", "head",
      [RD + "test_no_provider_no_control_and_release_recheck"], "fail",
      "_current: drop the callable(provider.current) requirement",
      [(R, "\n        or not callable(current)", "")]),
    S("AC5-m-sets-presence", "AC5", "row 3: operations/permissions presence and shape", "mutation",
      "head", ab(("operations", "permissions")) + ig(fields=("operations", "permissions")), "fail",
      "_checked_scope: dereference scope.operations / scope.permissions directly",
      [(R, '        or not _string_set(getattr(scope, "operations", None))\n'
           '        or not _string_set(getattr(scope, "permissions", None))',
        "        or not _string_set(scope.operations)\n        or not _string_set(scope.permissions)")]),
    S("AC5-m-sets-order", "AC5", "row 3 before row 4: set shape decided before binding", "mutation",
      "head", mx(("operations", "permissions")), "fail",
      "_checked_scope: move the operations/permissions check after the binding comparison",
      [(R, '    if (\n        type(scope) is not GrantScope\n'
           '        or not _string_set(getattr(scope, "operations", None))\n'
           '        or not _string_set(getattr(scope, "permissions", None))\n    ):',
        "    if type(scope) is not GrantScope:"),
       (R, '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")',
        '    if not _string_set(getattr(scope, "operations", None)) or not _string_set(\n'
        '        getattr(scope, "permissions", None)\n    ):\n'
        '        raise ReadFailure("current_authority_unknown", 503, "scope")\n'
        '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")')]),
    S("AC5-m-expiry-presence", "AC5", "row 3: expires_at presence", "mutation", "head",
      ab(("expires_at",)) + ig(fields=("expires_at",)), "fail",
      "_checked_scope: dereference scope.expires_at directly",
      [(R, '    expiry = getattr(scope, "expires_at", None)', "    expiry = scope.expires_at")]),
    S("AC5-m-expiry-order", "AC5", "row 3 before row 4: expiry shape decided before binding",
      "mutation", "head", mx(("expires_at",)), "fail",
      "_checked_scope: move the expires_at shape check after the binding comparison",
      [(R, EXPIRY_BLOCK, ""),
       (R, '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")',
        EXPIRY_BLOCK + '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")')]),
    S("AC5-m-missing-binding", "AC5", "row 4: deleted binding member is unknown (503), not mismatch",
      "mutation", "head", ab(BINDING), "fail",
      "_checked_scope: classify a missing binding member as an established mismatch (404)",
      [(R, "        if value is _MISSING:\n            incomplete = True",
        '        if value is _MISSING:\n            raise ReadFailure("absent", 404, "scope")')]),
    S("AC5-m-mismatch-first", "AC5", "row 4: established mismatch/elapsed wins over incompleteness",
      "mutation", "head", mx(("tenant_id", "purpose")), "fail",
      "_checked_scope: raise 503 at the first missing member instead of finishing classification",
      [(R, "            incomplete = True",
        '            raise ReadFailure("current_authority_unknown", 503, "scope")')]),
    S("AC5-m-elapsed-first", "AC5", "row 4: elapsed expiry wins over an incomplete binding",
      "mutation", "head", mx(("purpose",)), "fail",
      "_checked_scope: test incomplete before elapsed",
      [(R, '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")\n'
           '    if incomplete:\n        raise ReadFailure("current_authority_unknown", 503, "scope")',
        '    if incomplete:\n        raise ReadFailure("current_authority_unknown", 503, "scope")\n'
        '    if elapsed:\n        raise ReadFailure("absent", 404, "scope")')]),
    S("AC5-m-policy", "AC5", "row 5: affirmative policy evidence", "mutation", "head",
      TYPED_POLICY, "fail",
      "_checked_scope: do not raise on missing/invalid policy evidence",
      [(R, '        raise ReadFailure("current_authority_unknown", 503, "policy")', "        pass")]),
    S("AC5-m-bootstrap", "AC5", "row 6: bootstrap arch_c01_4 permission", "mutation", "head",
      BOOTSTRAP, "fail",
      "_checked_scope: drop require_operation(arch_c01_4)",
      [(R, '    require_operation(scope, catalog().operation("arch_c01_4"), Subject())\n', "")]),
    S("AC5-m-actor", "AC5", "row 7: stored actor presence (sem_c07_6)", "mutation", "head",
      OR[:1], "fail", "require_operation: dereference subject.actor directly",
      [(R, 'not _wire_id(getattr(subject, "actor", None))', "not _wire_id(subject.actor)")]),
    S("AC5-m-selected", "AC5", "row 7: stored selected_operation/selected_scope presence",
      "mutation", "head", OR[1:3], "fail",
      "require_operation: dereference selected_operation/selected_scope directly",
      [(R, '        selected = getattr(subject, "selected_operation", None)\n'
           '        selected_scope = getattr(subject, "selected_scope", None)',
        "        selected = subject.selected_operation\n        selected_scope = subject.selected_scope")]),
    S("AC5-m-kind", "AC5", "row 7: stored kind presence (authoring)", "mutation", "head", OR[3:],
      "fail", "require_operation: dereference subject.kind directly",
      [(R, '        kind = getattr(subject, "kind", None)', "        kind = subject.kind")]),
    S("AC5-m-evidence", "AC5", "row 8: supplied maturity evidence complete", "mutation", "head", SM,
      "fail", "read_registration: drop the Evidence member presence check",
      [(R, "                or any(\n                    getattr(proof, name, _MISSING) is _MISSING\n"
           "                    for name in Evidence.__dataclass_fields__\n                )\n", "")]),
    S("AC5-m-filter", "AC5", "row 8: only a 403 filters a row; other failures refuse the result",
      "mutation", "head", FILTER, "fail",
      "read_registration: filter every ReadFailure during enumeration",
      [(R, "                if failure.status != 403:\n                    raise\n", "")]),
    S("AC5-m-continuity", "AC5", "installation continuity decided before identity/expiry",
      "mutation", "head", [CO[503]], "fail",
      "recheck: evaluate _current before the installation continuity check",
      [(R, """        live_identity, live_realm, live_provider = installed()
        if live_identity is not identity or live_realm != realm or live_provider is not provider:
            raise ReadFailure("current_authority_unknown", 503, "installation")
        now = clock()
        live_scope = _current(identity, context, realm, provider, now)
""", """        now = clock()
        live_scope = _current(identity, context, realm, provider, now)
        live_identity, live_realm, live_provider = installed()
        if live_identity is not identity or live_realm != realm or live_provider is not provider:
            raise ReadFailure("current_authority_unknown", 503, "installation")
""")]),
    S("AC5-m-prepared", "AC5", "prepared operand validated at release", "mutation", "head",
      ig(sides=("prepared",)), "fail", "recheck: drop _checked_scope(scope) on the prepared grant",
      [(R, "        _checked_scope(scope, context, realm, now)\n", "")]),
    S("AC5-m-live", "AC5", "live operand re-obtained and validated at release", "mutation", "head",
      ig(sides=("live",)), "fail", "recheck: reuse the prepared grant instead of _current(...)",
      [(R, "        live_scope = _current(identity, context, realm, provider, now)",
        "        live_scope = prepared")]),
    S("AC5-m-buffered", "AC5", "release point: buffered/stream response construction", "mutation",
      "head", ig(releases=("buffer",)) + list(CO.values())
      + [RD + "test_epoch_rechecked_before_releasing_prepared_bytes[buffered]"], "fail",
      "RegistrationRead.response: drop self._recheck()",
      [(R, "        self._recheck()\n        if len(self._encoded)", "        if len(self._encoded)")]),
    S("AC5-m-first-chunk", "AC5", "release point: first chunk", "mutation", "head",
      ig(releases=("first",)) + [RD + "test_epoch_rechecked_before_releasing_prepared_bytes[first_chunk]"],
      "fail", "_chunks: recheck only when offset > 0",
      [(R, CHECK_EACH_CHUNK, chunk_gate("offset"))]),
    S("AC5-m-later-chunk", "AC5", "release point: later chunks", "mutation", "head",
      ig(releases=("next",)) + [RD + "test_epoch_rechecked_before_releasing_prepared_bytes[later_chunk]",
                                RD + "test_large_authorized_registration_rechecks_before_every_chunk"],
      "fail", "_chunks: recheck only the first chunk",
      [(R, CHECK_EACH_CHUNK, chunk_gate("not offset"))]),
    S("AC5-m-initial", "AC5", "release point: pre-serialization recheck of the prepared result",
      "mutation", "head", INITIAL, "fail", "read_registration: drop the recheck() before json serialization",
      [(R, "    recheck()\n    encoded = json.dumps(", "    encoded = json.dumps(")]),
    S("AC5-intact", "AC5", "intact matrix, limited/empty/buffered/streamed neighbors", "intact",
      "intact", ["tests/engine/admin/admin01a1/test_reader.py"], "pass"),
]

# ---------------- Second pass (independent review gaps, 2026-11-25) ----------------
NEW_PID = [NT + f"test_public_entry_refuses_a_rebound_principal_row[principal_id-{p}]" for p in P2]
NEW_IDX = [NT + "test_email_change_never_retires_another_principals_index_entry[other_principal]"]
NEW_ROW = [NT + "test_verified_mailbox_needs_the_exact_principal_row[other_id]"]
NEW_ECLOCK = [NT + f"test_email_change_replay_needs_a_utc_event_clock[{c}]"
              for c in ("naive", "plus_one")]


def utc(clocks=("created_at", "expires_at", "event"), purposes=P2, pubs=BOTH):
    return [NT + f"test_fresh_interval_needs_utc_clocks_not_merely_aware_ones[{c}-{p}-{b}]"
            for c in clocks for p in purposes for b in pubs]


NEW_INTACT = [NT + t for t in (
    "test_public_entry_refuses_a_rebound_principal_row",
    "test_email_change_never_retires_another_principals_index_entry",
    "test_verified_mailbox_needs_the_exact_principal_row",
    "test_email_change_replay_needs_a_utc_event_clock",
    "test_fresh_interval_needs_utc_clocks_not_merely_aware_ones")]
STALE_GEN = [GT + f"test_stale_conflict_requires_well_typed_expected_generations[{v}-{f}]"
             for v in ("True", "-1", "10.5", "10")
             for f in ("expected_auth_generation", "expected_principal_generation")]
AI = F3 + "test_action_inputs.py::test_stale_account_action_inputs"
KEY_NODES = [AI + f"[{k}-change_password-invalid_request]"
             for k in ("", "key1", "key2", "None", "\\ud800")]
ACTION_NODES = [AI + "[x--invalid_request]", AI + "[x-grant_admin-invalid_request]"]
EP = "tests/engine/admin/admin01a1/test_error_precedence.py::test_snapshot_error_precedence"
SL = "tests/engine/admin/admin01a1/test_snapshot_and_terms.py::test_snapshot_loss"
STREAM_RESPONSE = ([EP + f"[{ph}-{sig}-{e}]" for ph in ("first", "later")
                    for sig in ("unreadable", "timeout", "connection") for e in ("live", "expired")]
                   + [SL + f"[{sig}-response]" for sig in ("None", "revoked", "timeout", "connection")])
BUFFERED_RESPONSE = [EP + f"[response-{sig}-{e}]"
                     for sig in ("unreadable", "timeout", "connection") for e in ("live", "expired")]
WIDE = ["-m", "not pg", "tests/engine/admin/admin01a1", "tests/engine/foundation/fund03"]

SPECS += [
    S("R2-pre", "AC1-5", "second-pass checks on the predecessor", "predecessor", "pre",
      NEW_PID + NEW_IDX + NEW_ROW + NEW_ECLOCK + utc(), "fail"),
    S("AC4-m-pid-wire", "AC4", "public wire classifier: authoritative principal ID (403)",
      "mutation", "head", NEW_PID, "fail",
      "_wire_challenge: drop the principal_id equality (restricted 400 decides instead)",
      [(I, '            or vars(principal).get("principal_id") != challenge.principal_id\n'
           '        ):\n            raise _refuse("proof_required", 403)',
        '        ):\n            raise _refuse("proof_required", 403)')]),
    S("AC4-m-email-owner", "AC4", "change-email: old mailbox index entry belongs to this principal",
      "mutation", "head", NEW_IDX, "fail",
      "complete_email_change: drop the reverse-index ownership comparison for the old mailbox",
      [(I, "            if old_mailbox is None or self._by_mailbox.get(old_mailbox) != principal.principal_id:",
        "            if old_mailbox is None:")]),
    S("AC2-m-resolver-row", "AC2", "retained mailbox evidence needs the exact principal row",
      "mutation", "head", NEW_ROW, "fail",
      "verified_mailbox: drop the principal row principal_id equality",
      [(I, '                or vars(p).get("principal_id") != principal_id\n', "")]),
    S("AC2-m-email-clock", "AC2", "change-email replay needs a UTC event clock before its copy",
      "mutation", "head", NEW_ECLOCK, "fail",
      "complete_email_change: drop the _utc_clock(now) refusal",
      [(I, '            if not _utc_clock(now):\n                raise _refuse("invalid_code", 400)\n'
           "            if prior is not None:",
        "            if prior is not None:")]),
    S("AC2-m-clock-utc", "AC2", "comparable UTC clocks: an aware non-UTC clock is not accepted",
      "mutation", "head", utc(("created_at", "expires_at")) + utc(("event",), pubs=("False",)),
      "fail", "_proof_event: never classify absent/incomparable clocks as invalid (as AC2-m-clock)",
      [(I, "    if not (_utc_clock(issued) and _utc_clock(expiry) and _utc_clock(event)):",
        "    if False:")]),
    S("R2-intact", "AC1-5", "second-pass tests intact, including every valid neighbor", "intact",
      "intact", NEW_INTACT, "pass"),
    S("AC3-m-action-gen", "AC3", "apply_account_action: exact nonnegative expected generations",
      "mutation", "head", STALE_GEN, "fail", "apply_account_action: drop the _generation() checks",
      [(I, "            if not _generation(expected_auth_generation) or not _generation(\n"
           "                expected_principal_generation\n            ):\n"
           '                raise _refuse("invalid_request", 400)\n', "")]),
    S("AC3-m-action-key", "AC3", "apply_account_action: bounded string idempotency key",
      "mutation", "head", KEY_NODES, "fail", "apply_account_action: drop the idempotency_key check",
      [(I, "            if (\n                type(idempotency_key) is not str\n"
           "                or not 1 <= len(idempotency_key) <= 256\n"
           "                or any(0xD800 <= ord(char) <= 0xDFFF for char in idempotency_key)\n"
           '            ):\n                raise _refuse("invalid_request", 400)\n', "")]),
    S("AC3-m-action-domain", "AC3", "apply_account_action: action within ACCOUNT_ACTIONS",
      "mutation", "head", ACTION_NODES, "fail",
      "apply_account_action: keep the str type check, drop the ACCOUNT_ACTIONS membership",
      [(I, "            if type(action) is not str or action not in ACCOUNT_ACTIONS:",
        "            if type(action) is not str:")]),
    S("AC3-action-intact", "AC3", "account action input checks intact", "intact", "intact",
      [GT + "test_stale_conflict_requires_well_typed_expected_generations",
       F3 + "test_action_inputs.py"], "pass"),
    S("AC5-m-response-buffered-only", "AC5",
      "release point: response() rechecks before a streamed response too", "mutation", "head",
      STREAM_RESPONSE, "fail", "RegistrationRead.response: recheck only on the buffered branch",
      [(R, "        self._recheck()\n        if len(self._encoded) <= LIMITS.release_chunk_bytes:\n"
           "            return HttpResponse(",
        "        if len(self._encoded) <= LIMITS.release_chunk_bytes:\n            self._recheck()\n"
        "            return HttpResponse(")]),
    S("AC5-response-intact", "AC5", "streamed and buffered response-construction neighbors intact",
      "intact", "intact", STREAM_RESPONSE + BUFFERED_RESPONSE, "pass"),
    S("AC5-bootstrap-neighbors-intact", "AC5",
      "the 10 non-bootstrap nodes of the first AC5-m-bootstrap run, intact", "intact", "intact",
      BOOTSTRAP_NEIGHBORS, "pass"),
    S("AC5-m-control-callable", "AC5", "row 2: control witness must expose a callable available",
      "mutation", "head", WIDE, "fail", "_current: drop callable(identity.control.available)",
      [(R, "        not callable(available)\n        or _read_dependency(available",
        "        _read_dependency(available")]),
    S("AC5-m-expiry-try", "AC5", "row 3: incomparable expiry becomes 503, not an escaped error",
      "mutation", "head", WIDE, "fail",
      "_checked_scope: drop the try/except around the expiry offset and comparison",
      [(R, "    try:\n        if expiry.utcoffset() is None:\n"
           '            raise ValueError("missing timezone")\n        elapsed = now >= expiry\n'
           "    except (TypeError, ValueError, OverflowError):\n"
           '        raise ReadFailure("current_authority_unknown", 503, "scope") from None\n',
        "    if expiry.utcoffset() is None:\n"
        '        raise ValueError("missing timezone")\n    elapsed = now >= expiry\n')]),
    S("AC5-m-scope-prepared", "AC5", "release: prepared operand unchanged since preparation",
      "mutation", "head", WIDE, "fail", "recheck: drop scope != prepared",
      [(R, "        if scope != prepared or live_scope != prepared:",
        "        if live_scope != prepared:")]),
    S("AC4-m-prior-restricted", "AC4",
      "restricted historical copy does not impose public acknowledgement facts", "mutation",
      "head", WIDE, "fail", "_prior_account_effect: call _committed_challenge with public=True",
      [(I, "        self._committed_challenge(code, purpose, request_key, now, public=False)",
        "        self._committed_challenge(code, purpose, request_key, now)")]),
]

CONTROL = [NT + f"test_registration_reader_needs_a_callable_control_witness[{c}]"
           for c in ("absent", "not_callable")]
SPECS += [
    S("AC5-pre-control", "AC5", "row 2: callable control witness on the predecessor", "predecessor",
      "pre", CONTROL, "fail"),
    S("AC5-m-control-callable-direct", "AC5", "row 2: control witness must expose a callable available",
      "mutation", "head", CONTROL, "fail", "_current: drop callable(identity.control.available)",
      [(R, "        not callable(available)\n        or _read_dependency(available",
        "        _read_dependency(available")]),
    S("AC5-control-intact", "AC5", "callable control witness intact, with the valid neighbor",
      "intact", "intact",
      [NT + "test_registration_reader_needs_a_callable_control_witness"], "pass"),
]

PRIOR = [NT + f"test_restricted_replay_does_not_need_public_acknowledgement_facts[{p}]" for p in P2]
SPECS += [
    S("AC4-pre-prior", "AC4", "restricted historical copy without public facts, predecessor",
      "predecessor", "pre", PRIOR, "fail"),
    S("AC4-m-prior-restricted-direct", "AC4",
      "restricted historical copy does not impose public acknowledgement facts", "mutation",
      "head", PRIOR, "fail", "_prior_account_effect: call _committed_challenge with public=True",
      [(I, "        self._committed_challenge(code, purpose, request_key, now, public=False)",
        "        self._committed_challenge(code, purpose, request_key, now)")]),
    S("AC4-prior-intact", "AC4", "restricted copy and public refusal neighbor intact", "intact",
      "intact", PRIOR, "pass"),
]

SPECS += [
    S("AC5-pre-policy-typed", "AC5", "row 5 typed policy nodes on the predecessor (pre-existing)",
      "predecessor", "pre", TYPED_POLICY, "pass"),
]

# ---------------- Third pass: release-time prepared operand (deliverable 5 row 8) ----------------
SP = RD + "test_release_needs_the_prepared_grant_unchanged_even_when_still_valid"
SCOPE_CHANGED = [f"{SP}[{r}-{m}]" for r in ("buffer", "first", "next")
                 for m in ("operations", "permissions", "policy_epoch", "expires_at")]
SPECS += [
    S("AC5-pre-scope-prepared", "AC5",
      "release: prepared operand changed in place to another valid grant, predecessor",
      "predecessor", "pre", SCOPE_CHANGED, "pass"),
    S("AC5-m-scope-prepared-direct", "AC5", "release: prepared operand unchanged since preparation",
      "mutation", "head", SCOPE_CHANGED, "fail", "recheck: drop scope != prepared",
      [(R, "        if scope != prepared or live_scope != prepared:",
        "        if live_scope != prepared:")]),
    S("AC5-scope-prepared-intact", "AC5",
      "release-time prepared grant unchanged, with the equal-value intact neighbor", "intact",
      "intact", [SP], "pass"),
]

# ---------------- Fourth pass: recheck follow-ups ----------------
RC = NT + "test_same_key_replay_needs_a_utc_event_clock"
REPLAY_CLOCK = [f"{RC}[{c}-{p}-{b}]" for c in ("naive", "plus_one") for p in P2 for b in BOTH]
KEY = {k: AI + f"[{k}-change_password-invalid_request]" for k in ("", "key1", "key2", "None", "\\ud800")}
GEN = {f: [GT + f"test_stale_conflict_requires_well_typed_expected_generations[{v}-{f}]"
           for v in ("True", "-1", "10.5", "10")]
       for f in ("expected_auth_generation", "expected_principal_generation")}
SPECS += [
    S("AC2-pre-replay-clock", "AC2", "same-key replay needs a UTC event clock, predecessor",
      "predecessor", "pre", REPLAY_CLOCK, "fail"),
    S("AC2-m-replay-clock", "AC2",
      "_wire_challenge: UTC event clock before a consumed proof's historical copy", "mutation",
      "head", REPLAY_CLOCK, "fail", "_wire_challenge: drop the _utc_clock(now) refusal",
      [(I, '        if not _utc_clock(now):\n            raise _refuse("proof_required", 403)\n'
           '        if challenge.state == "consumed":',
        '        if challenge.state == "consumed":')]),
    S("AC2-replay-clock-intact", "AC2", "same-key replay clock with the UTC neighbor", "intact",
      "intact", [RC], "pass"),
    S("AC3-m-action-key-type", "AC3", "apply_account_action: idempotency key must be a str",
      "mutation", "head", [KEY["None"]], "fail",
      "apply_account_action: drop only type(idempotency_key) is not str",
      [(I, "                type(idempotency_key) is not str\n"
           "                or not 1 <= len(idempotency_key) <= 256\n",
        "                not 1 <= len(idempotency_key) <= 256\n")]),
    S("AC3-m-action-key-length", "AC3", "apply_account_action: idempotency key length 1-256",
      "mutation", "head", [KEY[""], KEY["key1"]], "fail",
      "apply_account_action: drop only the 1 <= len(idempotency_key) <= 256 bound",
      [(I, "                or not 1 <= len(idempotency_key) <= 256\n", "")]),
    S("AC3-m-action-key-surrogate", "AC3", "apply_account_action: idempotency key has no lone surrogate",
      "mutation", "head", [KEY["\\ud800"]], "fail",
      "apply_account_action: drop only the surrogate scan",
      [(I, "                or any(0xD800 <= ord(char) <= 0xDFFF for char in idempotency_key)\n", "")]),
    S("AC3-m-action-gen-auth", "AC3", "apply_account_action: exact nonnegative expected_auth_generation",
      "mutation", "head", GEN["expected_auth_generation"], "fail",
      "apply_account_action: drop only _generation(expected_auth_generation)",
      [(I, "            if not _generation(expected_auth_generation) or not _generation(\n",
        "            if not _generation(\n")]),
    S("AC3-m-action-gen-principal", "AC3",
      "apply_account_action: exact nonnegative expected_principal_generation", "mutation", "head",
      GEN["expected_principal_generation"], "fail",
      "apply_account_action: drop only _generation(expected_principal_generation)",
      [(I, "            if not _generation(expected_auth_generation) or not _generation(\n"
           "                expected_principal_generation\n            ):\n",
        "            if not _generation(expected_auth_generation):\n")]),
]
SPECS += [
    S("AC2-m-replay-clock-event-neighbors", "AC2",
      "public fresh +01:00 event nodes without the _wire_challenge UTC check (neighbors)",
      "mutation", "head",
      [NT + f"test_fresh_interval_needs_utc_clocks_not_merely_aware_ones[event-{p}-True]" for p in P2],
      "pass", "_wire_challenge: drop the _utc_clock(now) refusal (same edit as AC2-m-replay-clock)",
      [(I, '        if not _utc_clock(now):\n            raise _refuse("proof_required", 403)\n'
           '        if challenge.state == "consumed":',
        '        if challenge.state == "consumed":')]),
]
