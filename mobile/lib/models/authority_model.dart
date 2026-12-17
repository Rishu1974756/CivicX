class AuthorityCandidateModel {
  final String authorityId;
  final String authorityName;
  final String level;
  final String submissionMethod;
  final bool supportsStatusRetrieval;
  final bool configured;
  final String categoryId;
  final String categoryName;
  final String sector;
  final String officialPortalUrl;
  final String matchReason;

  const AuthorityCandidateModel({
    required this.authorityId,
    required this.authorityName,
    required this.level,
    required this.submissionMethod,
    this.supportsStatusRetrieval = false,
    this.configured = false,
    this.categoryId = '',
    this.categoryName = '',
    this.sector = '',
    this.officialPortalUrl = '',
    this.matchReason = '',
  });

  factory AuthorityCandidateModel.fromJson(Map<String, dynamic> json) {
    return AuthorityCandidateModel(
      authorityId: (json['authority_id'] ?? '').toString(),
      authorityName: (json['authority_name'] ?? '').toString(),
      level: (json['level'] ?? 'municipal').toString(),
      submissionMethod: (json['submission_method'] ?? 'official_portal_handoff').toString(),
      supportsStatusRetrieval: json['supports_status_retrieval'] == true,
      configured: json['configured'] == true,
      categoryId: (json['category_id'] ?? '').toString(),
      categoryName: (json['category_name'] ?? '').toString(),
      sector: (json['sector'] ?? '').toString(),
      officialPortalUrl: (json['official_portal_url'] ?? '').toString(),
      matchReason: (json['match_reason'] ?? '').toString(),
    );
  }
}

class CanonicalIssueModel {
  final String id;
  final String sector;
  final String label;
  final String description;

  const CanonicalIssueModel({
    required this.id,
    required this.sector,
    required this.label,
    required this.description,
  });

  factory CanonicalIssueModel.fromJson(Map<String, dynamic> json) {
    return CanonicalIssueModel(
      id: (json['id'] ?? '').toString(),
      sector: (json['sector'] ?? '').toString(),
      label: (json['label'] ?? '').toString(),
      description: (json['description'] ?? '').toString(),
    );
  }
}
