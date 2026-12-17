import 'authority_model.dart';
import 'complaint_model.dart';

class DemoModeInfoModel {
  final String appMode;
  final bool isDemoMode;
  final String intendedAuthorityName;
  final String? intendedAuthorityEmail;
  final String? actualDemoRecipient;
  final bool demoEmailConfigured;
  final bool citizenGmailConnected;
  final String? citizenGmailEmail;
  final bool sameAsDemoAuthority;
  final String notice;

  const DemoModeInfoModel({
    this.appMode = 'demo',
    this.isDemoMode = true,
    this.intendedAuthorityName = '',
    this.intendedAuthorityEmail,
    this.actualDemoRecipient,
    this.demoEmailConfigured = false,
    this.citizenGmailConnected = false,
    this.citizenGmailEmail,
    this.sameAsDemoAuthority = false,
    this.notice = '',
  });

  factory DemoModeInfoModel.fromJson(Map<String, dynamic> json) {
    return DemoModeInfoModel(
      appMode: (json['app_mode'] ?? 'demo').toString(),
      isDemoMode: json['is_demo_mode'] != false,
      intendedAuthorityName: (json['intended_authority_name'] ?? '').toString(),
      intendedAuthorityEmail: json['intended_authority_email'] as String?,
      actualDemoRecipient: json['actual_demo_recipient'] as String?,
      demoEmailConfigured: json['demo_email_configured'] == true,
      citizenGmailConnected: json['citizen_gmail_connected'] == true,
      citizenGmailEmail: json['citizen_gmail_email'] as String?,
      sameAsDemoAuthority: json['same_as_demo_authority'] == true,
      notice: (json['notice'] ?? '').toString(),
    );
  }
}

class AmbiguityInfoModel {
  final bool isAmbiguous;
  final String? ambiguityReason;
  final String? roadOwnership;

  const AmbiguityInfoModel({
    this.isAmbiguous = false,
    this.ambiguityReason,
    this.roadOwnership,
  });

  factory AmbiguityInfoModel.fromJson(Map<String, dynamic> json) {
    return AmbiguityInfoModel(
      isAmbiguous: json['is_ambiguous'] == true,
      ambiguityReason: json['ambiguity_reason'] as String?,
      roadOwnership: json['road_ownership'] as String?,
    );
  }
}

class DuplicateWarningModel {
  final bool hasSimilarNearby;
  final int count;
  final double? minDistanceMeters;
  final bool sameImageMatch;
  final String warningMessage;

  const DuplicateWarningModel({
    this.hasSimilarNearby = false,
    this.count = 0,
    this.minDistanceMeters,
    this.sameImageMatch = false,
    this.warningMessage = '',
  });

  factory DuplicateWarningModel.fromJson(Map<String, dynamic> json) {
    return DuplicateWarningModel(
      hasSimilarNearby: json['has_similar_nearby'] == true,
      count: (json['count'] as num?)?.toInt() ?? 0,
      minDistanceMeters: (json['min_distance_meters'] as num?)?.toDouble(),
      sameImageMatch: json['same_image_match'] == true,
      warningMessage: (json['warning_message'] ?? '').toString(),
    );
  }
}

class AnalysisDraftModel {
  final String analysisId;
  final String appMode;
  final String sector;
  final String sectorLabel;
  final String issueType;
  final String issueLabel;
  final String severity;
  final double? confidence;
  final List<String> visualEvidence;
  final String? safetyConcern;
  final String authorityId;
  final String authorityName;
  final String integrationMethod;
  final String authorityPortalUrl;
  final String categoryId;
  final String categoryName;
  final List<AuthorityCandidateModel> eligibleAuthorities;
  final AmbiguityInfoModel? ambiguityInfo;
  final DuplicateWarningModel? duplicateWarning;
  final DemoModeInfoModel? demoModeInfo;
  final LocationModel location;
  final String subject;
  final String language;
  final String formalDescription;
  final String publicSafetyImpact;
  final String actionRequired;
  final String suggestedLandmark;
  final List<RagSourceModel> ragSources;
  final String ragStatus;
  final int version;

  const AnalysisDraftModel({
    required this.analysisId,
    this.appMode = 'demo',
    required this.sector,
    required this.sectorLabel,
    required this.issueType,
    required this.issueLabel,
    required this.severity,
    this.confidence,
    this.visualEvidence = const [],
    this.safetyConcern,
    required this.authorityId,
    required this.authorityName,
    required this.integrationMethod,
    this.authorityPortalUrl = '',
    this.categoryId = '',
    this.categoryName = '',
    this.eligibleAuthorities = const [],
    this.ambiguityInfo,
    this.duplicateWarning,
    this.demoModeInfo,
    required this.location,
    required this.subject,
    this.language = 'en',
    required this.formalDescription,
    required this.publicSafetyImpact,
    required this.actionRequired,
    this.suggestedLandmark = '',
    this.ragSources = const [],
    this.ragStatus = 'verified',
    this.version = 1,
  });

  factory AnalysisDraftModel.fromJson(Map<String, dynamic> json) {
    return AnalysisDraftModel(
      analysisId: (json['analysis_id'] ?? '').toString(),
      appMode: (json['app_mode'] ?? 'demo').toString(),
      sector: (json['sector'] ?? '').toString(),
      sectorLabel: (json['sector_label'] ?? '').toString(),
      issueType: (json['issue_type'] ?? '').toString(),
      issueLabel: (json['issue_label'] ?? '').toString(),
      severity: (json['severity'] ?? 'MEDIUM').toString(),
      confidence: (json['confidence'] as num?)?.toDouble(),
      visualEvidence: (json['visual_evidence'] as List<dynamic>?)
              ?.map((e) => e.toString())
              .toList() ??
          const [],
      safetyConcern: json['safety_concern'] as String?,
      authorityId: (json['authority_id'] ?? '').toString(),
      authorityName: (json['authority_name'] ?? '').toString(),
      integrationMethod: (json['integration_method'] ?? 'official_email').toString(),
      authorityPortalUrl: (json['authority_portal_url'] ?? '').toString(),
      categoryId: (json['category_id'] ?? '').toString(),
      categoryName: (json['category_name'] ?? '').toString(),
      eligibleAuthorities: (json['eligible_authorities'] as List<dynamic>?)
              ?.whereType<Map<String, dynamic>>()
              .map(AuthorityCandidateModel.fromJson)
              .toList() ??
          const [],
      ambiguityInfo: json['ambiguity_info'] is Map<String, dynamic>
          ? AmbiguityInfoModel.fromJson(json['ambiguity_info'] as Map<String, dynamic>)
          : null,
      duplicateWarning: json['duplicate_warning'] is Map<String, dynamic>
          ? DuplicateWarningModel.fromJson(json['duplicate_warning'] as Map<String, dynamic>)
          : null,
      demoModeInfo: json['demo_mode_info'] is Map<String, dynamic>
          ? DemoModeInfoModel.fromJson(json['demo_mode_info'] as Map<String, dynamic>)
          : null,
      location: LocationModel.fromJson((json['location'] as Map<String, dynamic>?) ?? const {}),
      subject: (json['subject'] ?? '').toString(),
      language: (json['language'] ?? 'en').toString(),
      formalDescription: (json['formal_description'] ?? '').toString(),
      publicSafetyImpact: (json['public_safety_impact'] ?? '').toString(),
      actionRequired: (json['action_required'] ?? '').toString(),
      suggestedLandmark: (json['suggested_landmark'] ?? '').toString(),
      ragSources: (json['rag_sources'] as List<dynamic>?)
              ?.whereType<Map<String, dynamic>>()
              .map(RagSourceModel.fromJson)
              .toList() ??
          const [],
      ragStatus: (json['rag_status'] ?? 'verified').toString(),
      version: (json['version'] as num?)?.toInt() ?? 1,
    );
  }
}
