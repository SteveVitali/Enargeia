CREATE TABLE j1_contract.schema_catalog (record_type g2_contract.nonempty PRIMARY KEY, schema_uri g2_contract.nonempty NOT NULL UNIQUE, schema_artifact_digest g2_contract.sha256 NOT NULL, UNIQUE(record_type,schema_uri));
INSERT INTO j1_contract.schema_catalog VALUES ('F1.KnownValue','urn:enargeia:schema:F1:1.0.0#/$defs/KnownValue','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.VersionRef','urn:enargeia:schema:F1:1.0.0#/$defs/VersionRef','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.EvidenceRef','urn:enargeia:schema:F1:1.0.0#/$defs/EvidenceRef','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.UseScope','urn:enargeia:schema:F1:1.0.0#/$defs/UseScope','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.Condition','urn:enargeia:schema:F1:1.0.0#/$defs/Condition','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.DimensionDecision','urn:enargeia:schema:F1:1.0.0#/$defs/DimensionDecision','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.SourceResource','urn:enargeia:schema:F1:1.0.0#/$defs/SourceResource','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.AdmissionDecision','urn:enargeia:schema:F1:1.0.0#/$defs/AdmissionDecision','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.FieldPolicy','urn:enargeia:schema:F1:1.0.0#/$defs/FieldPolicy','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.LifecycleTransition','urn:enargeia:schema:F1:1.0.0#/$defs/LifecycleTransition','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.UseEvaluation','urn:enargeia:schema:F1:1.0.0#/$defs/UseEvaluation','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.ExceptionCase','urn:enargeia:schema:F1:1.0.0#/$defs/ExceptionCase','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F1.CorrectionDirective','urn:enargeia:schema:F1:1.0.0#/$defs/CorrectionDirective','639ed6fdd805411bd143cc96679033148d8ba2216ff70196817d4b764f988e53');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.VersionRef','urn:enargeia:schema:F2:1.0.0#/$defs/VersionRef','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Unknown','urn:enargeia:schema:F2:1.0.0#/$defs/Unknown','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Counter','urn:enargeia:schema:F2:1.0.0#/$defs/Counter','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Clock','urn:enargeia:schema:F2:1.0.0#/$defs/Clock','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.PolicyBinding','urn:enargeia:schema:F2:1.0.0#/$defs/PolicyBinding','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Budget','urn:enargeia:schema:F2:1.0.0#/$defs/Budget','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.NativeCell','urn:enargeia:schema:F2:1.0.0#/$defs/NativeCell','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.Frame','urn:enargeia:schema:F2:1.0.0#/$defs/Frame','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcquisitionContract','urn:enargeia:schema:F2:1.0.0#/$defs/AcquisitionContract','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.PartitionPlan','urn:enargeia:schema:F2:1.0.0#/$defs/PartitionPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.RunPlan','urn:enargeia:schema:F2:1.0.0#/$defs/RunPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.FetchAttempt','urn:enargeia:schema:F2:1.0.0#/$defs/FetchAttempt','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.EvidenceObject','urn:enargeia:schema:F2:1.0.0#/$defs/EvidenceObject','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.NativeObservation','urn:enargeia:schema:F2:1.0.0#/$defs/NativeObservation','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.ParseResult','urn:enargeia:schema:F2:1.0.0#/$defs/ParseResult','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.CompletenessAssessment','urn:enargeia:schema:F2:1.0.0#/$defs/CompletenessAssessment','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcceptanceDecision','urn:enargeia:schema:F2:1.0.0#/$defs/AcceptanceDecision','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.AcceptedBatch','urn:enargeia:schema:F2:1.0.0#/$defs/AcceptedBatch','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.ReplayPlan','urn:enargeia:schema:F2:1.0.0#/$defs/ReplayPlan','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.CoverageRecord','urn:enargeia:schema:F2:1.0.0#/$defs/CoverageRecord','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.FetchManifest','urn:enargeia:schema:F2:1.0.0#/$defs/FetchManifest','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1KnownValue','urn:enargeia:schema:F2:1.0.0#/$defs/F1KnownValue','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1VersionRef','urn:enargeia:schema:F2:1.0.0#/$defs/F1VersionRef','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1UseScope','urn:enargeia:schema:F2:1.0.0#/$defs/F1UseScope','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.F1UseEvaluation','urn:enargeia:schema:F2:1.0.0#/$defs/F1UseEvaluation','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.DurationMeasurement','urn:enargeia:schema:F2:1.0.0#/$defs/DurationMeasurement','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F2.TemporalAvailability','urn:enargeia:schema:F2:1.0.0#/$defs/TemporalAvailability','03513f1d736f497cb908ef590b49d4c6b8222c2391808588018fbf436b143891');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.CommitPoint','urn:enargeia:schema:F3:1.0.0#/$defs/CommitPoint','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.KnowledgeInterval','urn:enargeia:schema:F3:1.0.0#/$defs/KnowledgeInterval','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TimeEndpoint','urn:enargeia:schema:F3:1.0.0#/$defs/TimeEndpoint','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalExtent','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalExtent','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.SubjectRef','urn:enargeia:schema:F3:1.0.0#/$defs/SubjectRef','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ScopedIdentifier','urn:enargeia:schema:F3:1.0.0#/$defs/ScopedIdentifier','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.NativeValue','urn:enargeia:schema:F3:1.0.0#/$defs/NativeValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalValue','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.CodeValue','urn:enargeia:schema:F3:1.0.0#/$defs/CodeValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QuantityValue','urn:enargeia:schema:F3:1.0.0#/$defs/QuantityValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.EntityLinkValue','urn:enargeia:schema:F3:1.0.0#/$defs/EntityLinkValue','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.SourceRecordHandle','urn:enargeia:schema:F3:1.0.0#/$defs/SourceRecordHandle','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.EntityAnchor','urn:enargeia:schema:F3:1.0.0#/$defs/EntityAnchor','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.AssertionVersion','urn:enargeia:schema:F3:1.0.0#/$defs/AssertionVersion','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ResolutionDecision','urn:enargeia:schema:F3:1.0.0#/$defs/ResolutionDecision','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PublicBindingVersion','urn:enargeia:schema:F3:1.0.0#/$defs/PublicBindingVersion','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TenantReference','urn:enargeia:schema:F3:1.0.0#/$defs/TenantReference','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PublicationRecord','urn:enargeia:schema:F3:1.0.0#/$defs/PublicationRecord','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ImpactBudget','urn:enargeia:schema:F3:1.0.0#/$defs/ImpactBudget','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.IdentityChangeSet','urn:enargeia:schema:F3:1.0.0#/$defs/IdentityChangeSet','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.TemporalQuery','urn:enargeia:schema:F3:1.0.0#/$defs/TemporalQuery','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QueryItem','urn:enargeia:schema:F3:1.0.0#/$defs/QueryItem','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.QueryResult','urn:enargeia:schema:F3:1.0.0#/$defs/QueryResult','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.ResourceTargetRef','urn:enargeia:schema:F3:1.0.0#/$defs/ResourceTargetRef','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F3.PolicyGateFailure','urn:enargeia:schema:F3:1.0.0#/$defs/PolicyGateFailure','b123350613603aaf1448d12b29106034088332c84baab9cbfc9717c5a109f43e');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MappingRule','urn:enargeia:schema:F4:1.0.0#/$defs/MappingRule','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MappingProfile','urn:enargeia:schema:F4:1.0.0#/$defs/MappingProfile','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ExecutionBudget','urn:enargeia:schema:F4:1.0.0#/$defs/ExecutionBudget','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ReviewBudget','urn:enargeia:schema:F4:1.0.0#/$defs/ReviewBudget','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NormalizationRequest','urn:enargeia:schema:F4:1.0.0#/$defs/NormalizationRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.AssertionProposal','urn:enargeia:schema:F4:1.0.0#/$defs/AssertionProposal','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NormalizationResult','urn:enargeia:schema:F4:1.0.0#/$defs/NormalizationResult','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.OperationFailure','urn:enargeia:schema:F4:1.0.0#/$defs/OperationFailure','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CandidateRequest','urn:enargeia:schema:F4:1.0.0#/$defs/CandidateRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.PairCandidate','urn:enargeia:schema:F4:1.0.0#/$defs/PairCandidate','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.BlockAccounting','urn:enargeia:schema:F4:1.0.0#/$defs/BlockAccounting','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CandidateSet','urn:enargeia:schema:F4:1.0.0#/$defs/CandidateSet','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ScoreEvidence','urn:enargeia:schema:F4:1.0.0#/$defs/ScoreEvidence','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.PairAssessment','urn:enargeia:schema:F4:1.0.0#/$defs/PairAssessment','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ConstraintCheck','urn:enargeia:schema:F4:1.0.0#/$defs/ConstraintCheck','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.ConstraintReport','urn:enargeia:schema:F4:1.0.0#/$defs/ConstraintReport','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.AdjudicationLabel','urn:enargeia:schema:F4:1.0.0#/$defs/AdjudicationLabel','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.EvaluationSpec','urn:enargeia:schema:F4:1.0.0#/$defs/EvaluationSpec','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.MetricReadout','urn:enargeia:schema:F4:1.0.0#/$defs/MetricReadout','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.EvaluationResult','urn:enargeia:schema:F4:1.0.0#/$defs/EvaluationResult','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.CalibrationArtifact','urn:enargeia:schema:F4:1.0.0#/$defs/CalibrationArtifact','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F4.NativeLookupRequest','urn:enargeia:schema:F4:1.0.0#/$defs/NativeLookupRequest','13a280fcab5fc3750503adcf3969638fe2ebe72d52928b89cb206f312e27bf17');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CauseDecision','urn:enargeia:schema:F5:1.0.0#/$defs/CauseDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventRule','urn:enargeia:schema:F5:1.0.0#/$defs/EventRule','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseContent','urn:enargeia:schema:F5:1.0.0#/$defs/CaseContent','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseProposal','urn:enargeia:schema:F5:1.0.0#/$defs/CaseProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.CaseVersion','urn:enargeia:schema:F5:1.0.0#/$defs/CaseVersion','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventContent','urn:enargeia:schema:F5:1.0.0#/$defs/EventContent','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventProposal','urn:enargeia:schema:F5:1.0.0#/$defs/EventProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventVersion','urn:enargeia:schema:F5:1.0.0#/$defs/EventVersion','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.MaterialityDecision','urn:enargeia:schema:F5:1.0.0#/$defs/MaterialityDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.TenantCasePreference','urn:enargeia:schema:F5:1.0.0#/$defs/TenantCasePreference','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EvaluationBudget','urn:enargeia:schema:F5:1.0.0#/$defs/EvaluationBudget','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventEvaluationRequest','urn:enargeia:schema:F5:1.0.0#/$defs/EventEvaluationRequest','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventEvaluationResult','urn:enargeia:schema:F5:1.0.0#/$defs/EventEvaluationResult','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.EventChangeSet','urn:enargeia:schema:F5:1.0.0#/$defs/EventChangeSet','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ChangeOperation','urn:enargeia:schema:F5:1.0.0#/$defs/ChangeOperation','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.DeliveryRecord','urn:enargeia:schema:F5:1.0.0#/$defs/DeliveryRecord','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ContractSelector','urn:enargeia:schema:F5:1.0.0#/$defs/ContractSelector','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.StagedIdentityOverlay','urn:enargeia:schema:F5:1.0.0#/$defs/StagedIdentityOverlay','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.OccurrenceIdentityDecision','urn:enargeia:schema:F5:1.0.0#/$defs/OccurrenceIdentityDecision','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F5.ReservedAnchorProposal','urn:enargeia:schema:F5:1.0.0#/$defs/ReservedAnchorProposal','bc05985ebf6bee26e5d406f43c6395b8a28b8be6d7b90e21bd34b033415166be');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LineageInput','urn:enargeia:schema:F6:1.0.0#/$defs/LineageInput','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LineageManifest','urn:enargeia:schema:F6:1.0.0#/$defs/LineageManifest','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.BarrierScope','urn:enargeia:schema:F6:1.0.0#/$defs/BarrierScope','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.ServingBarrier','urn:enargeia:schema:F6:1.0.0#/$defs/ServingBarrier','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.RetentionDisposition','urn:enargeia:schema:F6:1.0.0#/$defs/RetentionDisposition','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.LayerOutcome','urn:enargeia:schema:F6:1.0.0#/$defs/LayerOutcome','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.RecipientRepair','urn:enargeia:schema:F6:1.0.0#/$defs/RecipientRepair','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.PropagationBudget','urn:enargeia:schema:F6:1.0.0#/$defs/PropagationBudget','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('F6.PropagationRun','urn:enargeia:schema:F6:1.0.0#/$defs/PropagationRun','1b4de5a6c103386861f460199be8a91faab92e545f1e00531ffb026294df66a4');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Error','urn:enargeia:schema:G2:1.0.0#/$defs/Error','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Scope','urn:enargeia:schema:G2:1.0.0#/$defs/Scope','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Coverage','urn:enargeia:schema:G2:1.0.0#/$defs/Coverage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CoverageResponse','urn:enargeia:schema:G2:1.0.0#/$defs/CoverageResponse','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeReferenceInput','urn:enargeia:schema:G2:1.0.0#/$defs/NativeReferenceInput','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.BaselineRequest','urn:enargeia:schema:G2:1.0.0#/$defs/BaselineRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeField','urn:enargeia:schema:G2:1.0.0#/$defs/NativeField','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.AssertionView','urn:enargeia:schema:G2:1.0.0#/$defs/AssertionView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.EvidenceView','urn:enargeia:schema:G2:1.0.0#/$defs/EvidenceView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CaseView','urn:enargeia:schema:G2:1.0.0#/$defs/CaseView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.LookupItem','urn:enargeia:schema:G2:1.0.0#/$defs/LookupItem','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.BaselinePage','urn:enargeia:schema:G2:1.0.0#/$defs/BaselinePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.Change','urn:enargeia:schema:G2:1.0.0#/$defs/Change','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.PublicationGroup','urn:enargeia:schema:G2:1.0.0#/$defs/PublicationGroup','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ChangePage','urn:enargeia:schema:G2:1.0.0#/$defs/ChangePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TenantReferenceView','urn:enargeia:schema:G2:1.0.0#/$defs/TenantReferenceView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ReferencePage','urn:enargeia:schema:G2:1.0.0#/$defs/ReferencePage','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportRequest','urn:enargeia:schema:G2:1.0.0#/$defs/ExportRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportStatus','urn:enargeia:schema:G2:1.0.0#/$defs/ExportStatus','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageView','urn:enargeia:schema:G2:1.0.0#/$defs/UsageView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.SubscriptionView','urn:enargeia:schema:G2:1.0.0#/$defs/SubscriptionView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CancelRequest','urn:enargeia:schema:G2:1.0.0#/$defs/CancelRequest','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ServiceNotice','urn:enargeia:schema:G2:1.0.0#/$defs/ServiceNotice','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CursorState','urn:enargeia:schema:G2:1.0.0#/$defs/CursorState','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageReservation','urn:enargeia:schema:G2:1.0.0#/$defs/UsageReservation','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ProviderCommand','urn:enargeia:schema:G2:1.0.0#/$defs/ProviderCommand','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ProviderReceipt','urn:enargeia:schema:G2:1.0.0#/$defs/ProviderReceipt','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CommitReceipt','urn:enargeia:schema:G2:1.0.0#/$defs/CommitReceipt','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TransactionGuard','urn:enargeia:schema:G2:1.0.0#/$defs/TransactionGuard','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ClockView','urn:enargeia:schema:G2:1.0.0#/$defs/ClockView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeCellView','urn:enargeia:schema:G2:1.0.0#/$defs/NativeCellView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.AvailabilityView','urn:enargeia:schema:G2:1.0.0#/$defs/AvailabilityView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CountView','urn:enargeia:schema:G2:1.0.0#/$defs/CountView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.NativeIdentifier','urn:enargeia:schema:G2:1.0.0#/$defs/NativeIdentifier','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TemporalEndpointView','urn:enargeia:schema:G2:1.0.0#/$defs/TemporalEndpointView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.TemporalView','urn:enargeia:schema:G2:1.0.0#/$defs/TemporalView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.CommitView','urn:enargeia:schema:G2:1.0.0#/$defs/CommitView','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.ExportDocument','urn:enargeia:schema:G2:1.0.0#/$defs/ExportDocument','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.VisibilityBound','urn:enargeia:schema:G2:1.0.0#/$defs/VisibilityBound','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G2.UsageConsumer','urn:enargeia:schema:G2:1.0.0#/$defs/UsageConsumer','7e6f940adde551b60d2005d08d3367e39e27453cbd8fa9fb3d2d532ac3d1da38');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.Principal','urn:enargeia:schema:G3:1.0.0#/$defs/Principal','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.Membership','urn:enargeia:schema:G3:1.0.0#/$defs/Membership','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.CredentialMetadata','urn:enargeia:schema:J1Security:1.0.0#/$defs/CredentialMetadata','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.SecurityContext','urn:enargeia:schema:J1Security:1.0.0#/$defs/SecurityContext','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.RecoveryRequest','urn:enargeia:schema:G3:1.0.0#/$defs/RecoveryRequest','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.AccountAction','urn:enargeia:schema:G3:1.0.0#/$defs/AccountAction','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.PrivateDisposition','urn:enargeia:schema:G3:1.0.0#/$defs/PrivateDisposition','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.ReleaseCheck','urn:enargeia:schema:J1Security:1.0.0#/$defs/ReleaseCheck','0d29d7c641ea1c4775f803dd5208d8769d753eaff954a291462edfa1088fe756');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.ThreatCase','urn:enargeia:schema:G3:1.0.0#/$defs/ThreatCase','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.CorrectionAuthority','urn:enargeia:schema:G3:1.0.0#/$defs/CorrectionAuthority','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G3.NoticeReleaseCheck','urn:enargeia:schema:G3:1.0.0#/$defs/NoticeReleaseCheck','823f31b9b3066e75c12896ee1a673429d95b71f1e7972009be400e8f46fca5a2');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Dependency','urn:enargeia:schema:G4:1.0.0#/$defs/Dependency','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Limits','urn:enargeia:schema:G4:1.0.0#/$defs/Limits','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.JobSpec','urn:enargeia:schema:G4:1.0.0#/$defs/JobSpec','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Lease','urn:enargeia:schema:G4:1.0.0#/$defs/Lease','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.Attempt','urn:enargeia:schema:G4:1.0.0#/$defs/Attempt','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.BudgetLedger','urn:enargeia:schema:G4:1.0.0#/$defs/BudgetLedger','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.AgentTask','urn:enargeia:schema:G4:1.0.0#/$defs/AgentTask','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.AgentResult','urn:enargeia:schema:G4:1.0.0#/$defs/AgentResult','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.RepairProposal','urn:enargeia:schema:G4:1.0.0#/$defs/RepairProposal','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.ReleaseDecision','urn:enargeia:schema:G4:1.0.0#/$defs/ReleaseDecision','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.ApprovalEvidence','urn:enargeia:schema:G4:1.0.0#/$defs/ApprovalEvidence','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.CancellationScope','urn:enargeia:schema:G4:1.0.0#/$defs/CancellationScope','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.LeaseScope','urn:enargeia:schema:G4:1.0.0#/$defs/LeaseScope','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G4.StagingAttempt','urn:enargeia:schema:G4:1.0.0#/$defs/StagingAttempt','40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.WitnessEnvelope','urn:enargeia:schema:G5:1.0.0#/$defs/WitnessEnvelope','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.FreshWitnessRead','urn:enargeia:schema:G5:1.0.0#/$defs/FreshWitnessRead','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.ControlMutation','urn:enargeia:schema:G5:1.0.0#/$defs/ControlMutation','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.EffectWitness','urn:enargeia:schema:G5:1.0.0#/$defs/EffectWitness','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.RestoreManifest','urn:enargeia:schema:G5:1.0.0#/$defs/RestoreManifest','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.RestoreReadiness','urn:enargeia:schema:G5:1.0.0#/$defs/RestoreReadiness','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.MigrationPlan','urn:enargeia:schema:G5:1.0.0#/$defs/MigrationPlan','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.MetricObservation','urn:enargeia:schema:G5:1.0.0#/$defs/MetricObservation','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G5.IntentFrontierEvidence','urn:enargeia:schema:G5:1.0.0#/$defs/IntentFrontierEvidence','14bbe7014e46f3fd9c27039db260f026778e40591d63311859dbfe4b14b6080e');
INSERT INTO j1_contract.schema_catalog VALUES ('G7.ReleaseCandidate','urn:enargeia:schema:G7:1.0.0','ddba02069124aff5c3f65b76540981a0f396359a6c664588bd604b38c5cee999');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.Offer','urn:enargeia:schema:J1:1.0.0#/$defs/Offer','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PurchaseRequest','urn:enargeia:schema:J1:1.0.0#/$defs/PurchaseRequest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PurchaseView','urn:enargeia:schema:J1:1.0.0#/$defs/PurchaseView','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PreferenceRequest','urn:enargeia:schema:J1:1.0.0#/$defs/PreferenceRequest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PreferenceView','urn:enargeia:schema:J1:1.0.0#/$defs/PreferenceView','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderRealm','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderRealm','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderCommandBinding','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderCommandBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderReceiptBinding','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderReceiptBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.InvoiceSnapshot','urn:enargeia:schema:J1:1.0.0#/$defs/InvoiceSnapshot','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.RefundAuthority','urn:enargeia:schema:J1:1.0.0#/$defs/RefundAuthority','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.NoticeBinding','urn:enargeia:schema:J1:1.0.0#/$defs/NoticeBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WorkItem','urn:enargeia:schema:J1:1.0.0#/$defs/WorkItem','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.DecisionPreview','urn:enargeia:schema:J1:1.0.0#/$defs/DecisionPreview','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EconomicInput','urn:enargeia:schema:J1:1.0.0#/$defs/EconomicInput','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.CashEntry','urn:enargeia:schema:J1:1.0.0#/$defs/CashEntry','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WorkEntry','urn:enargeia:schema:J1:1.0.0#/$defs/WorkEntry','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.WaitOutcome','urn:enargeia:schema:J1:1.0.0#/$defs/WaitOutcome','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.MetricWindow','urn:enargeia:schema:J1:1.0.0#/$defs/MetricWindow','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationCharter','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationCharter','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationUnit','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationUnit','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationLabel','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationLabel','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.LockedReadout','urn:enargeia:schema:J1:1.0.0#/$defs/LockedReadout','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.RelianceDecision','urn:enargeia:schema:J1:1.0.0#/$defs/RelianceDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.PublicationAuthorization','urn:enargeia:schema:J1:1.0.0#/$defs/PublicationAuthorization','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
ALTER TABLE j1_contract.document ADD FOREIGN KEY(record_type,schema_uri) REFERENCES j1_contract.schema_catalog(record_type,schema_uri);
ALTER TABLE j1_contract.document ENABLE ROW LEVEL SECURITY;
ALTER TABLE j1_contract.document FORCE ROW LEVEL SECURITY;
CREATE POLICY document_tenant_isolation ON j1_contract.document USING (tenant_id=nullif(current_setting('app.tenant_id',true),'')) WITH CHECK (tenant_id=nullif(current_setting('app.tenant_id',true),''));
CREATE FUNCTION j1_contract.check_document_authority_refs() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE u g2_contract.validated_record%ROWTYPE; r g2_contract.validated_record%ROWTYPE;
BEGIN
 SELECT * INTO u FROM g2_contract.validated_record WHERE storage_id=NEW.policy_binding_id;
 SELECT * INTO r FROM g2_contract.validated_record WHERE storage_id=NEW.retention_disposition_id;
 IF (u.record_type='F1.UseEvaluation' AND r.record_type='F6.RetentionDisposition') IS NOT TRUE
 THEN RAISE EXCEPTION 'document needs actual typed use evaluation and retention disposition'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER document_authority_refs BEFORE INSERT ON j1_contract.document FOR EACH ROW EXECUTE FUNCTION j1_contract.check_document_authority_refs();
-- policy_binding_id above names an actual F1.UseEvaluation storage row; no new
-- independently grantable PolicyBinding object or rights boolean is created.
ALTER TABLE g2_contract.validated_record ADD UNIQUE(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN resource_storage_id_type text NOT NULL DEFAULT 'F1.SourceResource' CHECK(resource_storage_id_type='F1.SourceResource');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(resource_storage_id,resource_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN observation_storage_id_type text NOT NULL DEFAULT 'F2.NativeObservation' CHECK(observation_storage_id_type='F2.NativeObservation');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(observation_storage_id,observation_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN accepted_batch_storage_id_type text NOT NULL DEFAULT 'F2.AcceptedBatch' CHECK(accepted_batch_storage_id_type='F2.AcceptedBatch');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(accepted_batch_storage_id,accepted_batch_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN coverage_storage_id_type text NOT NULL DEFAULT 'F2.CoverageRecord' CHECK(coverage_storage_id_type='F2.CoverageRecord');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(coverage_storage_id,coverage_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN native_handle_storage_id_type text NOT NULL DEFAULT 'F3.SourceRecordHandle' CHECK(native_handle_storage_id_type='F3.SourceRecordHandle');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(native_handle_storage_id,native_handle_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN resolution_storage_id_type text NOT NULL DEFAULT 'F3.ResolutionDecision' CHECK(resolution_storage_id_type='F3.ResolutionDecision');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(resolution_storage_id,resolution_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN case_storage_id_type text NOT NULL DEFAULT 'F5.CaseVersion' CHECK(case_storage_id_type='F5.CaseVersion');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(case_storage_id,case_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN event_storage_id_type text NOT NULL DEFAULT 'F5.EventVersion' CHECK(event_storage_id_type='F5.EventVersion');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(event_storage_id,event_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN reference_storage_id_type text NOT NULL DEFAULT 'F3.TenantReference' CHECK(reference_storage_id_type='F3.TenantReference');
ALTER TABLE j1_contract.evaluation_unit ADD FOREIGN KEY(reference_storage_id,reference_storage_id_type) REFERENCES g2_contract.validated_record(storage_id,record_type);
CREATE TRIGGER immutable_evaluation_charter BEFORE UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_frame BEFORE UPDATE ON j1_contract.evaluation_frame FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_unit BEFORE UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_evaluation_label BEFORE UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_release_candidate BEFORE UPDATE ON j1_contract.release_candidate FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_publication_authorization BEFORE UPDATE ON j1_contract.publication_authorization FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_economic_input BEFORE UPDATE ON j1_contract.economic_input FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

INSERT INTO j1_contract.schema_catalog VALUES ('J1.MailboxVerification','urn:enargeia:schema:J1:1.0.0#/$defs/MailboxVerification','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.check_publication_member() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p g2_contract.publication%ROWTYPE; v g2_contract.serving_projection%ROWTYPE; b g2_contract.validated_record%ROWTYPE; c g2_contract.validated_record%ROWTYPE; found_case boolean;
BEGIN
 SELECT * INTO p FROM g2_contract.publication WHERE publication_id=NEW.publication_id AND version=NEW.publication_version;
 SELECT * INTO v FROM g2_contract.serving_projection WHERE projection_id=NEW.projection_id;
 SELECT * INTO b FROM g2_contract.validated_record WHERE storage_id=NEW.binding_storage_id;
 SELECT * INTO c FROM g2_contract.validated_record WHERE storage_id=NEW.case_storage_id;
 IF (p.projection_storage_id=NEW.projection_id AND p.scope_id=v.scope_id AND v.payload_sha256=NEW.manifest_digest
 AND b.record_type='F3.PublicBindingVersion' AND b.body->>'entity_type'='CommercialCase' AND b.body->>'public_id'=NEW.case_public_id
 AND b.body->>'version'=NEW.binding_version AND (b.body->'target_ids') ? NEW.case_id
 AND c.record_type='F5.CaseVersion' AND c.body#>>'{ref,id}'=NEW.case_id AND c.body#>>'{ref,version}'=NEW.case_version) IS NOT TRUE
 THEN RAISE EXCEPTION 'unrelated publication evidence'; END IF;
 SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(CASE WHEN v.schema_name='PublicationGroup' THEN v.payload->'operations' WHEN v.schema_name='CaseView' THEN jsonb_build_array(jsonb_build_object('case',v.payload)) ELSE '[]'::jsonb END) AS x(op)
 WHERE op#>>'{case,public_id}'=NEW.case_public_id AND op#>>'{case,binding_version}'=NEW.binding_version
 AND op#>>'{case,case_ref,id}'=NEW.case_id AND op#>>'{case,case_ref,version}'=NEW.case_version
 AND op#>>'{case,publication_ref,id}'=NEW.publication_id AND op#>>'{case,publication_ref,version}'=NEW.publication_version) INTO found_case;
 IF found_case IS NOT TRUE THEN RAISE EXCEPTION 'case absent from exact publication projection'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER publication_member_guard BEFORE INSERT OR UPDATE ON j1_contract.publication_case_member FOR EACH ROW EXECUTE FUNCTION j1_contract.check_publication_member();
CREATE FUNCTION j1_contract.check_principal_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE; m j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO d FROM j1_contract.document WHERE document_id=NEW.document_id;
 IF (d.record_type='G3.Principal' AND d.body->>'principal_id'=NEW.principal_id AND (d.body->>'security_generation')::bigint=NEW.generation AND d.body->>'state'=NEW.state) IS NOT TRUE
 THEN RAISE EXCEPTION 'principal evidence mismatch'; END IF;
 IF NEW.state='active' THEN
  SELECT * INTO m FROM j1_contract.document WHERE document_id=NEW.verified_mailbox_evidence_id;
  IF (m.record_type='J1.MailboxVerification' AND m.body->>'principal_id'=NEW.principal_id AND m.body->>'mailbox_ref'=d.body->>'verified_email_ref' AND m.body->>'method'='single_use_mailbox_challenge') IS NOT TRUE
  THEN RAISE EXCEPTION 'mailbox proof belongs to another principal or mailbox'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER principal_evidence_guard BEFORE INSERT OR UPDATE ON j1_contract.principal FOR EACH ROW EXECUTE FUNCTION j1_contract.check_principal_evidence();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.Assent','urn:enargeia:schema:J1:1.0.0#/$defs/Assent','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.AdoptionDecision','urn:enargeia:schema:J1:1.0.0#/$defs/AdoptionDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ProviderAdmission','urn:enargeia:schema:J1:1.0.0#/$defs/ProviderAdmission','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationFrame','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationFrame','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.LabelManifest','urn:enargeia:schema:J1:1.0.0#/$defs/LabelManifest','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ThresholdPolicy','urn:enargeia:schema:J1:1.0.0#/$defs/ThresholdPolicy','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.IndependentBudget','urn:enargeia:schema:J1:1.0.0#/$defs/IndependentBudget','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.HumanEvidence','urn:enargeia:schema:J1:1.0.0#/$defs/HumanEvidence','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.UploadReceipt','urn:enargeia:schema:J1:1.0.0#/$defs/UploadReceipt','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.BudgetDecision','urn:enargeia:schema:J1:1.0.0#/$defs/BudgetDecision','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.typed_document_reference() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE ref_id text; record_name text;
BEGIN
 ref_id=to_jsonb(NEW)->>TG_ARGV[0];
 IF ref_id IS NULL THEN RETURN NEW; END IF;
 SELECT record_type INTO record_name FROM j1_contract.document WHERE document_id=ref_id;
 IF record_name IS DISTINCT FROM TG_ARGV[1] THEN RAISE EXCEPTION 'wrong document type for %.%',TG_TABLE_NAME,TG_ARGV[0]; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER type_membership_document_id BEFORE INSERT OR UPDATE ON j1_contract.membership FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','G3.Membership');
CREATE TRIGGER type_credential_metadata_id BEFORE INSERT OR UPDATE ON j1_contract.credential FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('metadata_id','G3.CredentialMetadata');
CREATE TRIGGER type_job_job_document_id BEFORE INSERT OR UPDATE ON j1_contract.job FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('job_document_id','G4.JobSpec');
CREATE TRIGGER type_cancellation_scope_authority_id BEFORE INSERT OR UPDATE ON j1_contract.cancellation_scope FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authority_id','G4.CancellationScope');
CREATE TRIGGER type_root_budget_approved_limits_id BEFORE INSERT OR UPDATE ON j1_contract.root_budget FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('approved_limits_id','G4.Limits');
CREATE TRIGGER type_staging_attempt_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.staging_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','G4.StagingAttempt');
CREATE TRIGGER type_control_intent_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.control_intent FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','G5.ControlMutation');
CREATE TRIGGER type_recovery_floor_witness_id BEFORE INSERT OR UPDATE ON j1_contract.recovery_floor FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('witness_id','G5.WitnessEnvelope');
CREATE TRIGGER type_effect_witness_binding_witness_id BEFORE INSERT OR UPDATE ON j1_contract.effect_witness_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('witness_id','G5.EffectWitness');
CREATE TRIGGER type_offer_document_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.Offer');
CREATE TRIGGER type_offer_public_preview_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('public_preview_id','G7.ReleaseCandidate');
CREATE TRIGGER type_offer_adoption_id BEFORE INSERT OR UPDATE ON j1_contract.offer FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('adoption_id','J1.AdoptionDecision');
CREATE TRIGGER type_assent_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.assent FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.Assent');
CREATE TRIGGER type_provider_realm_admission_id BEFORE INSERT OR UPDATE ON j1_contract.provider_realm FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('admission_id','J1.ProviderAdmission');
CREATE TRIGGER type_invoice_reconciliation_id BEFORE INSERT OR UPDATE ON j1_contract.invoice FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('reconciliation_id','J1.InvoiceSnapshot');
CREATE TRIGGER type_refund_authority_decision_id BEFORE INSERT OR UPDATE ON j1_contract.refund_authority FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('decision_id','J1.RefundAuthority');
CREATE TRIGGER type_work_activity_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.work_activity FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.WorkEntry');
CREATE TRIGGER type_evaluation_charter_charter_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('charter_id','J1.EvaluationCharter');
CREATE TRIGGER type_evaluation_charter_authorization_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authorization_id','J1.AdoptionDecision');
CREATE TRIGGER type_evaluation_charter_threshold_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_charter FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('threshold_id','J1.ThresholdPolicy');
CREATE TRIGGER type_evaluation_frame_frame_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_frame FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('frame_id','J1.EvaluationFrame');
CREATE TRIGGER type_evaluation_unit_document_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EvaluationUnit');
CREATE TRIGGER type_evaluation_unit_independent_budget_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('independent_budget_id','J1.IndependentBudget');
CREATE TRIGGER type_evaluation_label_label_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('label_id','J1.EvaluationLabel');
CREATE TRIGGER type_evaluation_label_human_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_label FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('human_evidence_id','J1.HumanEvidence');
CREATE TRIGGER type_evaluation_readout_readout_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('readout_id','J1.LockedReadout');
CREATE TRIGGER type_evaluation_readout_label_manifest_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('label_manifest_id','J1.LabelManifest');
CREATE TRIGGER type_evaluation_readout_policy_id BEFORE INSERT OR UPDATE ON j1_contract.evaluation_readout FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('policy_id','J1.ThresholdPolicy');
CREATE TRIGGER type_reliance_decision_decision_id BEFORE INSERT OR UPDATE ON j1_contract.reliance_decision FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('decision_id','J1.RelianceDecision');
CREATE TRIGGER type_work_item_work_item_id BEFORE INSERT OR UPDATE ON j1_contract.work_item FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('current_document_id','J1.WorkItem');
CREATE TRIGGER type_economic_input_document_id BEFORE INSERT OR UPDATE ON j1_contract.economic_input FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EconomicInput');
CREATE TRIGGER type_cash_entry_entry_id BEFORE INSERT OR UPDATE ON j1_contract.cash_entry FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('entry_id','J1.CashEntry');
CREATE TRIGGER type_metric_window_document_id BEFORE INSERT OR UPDATE ON j1_contract.metric_window FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.MetricWindow');
CREATE TRIGGER type_budget_decision_document_id BEFORE INSERT OR UPDATE ON j1_contract.budget_decision FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.BudgetDecision');
CREATE TRIGGER type_release_candidate_candidate_id BEFORE INSERT OR UPDATE ON j1_contract.release_candidate FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('candidate_id','G7.ReleaseCandidate');
CREATE TRIGGER type_publication_authorization_authorization_id BEFORE INSERT OR UPDATE ON j1_contract.publication_authorization FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('authorization_id','J1.PublicationAuthorization');
CREATE TRIGGER type_public_upload_attempt_receipt_id BEFORE INSERT OR UPDATE ON j1_contract.public_upload_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('receipt_id','J1.UploadReceipt');
CREATE TRIGGER type_notice_binding_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.notice_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.NoticeBinding');
CREATE TRIGGER type_provider_command_binding_evidence_id BEFORE INSERT OR UPDATE ON j1_contract.provider_command_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.ProviderCommandBinding');
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

-- J1-R1/R2/R3/R4 grouped successor deltas; proposed empty-schema design only.
ALTER TABLE g2_contract.semantic_head ADD CHECK(record_type<>'F5.TenantCasePreference');
-- The tenant-qualified preference_tuple is the sole preference head authority.
ALTER TABLE g2_contract.validated_record ADD UNIQUE(storage_id,tenant_id,record_type,object_id,version_key);
ALTER TABLE j1_contract.preference_tuple ADD COLUMN head_record_type text NOT NULL DEFAULT 'F5.TenantCasePreference' CHECK(head_record_type='F5.TenantCasePreference');
ALTER TABLE j1_contract.preference_tuple ADD FOREIGN KEY(head_storage_id,tenant_id,head_record_type,preference_id,head_version) REFERENCES g2_contract.validated_record(storage_id,tenant_id,record_type,object_id,version_key);
ALTER TABLE g2_contract.provider_command ADD UNIQUE(refund_decision_id);
-- An authorized amount is consumed by one immutable command, even after it settles.
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN analytic_role text NOT NULL CHECK(analytic_role IN ('development_training','calibration_development_validation','untouched_representative_test','purposive_challenge'));
ALTER TABLE j1_contract.evaluation_unit ADD COLUMN study_timing text NOT NULL CHECK(study_timing IN ('retrospective','prospective'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN truth_verdict text NOT NULL CHECK(truth_verdict IN ('supported','contradicted','uncertain','undecidable','unavailable','not_applicable'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN materiality_score text NOT NULL CHECK(materiality_score IN ('supported_no_material_error','material_error','minor_error_only','unresolved','not_applicable'));
ALTER TABLE j1_contract.evaluation_label ADD COLUMN uncertainty_reason text;
ALTER TABLE j1_contract.evaluation_label ADD CHECK(truth_verdict NOT IN ('uncertain','undecidable','unavailable') OR (materiality_score='unresolved' AND uncertainty_reason IS NOT NULL AND length(uncertainty_reason)>0));
CREATE TABLE j1_contract.reconciliation_unit (
 unit_id g2_contract.nonempty PRIMARY KEY,
 realm_id g2_contract.nonempty NOT NULL,
 subscription_id g2_contract.nonempty NOT NULL,
 tenant_id g2_contract.nonempty NOT NULL,
 current_generation bigint NOT NULL CHECK(current_generation>=0),
 current_token text, incarnation g2_contract.nonempty NOT NULL,
 state text NOT NULL CHECK(state IN ('idle','issued','unknown','inconsistent','applied')),
 UNIQUE(realm_id,subscription_id), UNIQUE(unit_id,realm_id,subscription_id,tenant_id),
 FOREIGN KEY(subscription_id,tenant_id,realm_id) REFERENCES g2_contract.subscription(subscription_id,tenant_id,realm_id),
 CHECK((current_generation=0)=(current_token IS NULL))
);
CREATE TABLE j1_contract.reconciliation_attempt (
 unit_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.reconciliation_unit,
 generation bigint NOT NULL CHECK(generation>0), request_token g2_contract.nonempty NOT NULL UNIQUE,
 incarnation g2_contract.nonempty NOT NULL,
 root_ledger_id g2_contract.nonempty NOT NULL,
 executor_job_id g2_contract.nonempty NOT NULL,
 lease_fence bigint NOT NULL CHECK(lease_fence>0),
 issued_at timestamptz NOT NULL, deadline timestamptz NOT NULL CHECK(deadline>issued_at),
 request_manifest_digest g2_contract.sha256 NOT NULL,
 state text NOT NULL CHECK(state IN ('issued','unknown','inconsistent','applied','superseded')),
 observation_digest text CHECK(observation_digest IS NULL OR observation_digest ~ '^[a-f0-9]{64}$'),
 observed_start timestamptz, observed_end timestamptz,
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(unit_id,generation), UNIQUE(unit_id,generation,request_token),
 FOREIGN KEY(executor_job_id,root_ledger_id) REFERENCES j1_contract.job(job_id,root_ledger_id),
 CHECK((observed_start IS NULL)=(observed_end IS NULL)),
 CHECK(observed_end IS NULL OR (observed_end>=observed_start AND observed_start>=issued_at AND observed_end<=deadline)),
 CHECK(state<>'applied' OR (observation_digest IS NOT NULL AND observed_end IS NOT NULL))
);
ALTER TABLE j1_contract.reconciliation_unit ADD FOREIGN KEY(unit_id,current_generation,current_token) REFERENCES j1_contract.reconciliation_attempt(unit_id,generation,request_token) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_unit_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_generation bigint;
ALTER TABLE j1_contract.invoice ADD COLUMN reconciliation_token text;
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(reconciliation_unit_id,realm_id,subscription_id,tenant_id) REFERENCES j1_contract.reconciliation_unit(unit_id,realm_id,subscription_id,tenant_id);
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(reconciliation_unit_id,reconciliation_generation,reconciliation_token) REFERENCES j1_contract.reconciliation_attempt(unit_id,generation,request_token) MATCH FULL;
CREATE TRIGGER reconciliation_evidence_type BEFORE INSERT OR UPDATE ON j1_contract.reconciliation_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.ReconciliationAttempt');
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
CREATE TABLE j1_contract.work_effect (
 work_item_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.work_item,
 effect_origin_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.origin_reference,
 PRIMARY KEY(work_item_id,effect_origin_id)
);
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
ALTER TABLE j1_contract.work_activity ADD FOREIGN KEY(work_item_id) REFERENCES j1_contract.work_item;
CREATE FUNCTION j1_contract.work_head_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d j1_contract.document%ROWTYPE;
BEGIN
 SELECT * INTO d FROM j1_contract.document WHERE document_id=NEW.current_document_id;
 IF (d.record_type='J1.WorkItem' AND d.body->>'work_id'=NEW.work_item_id AND (d.body->>'observation_revision')::bigint=NEW.observation_revision AND (d.body->>'first_detected_at')::timestamptz=NEW.first_detected_at) IS NOT TRUE THEN RAISE EXCEPTION 'work projection identity mismatch'; END IF;
 IF TG_OP='UPDATE' AND (ROW(NEW.work_item_id,NEW.trigger_origin_id,NEW.manual_duty_id,NEW.action,NEW.first_detected_at) IS DISTINCT FROM ROW(OLD.work_item_id,OLD.trigger_origin_id,OLD.manual_duty_id,OLD.action,OLD.first_detected_at) OR NEW.observation_revision<=OLD.observation_revision) THEN RAISE EXCEPTION 'work origin/first age immutable; append newer work observation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER work_head_identity BEFORE INSERT OR UPDATE ON j1_contract.work_item FOR EACH ROW EXECUTE FUNCTION j1_contract.work_head_guard();
CREATE FUNCTION j1_contract.reconciliation_generation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.current_generation<OLD.current_generation OR NEW.current_generation>OLD.current_generation+1 THEN RAISE EXCEPTION 'invalid reconciliation generation'; END IF;
 IF NEW.current_generation=OLD.current_generation AND ROW(NEW.current_token,NEW.incarnation) IS DISTINCT FROM ROW(OLD.current_token,OLD.incarnation) THEN RAISE EXCEPTION 'changed current request identity'; END IF;
 IF NEW.current_generation>OLD.current_generation AND (NEW.current_token IS NOT DISTINCT FROM OLD.current_token OR NEW.state<>'issued') THEN RAISE EXCEPTION 'new generation requires fresh token and issued state'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_generation BEFORE UPDATE ON j1_contract.reconciliation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.reconciliation_generation_guard();
CREATE FUNCTION j1_contract.invoice_reconciliation_fence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE u j1_contract.reconciliation_unit%ROWTYPE; a j1_contract.reconciliation_attempt%ROWTYPE;
BEGIN
 IF NEW.balance_state<>'known' THEN RETURN NEW; END IF;
 SELECT * INTO u FROM j1_contract.reconciliation_unit WHERE unit_id=NEW.reconciliation_unit_id FOR UPDATE;
 SELECT * INTO a FROM j1_contract.reconciliation_attempt WHERE unit_id=NEW.reconciliation_unit_id AND generation=NEW.reconciliation_generation;
 IF (u.current_generation=NEW.reconciliation_generation AND u.current_token=NEW.reconciliation_token AND a.request_token=u.current_token AND a.incarnation=u.incarnation AND u.state IN ('issued','unknown','applied') AND a.state IN ('issued','unknown','applied') AND clock_timestamp()<=a.deadline) IS NOT TRUE THEN RAISE EXCEPTION 'stale or expired invoice reconciliation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER invoice_generation_fence BEFORE INSERT OR UPDATE ON j1_contract.invoice FOR EACH ROW EXECUTE FUNCTION j1_contract.invoice_reconciliation_fence();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
CREATE FUNCTION j1_contract.preference_tuple_scope_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM j1_contract.reference_case WHERE tenant_id=NEW.tenant_id AND reference_id=NEW.reference_id AND case_public_id=NEW.case_public_id AND scope_id=NEW.scope_id) THEN RAISE EXCEPTION 'private tuple scope differs from actual reference relation'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER preference_scope BEFORE INSERT OR UPDATE ON j1_contract.preference_tuple FOR EACH ROW EXECUTE FUNCTION j1_contract.preference_tuple_scope_guard();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.ReconciliationAttempt','urn:enargeia:schema:J1:1.0.0#/$defs/ReconciliationAttempt','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE TABLE j1_contract.evaluation_opportunity (
 charter_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 document_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 disposition text NOT NULL CHECK(disposition IN ('released','safe_abstention','failed_no_output')),
 usefulness text NOT NULL CHECK(usefulness IN ('useful','not_useful','unresolved')),
 output_origin_id text REFERENCES j1_contract.origin_reference,
 unresolved_reference_reason text,
 PRIMARY KEY(charter_id,unit_id),
 FOREIGN KEY(charter_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,unit_id),
 CHECK(output_origin_id IS NOT NULL OR (unresolved_reference_reason IS NOT NULL AND length(unresolved_reference_reason)>0))
);
CREATE TABLE j1_contract.evaluation_label_prior (
 label_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_label,
 prior_label_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_label,
 PRIMARY KEY(label_id,prior_label_id), CHECK(label_id<>prior_label_id)
);
ALTER TABLE j1_contract.evaluation_label ADD UNIQUE(label_id,charter_id,unit_id,dimension);
CREATE TABLE j1_contract.label_manifest (
 manifest_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 digest g2_contract.sha256 NOT NULL,
 frozen_at timestamptz NOT NULL,
 UNIQUE(manifest_id,charter_id,frame_id),
 FOREIGN KEY(frame_id,charter_id) REFERENCES j1_contract.evaluation_frame(frame_id,charter_id)
);
CREATE TABLE j1_contract.label_manifest_member (
 manifest_id g2_contract.nonempty NOT NULL,
 charter_id g2_contract.nonempty NOT NULL,
 frame_id g2_contract.nonempty NOT NULL,
 unit_id g2_contract.nonempty NOT NULL,
 dimension g2_contract.nonempty NOT NULL,
 label_id g2_contract.nonempty NOT NULL,
 PRIMARY KEY(manifest_id,unit_id,dimension),
 FOREIGN KEY(manifest_id,charter_id,frame_id) REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id),
 FOREIGN KEY(charter_id,frame_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,frame_id,unit_id),
 FOREIGN KEY(label_id,charter_id,unit_id,dimension) REFERENCES j1_contract.evaluation_label(label_id,charter_id,unit_id,dimension)
);
ALTER TABLE j1_contract.evaluation_readout ADD FOREIGN KEY(label_manifest_id,charter_id,frame_id) REFERENCES j1_contract.label_manifest(manifest_id,charter_id,frame_id);
CREATE TRIGGER opportunity_type BEFORE INSERT OR UPDATE ON j1_contract.evaluation_opportunity FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('document_id','J1.EvaluationOpportunity');
CREATE TRIGGER label_manifest_type BEFORE INSERT OR UPDATE ON j1_contract.label_manifest FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('manifest_id','J1.LabelManifest');
CREATE TRIGGER immutable_opportunity BEFORE UPDATE ON j1_contract.evaluation_opportunity FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_label_manifest BEFORE UPDATE ON j1_contract.label_manifest FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
CREATE TRIGGER immutable_label_manifest_member BEFORE UPDATE ON j1_contract.label_manifest_member FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
CREATE TABLE j1_contract.evaluation_followup (
 followup_id g2_contract.nonempty PRIMARY KEY REFERENCES j1_contract.document,
 charter_id g2_contract.nonempty NOT NULL, unit_id g2_contract.nonempty NOT NULL,
 revision bigint NOT NULL CHECK(revision>=0),
 prior_followup_id text REFERENCES j1_contract.evaluation_followup,
 state text NOT NULL CHECK(state IN ('not_started','ongoing','complete','right_censored','interval_observed','left_truncated','lost_to_follow_up','competing_outcome','unavailable')),
 observed_at timestamptz NOT NULL, evidence_cutoff timestamptz NOT NULL,
 UNIQUE(charter_id,unit_id,revision),
 FOREIGN KEY(charter_id,unit_id) REFERENCES j1_contract.evaluation_unit(charter_id,unit_id)
);
CREATE TABLE j1_contract.readout_followup (
 readout_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_readout,
 followup_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.evaluation_followup,
 PRIMARY KEY(readout_id,followup_id)
);
CREATE TRIGGER followup_type BEFORE INSERT OR UPDATE ON j1_contract.evaluation_followup FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('followup_id','J1.EvaluationFollowup');
CREATE TRIGGER immutable_followup BEFORE UPDATE ON j1_contract.evaluation_followup FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationOpportunity','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationOpportunity','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
INSERT INTO j1_contract.schema_catalog VALUES ('J1.EvaluationFollowup','urn:enargeia:schema:J1:1.0.0#/$defs/EvaluationFollowup','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.reconciliation_attempt_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF ROW(NEW.unit_id,NEW.generation,NEW.request_token,NEW.incarnation,NEW.root_ledger_id,NEW.executor_job_id,NEW.lease_fence,NEW.issued_at,NEW.deadline,NEW.request_manifest_digest) IS DISTINCT FROM ROW(OLD.unit_id,OLD.generation,OLD.request_token,OLD.incarnation,OLD.root_ledger_id,OLD.executor_job_id,OLD.lease_fence,OLD.issued_at,OLD.deadline,OLD.request_manifest_digest) THEN RAISE EXCEPTION 'issued reconciliation identity immutable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_attempt_identity BEFORE UPDATE ON j1_contract.reconciliation_attempt FOR EACH ROW EXECUTE FUNCTION j1_contract.reconciliation_attempt_identity();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;

-- R4 final availability/paid-evidence follow-through. Apply this entire proposed
-- successor; the original check_refund_capacity above is replaced below.
ALTER TABLE j1_contract.offer ADD UNIQUE(offer_id,version,amount_minor,currency,period);
CREATE TABLE j1_contract.offer_price_binding (
 realm_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.provider_realm,
 offer_id g2_contract.nonempty NOT NULL, offer_version g2_contract.nonempty NOT NULL,
 provider_price_id g2_contract.nonempty NOT NULL,
 amount_minor bigint NOT NULL CHECK(amount_minor>0), currency text NOT NULL,
 billing_interval text NOT NULL CHECK(billing_interval IN ('month','year')),
 evidence_id g2_contract.nonempty NOT NULL REFERENCES j1_contract.document,
 PRIMARY KEY(realm_id,offer_id,offer_version),
 UNIQUE(realm_id,offer_id,offer_version,provider_price_id),
 FOREIGN KEY(offer_id,offer_version,amount_minor,currency,billing_interval) REFERENCES j1_contract.offer(offer_id,version,amount_minor,currency,period)
);
CREATE TRIGGER offer_price_type BEFORE INSERT OR UPDATE ON j1_contract.offer_price_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.typed_document_reference('evidence_id','J1.OfferPriceBinding');
CREATE TRIGGER immutable_offer_price BEFORE UPDATE ON j1_contract.offer_price_binding FOR EACH ROW EXECUTE FUNCTION j1_contract.deny_evidence_update();
ALTER TABLE j1_contract.invoice ADD COLUMN offer_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN offer_version text;
ALTER TABLE j1_contract.invoice ADD COLUMN provider_price_id text;
ALTER TABLE j1_contract.invoice ADD COLUMN invoice_status text CHECK(invoice_status IN ('draft','open','paid','uncollectible','void'));
ALTER TABLE j1_contract.invoice ADD COLUMN payment_status text CHECK(payment_status IN ('pending','succeeded','failed','unknown'));
ALTER TABLE j1_contract.invoice ADD COLUMN amount_due_minor bigint CHECK(amount_due_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN amount_paid_minor bigint CHECK(amount_paid_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN amount_remaining_minor bigint CHECK(amount_remaining_minor>=0);
ALTER TABLE j1_contract.invoice ADD COLUMN line_quantity bigint CHECK(line_quantity>0);
ALTER TABLE j1_contract.invoice ADD COLUMN period_start timestamptz;
ALTER TABLE j1_contract.invoice ADD COLUMN period_end timestamptz;
ALTER TABLE j1_contract.invoice ADD COLUMN billing_interval text CHECK(billing_interval IN ('month','year'));
ALTER TABLE j1_contract.invoice ADD FOREIGN KEY(realm_id,offer_id,offer_version,provider_price_id) REFERENCES j1_contract.offer_price_binding(realm_id,offer_id,offer_version,provider_price_id);
CREATE FUNCTION j1_contract.current_refund_invoice(p_invoice_key text) RETURNS j1_contract.invoice LANGUAGE plpgsql AS $$
DECLARE i j1_contract.invoice%ROWTYPE; u j1_contract.reconciliation_unit%ROWTYPE; a j1_contract.reconciliation_attempt%ROWTYPE; unit_key text;
BEGIN
 SELECT reconciliation_unit_id INTO unit_key FROM j1_contract.invoice WHERE invoice_key=p_invoice_key;
 SELECT * INTO u FROM j1_contract.reconciliation_unit WHERE unit_id=unit_key FOR UPDATE;
 SELECT * INTO i FROM j1_contract.invoice WHERE invoice_key=p_invoice_key FOR UPDATE;
 SELECT * INTO a FROM j1_contract.reconciliation_attempt WHERE unit_id=u.unit_id AND generation=u.current_generation;
 IF (u.state='applied' AND a.state='applied' AND u.current_generation=i.reconciliation_generation AND u.current_token=i.reconciliation_token AND a.request_token=u.current_token AND a.incarnation=u.incarnation AND u.realm_id=i.realm_id AND u.subscription_id=i.subscription_id AND u.tenant_id=i.tenant_id AND i.balance_state='known' AND i.current_refundable_minor IS NOT NULL AND i.provider_charge_id IS NOT NULL AND i.original_paid_minor>0) IS NOT TRUE THEN RAISE EXCEPTION 'refund unavailable without current applied invoice generation'; END IF;
 RETURN i;
END $$;
-- Caller MUST acquire deployment/control/job/root/outbox, then unit/subscription,
-- sorted invoice, remedy and command locks BEFORE provider_command DML. A trigger
-- cannot undo a command/invoice lock already acquired in the wrong order.
CREATE OR REPLACE FUNCTION j1_contract.check_refund_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE inv j1_contract.invoice%ROWTYPE; other_reserved bigint; auth j1_contract.refund_authority%ROWTYPE; needs_current boolean;
BEGIN
 IF NEW.kind<>'refund' THEN RETURN NEW; END IF;
 needs_current := TG_OP='INSERT';
 IF TG_OP='UPDATE' THEN needs_current := NEW.reserved_refund_minor>OLD.reserved_refund_minor OR (NEW.state IN ('submitted','unknown') AND OLD.state IN ('pending','reconciliation_hold')); END IF;
 IF needs_current THEN inv:=j1_contract.current_refund_invoice(NEW.invoice_key);
 ELSE SELECT * INTO inv FROM j1_contract.invoice WHERE invoice_key=NEW.invoice_key FOR UPDATE; END IF;
 SELECT * INTO auth FROM j1_contract.refund_authority WHERE decision_id=NEW.refund_decision_id FOR UPDATE;
 IF (inv.invoice_key IS NOT NULL AND auth.invoice_key=inv.invoice_key AND auth.authorized_minor>=NEW.amount_minor AND NEW.currency=inv.currency AND NEW.realm_id=inv.realm_id AND NEW.subscription_id=inv.subscription_id AND NEW.tenant_id=inv.tenant_id) IS NOT TRUE THEN RAISE EXCEPTION 'refund identity/authority mismatch'; END IF;
 IF NEW.state IN ('pending','submitted','unknown','reconciliation_hold') THEN
  IF NEW.reserved_refund_minor<>NEW.amount_minor THEN RAISE EXCEPTION 'unknown refund must reserve full amount'; END IF;
  IF needs_current THEN
   SELECT COALESCE(sum(reserved_refund_minor),0) INTO other_reserved FROM g2_contract.provider_command WHERE invoice_key=NEW.invoice_key AND command_id<>NEW.command_id;
   IF (NEW.reserved_refund_minor+other_reserved<=inv.current_refundable_minor) IS NOT TRUE THEN RAISE EXCEPTION 'insufficient current refundable capacity'; END IF;
  END IF;
 ELSE IF NEW.reserved_refund_minor<>0 THEN RAISE EXCEPTION 'settled refund needs atomic provider reconciliation'; END IF;
 END IF;
 RETURN NEW;
END $$;
-- Every retry handoff, including unknown→unknown, calls current_refund_invoice
-- under those SAME pre-acquired locks, plus current actor/remedy/job/root/G5 guards.
-- Recording a failed/unknown observation is not a new handoff and retains reserve.
CREATE VIEW j1_contract.paid_subscription_evidence WITH (security_invoker=true) AS
 SELECT DISTINCT s.subscription_id,s.tenant_id,s.realm_id,u.unit_id,u.current_generation,u.current_token
 FROM g2_contract.subscription s
 JOIN j1_contract.provider_realm realm ON realm.realm_id=s.realm_id
 JOIN j1_contract.assent assent ON assent.assent_id=s.assent_id AND assent.tenant_id=s.tenant_id
 JOIN j1_contract.offer_price_binding price ON price.realm_id=s.realm_id AND price.offer_id=assent.offer_id AND price.offer_version=assent.offer_version
 JOIN j1_contract.reconciliation_unit u ON u.realm_id=s.realm_id AND u.subscription_id=s.subscription_id AND u.tenant_id=s.tenant_id
 JOIN j1_contract.reconciliation_attempt a ON a.unit_id=u.unit_id AND a.generation=u.current_generation AND a.request_token=u.current_token AND a.incarnation=u.incarnation
 JOIN j1_contract.invoice i ON i.reconciliation_unit_id=u.unit_id AND i.reconciliation_generation=u.current_generation AND i.reconciliation_token=u.current_token AND i.realm_id=s.realm_id AND i.subscription_id=s.subscription_id AND i.tenant_id=s.tenant_id
 WHERE realm.provider='stripe' AND realm.environment='live' AND u.state='applied' AND a.state='applied' AND i.balance_state='known'
 AND s.state IN ('active','cancel_scheduled') AND (s.state<>'cancel_scheduled' OR s.cancel_at_period_end)
 AND s.provider_state='confirmed' AND i.provider_charge_id IS NOT NULL AND i.invoice_status='paid' AND i.payment_status='succeeded'
 AND i.offer_id=assent.offer_id AND i.offer_version=assent.offer_version AND i.provider_price_id=price.provider_price_id
 AND i.amount_due_minor=price.amount_minor AND i.amount_paid_minor=price.amount_minor AND i.original_paid_minor=i.amount_paid_minor AND i.amount_paid_minor>0 AND i.amount_remaining_minor=0
 AND s.amount_minor=price.amount_minor AND i.currency=price.currency AND s.currency=price.currency AND i.line_quantity=1 AND i.billing_interval=price.billing_interval
 AND i.period_start=s.period_start AND i.period_end=s.period_end AND s.period_start<=clock_timestamp() AND clock_timestamp()<s.period_end;
-- Necessary financial evidence only: actual current realm/test-live, adopted
-- authority, principal/tenant/source/private/retention/incarnation release checks
-- remain mandatory and cannot be replaced by this view.
REVOKE ALL ON ALL TABLES IN SCHEMA j1_contract FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
ALTER TABLE j1_contract.invoice ALTER COLUMN provider_charge_id DROP NOT NULL;
CREATE FUNCTION j1_contract.invalidate_current_invoice_balance() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text;
BEGIN
 IF NEW.state='issued' AND (NEW.current_generation<>OLD.current_generation OR OLD.state<>'issued') THEN
  FOR k IN SELECT invoice_key FROM j1_contract.invoice WHERE reconciliation_unit_id=NEW.unit_id ORDER BY invoice_key FOR UPDATE LOOP
   UPDATE j1_contract.invoice SET balance_state='unknown',current_refundable_minor=NULL WHERE invoice_key=k;
  END LOOP;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_invalidates_balance AFTER UPDATE ON j1_contract.reconciliation_unit FOR EACH ROW EXECUTE FUNCTION j1_contract.invalidate_current_invoice_balance();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
INSERT INTO j1_contract.schema_catalog VALUES ('J1.OfferPriceBinding','urn:enargeia:schema:J1:1.0.0#/$defs/OfferPriceBinding','b7bf68ce5868035fac0c82c2b95581dd24ec1cd41a397a0e724399522bb50ea0');
CREATE FUNCTION j1_contract.assert_refund_dispatch(p_command_id text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE cmd g2_contract.provider_command%ROWTYPE; inv j1_contract.invoice%ROWTYPE; held bigint; target_invoice text;
BEGIN
 SELECT invoice_key INTO target_invoice FROM g2_contract.provider_command WHERE command_id=p_command_id;
 inv:=j1_contract.current_refund_invoice(target_invoice);
 SELECT * INTO cmd FROM g2_contract.provider_command WHERE command_id=p_command_id FOR UPDATE;
 SELECT COALESCE(sum(reserved_refund_minor),0) INTO held FROM g2_contract.provider_command WHERE invoice_key=inv.invoice_key;
 IF (cmd.kind='refund' AND cmd.state IN ('pending','unknown') AND cmd.invoice_key=inv.invoice_key AND cmd.realm_id=inv.realm_id AND cmd.tenant_id=inv.tenant_id AND cmd.reserved_refund_minor=cmd.amount_minor AND held<=inv.current_refundable_minor) IS NOT TRUE THEN RAISE EXCEPTION 'current refund handoff capacity unavailable'; END IF;
END $$;
-- This necessary storage guard does not replace current actor/remedy/root/G5 or
-- finite same-key provider-idempotency checks; it is called before every handoff.
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA j1_contract FROM PUBLIC;
