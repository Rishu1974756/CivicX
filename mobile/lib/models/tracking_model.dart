class StatusHistoryEntryModel {
  final String statusType;
  final String? previousStatus;
  final String newStatus;
  final String source;
  final bool verified;
  final String? remarks;
  final String createdAt;

  const StatusHistoryEntryModel({
    required this.statusType,
    this.previousStatus,
    required this.newStatus,
    required this.source,
    this.verified = false,
    this.remarks,
    required this.createdAt,
  });

  factory StatusHistoryEntryModel.fromJson(Map<String, dynamic> json) {
    return StatusHistoryEntryModel(
      statusType: (json['status_type'] ?? 'internal').toString(),
      previousStatus: json['previous_status'] as String?,
      newStatus: (json['new_status'] ?? '').toString(),
      source: (json['source'] ?? '').toString(),
      verified: json['verified'] == true,
      remarks: json['remarks'] as String?,
      createdAt: (json['created_at'] ?? '').toString(),
    );
  }
}

class EmailMessageUpdateModel {
  final String? sender;
  final String? subject;
  final String? emailType;
  final String? summary;
  final List<String> evidenceQuotes;
  final String? processingStatus;
  final bool isSimulatedDemo;
  final String? receivedAt;

  const EmailMessageUpdateModel({
    this.sender,
    this.subject,
    this.emailType,
    this.summary,
    this.evidenceQuotes = const [],
    this.processingStatus,
    this.isSimulatedDemo = false,
    this.receivedAt,
  });

  factory EmailMessageUpdateModel.fromJson(Map<String, dynamic> json) {
    return EmailMessageUpdateModel(
      sender: json['sender'] as String?,
      subject: json['subject'] as String?,
      emailType: json['email_type'] as String?,
      summary: json['summary'] as String?,
      evidenceQuotes: (json['evidence_quotes'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [],
      processingStatus: json['processing_status'] as String?,
      isSimulatedDemo: json['is_simulated_demo'] == true,
      receivedAt: (json['received_at'] ?? json['created_at']) as String?,
    );
  }
}

class TrackingDetailsModel {
  final String internalComplaintId;
  final String referenceNumber;
  final String? governmentId;
  final String? citizenProvidedOfficialId;
  final String authorityId;
  final String authorityName;
  final String status;
  final String? internalStatus;
  final String? lifecycleStage;
  final String? officialStatus;
  final String? governmentStatus;
  final int? workCompletionPercentage;
  final String? expectedCompletionDate;
  final String? latestEmailSummary;
  final List<String> latestEmailEvidence;
  final bool supportsStatusRetrieval;
  final String? lastStatusSyncAt;
  final List<StatusHistoryEntryModel> statusHistory;
  final List<EmailMessageUpdateModel> emailMessages;

  const TrackingDetailsModel({
    required this.internalComplaintId,
    required this.referenceNumber,
    this.governmentId,
    this.citizenProvidedOfficialId,
    required this.authorityId,
    required this.authorityName,
    required this.status,
    this.internalStatus,
    this.lifecycleStage,
    this.officialStatus,
    this.governmentStatus,
    this.workCompletionPercentage,
    this.expectedCompletionDate,
    this.latestEmailSummary,
    this.latestEmailEvidence = const [],
    this.supportsStatusRetrieval = false,
    this.lastStatusSyncAt,
    this.statusHistory = const [],
    this.emailMessages = const [],
  });

  /// Maps CivicX internal_status + status onto the 6 citizen lifecycle indices (0..5).
  /// Strictly represents process milestones — never fabricates physical work completion %.
  int get lifecycleStepIndex {
    final stage = (lifecycleStage ?? internalStatus ?? '').toLowerCase();
    final rfStatus = status.toLowerCase();
    if (stage == 'citizen_confirmed_resolution' || stage == 'closed') return 5;
    if (stage == 'authority_reports_resolution' || rfStatus == 'government resolved') return 4;
    if ({'in_progress', 'work_started', 'work_progress', 'work_scheduled', 'inspection_scheduled', 'inspection_completed', 'assigned'}.contains(stage) ||
        rfStatus == 'government assigned') {
      return 3;
    }
    if (stage == 'officially_registered' || stage == 'registered' || (governmentId ?? '').isNotEmpty) return 2;
    if (stage == 'acknowledged') return 1;
    return 0;
  }

  factory TrackingDetailsModel.fromJson(Map<String, dynamic> json) {
    return TrackingDetailsModel(
      internalComplaintId: (json['internal_complaint_id'] ?? '').toString(),
      referenceNumber: (json['reference_number'] ?? '').toString(),
      governmentId: json['government_id'] as String?,
      citizenProvidedOfficialId: json['citizen_provided_official_id'] as String?,
      authorityId: (json['authority_id'] ?? '').toString(),
      authorityName: (json['authority_name'] ?? '').toString(),
      status: (json['status'] ?? 'Submitted').toString(),
      internalStatus: json['internal_status'] as String?,
      lifecycleStage: json['lifecycle_stage'] as String?,
      officialStatus: json['official_status'] as String?,
      governmentStatus: json['government_status'] as String?,
      workCompletionPercentage: (json['work_completion_percentage'] as num?)?.toInt(),
      expectedCompletionDate: json['expected_completion_date'] as String?,
      latestEmailSummary: json['latest_email_summary'] as String?,
      latestEmailEvidence: (json['latest_email_evidence'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [],
      supportsStatusRetrieval: json['supports_status_retrieval'] == true,
      lastStatusSyncAt: json['last_status_sync_at'] as String?,
      statusHistory: (json['status_history'] as List<dynamic>?)
              ?.whereType<Map<String, dynamic>>()
              .map(StatusHistoryEntryModel.fromJson)
              .toList() ??
          const [],
      emailMessages: (json['email_messages'] as List<dynamic>?)
              ?.whereType<Map<String, dynamic>>()
              .map(EmailMessageUpdateModel.fromJson)
              .toList() ??
          const [],
    );
  }
}
