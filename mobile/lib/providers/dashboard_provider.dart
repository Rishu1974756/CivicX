import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/complaint_model.dart';
import '../models/notification_model.dart';
import '../repositories/complaint_repository.dart';
import '../repositories/notification_repository.dart';
import '../repositories/tracking_repository.dart';
import '../services/location_service.dart';
import 'auth_provider.dart';

final complaintRepositoryProvider = Provider<ComplaintRepository>((ref) {
  return ComplaintRepository(ref.watch(apiClientProvider));
});

final trackingRepositoryProvider = Provider<TrackingRepository>((ref) {
  return TrackingRepository(ref.watch(apiClientProvider));
});

final notificationRepositoryProvider = Provider<NotificationRepository>((ref) {
  return NotificationRepository(ref.watch(apiClientProvider));
});

class DashboardState {
  final ComplaintsSummaryModel summary;
  final List<ComplaintModel> recentComplaints;
  final List<NotificationItem> latestUpdates;
  final CapturedGpsSnapshot? currentLocation;
  final bool loading;
  final bool checkingEmailUpdates;
  final String? updateBanner;
  final String? errorMessage;

  const DashboardState({
    this.summary = const ComplaintsSummaryModel(),
    this.recentComplaints = const [],
    this.latestUpdates = const [],
    this.currentLocation,
    this.loading = false,
    this.checkingEmailUpdates = false,
    this.updateBanner,
    this.errorMessage,
  });

  DashboardState copyWith({
    ComplaintsSummaryModel? summary,
    List<ComplaintModel>? recentComplaints,
    List<NotificationItem>? latestUpdates,
    CapturedGpsSnapshot? currentLocation,
    bool? loading,
    bool? checkingEmailUpdates,
    String? updateBanner,
    bool clearBanner = false,
    String? errorMessage,
    bool clearError = false,
  }) {
    return DashboardState(
      summary: summary ?? this.summary,
      recentComplaints: recentComplaints ?? this.recentComplaints,
      latestUpdates: latestUpdates ?? this.latestUpdates,
      currentLocation: currentLocation ?? this.currentLocation,
      loading: loading ?? this.loading,
      checkingEmailUpdates: checkingEmailUpdates ?? this.checkingEmailUpdates,
      updateBanner: clearBanner ? null : (updateBanner ?? this.updateBanner),
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class DashboardController extends StateNotifier<DashboardState> {
  final ComplaintRepository _complaints;
  final NotificationRepository _notifications;
  final TrackingRepository _tracking;
  final LocationService _locationService;

  DashboardController(this._complaints, this._notifications, this._tracking, this._locationService)
      : super(const DashboardState());

  Future<void> loadDashboard({bool silent = false}) async {
    if (!silent) {
      state = state.copyWith(loading: true, clearError: true);
    }
    try {
      final results = await Future.wait([
        _complaints.listMyComplaints(limit: 5),
        _notifications.list(limit: 4),
      ]);
      final listRes = results[0] as ComplaintsListResponse;
      final notifRes = results[1] as NotificationsResult;
      final gps = state.currentLocation ?? await _locationService.tryGetLastKnownLocation();

      state = state.copyWith(
        summary: listRes.summary,
        recentComplaints: listRes.complaints,
        latestUpdates: notifRes.notifications,
        currentLocation: gps,
        loading: false,
      );
    } catch (e) {
      state = state.copyWith(loading: false, errorMessage: e.toString());
    }
  }

  Future<void> checkEmailUpdates() async {
    state = state.copyWith(checkingEmailUpdates: true, clearBanner: true, clearError: true);
    try {
      final res = await _tracking.checkGmailUpdates();
      final applied = (res['updates_applied'] as num?)?.toInt() ?? 0;
      final msg = applied > 0
          ? 'Applied $applied authority email update(s) to your dashboard.'
          : (res['message'] ?? 'Checked active complaint threads — no new replies yet.').toString();
      state = state.copyWith(checkingEmailUpdates: false, updateBanner: msg);
      if (applied > 0) {
        await loadDashboard(silent: true);
      }
    } catch (e) {
      state = state.copyWith(checkingEmailUpdates: false, errorMessage: e.toString());
    }
  }
}

final dashboardControllerProvider = StateNotifierProvider<DashboardController, DashboardState>((ref) {
  return DashboardController(
    ref.watch(complaintRepositoryProvider),
    ref.watch(notificationRepositoryProvider),
    ref.watch(trackingRepositoryProvider),
    ref.watch(locationServiceProvider),
  );
});
