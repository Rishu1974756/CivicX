import 'dart:io';

import 'package:dio/dio.dart';

import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../models/analysis_draft_model.dart';
import '../models/authority_model.dart';
import '../models/complaint_model.dart';

class ComplaintsListResponse {
  final List<ComplaintModel> complaints;
  final ComplaintsSummaryModel summary;
  final int page;
  final int total;
  final int totalPages;

  const ComplaintsListResponse({
    required this.complaints,
    required this.summary,
    this.page = 1,
    this.total = 0,
    this.totalPages = 1,
  });
}

class ComplaintRepository {
  final ApiClient _api;

  ComplaintRepository(this._api);

  Stream<Map<String, dynamic>> analyzeIssueStream({
    required File imageFile,
    required double latitude,
    required double longitude,
    double? gpsAccuracy,
    required String captureSource,
    required DateTime capturedAtUtc,
    String language = 'en',
    String? roadOwnership,
    String? preferredAuthorityId,
    String? manualIssueType,
    String? manualDescription,
    String? manualAddress,
    CancelToken? cancelToken,
  }) async* {
    final map = <String, dynamic>{
      'image': await MultipartFile.fromFile(
        imageFile.path,
        filename: 'civic_issue_${capturedAtUtc.millisecondsSinceEpoch}.jpg',
      ),
      'latitude': latitude.toString(),
      'longitude': longitude.toString(),
      'location_source': 'device_gps',
      'device_latitude': latitude.toString(),
      'device_longitude': longitude.toString(),
      'capture_source': captureSource,
      'client_surface': 'mobile',
      'captured_at': capturedAtUtc.toUtc().toIso8601String(),
      'language': language,
    };
    if (gpsAccuracy != null) {
      map['gps_accuracy'] = gpsAccuracy.toString();
      map['device_accuracy'] = gpsAccuracy.toString();
    }
    if (roadOwnership != null && roadOwnership.isNotEmpty) map['road_ownership'] = roadOwnership;
    if (preferredAuthorityId != null && preferredAuthorityId.isNotEmpty) {
      map['preferred_authority_id'] = preferredAuthorityId;
    }
    if (manualIssueType != null && manualIssueType.isNotEmpty) {
      map['manual_issue_type'] = manualIssueType;
    }
    if (manualDescription != null && manualDescription.isNotEmpty) {
      map['manual_description'] = manualDescription;
    }
    if (manualAddress != null && manualAddress.isNotEmpty) {
      map['manual_address'] = manualAddress;
    }

    yield* _api.streamNdjsonMultipart(
      ApiEndpoints.analyzeComplaint,
      formData: FormData.fromMap(map),
      cancelToken: cancelToken,
    );
  }

  Future<List<CanonicalIssueModel>> listCanonicalIssues() async {
    final json = await _api.getJson(ApiEndpoints.sectors);
    final raw = (json['issues'] as List<dynamic>?) ?? const [];
    return raw.whereType<Map<String, dynamic>>().map(CanonicalIssueModel.fromJson).toList();
  }

  Future<AnalysisDraftModel> updateDraft({
    required String analysisId,
    String? formalDescription,
    String? suggestedLandmark,
    double? latitude,
    double? longitude,
    String? formattedAddress,
    String? roadOwnership,
    String? language,
  }) async {
    final json = await _api.putJson(
      ApiEndpoints.updateDraft(analysisId),
      data: {
        if (formalDescription != null) 'formal_description': formalDescription,
        if (suggestedLandmark != null) 'suggested_landmark': suggestedLandmark,
        if (latitude != null) 'latitude': latitude,
        if (longitude != null) 'longitude': longitude,
        if (formattedAddress != null) 'formatted_address': formattedAddress,
        if (roadOwnership != null) 'road_ownership': roadOwnership,
        if (language != null) 'language': language,
      },
    );
    return AnalysisDraftModel.fromJson(json);
  }

  Future<AnalysisDraftModel> changeCategory({
    required String analysisId,
    required String issueType,
    String? descriptionOverride,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.changeCategory(analysisId),
      data: {
        'issue_type': issueType,
        if (descriptionOverride != null) 'description_override': descriptionOverride,
      },
    );
    return AnalysisDraftModel.fromJson(json);
  }

  Future<AnalysisDraftModel> reselectAuthority({
    required String analysisId,
    required String authorityId,
    String? roadOwnership,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.reselectAuthority(analysisId),
      data: {
        'authority_id': authorityId,
        if (roadOwnership != null) 'road_ownership': roadOwnership,
      },
    );
    return AnalysisDraftModel.fromJson(json);
  }

  Future<void> discardDraft(String analysisId) async {
    await _api.deleteJson(ApiEndpoints.discardDraft(analysisId));
  }

  Future<ComplaintModel> confirmAndSubmit({
    required String analysisId,
    required String authorityId,
    String? formalDescriptionOverride,
    String? landmarkOverride,
    required bool sharePersonalInfo,
    required bool locationConfirmed,
    String? idempotencyKey,
  }) async {
    final json = await _api.postJson(
      ApiEndpoints.confirmComplaint,
      data: {
        'analysis_id': analysisId,
        'authority_id': authorityId,
        if (formalDescriptionOverride != null && formalDescriptionOverride.trim().isNotEmpty)
          'formal_description_override': formalDescriptionOverride.trim(),
        if (landmarkOverride != null && landmarkOverride.trim().isNotEmpty)
          'landmark_override': landmarkOverride.trim(),
        'idempotency_key': idempotencyKey ?? 'mob-$analysisId-$authorityId',
        'confirmed': true,
        'share_personal_info': sharePersonalInfo,
        'share_public_image': true,
        'location_confirmed': locationConfirmed,
      },
    );
    return ComplaintModel.fromJson(json);
  }

  Future<ComplaintsListResponse> listMyComplaints({
    String? status,
    int page = 1,
    int limit = 15,
  }) async {
    final query = <String, dynamic>{'page': page, 'limit': limit};
    if (status != null && status.isNotEmpty && status != 'ALL') {
      query['status'] = status;
    }
    final json = await _api.getJson(ApiEndpoints.myComplaints, queryParameters: query);
    final rawList = (json['complaints'] as List<dynamic>?) ?? const [];
    final pagination = (json['pagination'] as Map<String, dynamic>?) ?? const {};
    return ComplaintsListResponse(
      complaints: rawList.whereType<Map<String, dynamic>>().map(ComplaintModel.fromJson).toList(),
      summary: ComplaintsSummaryModel.fromJson((json['summary'] as Map<String, dynamic>?) ?? const {}),
      page: (pagination['page'] as num?)?.toInt() ?? page,
      total: (pagination['total'] as num?)?.toInt() ?? rawList.length,
      totalPages: (pagination['total_pages'] as num?)?.toInt() ?? 1,
    );
  }

  Future<ComplaintModel> getDetail(String internalId) async {
    final json = await _api.getJson(ApiEndpoints.complaintDetail(internalId));
    return ComplaintModel.fromJson(json);
  }

  Future<ComplaintModel> submitResolutionFeedback({
    required String internalId,
    required String resolutionStatus,
    String? comments,
    File? evidencePhoto,
  }) async {
    if (evidencePhoto != null) {
      final form = FormData.fromMap({
        'resolution_status': resolutionStatus,
        if (comments != null && comments.trim().isNotEmpty) 'comments': comments.trim(),
        'photo': await MultipartFile.fromFile(evidencePhoto.path, filename: 'resolution_evidence.jpg'),
      });
      final json = await _api.postMultipart(ApiEndpoints.resolutionFeedback(internalId), formData: form);
      return ComplaintModel.fromJson(json);
    }
    final json = await _api.postJson(
      ApiEndpoints.resolutionFeedback(internalId),
      data: {
        'resolution_status': resolutionStatus,
        if (comments != null && comments.trim().isNotEmpty) 'comments': comments.trim(),
      },
    );
    return ComplaintModel.fromJson(json);
  }

  Future<Map<String, dynamic>> simulateDemoReply({
    required String internalId,
    required String stage,
    String? officialTicketId,
    int? workCompletionPercentage,
  }) {
    return _api.postJson(
      ApiEndpoints.simulateDemoReply(internalId),
      data: {
        'stage': stage,
        if (officialTicketId != null) 'official_ticket_id': officialTicketId,
        if (workCompletionPercentage != null) 'work_completion_percentage': workCompletionPercentage,
      },
    );
  }
}
