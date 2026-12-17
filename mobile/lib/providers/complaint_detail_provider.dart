import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/complaint_model.dart';
import '../models/tracking_model.dart';
import '../repositories/complaint_repository.dart';
import '../repositories/tracking_repository.dart';
import 'dashboard_provider.dart';

class ComplaintDetailState {
  final ComplaintModel? complaint;
  final TrackingDetailsModel? tracking;
  final bool loading;
  final bool syncing;
  final bool submittingFeedback;
  final String? actionMessage;
  final String? errorMessage;

  const ComplaintDetailState({
    this.complaint,
    this.tracking,
    this.loading = false,
    this.syncing = false,
    this.submittingFeedback = false,
    this.actionMessage,
    this.errorMessage,
  });

  ComplaintDetailState copyWith({
    ComplaintModel? complaint,
    TrackingDetailsModel? tracking,
    bool? loading,
    bool? syncing,
    bool? submittingFeedback,
    String? actionMessage,
    bool clearAction = false,
    String? errorMessage,
    bool clearError = false,
  }) {
    return ComplaintDetailState(
      complaint: complaint ?? this.complaint,
      tracking: tracking ?? this.tracking,
      loading: loading ?? this.loading,
      syncing: syncing ?? this.syncing,
      submittingFeedback: submittingFeedback ?? this.submittingFeedback,
      actionMessage: clearAction ? null : (actionMessage ?? this.actionMessage),
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class ComplaintDetailController extends StateNotifier<ComplaintDetailState> {
  final ComplaintRepository _complaints;
  final TrackingRepository _tracking;

  ComplaintDetailController(this._complaints, this._tracking) : super(const ComplaintDetailState());

  Future<void> load(String internalId) async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final results = await Future.wait([
        _complaints.getDetail(internalId),
        _tracking.getTrackingStatus(internalId),
      ]);
      state = state.copyWith(
        complaint: results[0] as ComplaintModel,
        tracking: results[1] as TrackingDetailsModel,
        loading: false,
      );
    } catch (e) {
      state = state.copyWith(loading: false, errorMessage: e.toString());
    }
  }

  Future<void> checkEmailReplies(String internalId) async {
    state = state.copyWith(syncing: true, clearAction: true, clearError: true);
    try {
      final res = await _tracking.checkGmailUpdates();
      final applied = (res['updates_applied'] as num?)?.toInt() ?? 0;
      await load(internalId);
      state = state.copyWith(
        syncing: false,
        actionMessage: applied > 0
            ? 'Synced $applied reply update(s) from Gmail thread.'
            : (res['message'] ?? 'No new Gmail authority replies yet.').toString(),
      );
    } catch (e) {
      state = state.copyWith(syncing: false, errorMessage: e.toString());
    }
  }

  Future<void> syncGovernmentApi(String internalId) async {
    state = state.copyWith(syncing: true, clearAction: true, clearError: true);
    try {
      final res = await _tracking.syncOfficialStatus(internalId);
      await load(internalId);
      state = state.copyWith(
        syncing: false,
        actionMessage: (res['sync_message'] ?? 'Official status checked.').toString(),
      );
    } catch (e) {
      state = state.copyWith(syncing: false, errorMessage: e.toString());
    }
  }

  Future<bool> submitResolutionFeedback({
    required String internalId,
    required String resolutionStatus,
    String? comments,
    File? evidencePhoto,
  }) async {
    state = state.copyWith(submittingFeedback: true, clearAction: true, clearError: true);
    try {
      await _complaints.submitResolutionFeedback(
        internalId: internalId,
        resolutionStatus: resolutionStatus,
        comments: comments,
        evidencePhoto: evidencePhoto,
      );
      await load(internalId);
      state = state.copyWith(
        submittingFeedback: false,
        actionMessage: resolutionStatus == 'confirmed_resolved'
            ? 'Resolution confirmed. Thank you for verifying!'
            : 'Dispute recorded — official status preserved for follow-up.',
      );
      return true;
    } catch (e) {
      state = state.copyWith(submittingFeedback: false, errorMessage: e.toString());
      return false;
    }
  }

  Future<void> simulateDemoStage(String internalId, String stage) async {
    state = state.copyWith(syncing: true, clearAction: true, clearError: true);
    try {
      await _complaints.simulateDemoReply(
        internalId: internalId,
        stage: stage,
        officialTicketId: stage == 'acknowledgement' ? 'DEMO-REG-2026' : null,
        workCompletionPercentage: stage == 'work_started' ? 45 : null,
      );
      await load(internalId);
      state = state.copyWith(
        syncing: false,
        actionMessage: 'Processed simulated $stage reply through Gmail LangGraph pipeline.',
      );
    } catch (e) {
      state = state.copyWith(syncing: false, errorMessage: e.toString());
    }
  }
}

final complaintDetailControllerProvider =
    StateNotifierProvider.autoDispose<ComplaintDetailController, ComplaintDetailState>((ref) {
  return ComplaintDetailController(
    ref.watch(complaintRepositoryProvider),
    ref.watch(trackingRepositoryProvider),
  );
});
