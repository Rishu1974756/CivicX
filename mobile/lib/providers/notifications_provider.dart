import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/notification_model.dart';
import '../repositories/notification_repository.dart';
import 'dashboard_provider.dart';

class NotificationsState {
  final List<NotificationItem> items;
  final int unreadCount;
  final bool loading;
  final String? errorMessage;

  const NotificationsState({
    this.items = const [],
    this.unreadCount = 0,
    this.loading = false,
    this.errorMessage,
  });

  NotificationsState copyWith({
    List<NotificationItem>? items,
    int? unreadCount,
    bool? loading,
    String? errorMessage,
    bool clearError = false,
  }) {
    return NotificationsState(
      items: items ?? this.items,
      unreadCount: unreadCount ?? this.unreadCount,
      loading: loading ?? this.loading,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
    );
  }
}

class NotificationsController extends StateNotifier<NotificationsState> {
  final NotificationRepository _repo;

  NotificationsController(this._repo) : super(const NotificationsState());

  Future<void> load() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final res = await _repo.list(limit: 50);
      state = state.copyWith(items: res.notifications, unreadCount: res.unreadCount, loading: false);
    } catch (e) {
      state = state.copyWith(loading: false, errorMessage: e.toString());
    }
  }

  Future<void> markRead(String id) async {
    await _repo.markRead(id);
    await load();
  }

  Future<void> markAllRead() async {
    await _repo.markAllRead();
    await load();
  }
}

final notificationsControllerProvider = StateNotifierProvider<NotificationsController, NotificationsState>((ref) {
  return NotificationsController(ref.watch(notificationRepositoryProvider));
});
