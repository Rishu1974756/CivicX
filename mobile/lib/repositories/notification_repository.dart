import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../models/notification_model.dart';

class NotificationsResult {
  final List<NotificationItem> notifications;
  final int unreadCount;

  const NotificationsResult({required this.notifications, required this.unreadCount});
}

class NotificationRepository {
  final ApiClient _api;

  NotificationRepository(this._api);

  Future<NotificationsResult> list({bool unreadOnly = false, int limit = 30}) async {
    final json = await _api.getJson(
      ApiEndpoints.notifications,
      queryParameters: {'unread_only': unreadOnly, 'limit': limit},
    );
    final list = (json['notifications'] as List<dynamic>?) ?? const [];
    return NotificationsResult(
      notifications: list.whereType<Map<String, dynamic>>().map(NotificationItem.fromJson).toList(),
      unreadCount: (json['unread_count'] as num?)?.toInt() ?? 0,
    );
  }

  Future<void> markRead(String notificationId) async {
    await _api.postJson(ApiEndpoints.markNotificationRead(notificationId));
  }

  Future<void> markAllRead() async {
    await _api.postJson(ApiEndpoints.markAllNotificationsRead);
  }
}
