import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/analysis_draft_model.dart';
import '../models/authority_model.dart';
import '../models/complaint_model.dart';
import '../repositories/complaint_repository.dart';
import '../services/draft_storage_service.dart';
import '../services/image_service.dart';
import '../services/location_service.dart';
import 'auth_provider.dart';
import 'dashboard_provider.dart';

class AnalysisStageProgress {
  final String key;
  final String label;
  final String status; // pending | in_progress | completed | failed
  final double? ms;

  const AnalysisStageProgress({
    required this.key,
    required this.label,
    this.status = 'pending',
    this.ms,
  });

  AnalysisStageProgress copyWith({String? status, double? ms}) {
    return AnalysisStageProgress(
      key: key,
      label: label,
      status: status ?? this.status,
      ms: ms ?? this.ms,
    );
  }
}

class ReportFlowState {
  final PreparedPhotoAsset? capturedPhoto;
  final CapturedGpsSnapshot? capturedGps;
  final Map<String, AnalysisStageProgress> stages;
  final bool analyzing;
  final AnalysisDraftModel? draft;
  final List<CanonicalIssueModel> canonicalIssues;
  final bool updatingDraft;
  final bool submitting;
  final ComplaintModel? submittedComplaint;
  final String? errorMessage;

  const ReportFlowState({
    this.capturedPhoto,
    this.capturedGps,
    this.stages = const {},
    this.analyzing = false,
    this.draft,
    this.canonicalIssues = const [],
    this.updatingDraft = false,
    this.submitting = false,
    this.submittedComplaint,
    this.errorMessage,
  });

  static Map<String, AnalysisStageProgress> initialStages() => {
        'optimizing_photo': const AnalysisStageProgress(key: 'optimizing_photo', label: 'Uploading photograph'),
        'identifying_problem': const AnalysisStageProgress(key: 'identifying_problem', label: 'Identifying civic issue'),
        'detecting_location': const AnalysisStageProgress(key: 'detecting_location', label: 'Detecting location'),
        'finding_authority': const AnalysisStageProgress(key: 'finding_authority', label: 'Identifying responsible authority'),
        'retrieving_rag': const AnalysisStageProgress(key: 'retrieving_rag', label: 'Retrieving government information'),
        'preparing_complaint': const AnalysisStageProgress(key: 'preparing_complaint', label: 'Preparing complaint'),
      };

  ReportFlowState copyWith({
    PreparedPhotoAsset? capturedPhoto,
    CapturedGpsSnapshot? capturedGps,
    Map<String, AnalysisStageProgress>? stages,
    bool? analyzing,
    AnalysisDraftModel? draft,
    bool clearDraft = false,
    List<CanonicalIssueModel>? canonicalIssues,
    bool? updatingDraft,
    bool? submitting,
    ComplaintModel? submittedComplaint,
    bool clearSubmitted = false,
    String? errorMessage,
    bool clearError = false,
  }) {
    return ReportFlowState(
      capturedPhoto: capturedPhoto ?? this.capturedPhoto,
      capturedGps: capturedGps ?? this.capturedGps,
      stages: stages ?? this.stages,
      analyzing: analyzing ?? this.analyzing,
      draft: clearDraft ? null : (draft ?? this.draft),
      canonicalIssues: canonicalIssues ?? this.canonicalIssues,
      updatingDraft: updatingDraft ?? this.updatingDraft,
      submitting: submitting ?? this.submitting,
      submittedComplaint: clearSubmitted ? null : (submittedComplaint ?? this.submittedComplaint),
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class ReportFlowController extends StateNotifier<ReportFlowState> {
  final ComplaintRepository _repo;
  final ImageService _imageService;
  final DraftStorageService _draftStorage;
  CancelToken? _activeCancel;

  ReportFlowController(this._repo, this._imageService, this._draftStorage)
      : super(ReportFlowState(stages: ReportFlowState.initialStages()));

  Future<void> setCapturedEvidence({
    required File rawPhoto,
    required CapturedGpsSnapshot gps,
    required String captureSource,
  }) async {
    state = state.copyWith(clearError: true, clearSubmitted: true, clearDraft: true);
    final prepared = await _imageService.prepareForUpload(
      sourceFile: rawPhoto,
      captureSource: captureSource,
    );
    state = state.copyWith(capturedPhoto: prepared, capturedGps: gps);
  }

  Future<bool> runAiAnalysis({
    String language = 'en',
    String? manualIssueType,
    String? manualDescription,
    String? manualAddress,
  }) async {
    final photo = state.capturedPhoto;
    final gps = state.capturedGps;
    if (photo == null || gps == null) {
      state = state.copyWith(errorMessage: 'Capture an issue photograph with fresh GPS first.');
      return false;
    }

    _activeCancel?.cancel();
    _activeCancel = CancelToken();

    final stagesMap = ReportFlowState.initialStages();
    state = state.copyWith(
      analyzing: true,
      stages: stagesMap,
      clearError: true,
      clearDraft: true,
    );

    try {
      final issuesFuture = _repo.listCanonicalIssues().catchError((_) => <CanonicalIssueModel>[]);
      AnalysisDraftModel? completedDraft;

      await for (final evt in _repo.analyzeIssueStream(
        imageFile: photo.file,
        latitude: gps.latitude,
        longitude: gps.longitude,
        gpsAccuracy: gps.accuracyMeters,
        captureSource: photo.captureSource,
        capturedAtUtc: photo.capturedAtUtc,
        language: language,
        manualIssueType: manualIssueType,
        manualDescription: manualDescription,
        manualAddress: manualAddress,
        cancelToken: _activeCancel,
      )) {
        final stageKey = (evt['stage'] ?? '').toString();
        final statusVal = (evt['status'] ?? 'in_progress').toString();
        final msVal = (evt['ms'] as num?)?.toDouble();

        if (stageKey == 'error') {
          state = state.copyWith(
            analyzing: false,
            errorMessage: (evt['message'] ?? 'AI analysis failed.').toString(),
          );
          return false;
        }
        if (stageKey == 'complete' && evt['draft'] is Map<String, dynamic>) {
          completedDraft = AnalysisDraftModel.fromJson(evt['draft'] as Map<String, dynamic>);
        } else if (state.stages.containsKey(stageKey)) {
          final updated = Map<String, AnalysisStageProgress>.from(state.stages);
          updated[stageKey] = updated[stageKey]!.copyWith(status: statusVal, ms: msVal);
          state = state.copyWith(stages: updated);
        }
      }

      final issues = await issuesFuture;
      if (completedDraft == null) {
        state = state.copyWith(
          analyzing: false,
          errorMessage: 'Server ended analysis before draft preparation finished.',
        );
        return false;
      }

      await _draftStorage.saveDraftSnapshot(
        analysisId: completedDraft.analysisId,
        formalDescription: completedDraft.formalDescription,
        landmark: completedDraft.suggestedLandmark,
        authorityId: completedDraft.authorityId,
        language: completedDraft.language,
        localImagePath: photo.file.path,
      );

      state = state.copyWith(
        analyzing: false,
        draft: completedDraft,
        canonicalIssues: issues,
      );
      return true;
    } catch (e) {
      state = state.copyWith(analyzing: false, errorMessage: e.toString());
      return false;
    }
  }

  void cancelAnalysis() {
    _activeCancel?.cancel();
    state = state.copyWith(analyzing: false, errorMessage: 'Analysis cancelled.');
  }

  Future<void> changeIssueCategory(String issueType) async {
    final current = state.draft;
    if (current == null) return;
    state = state.copyWith(updatingDraft: true, clearError: true);
    try {
      final updated = await _repo.changeCategory(analysisId: current.analysisId, issueType: issueType);
      state = state.copyWith(draft: updated, updatingDraft: false);
    } catch (e) {
      state = state.copyWith(updatingDraft: false, errorMessage: e.toString());
    }
  }

  Future<void> reselectAuthority(String authorityId, {String? roadOwnership}) async {
    final current = state.draft;
    if (current == null) return;
    state = state.copyWith(updatingDraft: true, clearError: true);
    try {
      final updated = await _repo.reselectAuthority(
        analysisId: current.analysisId,
        authorityId: authorityId,
        roadOwnership: roadOwnership,
      );
      state = state.copyWith(draft: updated, updatingDraft: false);
    } catch (e) {
      state = state.copyWith(updatingDraft: false, errorMessage: e.toString());
    }
  }

  Future<void> updateDraftLocationOrText({
    String? formalDescription,
    String? landmark,
    double? latitude,
    double? longitude,
    String? formattedAddress,
  }) async {
    final current = state.draft;
    if (current == null) return;
    state = state.copyWith(updatingDraft: true, clearError: true);
    try {
      final updated = await _repo.updateDraft(
        analysisId: current.analysisId,
        formalDescription: formalDescription,
        suggestedLandmark: landmark,
        latitude: latitude,
        longitude: longitude,
        formattedAddress: formattedAddress,
      );
      state = state.copyWith(draft: updated, updatingDraft: false);
    } catch (e) {
      state = state.copyWith(updatingDraft: false, errorMessage: e.toString());
    }
  }

  Future<bool> confirmAndSubmit({
    required String formalDescription,
    required String landmark,
    required bool sharePersonalInfo,
    required bool locationConfirmed,
  }) async {
    final current = state.draft;
    if (current == null || state.submitting) return false;
    state = state.copyWith(submitting: true, clearError: true);
    try {
      final created = await _repo.confirmAndSubmit(
        analysisId: current.analysisId,
        authorityId: current.authorityId,
        formalDescriptionOverride: formalDescription,
        landmarkOverride: landmark,
        sharePersonalInfo: sharePersonalInfo,
        locationConfirmed: locationConfirmed,
      );
      await _draftStorage.clear();
      state = state.copyWith(submitting: false, submittedComplaint: created);
      return true;
    } catch (e) {
      state = state.copyWith(submitting: false, errorMessage: e.toString());
      return false;
    }
  }

  Future<void> discardCurrentDraft() async {
    final current = state.draft;
    if (current != null) {
      await _repo.discardDraft(current.analysisId).catchError((_) {});
    }
    await _draftStorage.clear();
    state = ReportFlowState(stages: ReportFlowState.initialStages());
  }
}

final reportFlowControllerProvider = StateNotifierProvider<ReportFlowController, ReportFlowState>((ref) {
  return ReportFlowController(
    ref.watch(complaintRepositoryProvider),
    ref.watch(imageServiceProvider),
    ref.watch(draftStorageServiceProvider),
  );
});
