import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

import '../core/config/app_config.dart';
import '../core/constants/api_endpoints.dart';
import '../core/network/api_client.dart';
import '../core/utils/app_logger.dart';

/// Optional Firebase Cloud Messaging integration for future push notifications.
/// Fails cleanly with zero crashes when Firebase config files are not yet provisioned.
class PushNotificationService {
  final ApiClient _apiClient;
  bool _initialized = false;

  PushNotificationService({required ApiClient apiClient}) : _apiClient = apiClient;

  Future<void> initAndSyncToken() async {
    if (!AppConfig.fcmEnabled) return;
    try {
      if (!_initialized) {
        await Firebase.initializeApp();
        _initialized = true;
      }
      final messaging = FirebaseMessaging.instance;
      await messaging.requestPermission(alert: true, badge: true, sound: true);
      final token = await messaging.getToken();
      if (token != null && token.length >= 12) {
        await _apiClient.postJson(
          ApiEndpoints.deviceToken,
          data: {'fcm_token': token, 'platform': 'android'},
        );
      }
      FirebaseMessaging.instance.onTokenRefresh.listen((newTok) {
        if (newTok.length >= 12) {
          _apiClient.postJson(
            ApiEndpoints.deviceToken,
            data: {'fcm_token': newTok, 'platform': 'android'},
          ).catchError((_) => <String, dynamic>{});
        }
      });
    } catch (e) {
      AppLogger.info('PushNotificationService', 'FCM unavailable cleanly skipped (${e.runtimeType})');
    }
  }
}
