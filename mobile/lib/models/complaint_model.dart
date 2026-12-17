class LocationModel {
  final double latitude;
  final double longitude;
  final double? gpsAccuracy;
  final String formattedAddress;
  final String? city;
  final String? district;
  final String? state;
  final String? postcode;
  final String? osmUrl;
  final String? googleMapsUrl;
  final String? locationSource;

  const LocationModel({
    required this.latitude,
    required this.longitude,
    this.gpsAccuracy,
    required this.formattedAddress,
    this.city,
    this.district,
    this.state,
    this.postcode,
    this.osmUrl,
    this.googleMapsUrl,
    this.locationSource,
  });

  factory LocationModel.fromJson(Map<String, dynamic> json) {
    return LocationModel(
      latitude: (json['latitude'] as num?)?.toDouble() ?? 0.0,
      longitude: (json['longitude'] as num?)?.toDouble() ?? 0.0,
      gpsAccuracy: (json['gps_accuracy'] as num?)?.toDouble(),
      formattedAddress: (json['formatted_address'] ?? 'Address unavailable').toString(),
      city: json['city'] as String?,
      district: json['district'] as String?,
      state: json['state'] as String?,
      postcode: json['postcode'] as String?,
      osmUrl: json['osm_url'] as String?,
      googleMapsUrl: json['google_maps_url'] as String?,
      locationSource: json['location_source'] as String?,
    );
  }
}

class RagSourceModel {
  final String authorityId;
  final String sourceName;
  final String documentType;
  final String snippet;

  const RagSourceModel({
    required this.authorityId,
    required this.sourceName,
    required this.documentType,
    required this.snippet,
  });

  factory RagSourceModel.fromJson(Map<String, dynamic> json) {
    return RagSourceModel(
      authorityId: (json['authority_id'] ?? '').toString(),
      sourceName: (json['source_name'] ?? '').toString(),
      documentType: (json['document_type'] ?? 'guide').toString(),
      snippet: (json['snippet'] ?? '').toString(),
    );
  }
}

class ResolutionFeedbackModel {
  final String status;
  final String? comments;
  final String? evidenceImageUrl;
  final String? updatedAt;

  const ResolutionFeedbackModel({
    this.status = 'not_checked',
    this.comments,
    this.evidenceImageUrl,
    this.updatedAt,
  });

  factory ResolutionFeedbackModel.fromJson(Map<String, dynamic> json) {
    return ResolutionFeedbackModel(
      status: (json['status'] ?? 'not_checked').toString(),
      comments: json['comments'] as String?,
      evidenceImageUrl: json['evidence_image_url'] as String?,
      updatedAt: json['updated_at'] as String?,
    );
  }
}

class ComplaintModel {
  final String internalComplaintId;
  final String referenceNumber;
  final String appMode;
  final bool isDemo;
  final String? governmentId;
  final String? citizenProvidedOfficialId;
  final String authorityId;
  final String authorityName;
  final String? intendedAuthorityEmail;
  final String? demoRecipientEmail;
  final String? senderEmail;
  final String sector;
  final String? issueType;
  final String? issueLabel;
  final String categoryId;
  final String categoryName;
  final String submissionMethod;
  final String submissionMessage;
  final String? authorityPortalUrl;
  final String? handoffInstructions;
  final String status;
  final String? internalStatus;
  final String? governmentStatus;
  final int? workCompletionPercentage;
  final String? expectedCompletionDate;
  final String? lastStatusSyncAt;
  final String? imageUrl;
  final String? thumbnailUrl;
  final double latitude;
  final double longitude;
  final double? gpsAccuracy;
  final String address;
  final String? city;
  final String? state;
  final String severity;
  final double? confidence;
  final String? subject;
  final String formalDescription;
  final String publicSafetyImpact;
  final String actionRequired;
  final String? landmark;
  final String? osmUrl;
  final String? googleMapsUrl;
  final ResolutionFeedbackModel? resolutionFeedback;
  final String createdAt;
  final String updatedAt;

  const ComplaintModel({
    required this.internalComplaintId,
    required this.referenceNumber,
    this.appMode = 'demo',
    this.isDemo = false,
    this.governmentId,
    this.citizenProvidedOfficialId,
    required this.authorityId,
    required this.authorityName,
    this.intendedAuthorityEmail,
    this.demoRecipientEmail,
    this.senderEmail,
    required this.sector,
    this.issueType,
    this.issueLabel,
    required this.categoryId,
    required this.categoryName,
    required this.submissionMethod,
    this.submissionMessage = '',
    this.authorityPortalUrl,
    this.handoffInstructions,
    required this.status,
    this.internalStatus,
    this.governmentStatus,
    this.workCompletionPercentage,
    this.expectedCompletionDate,
    this.lastStatusSyncAt,
    this.imageUrl,
    this.thumbnailUrl,
    required this.latitude,
    required this.longitude,
    this.gpsAccuracy,
    required this.address,
    this.city,
    this.state,
    this.severity = 'MEDIUM',
    this.confidence,
    this.subject,
    this.formalDescription = '',
    this.publicSafetyImpact = '',
    this.actionRequired = '',
    this.landmark,
    this.osmUrl,
    this.googleMapsUrl,
    this.resolutionFeedback,
    required this.createdAt,
    required this.updatedAt,
  });

  factory ComplaintModel.fromJson(Map<String, dynamic> json) {
    final subRes = (json['submission_result'] as Map<String, dynamic>?) ?? const {};
    final loc = (json['location'] as Map<String, dynamic>?) ?? const {};
    return ComplaintModel(
      internalComplaintId: (json['internal_complaint_id'] ?? '').toString(),
      referenceNumber: (json['reference_number'] ?? json['internal_complaint_id'] ?? '').toString(),
      appMode: (json['app_mode'] ?? 'demo').toString(),
      isDemo: json['is_demo'] == true || json['app_mode'] == 'demo',
      governmentId: json['government_id'] as String?,
      citizenProvidedOfficialId: json['citizen_provided_official_id'] as String?,
      authorityId: (json['authority_id'] ?? '').toString(),
      authorityName: (json['authority_name'] ?? '').toString(),
      intendedAuthorityEmail: json['intended_authority_email'] as String?,
      demoRecipientEmail: json['demo_recipient_email'] as String?,
      senderEmail: json['sender_email'] as String?,
      sector: (json['sector'] ?? '').toString(),
      issueType: json['issue_type'] as String?,
      issueLabel: json['issue_label'] as String?,
      categoryId: (json['category_id'] ?? '').toString(),
      categoryName: (json['category_name'] ?? '').toString(),
      submissionMethod: (json['submission_method'] ?? 'official_portal_handoff').toString(),
      submissionMessage: (subRes['message'] ?? '').toString(),
      authorityPortalUrl: json['authority_portal_url'] as String?,
      handoffInstructions: json['handoff_instructions'] as String?,
      status: (json['status'] ?? 'Prepared').toString(),
      internalStatus: json['internal_status'] as String?,
      governmentStatus: json['government_status'] as String?,
      workCompletionPercentage: (json['work_completion_percentage'] as num?)?.toInt(),
      expectedCompletionDate: json['expected_completion_date'] as String?,
      lastStatusSyncAt: json['last_status_sync_at'] as String?,
      imageUrl: json['image_url'] as String?,
      thumbnailUrl: json['thumbnail_url'] as String?,
      latitude: (json['latitude'] as num?)?.toDouble() ?? 0.0,
      longitude: (json['longitude'] as num?)?.toDouble() ?? 0.0,
      gpsAccuracy: (json['gps_accuracy'] as num?)?.toDouble(),
      address: (json['address'] ?? loc['formatted_address'] ?? '').toString(),
      city: (json['city'] ?? loc['city']) as String?,
      state: (json['state'] ?? loc['state']) as String?,
      severity: (json['severity'] ?? 'MEDIUM').toString(),
      confidence: (json['confidence'] as num?)?.toDouble(),
      subject: json['subject'] as String?,
      formalDescription: (json['formal_description'] ?? '').toString(),
      publicSafetyImpact: (json['public_safety_impact'] ?? '').toString(),
      actionRequired: (json['action_required'] ?? '').toString(),
      landmark: json['landmark'] as String?,
      osmUrl: loc['osm_url'] as String?,
      googleMapsUrl: loc['google_maps_url'] as String?,
      resolutionFeedback: json['resolution_feedback'] is Map<String, dynamic>
          ? ResolutionFeedbackModel.fromJson(json['resolution_feedback'] as Map<String, dynamic>)
          : null,
      createdAt: (json['created_at'] ?? '').toString(),
      updatedAt: (json['updated_at'] ?? json['created_at'] ?? '').toString(),
    );
  }
}

class ComplaintsSummaryModel {
  final int total;
  final int submitted;
  final int assigned;
  final int resolved;
  final int awaitingAction;
  final int failed;
  final int awaitingAcknowledgement;
  final int officiallyRegistered;
  final int inProgress;
  final int authorityReportedResolution;
  final int citizenConfirmedResolution;

  const ComplaintsSummaryModel({
    this.total = 0,
    this.submitted = 0,
    this.assigned = 0,
    this.resolved = 0,
    this.awaitingAction = 0,
    this.failed = 0,
    this.awaitingAcknowledgement = 0,
    this.officiallyRegistered = 0,
    this.inProgress = 0,
    this.authorityReportedResolution = 0,
    this.citizenConfirmedResolution = 0,
  });

  factory ComplaintsSummaryModel.fromJson(Map<String, dynamic> json) {
    int readInt(String k) => (json[k] as num?)?.toInt() ?? 0;
    return ComplaintsSummaryModel(
      total: readInt('total'),
      submitted: readInt('submitted'),
      assigned: readInt('assigned'),
      resolved: readInt('resolved'),
      awaitingAction: readInt('awaiting_action'),
      failed: readInt('failed'),
      awaitingAcknowledgement: readInt('awaiting_acknowledgement'),
      officiallyRegistered: readInt('officially_registered'),
      inProgress: readInt('in_progress'),
      authorityReportedResolution: readInt('authority_reported_resolution'),
      citizenConfirmedResolution: readInt('citizen_confirmed_resolution'),
    );
  }
}
